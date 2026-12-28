package com.nexishub.app

import com.nexishub.app.data.ApiClient
import com.nexishub.app.data.AppSecurity
import com.nexishub.app.data.MemoryCodeVault
import com.nexishub.app.data.Texts
import java.io.File
import com.nexishub.app.data.AppNotification
import com.nexishub.app.data.AppFeature
import com.nexishub.app.data.CodeChannel
import com.nexishub.app.data.HttpResponse
import com.nexishub.app.data.HttpTransport
import com.nexishub.app.data.InterventionMode
import com.nexishub.app.data.LegalDocumentKey
import com.nexishub.app.data.DeviceSigner
import com.nexishub.app.data.MemorySessionVault
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.NotificationPage
import com.nexishub.app.data.PlaceKind
import com.nexishub.app.data.ProfilePhotoState
import com.nexishub.app.data.RequestLocation
import com.nexishub.app.data.ServerConfig
import com.nexishub.app.data.ServerDate
import com.nexishub.app.data.ServerRepository
import com.nexishub.app.data.ServiceRequestDraft
import com.nexishub.app.data.SignedMessage
import com.nexishub.app.data.StoredSession
import java.io.IOException
import java.security.KeyFactory
import java.security.KeyPair
import java.security.KeyPairGenerator
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.security.spec.X509EncodedKeySpec
import java.time.Instant
import java.time.LocalDate
import java.util.Base64
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Le dépôt branché au serveur, contre un faux serveur : ce que l'app
 * envoie, ce qu'elle garde, et les refus qu'elle rend. */
class ServerRepositoryTest {
    private val now = Instant.parse("2026-12-04T08:00:00Z")
    private lateinit var server: FakeServer
    private lateinit var vault: MemorySessionVault
    private lateinit var signer: MemoryDeviceSigner
    private lateinit var api: ApiClient
    private lateinit var repo: ServerRepository

    @Before
    fun setUp() {
        server = FakeServer()
        vault = MemorySessionVault()
        signer = MemoryDeviceSigner()
        api = ApiClient("https://nexis.test/", vault, signer, server, appVersion = "1.0.0", clock = { now })
        repo = ServerRepository(api, deviceLabel = "Samsung SM-A145F", language = { "ln" })
    }

    private val session get() = StoredSession(
        accessToken = "acc", accessExpiresAt = now.plusSeconds(600),
        refreshToken = "ref", refreshExpiresAt = now.plusSeconds(86_400), deviceId = 7, phone = "+243812345678",
    )

    private fun verifies(message: String, signature: String, publicKey: String = signer.publicKeyBase64()): Boolean {
        val key = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(Base64.getDecoder().decode(publicKey)))
        return Signature.getInstance("SHA256withECDSA").run {
            initVerify(key)
            update(message.toByteArray())
            verify(Base64.getDecoder().decode(signature))
        }
    }

    @Test
    fun maintenanceIsReadFromTheConfigAndAMaintenanceRefusalIsReported() = runBlocking {
        server.on("GET", "/api/app/v1/config", 200, """{"min_version": "1.0.0", "channels": [], "maintenance": true}""")
        assertTrue(repo.serviceInMaintenance())

        var reported = 0
        api.onMaintenance = { reported += 1 }
        server.on("GET", "/api/app/v1/catalog", 503, """{"detail": {"code": "maintenance"}}""")
        assertEquals("maintenance", refusal { repo.serviceCatalog() })
        assertEquals(1, reported)
    }

    @Test
    fun anOlderServerWithoutMaintenanceMeansOpen() = runBlocking {
        server.prepared()
        assertFalse(repo.serviceInMaintenance())
    }

    /** Un admin connecté n'est jamais couvert : il doit pouvoir confirmer la
     * réouverture (« Sortir NexisHub de la maintenance ? ») sur ce téléphone. */
    @Test
    fun maintenanceCoversEveryoneButASignedInAdmin() = runBlocking {
        vault.save(session)
        server.on("GET", "/api/app/v1/config", 200, """{"min_version": "1.0.0", "channels": [], "maintenance": true}""")
        server.on("GET", "/api/app/v1/me", 503, """{"detail": {"code": "maintenance"}}""")
        val texts = Texts(File("src/main/assets/textes.json").readText())
        val app = AppModel(repo, texts, AppSecurity(MemoryCodeVault(), NoBiometrics()), "fr",
            // Le travail lancé à la connexion (relire la photo) tourne sans fil principal.
            requests = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined),
        )
        app.signIn()
        app.checkService()
        assertTrue(app.maintenance)
        assertTrue(app.maintenanceCovers)
        app.moneyScreenAppeared()
        assertFalse("un écran d'argent garde sa place, avec un bandeau", app.maintenanceCovers)
        app.moneyScreenGone()

        server.on("GET", "/api/app/v1/me", 200, """{"admin": true}""")
        app.checkService()
        assertFalse(app.maintenance)

        server.on("GET", "/api/app/v1/config", 200, """{"min_version": "1.0.0", "channels": [], "maintenance": false}""")
        app.checkService()
        assertFalse(app.maintenance)
    }

    private fun refusal(block: suspend () -> Unit): String = runBlocking {
        try {
            block()
            "accepted"
        } catch (e: NexisRefusal) {
            e.code
        }
    }

    @Test
    fun onlyHttpsAddressesAreUsed() {
        assertEquals("https://api.nexis.test/", ServerConfig.baseUrl(" https://api.nexis.test "))
        assertNull(ServerConfig.baseUrl("http://api.nexis.test"))
        assertNull(ServerConfig.baseUrl(""))
        assertNull(ServerConfig.baseUrl("https://"))
    }

    @Test
    fun theDeviceKeyIsAP256KeyTheServerCanCheck() {
        assertTrue(verifies("nexis-app-login-v1\nabc", signer.sign(SignedMessage.login("abc"))))
    }

    @Test
    fun prepareLoadsChannelsCommunesAndCurrentTerms() = runBlocking {
        server.prepared()
        repo.prepare()
        assertEquals(listOf(CodeChannel.TELEGRAM, CodeChannel.WHATSAPP), repo.codeChannels)
        assertEquals(listOf("Bandalungwa", "Gombe"), repo.communes)
        val catalog = repo.serviceCatalog()
        assertEquals(listOf("plomberie"), catalog.map { it.id })
        assertEquals("Plumbing", catalog.first().label("en"))
        assertEquals(LocalDate.of(2026, 11, 20), repo.signupTermsVersion)
        assertEquals("1.0.0", server.header("/api/app/v1/catalog", "X-App-Version"))
        // Seule la cloche est branchée : aucun écran fictif.
        assertEquals(setOf(AppFeature.BELL), repo.features)
        assertFalse(AppFeature.MONEY in repo.features)
    }

    @Test
    fun notificationSettingsShowOnlyWhenPushIsBuiltIn() {
        val withPush = ServerRepository(api, deviceLabel = "Pixel", language = { "fr" }, pushReady = true)
        assertEquals(setOf(AppFeature.BELL, AppFeature.NOTIFICATIONS), withPush.features)
        // L'aide et les litiges attendent le lot des missions.
        assertFalse(AppFeature.HELP in withPush.features)
    }

    @Test
    fun aBrokenAnswerLeavesNothingHalfLoaded() = runBlocking {
        server.prepared()
        server.on("GET", "/api/app/v1/legal/documents/cgu", 200, """{"document_key": "cgu"}""")
        assertEquals("unreadable_response", refusal { repo.prepare() })
        assertTrue(repo.codeChannels.isEmpty())
        assertTrue(repo.communes.isEmpty())
    }

    @Test
    fun signInSignsTheChallengeKeepsTheSessionAndAsksForSignup() = runBlocking {
        server.prepared()
        repo.prepare()
        server.on("POST", "/api/app/v1/auth/challenges", 200, """
            {"public_id": "ch1", "channel": "telegram", "expires_at": "2026-12-04T09:00:00",
             "telegram_link": "https://t.me/NexisHubBot?start=app_x"}
        """)
        assertEquals("https://t.me/NexisHubBot?start=app_x", repo.sendCode("+243812345678", CodeChannel.TELEGRAM))
        val challenge = server.body("/api/app/v1/auth/challenges")
        assertEquals("telegram", challenge.getString("channel"))
        assertEquals("ln", challenge.getString("language"))
        assertEquals(signer.publicKeyBase64(), challenge.getString("public_key"))

        server.on("POST", "/api/app/v1/auth/challenges/ch1/verify", 200, TOKENS)
        server.on("GET", "/api/app/v1/me", 200, """{"language": "fr", "roles": [], "profile": null}""")
        assertFalse(repo.verifyCode("+243812345678", "123456"))

        assertEquals("acc", vault.load()?.accessToken)
        assertEquals("+243812345678", vault.load()?.phone)
        val verify = server.body("/api/app/v1/auth/challenges/ch1/verify")
        assertEquals("123456", verify.getString("code"))
        assertEquals("android", verify.getString("platform"))
        assertEquals("Samsung SM-A145F", verify.getString("label"))
        assertTrue(verifies("nexis-app-login-v1\nch1", verify.getString("signature"), verify.getString("public_key")))
    }

    @Test
    fun aChannelTheServerDoesNotOfferIsRefusedBeforeAnyCall() = runBlocking {
        server.prepared()
        repo.prepare()
        assertEquals("invalid_request", refusal { repo.sendCode("+243812345678", CodeChannel.SMS) })
        assertEquals("invalid_request", refusal { repo.sendCode("+33612345678", CodeChannel.TELEGRAM) })
        assertNull(server.body["/api/app/v1/auth/challenges"])
    }

    @Test
    fun aWrongCodeKeepsTheServerCode() = runBlocking {
        server.prepared()
        repo.prepare()
        server.on("POST", "/api/app/v1/auth/challenges", 200, """{"public_id": "ch1", "telegram_link": null}""")
        assertNull(repo.sendCode("+243812345678", CodeChannel.TELEGRAM))
        server.on("POST", "/api/app/v1/auth/challenges/ch1/verify", 400, """{"detail": {"code": "invalid_code"}}""")
        assertEquals("invalid_code", refusal { repo.verifyCode("+243812345678", "000000") })
        assertNull(vault.load())
    }

    @Test
    fun signupSendsTheTickedTermsVersionOnly() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("PUT", "/api/app/v1/me/profile", 200, """{"profile": {"first_name": "Ana", "last_name": "K", "commune": "Gombe"}}""")

        repo.registerClient("+243812345678", "Ana", "K", "Gombe", repo.signupTermsVersion)

        val body = server.body("/api/app/v1/me/profile")
        val terms = body.getJSONArray("terms")
        assertEquals(1, terms.length())
        assertEquals("cgu", terms.getJSONObject(0).getString("document_key"))
        assertEquals("2026-11-20", terms.getJSONObject(0).getString("version"))
        assertEquals("Bearer acc", server.header("/api/app/v1/me/profile", "Authorization"))
    }

    @Test
    fun signupWithoutTheBoxSendsNoTerms() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("PUT", "/api/app/v1/me/profile", 409, """{"detail": {"code": "terms_not_accepted"}}""")
        assertEquals("terms_not_accepted", refusal { repo.registerClient("+243812345678", "Ana", "K", "Gombe", null) })
        assertTrue(server.body("/api/app/v1/me/profile").isNull("terms"))
    }

    @Test
    fun anExpiredAccessTokenIsRenewedOnceWithTheDeviceKey() = runBlocking {
        vault.save(session.copy(accessExpiresAt = now.minusSeconds(60)))
        server.on("POST", "/api/app/v1/auth/refresh", 200, TOKENS.replace("\"acc\"", "\"acc2\""))
        server.on("GET", "/api/app/v1/me", 200, """{"profile": {"first_name": "Ana", "last_name": null, "commune": null}}""")

        val profile = repo.profile()

        assertEquals("Ana", profile.firstName)
        assertEquals("+243812345678", profile.phone)
        assertEquals("acc2", vault.load()?.accessToken)
        // Le numéro tapé à la connexion reste après le renouvellement.
        assertEquals("+243812345678", vault.load()?.phone)
        assertEquals("Bearer acc2", server.header("/api/app/v1/me", "Authorization"))
        val refresh = server.body("/api/app/v1/auth/refresh")
        assertTrue(verifies(SignedMessage.refresh("ref"), refresh.getString("signature")))
    }

    @Test
    fun aRefusedRenewalClosesTheSession() = runBlocking {
        vault.save(session.copy(accessExpiresAt = now.minusSeconds(60)))
        var lost = false
        api.onSessionLost = { lost = true }
        server.on("POST", "/api/app/v1/auth/refresh", 401, """{"detail": {"code": "unauthorized"}}""")

        assertEquals("unauthorized", refusal { repo.profile() })

        assertNull(vault.load())
        assertTrue(lost)
    }

    @Test
    fun noNetworkKeepsTheSession() = runBlocking {
        vault.save(session)
        server.offline = true
        assertEquals("offline", refusal { repo.profile() })
        assertTrue(repo.restoreSession())
        assertEquals("acc", vault.load()?.accessToken)
    }

    @Test
    fun aHalfFinishedSignupIsNotRestored() = runBlocking {
        vault.save(session)
        server.on("GET", "/api/app/v1/me", 200, """{"profile": null}""")
        server.on("POST", "/api/app/v1/auth/logout", 200, """{"status": "ok"}""")
        assertFalse(repo.restoreSession())
        assertNull(vault.load())
    }

    @Test
    fun signOutForgetsTheSessionAndClosesItOnTheServer() = runBlocking {
        vault.save(session)
        server.on("POST", "/api/app/v1/auth/logout", 200, """{"status": "ok"}""")
        repo.signOut()
        assertNull(vault.load())
        assertEquals("Bearer acc", server.header("/api/app/v1/auth/logout", "Authorization"))
    }

    @Test
    fun signOutWithoutNetworkStillForgetsTheSession() = runBlocking {
        vault.save(session)
        server.offline = true
        repo.signOut()
        assertNull(vault.load())
    }

    @Test
    fun signingOutAnotherPhoneIsSignedByThisPhone() = runBlocking {
        vault.save(session)
        server.on("DELETE", "/api/app/v1/me/devices/9", 200, """{"status": "ok"}""")
        repo.signOutDevice(9)
        val headers = server.headers.getValue("/api/app/v1/me/devices/9")
        val message = SignedMessage.request(
            "DELETE", "/api/app/v1/me/devices/9", ByteArray(0),
            headers.getValue("X-Request-Timestamp"), headers.getValue("X-Request-Nonce"), "acc",
        )
        assertTrue(verifies(message, headers.getValue("X-Request-Signature")))
        assertEquals(now.epochSecond.toString(), headers.getValue("X-Request-Timestamp"))
    }

    @Test
    fun theBellPageIsSignedWithItsQuery() = runBlocking {
        vault.save(session)
        val path = "/api/app/v1/me/notifications"
        server.on("GET", path, 200, """{"notifications": [
            {"id": 42, "kind": "quote_received", "title": "Nouveau devis", "body": "Mission NXH-0007 : un devis vous attend.",
             "mission_id": 7, "created_at": "2026-12-19T08:30:00.123456", "read": false},
            {"id": 40, "kind": "specialties_published", "title": "Nouvelles spécialités", "body": "Plomberie",
             "mission_id": null, "created_at": "2026-12-18T08:30:00", "read": true}],
            "next_before": 40, "unread_count": 3}""")
        val page = repo.notifications(before = 51)
        assertEquals(listOf(42, 40), page.items.map { it.id })
        assertEquals(7, page.items[0].missionId)
        assertEquals("Mission NXH-0007 : un devis vous attend.", page.items[0].message)
        assertNull(page.items[1].missionId)
        assertEquals(3, page.unreadCount)
        assertEquals(40, page.nextBefore)
        assertEquals("limit=30&before=51", server.queries[path])
        val headers = server.headers.getValue(path)
        val message = SignedMessage.request(
            "GET", "$path?limit=30&before=51", ByteArray(0),
            headers.getValue("X-Request-Timestamp"), headers.getValue("X-Request-Nonce"), "acc",
        )
        assertTrue(verifies(message, headers.getValue("X-Request-Signature")))
    }

    @Test
    fun theFirstBellPageAsksNoCursor() = runBlocking {
        vault.save(session)
        server.on("GET", "/api/app/v1/me/notifications", 200, """{"notifications": [], "next_before": null, "unread_count": 0}""")
        assertEquals(NotificationPage.EMPTY, repo.notifications())
        assertEquals("limit=30", server.queries["/api/app/v1/me/notifications"])
    }

    @Test
    fun readingANotificationIsSignedAndLowersTheUnreadCount() = runBlocking {
        vault.save(session)
        val path = "/api/app/v1/me/notifications/42/read"
        server.on("POST", path, 200, """{"notification": {"id": 42, "kind": "quote_received", "title": "Nouveau devis",
            "body": "Un devis vous attend.", "mission_id": 7, "created_at": "2026-12-19T08:30:00", "read": true}}""")
        val before = NotificationPage(
            listOf(AppNotification(42, "quote_received", "Nouveau devis", "Un devis vous attend.", 7, now, read = false)),
            unreadCount = 2, nextBefore = null,
        )
        val updated = repo.markNotificationRead(42)
        assertTrue(updated.read)
        val headers = server.headers.getValue(path)
        val message = SignedMessage.request(
            "POST", path, ByteArray(0), headers.getValue("X-Request-Timestamp"), headers.getValue("X-Request-Nonce"), "acc",
        )
        assertTrue(verifies(message, headers.getValue("X-Request-Signature")))
        val after = before.marking(updated)
        assertEquals(1, after.unreadCount)
        assertTrue(after.items[0].read)
        // Une notification déjà lue ne baisse pas le compte une seconde fois.
        assertEquals(1, after.marking(updated).unreadCount)
    }

    @Test
    fun anotherPersonsNotificationKeepsTheServerRefusal() = runBlocking {
        vault.save(session)
        server.on("POST", "/api/app/v1/me/notifications/9/read", 404, """{"detail": {"code": "notification_not_found"}}""")
        val refusal = assertThrows(NexisRefusal::class.java) { runBlocking { repo.markNotificationRead(9) } }
        assertEquals("notification_not_found", refusal.code)
    }

    @Test
    fun aNextBellPageIsAddedWithoutRepeatingARow() {
        fun row(id: Int) = AppNotification(id, "k", "t", "m", null, now, read = false)
        val all = NotificationPage(listOf(row(9), row(8)), 5, 8).appending(NotificationPage(listOf(row(8), row(7)), 4, null))
        assertEquals(listOf(9, 8, 7), all.items.map { it.id })
        assertEquals(4, all.unreadCount)
        assertNull(all.nextBefore)
    }

    @Test
    fun devicesAndLegalDocumentsComeFromTheServer() = runBlocking {
        vault.save(session)
        server.on("GET", "/api/app/v1/me/devices", 200, """{"devices": [
            {"id": 3, "platform": "ios", "label": null, "created_at": "2026-11-01T10:00:00", "last_seen_at": null,
             "money_unlocked_at": "2026-11-04T10:00:00", "revoked_at": null, "current": false},
            {"id": 7, "platform": "android", "label": "Samsung", "created_at": "2026-12-01T10:00:00.123456",
             "last_seen_at": "2026-12-04T07:00:00", "money_unlocked_at": "2026-12-04T10:00:00", "revoked_at": null, "current": true},
            {"id": 2, "platform": "android", "label": "Ancien", "created_at": "2026-10-01T10:00:00", "last_seen_at": null,
             "money_unlocked_at": "2026-10-01T10:00:00", "revoked_at": "2026-10-02T10:00:00", "current": false}]}""")
        val devices = repo.devices()
        assertEquals(listOf(7, 3), devices.map { it.id })
        assertEquals("iPhone", devices[1].label)
        assertEquals(2, devices[0].moneyHoursLeft(now))

        server.on("GET", "/api/app/v1/me/legal", 200, """{"documents": [
            {"document_key": "cgu", "version": "2026-11-20", "effective_at": "2026-11-20T00:00:00", "accepted_at": "2026-12-01T09:00:00"}]}""")
        val documents = repo.legalDocuments()
        assertEquals(LegalDocumentKey.CGU, documents.single().key)
        assertEquals(LocalDate.of(2026, 12, 1), documents.single().acceptedAt)
    }

    @Test
    fun aDeviceWithoutUnlockDateIsRefusedNotGuessed() = runBlocking {
        vault.save(session)
        server.on("GET", "/api/app/v1/me/devices", 200, """{"devices": [
            {"id": 7, "platform": "android", "label": "Samsung", "created_at": "2026-12-01T10:00:00",
             "last_seen_at": null, "money_unlocked_at": null, "revoked_at": null, "current": true}]}""")
        assertEquals("unreadable_response", refusal { repo.devices() })
    }

    @Test
    fun notBranchedYetNeverInventsData() {
        assertEquals("not_available", refusal { repo.wallet() })
        assertEquals("not_available", refusal { repo.missions() })
    }

    @Test
    fun theCatalogCarriesEachServiceSpecialties() = runBlocking {
        server.prepared()
        repo.prepare()
        val plumbing = repo.serviceCatalog().single()
        assertEquals("service_plomberie", plumbing.serverKey)
        // La spécialité au mode inconnu n'est pas proposée : elle ne pourrait
        // pas être demandée.
        assertEquals(listOf("fuites", "conseil"), plumbing.specialties.map { it.code })
        assertEquals(listOf(InterventionMode.ON_SITE), plumbing.specialties[0].modes)
        assertEquals(listOf(InterventionMode.ON_SITE, InterventionMode.REMOTE), plumbing.specialties[1].modes)
        assertEquals("Fuites", plumbing.specialties[0].label("ln"))
        // La fiche « i » : sa version partira avec la demande ; sans la langue
        // de la personne, le français. Une fiche sans français n'est pas
        // lisible : sa spécialité n'est pas proposée (ci-dessus, « abime »).
        val sheet = plumbing.specialties[0].sheet!!
        assertEquals("2026-12-04.3", sheet.version)
        assertEquals(listOf("Search"), sheet.text("en").included)
        assertEquals("Trouver la fuite.", sheet.text("ln").description)
        assertEquals(listOf("Carrelage"), sheet.text("ln").excluded)
        assertNull(plumbing.specialties[1].sheet)
    }

    @Test
    fun everyBuildingCanBeRequestedIndustrialSiteIncluded() {
        assertEquals(PlaceKind.entries.toList(), PlaceKind.requestable)
    }

    @Test
    fun anOnSiteRequestSendsSpecialtyModePlaceAndAddress() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("POST", "/api/app/v1/missions", 200, MISSION_CREATED)
        val plumbing = repo.serviceCatalog().single()
        val draft = ServiceRequestDraft(
            service = plumbing, commune = "Gombe", specialty = plumbing.specialties[0],
            mode = InterventionMode.ON_SITE, place = PlaceKind.HOUSE,
            location = RequestLocation(-4.3, 15.3, "Près du marché"), description = "  Fuite sous l'évier ",
        )
        repo.requestService(draft)
        val sent = server.body("/api/app/v1/missions")
        assertEquals(draft.creationKey, sent.getString("creation_key"))
        assertEquals("service_plomberie", sent.getString("service"))
        assertEquals("fuites", sent.getString("specialty_code"))
        assertEquals("sur_place", sent.getString("mode"))
        assertEquals("house", sent.getString("place_type"))
        assertEquals("2026-12-04.3", sent.getString("sheet_version"))
        assertEquals("Fuite sous l'évier", sent.getString("description"))
        assertEquals("Près du marché", sent.getJSONObject("destination").getString("landmark"))
        assertEquals("Bearer acc", server.header("/api/app/v1/missions", "Authorization"))
    }

    @Test
    fun aRemoteRequestSendsNeitherPlaceNorAddress() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("POST", "/api/app/v1/missions", 200, MISSION_CREATED)
        val plumbing = repo.serviceCatalog().single()
        repo.requestService(ServiceRequestDraft(
            service = plumbing, commune = "Gombe", specialty = plumbing.specialties[1],
            mode = InterventionMode.REMOTE, description = "Conseil",
        ))
        val sent = server.body("/api/app/v1/missions")
        assertEquals("a_distance", sent.getString("mode"))
        assertFalse(sent.has("place_type"))
        assertFalse(sent.has("destination"))
        assertFalse(sent.has("sheet_version"))
    }

    @Test
    fun anIncompleteRequestNeverLeavesThePhone() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        val plumbing = repo.serviceCatalog().single()
        // Sur place sans adresse, et un mode que la spécialité n'offre pas.
        val drafts = listOf(
            ServiceRequestDraft(plumbing, "Gombe", plumbing.specialties[0], InterventionMode.ON_SITE, PlaceKind.HOUSE),
            ServiceRequestDraft(plumbing, "Gombe", plumbing.specialties[0], InterventionMode.REMOTE),
            ServiceRequestDraft(plumbing, "Gombe"),
        )
        for (draft in drafts) {
            assertFalse(draft.isComplete)
            assertTrue(runCatching { repo.requestService(draft) }.exceptionOrNull() is IllegalArgumentException)
        }
        assertFalse(server.body.containsKey("/api/app/v1/missions"))
    }

    @Test
    fun aMissingSpecialtyGoesToTheTeamWithItsKey() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("POST", "/api/app/v1/me/service-requests", 200, """{"service_request": {"id": 12}}""")
        repo.reportMissingSpecialty(repo.serviceCatalog().single(), " Chauffe-eau solaire ", "Panneau à poser", "cle-1")
        val sent = server.body("/api/app/v1/me/service-requests")
        assertEquals("service_plomberie", sent.getString("service_key"))
        assertEquals("Chauffe-eau solaire", sent.getString("requested_specialty"))
        assertEquals("cle-1", server.header("/api/app/v1/me/service-requests", "Idempotency-Key"))
    }

    @Test
    fun serverDatesWithMicroseconds() {
        val wholeSecond = Instant.parse("2026-12-04T08:30:00Z")
        val microseconds = wholeSecond.plusNanos(123_456_000)
        assertEquals(wholeSecond, ServerDate.parse("2026-12-04T08:30:00"))
        assertEquals(wholeSecond, ServerDate.parse("2026-12-04T08:30:00+00:00"))
        assertEquals(microseconds, ServerDate.parse("2026-12-04T08:30:00.123456"))
        assertEquals(microseconds, ServerDate.parse("2026-12-04T08:30:00.123456Z"))
        assertEquals(microseconds, ServerDate.parse("2026-12-04T08:30:00.123456+00:00"))
        assertNull(ServerDate.parse("demain"))
    }

    @Test
    fun theStoredSessionSurvivesItsOwnFormat() {
        assertEquals(session, StoredSession.fromJson(session.toJson()))
        assertNull(StoredSession.fromJson("{}"))
    }

    private companion object {
        const val MISSION_CREATED = """{"created": true, "mission": {"mission_id": 41}, "alerted_provider_count": 2}"""
        const val TOKENS = """
            {"access_token": "acc", "access_expires_at": "2099-01-01T00:00:00",
             "refresh_token": "ref", "refresh_expires_at": "2099-01-01T00:00:00",
             "device_id": 7, "new_device": true}
        """
    }

    @Test
    fun profilePhotoIsSentAsSignedJpeg() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("PUT", "/api/app/v1/me/profile-photo", 200, """
            {"profile_photo": {"photo": {"status": "pending"}, "rejected": null}}
        """)
        val jpeg = byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 1, 2, 3)

        val state = repo.setProfilePhoto(jpeg)

        assertEquals(ProfilePhotoState.Status.PENDING, state.status)
        assertNull(state.refusal)
        assertFalse(state.canDelete)
        assertTrue(jpeg.contentEquals(server.rawBody.getValue("/api/app/v1/me/profile-photo")))
        assertEquals("image/jpeg", server.header("/api/app/v1/me/profile-photo", "Content-Type"))
        assertEquals("Bearer acc", server.header("/api/app/v1/me/profile-photo", "Authorization"))
        assertNotNull(server.header("/api/app/v1/me/profile-photo", "X-Request-Signature"))
    }

    @Test
    fun profilePhotoStateTellsTheRefusalReason() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("GET", "/api/app/v1/me", 200, """
            {"account_id": 1, "profile_photo": {"photo": null,
             "rejected": {"reason_code": "face_mismatch", "decided_at": "2026-12-27T08:00:00"}}}
        """)

        val state = repo.profilePhotoState()

        assertNull(state.status)
        assertEquals(ProfilePhotoState.Refusal.FACE_MISMATCH, state.refusal)
    }

    @Test
    fun profilePhotoIsReadAsBytesAndMissingMeansNone() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        val jpeg = byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 0x00, 0x7F)
        server.onBytes("GET", "/api/app/v1/me/profile-photo", 200, jpeg)
        assertTrue(jpeg.contentEquals(repo.profilePhoto()))

        server.on("GET", "/api/app/v1/me/profile-photo", 404, """{"detail": {"code": "photo_not_found"}}""")
        assertNull(repo.profilePhoto())
    }

    @Test
    fun providerCannotRemoveTheirPhoto() = runBlocking {
        server.prepared()
        repo.prepare()
        vault.save(session)
        server.on("DELETE", "/api/app/v1/me/profile-photo", 409, """{"detail": {"code": "provider_photo_required"}}""")
        assertEquals("provider_photo_required", refusal { repo.removeProfilePhoto() })
    }
}

/** Faux serveur : une réponse par méthode et chemin, et la trace des demandes. */
class FakeServer : HttpTransport {
    private val responses = mutableMapOf<String, HttpResponse>()
    val body = mutableMapOf<String, String>()
    val headers = mutableMapOf<String, Map<String, String>>()
    /** La requête (`limit=30&before=51`) telle qu'elle est partie, par chemin. */
    val queries = mutableMapOf<String, String?>()
    /** Chaque demande reçue, dans l'ordre (« PUT /api/app/v1/me/push-token »). */
    val calls = mutableListOf<String>()
    var offline = false

    fun on(method: String, path: String, status: Int, json: String) {
        responses["$method $path"] = HttpResponse(status, json)
    }

    /** Réponse faite d'octets (une photo). */
    fun onBytes(method: String, path: String, status: Int, bytes: ByteArray) {
        responses["$method $path"] = HttpResponse(status, bytes)
    }

    /** Les octets envoyés, par chemin, tels quels. */
    val rawBody = mutableMapOf<String, ByteArray>()

    fun body(path: String) = JSONObject(body.getValue(path))

    fun header(path: String, name: String) = headers[path]?.get(name)

    fun prepared() {
        on("GET", "/api/app/v1/config", 200, """{"min_version": "1.0.0", "channels": ["telegram", "whatsapp"]}""")
        on("GET", "/api/app/v1/catalog", 200, """
            {"services": [
               {"key": "service_plomberie", "names": {"fr": "Plomberie", "ln": "Plomberie", "en": "Plumbing"}},
               {"key": "service_autre", "names": {"fr": "Autre service", "ln": "Service mosusu", "en": "Other service"}}],
             "specialties": {"service_plomberie": [
               {"code": "fuites", "names": {"fr": "Fuites", "ln": "Fuites", "en": "Leaks"}, "modes": ["sur_place"],
                "sheet": {"version": "2026-12-04.3", "content": {
                  "fr": {"description": "Trouver la fuite.", "included": ["Recherche"], "excluded": ["Carrelage"]},
                  "en": {"description": "Find the leak.", "included": ["Search"], "excluded": []}}}},
               {"code": "abime", "names": {"fr": "Abîmé"}, "modes": ["sur_place"],
                "sheet": {"version": "v1", "content": {"en": {"description": "No French", "included": ["x"], "excluded": []}}}},
               {"code": "conseil", "names": {"fr": "Conseil", "ln": "Toli", "en": "Advice"}, "modes": ["sur_place", "a_distance"]},
               {"code": "futur", "names": {"fr": "Futur"}, "modes": ["sur_place", "hologramme"]}]},
             "place_types": ["house", "apartment", "office", "shop", "industrial_site"],
             "communes": ["Bandalungwa", "Gombe"], "client_excluded_services": ["service_autre"]}
        """)
        on("GET", "/api/app/v1/legal/documents/cgu", 200, """
            {"document_key": "cgu", "version": "2026-11-20", "effective_at": "2026-11-20T00:00:00",
             "language": "fr", "text": "Texte", "text_sha256": "x"}
        """)
    }

    override suspend fun send(method: String, url: String, headers: Map<String, String>, body: ByteArray?): HttpResponse {
        if (offline) throw IOException("hors ligne")
        val uri = java.net.URI(url)
        val path = uri.path
        calls += "$method $path"
        this.headers[path] = headers
        queries[path] = uri.rawQuery
        if (body != null) {
            this.body[path] = String(body)
            rawBody[path] = body
        }
        return responses["$method $path"] ?: HttpResponse(404, """{"detail": {"code": "not_found"}}""")
    }
}

/** Clé P-256 gardée en mémoire, à la place du Keystore d'Android. */
class MemoryDeviceSigner : DeviceSigner {
    private val keyPair: KeyPair = KeyPairGenerator.getInstance("EC").run {
        initialize(ECGenParameterSpec("secp256r1"))
        generateKeyPair()
    }

    override fun publicKeyBase64(): String = Base64.getEncoder().encodeToString(keyPair.public.encoded)

    override fun sign(message: String): String = Signature.getInstance("SHA256withECDSA").run {
        initSign(keyPair.private)
        update(message.toByteArray(Charsets.UTF_8))
        Base64.getEncoder().encodeToString(sign())
    }
}
