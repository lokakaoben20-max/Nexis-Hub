package com.nexishub.app.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import java.security.KeyPair
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.MessageDigest
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneOffset
import java.time.format.DateTimeParseException
import java.util.Base64
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONException
import org.json.JSONObject

/** Adresse du serveur, écrite au moment de construire l'app
 * (`NEXIS_API_BASE_URL`, champ `BuildConfig.NEXIS_API_BASE_URL`). Vide :
 * l'app tourne en démonstration, sans aucun appel réseau. */
object ServerConfig {
    /** Toujours en HTTPS : un jeton ou un code ne passe jamais en clair. */
    fun baseUrl(raw: String): String? {
        val value = raw.trim()
        if (value.isEmpty()) return null
        val uri = runCatching { URI(value) }.getOrNull() ?: return null
        if (uri.scheme != "https" || uri.host.isNullOrEmpty()) return null
        return if (value.endsWith("/")) value else "$value/"
    }
}

/** Préfixes des messages signés : les mêmes que le serveur
 * (`backend/app/app_sessions.py`). */
object SignedMessage {
    fun login(challengeId: String) = "nexis-app-login-v1\n$challengeId"

    fun refresh(refreshToken: String) = "nexis-app-refresh-v1\n${sha256Hex(refreshToken)}"

    fun request(method: String, path: String, body: ByteArray, timestamp: String, nonce: String, accessToken: String) =
        listOf(
            "nexis-app-request-v1", method.uppercase(), path, sha256Hex(body), timestamp, nonce,
            sha256Hex(accessToken),
        ).joinToString("\n")

    fun sha256Hex(text: String): String = sha256Hex(text.toByteArray(Charsets.UTF_8))

    fun sha256Hex(data: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(data).joinToString("") { "%02x".format(it) }
}

/** La clé P-256 de ce téléphone. Le serveur n'en connaît que la clé
 * publique ; chaque connexion, renouvellement ou demande sensible est signé
 * par elle. */
interface DeviceSigner {
    /** Clé publique au format SubjectPublicKeyInfo (DER), en base64. */
    fun publicKeyBase64(): String

    /** Signature ECDSA P-256 / SHA-256 au format DER, en base64. */
    fun sign(message: String): String
}

/** Clé créée dans le Keystore d'Android (puce sécurisée quand le téléphone
 * en a une) et jamais exportée. */
class KeystoreDeviceSigner : DeviceSigner {
    private val keyPair: KeyPair by lazy { loadOrCreate() }

    override fun publicKeyBase64(): String = guarded {
        Base64.getEncoder().encodeToString(keyPair.public.encoded)
    }

    override fun sign(message: String): String = guarded { signWith(keyPair.private, message) }

    private fun loadOrCreate(): KeyPair {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val existing = store.getKey(ALIAS, null) as? PrivateKey
        val certificate = store.getCertificate(ALIAS)
        if (existing != null && certificate != null) return KeyPair(certificate.publicKey, existing)
        val generator = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore")
        generator.initialize(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_SIGN)
                .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
                .setDigests(KeyProperties.DIGEST_SHA256)
                .build(),
        )
        return generator.generateKeyPair()
    }

    private inline fun <T> guarded(block: () -> T): T = try {
        block()
    } catch (error: java.security.GeneralSecurityException) {
        throw NexisRefusal("device_key_unavailable")
    } catch (error: IOException) {
        throw NexisRefusal("device_key_unavailable")
    }

    private companion object {
        const val ALIAS = "nexis_device_key"
    }
}

private fun signWith(key: PrivateKey, message: String): String {
    val signature = Signature.getInstance("SHA256withECDSA")
    signature.initSign(key)
    signature.update(message.toByteArray(Charsets.UTF_8))
    return Base64.getEncoder().encodeToString(signature.sign())
}

/** Les jetons de la session, gardés sur ce téléphone seulement. */
data class StoredSession(
    val accessToken: String,
    val accessExpiresAt: Instant,
    val refreshToken: String,
    val refreshExpiresAt: Instant,
    val deviceId: Int,
    /** Le numéro tapé à la connexion (le serveur ne le renvoie que masqué). */
    val phone: String? = null,
) {
    fun toJson(): String = JSONObject()
        .put("access_token", accessToken)
        .put("access_expires_at", accessExpiresAt.toString())
        .put("refresh_token", refreshToken)
        .put("refresh_expires_at", refreshExpiresAt.toString())
        .put("device_id", deviceId)
        .apply { if (phone != null) put("phone", phone) }
        .toString()

    companion object {
        fun fromJson(text: String): StoredSession? = try {
            val json = JSONObject(text)
            StoredSession(
                accessToken = json.getString("access_token"),
                accessExpiresAt = Instant.parse(json.getString("access_expires_at")),
                refreshToken = json.getString("refresh_token"),
                refreshExpiresAt = Instant.parse(json.getString("refresh_expires_at")),
                deviceId = json.getInt("device_id"),
                phone = json.optString("phone").takeIf { it.isNotEmpty() },
            )
        } catch (error: JSONException) {
            null
        } catch (error: DateTimeParseException) {
            null
        }

        /** Les jetons rendus par `/auth/challenges/{id}/verify` et `/auth/refresh`. */
        fun fromTokens(json: JSONObject, phone: String? = null): StoredSession = try {
            fun date(key: String) = ServerDate.parse(json.getString(key)) ?: throw NexisRefusal("unreadable_response")
            StoredSession(
                accessToken = json.getString("access_token"),
                accessExpiresAt = date("access_expires_at"),
                refreshToken = json.getString("refresh_token"),
                refreshExpiresAt = date("refresh_expires_at"),
                deviceId = json.getInt("device_id"),
                phone = phone,
            )
        } catch (error: JSONException) {
            throw NexisRefusal("unreadable_response")
        }
    }
}

interface SessionVault {
    fun load(): StoredSession?
    fun save(session: StoredSession)
    fun erase()
}

/** Session chiffrée (AES-GCM) par une clé du Keystore qui ne quitte pas ce
 * téléphone : une copie des préférences ailleurs ne se lit pas. */
class KeystoreSessionVault(context: Context) : SessionVault {
    private val prefs = context.getSharedPreferences("nexis_session", Context.MODE_PRIVATE)

    override fun load(): StoredSession? {
        val stored = prefs.getString("session", null) ?: return null
        return try {
            val bytes = Base64.getDecoder().decode(stored)
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, bytes, 0, IV_LENGTH))
            val plain = cipher.doFinal(bytes, IV_LENGTH, bytes.size - IV_LENGTH)
            StoredSession.fromJson(String(plain, Charsets.UTF_8))
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            // Illisible (clé changée, restauration d'une sauvegarde) : aucune session.
            erase()
            null
        }
    }

    override fun save(session: StoredSession) {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val sealed = cipher.iv + cipher.doFinal(session.toJson().toByteArray(Charsets.UTF_8))
        check(cipher.iv.size == IV_LENGTH)
        prefs.edit().putString("session", Base64.getEncoder().encodeToString(sealed)).commit()
    }

    override fun erase() {
        prefs.edit().clear().commit()
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return generator.generateKey()
    }

    private companion object {
        const val ALIAS = "nexis_session_key"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val IV_LENGTH = 12
    }
}

class MemorySessionVault(private var session: StoredSession? = null) : SessionVault {
    override fun load(): StoredSession? = session
    override fun save(session: StoredSession) {
        this.session = session
    }
    override fun erase() {
        session = null
    }
}

/** Le serveur écrit ses dates en UTC, sans fuseau (`2026-12-04T08:30:00`),
 * parfois avec des fractions de seconde ou `+00:00`. */
object ServerDate {
    fun parse(text: String): Instant? {
        var value = text.trim()
        if (value.endsWith("Z")) value = value.dropLast(1)
        if (value.endsWith("+00:00")) value = value.dropLast(6)
        return try {
            LocalDateTime.parse(value).toInstant(ZoneOffset.UTC)
        } catch (error: DateTimeParseException) {
            null
        }
    }
}

/** Réponse du serveur : ses octets (une photo), lus aussi comme texte (JSON). */
class HttpResponse(val status: Int, val bytes: ByteArray) {
    constructor(status: Int, body: String) : this(status, body.toByteArray(Charsets.UTF_8))

    val body: String get() = String(bytes, Charsets.UTF_8)
}

/** L'envoi réseau, remplaçable dans les tests. Une panne de réseau lève
 * `IOException`. */
fun interface HttpTransport {
    suspend fun send(method: String, url: String, headers: Map<String, String>, body: ByteArray?): HttpResponse
}

class UrlConnectionTransport : HttpTransport {
    override suspend fun send(
        method: String, url: String, headers: Map<String, String>, body: ByteArray?,
    ): HttpResponse = withContext(Dispatchers.IO) {
        val connection = URL(url).openConnection() as HttpURLConnection
        try {
            connection.requestMethod = method
            connection.connectTimeout = 20_000
            connection.readTimeout = 20_000
            connection.instanceFollowRedirects = false
            connection.useCaches = false
            headers.forEach { (name, value) -> connection.setRequestProperty(name, value) }
            if (body != null) {
                connection.doOutput = true
                connection.setFixedLengthStreamingMode(body.size)
                connection.outputStream.use { it.write(body) }
            }
            val status = connection.responseCode
            val stream = if (status >= 400) connection.errorStream else connection.inputStream
            val bytes = stream?.use { it.readBytes() } ?: ByteArray(0)
            HttpResponse(status, bytes)
        } finally {
            connection.disconnect()
        }
    }
}

/** Appels à `/api/app/v1`. Les refus du serveur (`{"detail": {"code": …}}`)
 * deviennent `NexisRefusal(code)` ; un réseau absent devient `offline`. Un
 * jeton d'accès expiré est renouvelé une seule fois, par la clé du téléphone ;
 * si le renouvellement est refusé, la session est fermée. */
class ApiClient(
    baseUrl: String,
    private val vault: SessionVault,
    private val signer: DeviceSigner,
    private val transport: HttpTransport = UrlConnectionTransport(),
    private val appVersion: String,
    private val clock: () -> Instant = { Instant.now() },
) {
    private val base = baseUrl.trimEnd('/')
    private val basePath = URI(base).rawPath.orEmpty()

    /** Un seul renouvellement à la fois : le serveur coupe toute la famille
     * de sessions si un ancien jeton de renouvellement revient. */
    private val refreshLock = Mutex()

    /** Appelé quand le serveur ne reconnaît plus la session : l'app revient
     * à l'écran de bienvenue. */
    var onSessionLost: (() -> Unit)? = null

    /** Le serveur répond « NexisHub est en maintenance » (503 `maintenance`). */
    var onMaintenance: (() -> Unit)? = null

    val session: StoredSession? get() = vault.load()

    fun store(session: StoredSession) = vault.save(session)

    val deviceKey: DeviceSigner get() = signer

    suspend fun get(path: String, authorized: Boolean = false): JSONObject = call("GET", path, null, authorized)

    /** `idempotencyKey` : la même à chaque nouvel essai de la même demande
     * (en-tête `Idempotency-Key`) ; le serveur rend alors la même réponse. */
    suspend fun send(
        method: String, path: String, body: JSONObject, authorized: Boolean = false, idempotencyKey: String? = null,
    ): JSONObject = call(method, path, body.toString().toByteArray(Charsets.UTF_8), authorized, idempotencyKey = idempotencyKey)

    /** Demande signée par la clé du téléphone (couper un téléphone, argent). */
    suspend fun signed(method: String, path: String, body: JSONObject? = null): JSONObject {
        val bytes = body?.toString()?.toByteArray(Charsets.UTF_8) ?: ByteArray(0)
        return call(method, path, if (method == "GET" || method == "DELETE") null else bytes, true, signedBody = bytes)
    }

    /** Fichier envoyé tel quel (une photo JPEG), demande signée. */
    suspend fun signedFile(method: String, path: String, bytes: ByteArray, contentType: String): JSONObject =
        json(callRaw(method, path, bytes, true, signedBody = bytes, contentType = contentType))

    /** Fichier lu avec la session (une photo) : ses octets tels quels. */
    suspend fun file(path: String): ByteArray = callRaw("GET", path, null, true).bytes

    private suspend fun call(
        method: String, path: String, body: ByteArray?, authorized: Boolean,
        signedBody: ByteArray? = null, idempotencyKey: String? = null,
    ): JSONObject {
        return json(callRaw(method, path, body, authorized, signedBody, idempotencyKey))
    }

    private fun json(response: HttpResponse): JSONObject = try {
        JSONObject(response.body)
    } catch (error: JSONException) {
        throw NexisRefusal("unreadable_response")
    }

    /** L'appel, sa réponse réussie telle quelle ; un refus lève `NexisRefusal`. */
    private suspend fun callRaw(
        method: String, path: String, body: ByteArray?, authorized: Boolean,
        signedBody: ByteArray? = null, idempotencyKey: String? = null,
        contentType: String = "application/json", retried: Boolean = false,
    ): HttpResponse {
        var token: String? = null
        if (authorized) {
            val current = vault.load() ?: throw NexisRefusal("unauthorized")
            token = if (current.accessExpiresAt.isAfter(clock().plusSeconds(30))) {
                current.accessToken
            } else {
                refreshed(force = false).accessToken
            }
        }
        val fullPath = "$basePath/api/app/v1$path"
        val headers = buildMap {
            put("X-App-Version", appVersion)
            put("Accept", "application/json")
            if (token != null) put("Authorization", "Bearer $token")
            if (body != null) put("Content-Type", contentType)
            if (idempotencyKey != null) put("Idempotency-Key", idempotencyKey)
            if (signedBody != null && token != null) {
                val timestamp = clock().epochSecond.toString()
                val nonce = UUID.randomUUID().toString().replace("-", "")
                val message = SignedMessage.request(method, fullPath, signedBody, timestamp, nonce, token)
                put("X-Request-Timestamp", timestamp)
                put("X-Request-Nonce", nonce)
                put("X-Request-Signature", signer.sign(message))
            }
        }
        val response = try {
            transport.send(method, "$base/api/app/v1$path", headers, body)
        } catch (error: IOException) {
            throw NexisRefusal("offline")
        }
        if (response.status in 200..299) return response
        val code = errorCode(response.body) ?: "http_${response.status}"
        if (authorized && response.status == 401 && !retried && code == "unauthorized") {
            // Jeton refusé avant son heure (coupé ailleurs ?) : un seul
            // renouvellement, puis on abandonne.
            refreshed(force = true)
            return callRaw(method, path, body, authorized, signedBody, idempotencyKey, contentType, retried = true)
        }
        if (authorized && response.status == 401) sessionLost()
        if (response.status == 503 && code == "maintenance") onMaintenance?.invoke()
        throw NexisRefusal(code)
    }

    /** Ferme la session : effacée d'abord de ce téléphone (une nouvelle
     * connexion qui suivrait n'est jamais touchée), puis coupée sur le
     * serveur avec les jetons gardés de côté. Sans réseau, le serveur la
     * laisse expirer seule. */
    suspend fun signOut() {
        val current = refreshLock.withLock { vault.load().also { vault.erase() } } ?: return
        try {
            var token = current.accessToken
            if (!current.accessExpiresAt.isAfter(clock().plusSeconds(30))) {
                if (!current.refreshExpiresAt.isAfter(clock())) return
                val body = JSONObject()
                    .put("refresh_token", current.refreshToken)
                    .put("signature", signer.sign(SignedMessage.refresh(current.refreshToken)))
                token = StoredSession.fromTokens(
                    call("POST", "/auth/refresh", body.toString().toByteArray(Charsets.UTF_8), authorized = false),
                ).accessToken
            }
            transport.send(
                "POST", "$base/api/app/v1/auth/logout",
                mapOf(
                    "X-App-Version" to appVersion, "Accept" to "application/json",
                    "Authorization" to "Bearer $token", "Content-Type" to "application/json",
                ),
                "{}".toByteArray(Charsets.UTF_8),
            )
        } catch (error: NexisRefusal) {
            // Déjà fermée ou refusée par le serveur : rien de plus à faire ici.
        } catch (error: IOException) {
            // Sans réseau : la session expire seule sur le serveur.
        }
    }

    private fun errorCode(text: String): String? = try {
        JSONObject(text).optJSONObject("detail")?.optString("code")?.takeIf { it.isNotEmpty() }
    } catch (error: JSONException) {
        null
    }

    private suspend fun refreshed(force: Boolean): StoredSession = refreshLock.withLock {
        val current = vault.load() ?: throw NexisRefusal("unauthorized")
        // Un autre appel vient peut-être de renouveler : on reprend son jeton.
        if (!force && current.accessExpiresAt.isAfter(clock().plusSeconds(30))) current else renew(current)
    }

    private suspend fun renew(current: StoredSession): StoredSession {
        return try {
            if (!current.refreshExpiresAt.isAfter(clock())) throw NexisRefusal("unauthorized")
            val body = JSONObject()
                .put("refresh_token", current.refreshToken)
                .put("signature", signer.sign(SignedMessage.refresh(current.refreshToken)))
            val tokens = call("POST", "/auth/refresh", body.toString().toByteArray(Charsets.UTF_8), authorized = false)
            val next = StoredSession.fromTokens(tokens, phone = current.phone)
            vault.save(next)
            next
        } catch (refusal: NexisRefusal) {
            if (refusal.code != "offline") sessionLost()
            throw refusal
        }
    }

    private fun sessionLost() {
        vault.erase()
        onSessionLost?.invoke()
    }
}
