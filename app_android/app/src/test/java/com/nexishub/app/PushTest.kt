package com.nexishub.app

import com.nexishub.app.data.ApiClient
import com.nexishub.app.data.MemorySessionVault
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.PushSync
import com.nexishub.app.data.PushTokens
import com.nexishub.app.data.SignedMessage
import com.nexishub.app.data.StoredSession
import java.security.KeyFactory
import java.security.Signature
import java.security.spec.X509EncodedKeySpec
import java.time.Instant
import java.util.Base64
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Le jeton de push du téléphone auprès du serveur (data/Push.kt). */
class PushTest {
    private val now = Instant.parse("2026-12-19T10:00:00Z")
    private val path = "/api/app/v1/me/push-token"
    private lateinit var server: FakeServer
    private lateinit var vault: MemorySessionVault
    private lateinit var signer: MemoryDeviceSigner
    private lateinit var sync: PushSync
    private var allowed = true
    private var token = "fcm-token-0000000000000001"

    @Before
    fun setUp() {
        server = FakeServer()
        vault = MemorySessionVault()
        signer = MemoryDeviceSigner()
        val api = ApiClient("https://nexis.test/", vault, signer, server, appVersion = "1.0.0", clock = { now })
        sync = PushSync(PushTokens(api, "test"), signedIn = { api.session != null }, allowed = { allowed }, currentToken = { token })
        server.on("PUT", path, 200, """{"status": "ok", "service": "fcm", "environment": "test"}""")
        server.on("DELETE", path, 200, """{"status": "ok", "removed": true}""")
    }

    private fun signIn() = vault.save(
        StoredSession(
            accessToken = "acc", accessExpiresAt = now.plusSeconds(600),
            refreshToken = "ref", refreshExpiresAt = now.plusSeconds(86_400), deviceId = 7,
        ),
    )

    private fun verifies(message: String, signature: String): Boolean {
        val key = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(Base64.getDecoder().decode(signer.publicKeyBase64())))
        return Signature.getInstance("SHA256withECDSA").run {
            initVerify(key)
            update(message.toByteArray())
            verify(Base64.getDecoder().decode(signature))
        }
    }

    @Test
    fun theTokenIsSentSignedWithItsServiceAndEnvironment() = runBlocking {
        signIn()
        sync.sync()
        assertEquals(listOf("PUT $path"), server.calls)
        val body = server.body(path)
        assertEquals("fcm", body.getString("service"))
        assertEquals("test", body.getString("environment"))
        assertEquals(token, body.getString("token"))
        val headers = server.headers.getValue(path)
        val message = SignedMessage.request(
            "PUT", path, server.body.getValue(path).toByteArray(), headers.getValue("X-Request-Timestamp"),
            headers.getValue("X-Request-Nonce"), "acc",
        )
        assertTrue(verifies(message, headers.getValue("X-Request-Signature")))
    }

    @Test
    fun nothingIsSentWithoutASession() = runBlocking {
        sync.sync(force = true)
        assertTrue(server.calls.isEmpty())
    }

    @Test
    fun anUnchangedTokenIsNotSentAgainUnlessForced() = runBlocking {
        signIn()
        sync.sync()
        sync.sync()
        assertEquals(1, server.calls.size)
        // Nouvelle connexion : le serveur a effacé le jeton, on le renvoie.
        sync.sync(force = true)
        assertEquals(2, server.calls.size)
    }

    @Test
    fun notificationsTurnedOffRemoveTheTokenSoTheBotTakesOver() = runBlocking {
        signIn()
        sync.sync()
        allowed = false
        sync.sync()
        assertEquals(listOf("PUT $path", "DELETE $path"), server.calls)
        sync.sync()
        assertEquals(2, server.calls.size)
        allowed = true
        sync.sync()
        assertEquals("PUT $path", server.calls.last())
    }

    @Test
    fun aNewTokenFromFirebaseReplacesTheOldOne() = runBlocking {
        signIn()
        sync.sync()
        sync.sync(newToken = "fcm-token-0000000000000002")
        assertEquals("fcm-token-0000000000000002", server.body(path).getString("token"))
        assertEquals(2, server.calls.size)
    }

    @Test
    fun aFailedSendIsTriedAgainNextTime() = runBlocking {
        signIn()
        server.offline = true
        assertThrows(NexisRefusal::class.java) { runBlocking { sync.sync() } }
        server.offline = false
        sync.sync()
        assertEquals("PUT $path", server.calls.last())
    }

    @Test
    fun aRefusedEnvironmentIsReported() = runBlocking {
        signIn()
        server.on("PUT", path, 409, """{"detail": {"code": "push_environment_mismatch"}}""")
        val refusal = assertThrows(NexisRefusal::class.java) { runBlocking { sync.sync() } }
        assertEquals("push_environment_mismatch", refusal.code)
    }
}
