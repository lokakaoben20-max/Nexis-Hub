package com.nexishub.app

import com.nexishub.app.data.ApiClient
import com.nexishub.app.data.CodeChannel
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.EntryLink
import com.nexishub.app.data.LinkEntry
import com.nexishub.app.data.MemoryPendingLinkStore
import com.nexishub.app.data.MemorySessionVault
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.PendingLink
import com.nexishub.app.data.SavedChoices
import com.nexishub.app.data.ServerRepository
import com.nexishub.app.data.SignedMessage
import java.time.Instant
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** L'entrée par le lien du bot (WhatsApp, Telegram), sans numéro ni code. */
class EntryLinkTest {
    private val token = "abcdefghijklmnopqrstuvwxyz012345"
    private lateinit var server: FakeServer
    private lateinit var vault: MemorySessionVault
    private lateinit var store: MemoryPendingLinkStore

    private val challenges = "/api/app/v1/auth/challenges"
    private val tokens = """
        {"access_token": "acc", "access_expires_at": "2099-01-01T00:00:00",
         "refresh_token": "ref", "refresh_expires_at": "2099-01-01T00:00:00",
         "device_id": 7, "new_device": true, "phone": "+243812345678"}
    """

    @Before
    fun setUp() {
        server = FakeServer()
        server.prepared()
        server.on(
            "GET", "/api/app/v1/config", 200,
            """{"min_version": "1.0.0", "channels": ["whatsapp", "telegram", "sms"], "link_channels": ["whatsapp", "telegram"]}""",
        )
        vault = MemorySessionVault()
        store = MemoryPendingLinkStore()
    }

    /** Une app neuve à chaque appel : seuls le coffre et la demande restent. */
    private fun repo(signer: MemoryDeviceSigner = MemoryDeviceSigner()) = ServerRepository(
        ApiClient("https://nexis.test/", vault, signer, server, appVersion = "1.0.0", clock = { Instant.parse("2026-12-29T08:00:00Z") }),
        deviceLabel = "Samsung SM-A145F", language = { "ln" }, linkStore = store,
    )

    private fun refusal(block: suspend () -> Unit): String = runBlocking {
        try {
            block()
            "accepted"
        } catch (e: NexisRefusal) {
            e.code
        }
    }

    @Test
    fun theTokenIsReadFromBothFormsOfTheLinkAndNothingElse() {
        assertEquals(token, EntryLink.token("nexishub://entrer?t=$token"))
        assertEquals(token, EntryLink.token("https://app.nexis.test/entrer?l=fr#$token"))
        assertNull(EntryLink.token("nexishub://autre?t=$token"))
        assertNull(EntryLink.token("https://app.nexis.test/autre#$token"))
        // Dans l'adresse envoyée au site, jamais : seul le fragment compte.
        assertNull(EntryLink.token("https://app.nexis.test/entrer?t=$token"))
        assertNull(EntryLink.token("http://app.nexis.test/entrer#$token"))
        assertNull(EntryLink.token("nexishub://entrer?t=court"))
        assertNull(EntryLink.token("nexishub://entrer?t=$token%20x"))
        assertNull(EntryLink.token("pas un lien"))
        assertNull(EntryLink.token(null))
    }

    @Test
    fun theRequestCarriesNoNumberAndTheLinkOpensTheSession() = runBlocking {
        val signer = MemoryDeviceSigner()
        val repo = repo(signer)
        repo.prepare()
        assertEquals(listOf(CodeChannel.WHATSAPP, CodeChannel.TELEGRAM), repo.linkChannels)
        server.on("POST", challenges, 200, """{"public_id": "ch1", "proof": "link", "whatsapp_link": "https://wa.me/243?text=x"}""")
        assertEquals("https://wa.me/243?text=x", repo.startLink(CodeChannel.WHATSAPP, login = false).url)
        val sent = server.body(challenges)
        assertFalse(sent.has("phone"))
        assertEquals("link", sent.getString("proof"))
        assertEquals("whatsapp", sent.getString("channel"))
        assertEquals("ln", sent.getString("language"))

        server.on("POST", "$challenges/ch1/verify", 200, tokens)
        server.on("GET", "/api/app/v1/me", 200, """{"profile": {"first_name": "Ana", "pseudo": "Maman Ana", "needs": ["service_plomberie"]}}""")
        assertEquals(LinkEntry("+243812345678", hasProfile = true), repo.verifyLink(token))
        val verify = server.body("$challenges/ch1/verify")
        assertEquals(token, verify.getString("link"))
        assertFalse(verify.has("code"))
        assertEquals(signer.publicKeyBase64(), verify.getString("public_key"))
        assertTrue(verify.getString("signature").isNotEmpty())
        assertEquals("nexis-app-login-v1\nch1", SignedMessage.login("ch1"))
        // Le numéro prouvé par la messagerie est gardé pour le profil.
        assertEquals("+243812345678", vault.load()?.phone)
        assertEquals(SavedChoices("Maman Ana", listOf("plomberie")), repo.savedChoices)
        assertNull(repo.pendingLink)
    }

    @Test
    fun theRequestSurvivesTheAppBeingClosedWhileInTheMessenger() = runBlocking {
        val signer = MemoryDeviceSigner()
        server.on("POST", challenges, 200, """{"public_id": "ch1", "telegram_link": "https://t.me/NexisHubBot?start=app_x"}""")
        repo(signer).startLink(CodeChannel.TELEGRAM, login = true)

        val reopened = repo(signer)
        assertEquals(PendingLink("ch1", CodeChannel.TELEGRAM, login = true), reopened.pendingLink)
        server.on("POST", "$challenges/ch1/verify", 200, tokens)
        server.on("GET", "/api/app/v1/me", 200, """{"profile": null}""")
        assertEquals(LinkEntry("+243812345678", hasProfile = false), reopened.verifyLink(token))
    }

    @Test
    fun aRefusedLinkOpensNothingAndTheRequestStays() = runBlocking {
        val repo = repo()
        server.on("POST", challenges, 200, """{"public_id": "ch1", "whatsapp_link": "https://wa.me/243"}""")
        repo.startLink(CodeChannel.WHATSAPP, login = false)
        server.on("POST", "$challenges/ch1/verify", 400, """{"detail": {"code": "login_link_expired"}}""")
        assertEquals("login_link_expired", refusal { repo.verifyLink(token) })
        assertNull(vault.load())
        assertEquals("ch1", repo.pendingLink?.challengeId)
    }

    @Test
    fun aLinkThisPhoneNeverAskedForIsRefusedWithoutAnyCall() {
        assertEquals("login_link_invalid", refusal { repo().verifyLink(token) })
        assertTrue(server.calls.isEmpty())
    }

    @Test
    fun anOlderServerKeepsTheCode() = runBlocking {
        server.prepared()
        val repo = repo()
        repo.prepare()
        assertTrue(repo.linkChannels.isEmpty())
        assertEquals("invalid_request", refusal { repo.startLink(CodeChannel.WHATSAPP, login = false) })
        assertFalse("POST $challenges" in server.calls)
    }

    @Test
    fun smsNeverGoesThroughTheLink() = runBlocking {
        assertEquals("invalid_request", refusal { repo().startLink(CodeChannel.SMS, login = false) })
    }

    @Test
    fun signupSendsTheNicknameAndTheNeeds() = runBlocking {
        val repo = repo()
        repo.prepare()
        server.on("PUT", "/api/app/v1/me/profile", 200, """{"profile": {"first_name": "Ana"}}""")
        server.on("POST", challenges, 200, """{"public_id": "ch1", "whatsapp_link": "https://wa.me/243"}""")
        server.on("POST", "$challenges/ch1/verify", 200, tokens)
        server.on("GET", "/api/app/v1/me", 200, """{"profile": null}""")
        repo.startLink(CodeChannel.WHATSAPP, login = false)
        repo.verifyLink(token)
        repo.registerClient("+243812345678", "Ana", "K", "Gombe", repo.signupTermsVersion, " Maman Ana ", listOf("plomberie"))
        val body = server.body("/api/app/v1/me/profile")
        assertEquals("Maman Ana", body.getString("pseudo"))
        assertEquals("service_plomberie", body.getJSONArray("needs").getString(0))
        assertEquals(1, body.getJSONArray("needs").length())
    }

    @Test
    fun theDemoOpensTheSampleAccountOrANewOne() = runBlocking {
        val demo = DemoRepository()
        val known = demo.startLink(CodeChannel.TELEGRAM, login = true)
        assertNull(known.url)
        assertTrue(demo.verifyLink(known.demoToken!!).hasProfile)
        val fresh = demo.verifyLink(demo.startLink(CodeChannel.WHATSAPP, login = false).demoToken!!)
        assertFalse(fresh.hasProfile)
        demo.registerClient(fresh.phone, "Ana", "K", "Gombe", demo.signupTermsVersion, "Maman Ana", listOf("plomberie"))
        assertEquals(SavedChoices("Maman Ana", listOf("plomberie")), demo.savedChoices)
        // Le lien ne sert qu'une fois.
        assertEquals("login_link_invalid", refusal { demo.verifyLink("demonstration-sans-messagerie") })
    }
}
