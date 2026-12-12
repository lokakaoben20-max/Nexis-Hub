package com.nexishub.app

import com.nexishub.app.data.ApiClient
import com.nexishub.app.data.DeviceVerification
import com.nexishub.app.data.IntegrityTokens
import com.nexishub.app.data.MemorySessionVault
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.StoredSession
import java.time.Instant
import java.util.Base64
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Vérification du téléphone par Google, contre un faux serveur. */
class DeviceVerificationTest {
    private val now = Instant.parse("2026-12-12T09:00:00Z")
    private lateinit var server: FakeServer
    private lateinit var signer: MemoryDeviceSigner
    private lateinit var api: ApiClient
    private val nonces = mutableListOf<String>()

    @Before
    fun setUp() {
        server = FakeServer()
        signer = MemoryDeviceSigner()
        val vault = MemorySessionVault()
        vault.save(
            StoredSession(
                accessToken = "acc", accessExpiresAt = now.plusSeconds(600),
                refreshToken = "ref", refreshExpiresAt = now.plusSeconds(86_400), deviceId = 7, phone = "+243812345678",
            ),
        )
        api = ApiClient("https://nexis.test/", vault, signer, server, appVersion = "1.0.0", clock = { now })
    }

    private fun verification(token: String = "jeton-google") = DeviceVerification(
        api,
        object : IntegrityTokens {
            override suspend fun token(nonce: String): String {
                nonces += nonce
                if (token.isEmpty()) throw NexisRefusal("integrity_unavailable")
                return token
            }
        },
        clock = { now },
    )

    private fun devices(attestation: String, expires: String?) = server.on(
        "GET", "/api/app/v1/me/devices", 200,
        """{"devices": [{"id": 7, "platform": "android", "current": true, "attestation": "$attestation",
           "attestation_expires_at": ${expires?.let { "\"$it\"" } ?: "null"}, "created_at": "2026-12-01T08:00:00",
           "money_unlocked_at": "2026-12-01T08:00:00"}]}""",
    )

    @Test
    fun theNonceIsTheOneTheServerExpects() {
        // Même valeur que test_the_apps_compute_the_same_nonce_as_the_server.
        val key = Base64.getEncoder().encodeToString("cle-de-test".toByteArray())
        assertEquals("43Jk_8yjwfpHxOF1X_a_guwFNxWv2RdcR9kpcsBPHo4", DeviceVerification.nonce("defi-42", key))
    }

    @Test
    fun anUnverifiedPhoneAsksGoogleWithTheChallengeAndSendsTheSignedToken() = runBlocking {
        devices("unverified", null)
        server.on("POST", "/api/app/v1/me/device/attestation/challenge", 200, """{"challenge": "defi-1", "platform": "android"}""")
        server.on("POST", "/api/app/v1/me/device/attestation", 200, """{"attestation": "verified"}""")

        assertTrue(verification().ensureVerified())

        assertEquals(listOf(DeviceVerification.nonce("defi-1", signer.publicKeyBase64())), nonces)
        val sent = server.body("/api/app/v1/me/device/attestation")
        assertEquals("defi-1", sent.getString("challenge"))
        assertEquals("jeton-google", sent.getJSONObject("google").getString("token"))
        // Les deux demandes sont signées par la clé du téléphone.
        assertTrue(server.header("/api/app/v1/me/device/attestation", "X-Request-Signature") != null)
        assertTrue(server.header("/api/app/v1/me/device/attestation/challenge", "X-Request-Signature") != null)
    }

    @Test
    fun aRecentVerificationIsNotRedone() = runBlocking {
        devices("verified", "2027-01-05T09:00:00")

        assertTrue(verification().ensureVerified())

        assertTrue(nonces.isEmpty())
        assertNull(server.header("/api/app/v1/me/device/attestation/challenge", "X-Request-Signature"))
    }

    @Test
    fun aVerificationEndingWithinThreeDaysIsRenewed() = runBlocking {
        devices("verified", "2026-12-14T09:00:00")
        server.on("POST", "/api/app/v1/me/device/attestation/challenge", 200, """{"challenge": "defi-2"}""")
        server.on("POST", "/api/app/v1/me/device/attestation", 200, """{"attestation": "verified"}""")

        assertTrue(verification().ensureVerified())
        assertEquals(1, nonces.size)
    }

    @Test
    fun aRefusalOrGoogleUnavailableLeavesThePhoneUnverifiedWithoutCrashing() = runBlocking {
        devices("unverified", null)
        server.on("POST", "/api/app/v1/me/device/attestation/challenge", 200, """{"challenge": "defi-3"}""")
        server.on("POST", "/api/app/v1/me/device/attestation", 403, """{"detail": {"code": "device_attestation_refused"}}""")

        assertFalse(verification().ensureVerified())
        assertFalse(verification(token = "").ensureVerified())
        server.offline = true
        assertFalse(verification().ensureVerified())
    }
}
