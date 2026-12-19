package com.nexishub.app.data

import android.content.Context
import com.google.android.play.core.integrity.IntegrityManagerFactory
import com.google.android.play.core.integrity.IntegrityTokenRequest
import java.security.MessageDigest
import java.time.Instant
import java.util.Base64
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.suspendCancellableCoroutine
import org.json.JSONException
import org.json.JSONObject

/** Ce qui demande à Google de garantir l'app et le téléphone : Play
 * Integrity dans l'app, une réponse fabriquée dans les tests. */
interface IntegrityTokens {
    /** Jeton Play Integrity pour ce nonce (base64 « URL », sans `=`). */
    suspend fun token(nonce: String): String
}

/** Play Integrity (requête classique, avec nonce). `cloudProjectNumber` :
 * le numéro du projet Google Cloud relié à l'app dans la Play Console ; 0
 * pour une app installée depuis Google Play, qui le connaît déjà. */
class PlayIntegrityTokens(context: Context, private val cloudProjectNumber: Long) : IntegrityTokens {
    private val manager = IntegrityManagerFactory.create(context.applicationContext)

    override suspend fun token(nonce: String): String = suspendCancellableCoroutine { continuation ->
        val request = IntegrityTokenRequest.builder().setNonce(nonce).apply {
            if (cloudProjectNumber > 0) setCloudProjectNumber(cloudProjectNumber)
        }.build()
        manager.requestIntegrityToken(request)
            .addOnSuccessListener { continuation.resume(it.token()) }
            .addOnFailureListener { continuation.resumeWithException(NexisRefusal("integrity_unavailable")) }
    }
}

/** Vérification de ce téléphone par Google, comme le serveur l'attend
 * (`backend/app/attestation.py`) : un défi, puis le jeton de Google sur
 * l'empreinte de « nexis-app-attest-v1, défi, empreinte de la clé du
 * téléphone ». Sans elle, aucune sortie d'argent ni décision d'argent d'un
 * admin ne part de ce téléphone. Une vérification vaut 30 jours ; elle est
 * refaite quand il en reste moins de 3. */
class DeviceVerification(
    private val api: ApiClient,
    private val tokens: IntegrityTokens,
    private val clock: () -> Instant = { Instant.now() },
) {
    /** Vrai si le téléphone est vérifié (déjà, ou à l'instant). Ne lève
     * jamais : sans réseau ou sans Google, on réessaiera au prochain lancement. */
    suspend fun ensureVerified(): Boolean = try {
        if (stillVerified()) true else verify()
    } catch (refusal: NexisRefusal) {
        false
    } catch (unreadable: JSONException) {
        false
    }

    private suspend fun stillVerified(): Boolean {
        val devices = api.get("/me/devices", authorized = true).getJSONArray("devices")
        val current = (0 until devices.length()).map { devices.getJSONObject(it) }
            .firstOrNull { it.optBoolean("current") } ?: return false
        if (current.optString("attestation") != "verified") return false
        val expires = current.optStringOrNull("attestation_expires_at")?.let(ServerDate::parse) ?: return false
        return expires.isAfter(clock().plusSeconds(RENEW_BEFORE_SECONDS))
    }

    private suspend fun verify(): Boolean {
        val challenge = api.signed("POST", "/me/device/attestation/challenge").getString("challenge")
        val nonce = nonce(challenge, api.deviceKey.publicKeyBase64())
        val token = tokens.token(nonce)
        val answer = api.signed(
            "POST", "/me/device/attestation",
            JSONObject().put("challenge", challenge).put("google", JSONObject().put("token", token)),
        )
        return answer.optString("attestation") == "verified"
    }

    companion object {
        const val CONTEXT = "nexis-app-attest-v1"
        private const val RENEW_BEFORE_SECONDS = 3L * 24 * 3600

        /** Base64 « URL » sans `=` de SHA-256(contexte, défi, empreinte de la
         * clé publique du téléphone), séparés par des retours à la ligne. */
        fun nonce(challenge: String, publicKeyBase64: String): String {
            val thumbprint = SignedMessage.sha256Hex(Base64.getDecoder().decode(publicKeyBase64))
            val digest = MessageDigest.getInstance("SHA-256")
                .digest("$CONTEXT\n$challenge\n$thumbprint".toByteArray(Charsets.UTF_8))
            return Base64.getUrlEncoder().withoutPadding().encodeToString(digest)
        }
    }
}
