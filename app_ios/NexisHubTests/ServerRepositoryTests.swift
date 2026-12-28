import CryptoKit
import XCTest
@testable import NexisHub

/// Le dépôt branché au serveur, contre un faux serveur (URLProtocol) : ce
/// que l'app envoie, ce qu'elle garde, et les refus qu'elle rend.
@MainActor
final class ServerRepositoryTests: XCTestCase {
    private var vault: MemorySessionVault!
    private var repo: ServerRepository!
    private var api: ApiClient!
    private var signer: MemoryDeviceSigner!

    override func setUp() async throws {
        FakeServer.reset()
        vault = MemorySessionVault()
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [FakeServer.self]
        signer = MemoryDeviceSigner()
        let key: MemoryDeviceSigner = self.signer
        api = ApiClient(baseURL: URL(string: "https://nexis.test/")!, vault: vault,
                        urlSession: URLSession(configuration: configuration), signer: { key })
        repo = ServerRepository(api: api)
    }

    /// La clé de la Secure Enclave donne sa clé publique brute (X9.63) : l'en-tête
    /// ajouté doit donner exactement la clé SubjectPublicKeyInfo que le serveur lit.
    func testDeviceKeyPublicKeyIsTheDerTheServerReads() {
        let key = P256.Signing.PrivateKey()
        XCTAssertEqual(DeviceKey.subjectPublicKeyInfo(key.publicKey.x963Representation),
                       key.publicKey.derRepresentation)
    }

    func testRequestsSignedByThisPhoneCarryAValidSignature() async throws {
        vault.save(FakeServer.session)
        FakeServer.on("DELETE", "/api/app/v1/me/devices/9", status: 200, json: #"{"status": "ok"}"#)
        try await repo.signOutDevice(id: 9)
        let path = "/api/app/v1/me/devices/9"
        let message = SignedMessage.request(
            method: "DELETE", path: path, body: Data(),
            timestamp: try XCTUnwrap(FakeServer.header("X-Request-Timestamp", of: path)),
            nonce: try XCTUnwrap(FakeServer.header("X-Request-Nonce", of: path)), accessToken: "acc")
        let signature = try P256.Signing.ECDSASignature(
            derRepresentation: try XCTUnwrap(Data(base64Encoded: FakeServer.header("X-Request-Signature", of: path) ?? "")))
        XCTAssertTrue(signer.publicKey.isValidSignature(signature, for: Data(message.utf8)))
    }

    func testPrepareLoadsChannelsCommunesAndCurrentTerms() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        XCTAssertEqual(repo.codeChannels, [.telegram, .whatsapp])
        XCTAssertEqual(repo.communes, ["Bandalungwa", "Gombe"])
        let catalog = try await repo.serviceCatalog()
        XCTAssertEqual(catalog.map(\.id), ["plomberie"])
        XCTAssertEqual(catalog.first?.service, .plomberie)
        XCTAssertEqual(catalog.first?.name("en"), "Plumbing")
        XCTAssertEqual(repo.signupTermsVersion, ServerDate.parse("2026-11-20T00:00:00"))
        // Seule la cloche est branchée : aucun écran fictif.
        XCTAssertEqual(repo.features, [.bell])
    }

    func testMaintenanceIsReadFromTheConfigAndAMaintenanceRefusalIsReported() async throws {
        FakeServer.on("GET", "/api/app/v1/config", status: 200,
                      json: #"{"min_version": "1.0.0", "channels": [], "maintenance": true}"#)
        let under = try await repo.serviceInMaintenance()
        XCTAssertTrue(under)

        var reported = 0
        api.onMaintenance = { reported += 1 }
        FakeServer.on("GET", "/api/app/v1/catalog", status: 503, json: #"{"detail": {"code": "maintenance"}}"#)
        do {
            _ = try await repo.serviceCatalog()
            XCTFail("refus attendu")
        } catch let refusal as NexisRefusal {
            XCTAssertEqual(refusal.code, "maintenance")
        }
        XCTAssertEqual(reported, 1)
    }

    func testAnOlderServerWithoutMaintenanceMeansOpen() async throws {
        FakeServer.prepared()
        let under = try await repo.serviceInMaintenance()
        XCTAssertFalse(under)
    }

    /// Un admin connecté n'est jamais couvert : il doit pouvoir confirmer la
    /// réouverture (« Sortir NexisHub de la maintenance ? ») sur ce téléphone.
    func testMaintenanceCoversEveryoneButASignedInAdmin() async throws {
        vault.save(FakeServer.session)
        FakeServer.on("GET", "/api/app/v1/config", status: 200,
                      json: #"{"min_version": "1.0.0", "channels": [], "maintenance": true}"#)
        FakeServer.on("GET", "/api/app/v1/me", status: 503, json: #"{"detail": {"code": "maintenance"}}"#)
        let app = AppModel(repository: repo, security: AppSecurity(vault: MemoryCodeVault()))
        app.signedIn = true
        await app.checkService()
        XCTAssertTrue(app.maintenance)
        XCTAssertTrue(app.maintenanceCovers)
        app.moneyScreenAppeared()
        XCTAssertFalse(app.maintenanceCovers, "un écran d'argent garde sa place, avec un bandeau")
        app.moneyScreenGone()

        FakeServer.on("GET", "/api/app/v1/me", status: 200, json: #"{"admin": true}"#)
        await app.checkService()
        XCTAssertFalse(app.maintenance)

        FakeServer.on("GET", "/api/app/v1/config", status: 200,
                      json: #"{"min_version": "1.0.0", "channels": [], "maintenance": false}"#)
        await app.checkService()
        XCTAssertFalse(app.maintenance)
    }

    func testTheCatalogCarriesThePublishedSpecialtiesTheAppCanRequest() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        let catalog = try await repo.serviceCatalog()
        let plumbing = try XCTUnwrap(catalog.first)
        XCTAssertEqual(plumbing.serverKey, "service_plomberie")
        // Une spécialité dont l'app ne connaît pas le mode n'est pas proposée.
        XCTAssertEqual(plumbing.specialties.map(\.code), ["fuites", "conseil"])
        XCTAssertEqual(plumbing.specialties[1].modes, [.onSite, .remote])
        XCTAssertEqual(plumbing.specialties[0].name("en"), "Leaks")
        // La fiche « i » : sa version partira avec la demande ; sans la langue
        // de la personne, le français. Une fiche sans français est illisible :
        // sa spécialité (« abime ») n'est pas proposée, le reste se lit.
        let sheet = try XCTUnwrap(plumbing.specialties[0].sheet)
        XCTAssertEqual(sheet.version, "2026-12-04.3")
        XCTAssertEqual(sheet.text("en")?.included, ["Search"])
        XCTAssertEqual(sheet.text("ln")?.description, "Trouver la fuite.")
        XCTAssertEqual(sheet.text("ln")?.excluded, ["Carrelage"])
        XCTAssertNil(plumbing.specialties[1].sheet)
    }

    func testEveryBuildingCanBeRequestedIndustrialSiteIncluded() {
        XCTAssertEqual(PlaceKind.requestable, PlaceKind.allCases)
    }

    func testAnOnSiteRequestSendsSpecialtyPlaceAndExactLocation() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        vault.save(FakeServer.session)
        FakeServer.on("POST", "/api/app/v1/missions", status: 200,
                      json: #"{"created": true, "mission": {"mission_id": 12}, "alerted_provider_count": 1}"#)
        let catalog = try await repo.serviceCatalog()
        let plumbing = try XCTUnwrap(catalog.first)
        var draft = ServiceRequestDraft(service: plumbing, commune: "Gombe")
        draft.specialty = plumbing.specialties[0]
        draft.mode = .onSite
        draft.place = .house
        draft.description = "  Fuite sous l'évier de la cuisine  "
        draft.location = RequestLocation(latitude: -4.3076, longitude: 15.3125, landmark: "Portail bleu")
        try await repo.requestService(draft)

        let body = try XCTUnwrap(FakeServer.body(of: "/api/app/v1/missions"))
        XCTAssertEqual(body["creation_key"] as? String, draft.creationKey)
        XCTAssertEqual(body["service"] as? String, "service_plomberie")
        XCTAssertEqual(body["specialty_code"] as? String, "fuites")
        XCTAssertEqual(body["mode"] as? String, "sur_place")
        XCTAssertEqual(body["place_type"] as? String, "house")
        XCTAssertEqual(body["sheet_version"] as? String, "2026-12-04.3")
        XCTAssertEqual(body["description"] as? String, "Fuite sous l'évier de la cuisine")
        let point = try XCTUnwrap(body["destination"] as? [String: Any])
        XCTAssertEqual(point["landmark"] as? String, "Portail bleu")
        XCTAssertEqual(point["latitude"] as? Double, -4.3076)
    }

    func testARemoteRequestSendsNoPlace() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        vault.save(FakeServer.session)
        FakeServer.on("POST", "/api/app/v1/missions", status: 200,
                      json: #"{"created": true, "mission": {"mission_id": 13}, "alerted_provider_count": 0}"#)
        let catalog = try await repo.serviceCatalog()
        let plumbing = try XCTUnwrap(catalog.first)
        var draft = ServiceRequestDraft(service: plumbing, commune: "Gombe")
        draft.specialty = plumbing.specialties[1]
        draft.mode = .remote
        draft.description = "Conseil pour choisir une pompe"
        try await repo.requestService(draft)

        let body = try XCTUnwrap(FakeServer.body(of: "/api/app/v1/missions"))
        XCTAssertEqual(body["mode"] as? String, "a_distance")
        XCTAssertNil(body["place_type"])
        XCTAssertNil(body["destination"])
        XCTAssertNil(body["sheet_version"])
    }

    func testAnIncompleteRequestNeverLeavesThePhone() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        vault.save(FakeServer.session)
        let catalog = try await repo.serviceCatalog()
        let plumbing = try XCTUnwrap(catalog.first)
        var draft = ServiceRequestDraft(service: plumbing, commune: "Gombe")
        draft.description = "Fuite sous l'évier de la cuisine"
        var refused: [ServiceRequestDraft] = [draft]                     // sans spécialité
        draft.specialty = plumbing.specialties[0]
        draft.mode = .remote
        refused.append(draft)                                           // mode non proposé
        draft.mode = .onSite
        refused.append(draft)                                           // sur place sans lieu
        draft.specialty = plumbing.specialties[1]
        draft.mode = .remote
        draft.place = .house
        refused.append(draft)                                           // à distance avec un lieu
        for draft in refused {
            do {
                try await repo.requestService(draft)
                XCTFail("demande incomplète envoyée")
            } catch is InvalidRequest {
            } catch {
                XCTFail("\(error)")
            }
        }
        XCTAssertNil(FakeServer.body(of: "/api/app/v1/missions"))
    }

    func testAMissingSpecialtyGoesToTheTeamWithAnIdempotencyKey() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        vault.save(FakeServer.session)
        FakeServer.on("POST", "/api/app/v1/me/service-requests", status: 200,
                      json: #"{"service_request": {"id": 4, "status": "pending"}}"#)
        let catalog = try await repo.serviceCatalog()
        let plumbing = try XCTUnwrap(catalog.first)
        try await repo.reportMissingSpecialty(service: plumbing, specialty: " Détection acoustique ",
                                              text: "Chercher une fuite derrière une cloison", key: "cle-0000001")
        let path = "/api/app/v1/me/service-requests"
        XCTAssertEqual(FakeServer.header("Idempotency-Key", of: path), "cle-0000001")
        let body = try XCTUnwrap(FakeServer.body(of: path))
        XCTAssertEqual(body["service_key"] as? String, "service_plomberie")
        XCTAssertEqual(body["requested_specialty"] as? String, "Détection acoustique")
    }

    func testSignInSignsTheChallengeKeepsTheSessionAndAsksForSignup() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        FakeServer.on("POST", "/api/app/v1/auth/challenges", status: 200, json: """
            {"public_id": "ch1", "channel": "telegram", "expires_at": "2026-12-04T09:00:00",
             "telegram_link": "https://t.me/NexisHubBot?start=app_x"}
            """)
        let link = try await repo.sendCode(phone: "+243812345678", channel: .telegram)
        XCTAssertEqual(link?.absoluteString, "https://t.me/NexisHubBot?start=app_x")

        FakeServer.on("POST", "/api/app/v1/auth/challenges/ch1/verify", status: 200, json: FakeServer.tokens)
        FakeServer.on("GET", "/api/app/v1/me", status: 200, json: #"{"language": "fr", "roles": [], "profile": null}"#)
        let hasProfile = try await repo.verifyCode(phone: "+243812345678", code: "123456")

        XCTAssertFalse(hasProfile)
        XCTAssertEqual(vault.load()?.accessToken, "acc")
        XCTAssertEqual(vault.load()?.phone, "+243812345678")
        let verify = try XCTUnwrap(FakeServer.body(of: "/api/app/v1/auth/challenges/ch1/verify"))
        XCTAssertEqual(verify["code"] as? String, "123456")
        XCTAssertEqual(verify["platform"] as? String, "ios")
        // La signature porte sur le défi : le serveur la vérifie avec la clé publique envoyée.
        let der = try XCTUnwrap(Data(base64Encoded: verify["public_key"] as? String ?? ""))
        let signature = try P256.Signing.ECDSASignature(
            derRepresentation: try XCTUnwrap(Data(base64Encoded: verify["signature"] as? String ?? "")))
        XCTAssertTrue(try P256.Signing.PublicKey(derRepresentation: der)
            .isValidSignature(signature, for: Data("nexis-app-login-v1\nch1".utf8)))
    }

    func testSignupSendsTheTickedTermsVersionOnly() async throws {
        FakeServer.prepared()
        try await repo.prepare()
        vault.save(FakeServer.session)
        FakeServer.on("PUT", "/api/app/v1/me/profile", status: 200, json: #"{"profile": {"first_name": "Ana", "last_name": "K", "commune": "Gombe"}}"#)

        try await repo.registerClient(phone: "+243812345678", firstName: "Ana", lastName: "K", commune: "Gombe",
                                      acceptedTermsVersion: repo.signupTermsVersion)

        let body = try XCTUnwrap(FakeServer.body(of: "/api/app/v1/me/profile"))
        let terms = try XCTUnwrap(body["terms"] as? [[String: String]])
        XCTAssertEqual(terms, [["document_key": "cgu", "version": "2026-11-20"]])
        XCTAssertEqual(FakeServer.header("Authorization", of: "/api/app/v1/me/profile"), "Bearer acc")
    }

    func testServerRefusalsKeepTheirCode() async throws {
        vault.save(FakeServer.session)
        FakeServer.on("PUT", "/api/app/v1/me/profile", status: 400, json: #"{"detail": {"code": "unknown_commune"}}"#)
        do {
            _ = try await repo.updateProfile(firstName: "Ana", lastName: "K", commune: "Paris")
            XCTFail("le serveur a refusé")
        } catch let refusal as NexisRefusal {
            XCTAssertEqual(refusal.code, "unknown_commune")
        }
    }

    func testAnExpiredAccessTokenIsRenewedOnceWithTheDeviceKey() async throws {
        var expired = FakeServer.session
        expired.accessExpiresAt = .now.addingTimeInterval(-60)
        vault.save(expired)
        FakeServer.on("POST", "/api/app/v1/auth/refresh", status: 200, json: FakeServer.tokens.replacingOccurrences(of: "\"acc\"", with: "\"acc2\""))
        FakeServer.on("GET", "/api/app/v1/me", status: 200, json: #"{"profile": {"first_name": "Ana", "last_name": null, "commune": null}}"#)

        let profile = try await repo.profile()

        XCTAssertEqual(profile.firstName, "Ana")
        XCTAssertEqual(vault.load()?.accessToken, "acc2")
        XCTAssertEqual(vault.load()?.phone, "+243812345678")
        XCTAssertEqual(FakeServer.header("Authorization", of: "/api/app/v1/me"), "Bearer acc2")
    }

    func testARefusedRenewalClosesTheSession() async throws {
        var expired = FakeServer.session
        expired.accessExpiresAt = .now.addingTimeInterval(-60)
        vault.save(expired)
        var lost = false
        api.onSessionLost = { lost = true }
        FakeServer.on("POST", "/api/app/v1/auth/refresh", status: 401, json: #"{"detail": {"code": "unauthorized"}}"#)

        do {
            _ = try await repo.profile()
            XCTFail("session perdue")
        } catch {}

        XCTAssertNil(vault.load())
        XCTAssertTrue(lost)
    }

    func testSignOutForgetsTheSessionAndClosesItOnTheServer() async throws {
        vault.save(FakeServer.session)
        FakeServer.on("POST", "/api/app/v1/auth/logout", status: 200, json: #"{"status": "ok"}"#)

        await repo.signOut()

        XCTAssertNil(vault.load())
        XCTAssertEqual(FakeServer.header("Authorization", of: "/api/app/v1/auth/logout"), "Bearer acc")
    }

    func testSignOutWithoutNetworkStillForgetsTheSession() async {
        vault.save(FakeServer.session)
        await repo.signOut()
        XCTAssertNil(vault.load())
    }

    func testNotBranchedYetNeverInventsData() async {
        do {
            _ = try await repo.wallet()
            XCTFail("le portefeuille n'est pas encore branché")
        } catch let refusal as NexisRefusal {
            XCTAssertEqual(refusal.code, "not_available")
        } catch {
            XCTFail("\(error)")
        }
    }

    /// La cloche : une page signée par ce téléphone, requête comprise dans
    /// le chemin signé (le serveur relit `?limit=…&before=…`).
    func testTheBellPageIsSignedWithItsQuery() async throws {
        vault.save(FakeServer.session)
        let path = "/api/app/v1/me/notifications"
        FakeServer.on("GET", path, status: 200, json: """
            {"notifications": [
               {"id": 42, "kind": "quote_received", "title": "Nouveau devis", "body": "Mission NXH-0007 : un devis vous attend.",
                "mission_id": 7, "created_at": "2026-12-19T08:30:00.123456", "read": false},
               {"id": 40, "kind": "specialties_published", "title": "Nouvelles spécialités", "body": "Plomberie",
                "mission_id": null, "created_at": "2026-12-18T08:30:00", "read": true}],
             "next_before": 40, "unread_count": 3}
            """)
        let page = try await repo.notifications(before: 51)
        XCTAssertEqual(page.items.map(\.id), [42, 40])
        XCTAssertEqual(page.items.first?.missionId, 7)
        XCTAssertEqual(page.items.first?.message, "Mission NXH-0007 : un devis vous attend.")
        XCTAssertNil(page.items.last?.missionId)
        XCTAssertEqual(page.unreadCount, 3)
        XCTAssertEqual(page.nextBefore, 40)
        XCTAssertEqual(FakeServer.query(of: path), "limit=30&before=51")
        let message = SignedMessage.request(
            method: "GET", path: path + "?limit=30&before=51", body: Data(),
            timestamp: try XCTUnwrap(FakeServer.header("X-Request-Timestamp", of: path)),
            nonce: try XCTUnwrap(FakeServer.header("X-Request-Nonce", of: path)), accessToken: "acc")
        let signature = try P256.Signing.ECDSASignature(
            derRepresentation: try XCTUnwrap(Data(base64Encoded: FakeServer.header("X-Request-Signature", of: path) ?? "")))
        XCTAssertTrue(signer.publicKey.isValidSignature(signature, for: Data(message.utf8)))
    }

    func testTheFirstBellPageAsksNoCursor() async throws {
        vault.save(FakeServer.session)
        FakeServer.on("GET", "/api/app/v1/me/notifications", status: 200,
                      json: #"{"notifications": [], "next_before": null, "unread_count": 0}"#)
        let page = try await repo.notifications(before: nil)
        XCTAssertEqual(page, .empty)
        XCTAssertEqual(FakeServer.query(of: "/api/app/v1/me/notifications"), "limit=30")
    }

    func testReadingANotificationIsSignedAndLowersTheUnreadCount() async throws {
        vault.save(FakeServer.session)
        let path = "/api/app/v1/me/notifications/42/read"
        FakeServer.on("POST", path, status: 200, json: """
            {"notification": {"id": 42, "kind": "quote_received", "title": "Nouveau devis", "body": "Un devis vous attend.",
             "mission_id": 7, "created_at": "2026-12-19T08:30:00", "read": true}}
            """)
        let before = NotificationPage(items: [
            AppNotification(id: 42, kind: "quote_received", title: "Nouveau devis", message: "Un devis vous attend.",
                            missionId: 7, when: .now, read: false)], unreadCount: 2, nextBefore: nil)
        let updated = try await repo.markNotificationRead(id: 42)
        XCTAssertTrue(updated.read)
        XCTAssertNotNil(FakeServer.header("X-Request-Signature", of: path))
        let after = before.marking(updated)
        XCTAssertEqual(after.unreadCount, 1)
        XCTAssertTrue(after.items[0].read)
        // Une notification déjà lue ne baisse pas le compte une seconde fois.
        XCTAssertEqual(after.marking(updated).unreadCount, 1)
    }

    func testAnotherPersonsNotificationKeepsTheServerRefusal() async {
        vault.save(FakeServer.session)
        FakeServer.on("POST", "/api/app/v1/me/notifications/9/read", status: 404,
                      json: #"{"detail": {"code": "notification_not_found"}}"#)
        do {
            _ = try await repo.markNotificationRead(id: 9)
            XCTFail("le serveur a refusé")
        } catch let refusal as NexisRefusal {
            XCTAssertEqual(refusal.code, "notification_not_found")
        } catch {
            XCTFail("\(error)")
        }
    }

    func testANextBellPageIsAddedWithoutRepeatingARow() {
        func row(_ id: Int) -> AppNotification {
            AppNotification(id: id, kind: "k", title: "t", message: "m", missionId: nil, when: .now, read: false)
        }
        let first = NotificationPage(items: [row(9), row(8)], unreadCount: 5, nextBefore: 8)
        let next = NotificationPage(items: [row(8), row(7)], unreadCount: 4, nextBefore: nil)
        let all = first.appending(next)
        XCTAssertEqual(all.items.map(\.id), [9, 8, 7])
        XCTAssertEqual(all.unreadCount, 4)
        XCTAssertNil(all.nextBefore)
    }

    func testServerDatesWithMicroseconds() {
        XCTAssertEqual(ServerDate.parse("2026-12-04T08:30:00.123456"), ServerDate.parse("2026-12-04T08:30:00"))
        XCTAssertNotNil(ServerDate.parse("2026-12-04T08:30:00+00:00"))
    }
}

/// Faux serveur : une réponse par méthode et chemin, et la trace des demandes.
final class FakeServer: URLProtocol {
    nonisolated(unsafe) private static var responses: [String: (Int, Data)] = [:]
    nonisolated(unsafe) private static var requests: [String: URLRequest] = [:]
    nonisolated(unsafe) private static var bodies: [String: Data] = [:]

    static func reset() {
        responses = [:]
        requests = [:]
        bodies = [:]
    }

    static func on(_ method: String, _ path: String, status: Int, json: String) {
        responses["\(method) \(path)"] = (status, Data(json.utf8))
    }

    static func body(of path: String) -> [String: Any]? {
        guard let data = bodies[path] else { return nil }
        return try? JSONSerialization.jsonObject(with: data) as? [String: Any]
    }

    static func header(_ name: String, of path: String) -> String? {
        requests[path]?.value(forHTTPHeaderField: name)
    }

    /// La requête (`limit=30&before=51`) telle qu'elle est partie.
    static func query(of path: String) -> String? {
        requests[path]?.url?.query(percentEncoded: true)
    }

    static let tokens = """
        {"access_token": "acc", "access_expires_at": "2099-01-01T00:00:00",
         "refresh_token": "ref", "refresh_expires_at": "2099-01-01T00:00:00",
         "device_id": 7, "new_device": true}
        """

    static let session = StoredSession(accessToken: "acc", accessExpiresAt: .now.addingTimeInterval(600),
                                       refreshToken: "ref", refreshExpiresAt: .now.addingTimeInterval(86_400),
                                       deviceId: 7, phone: "+243812345678")

    static func prepared() {
        on("GET", "/api/app/v1/config", status: 200, json: #"{"min_version": "1.0.0", "channels": ["telegram", "whatsapp"]}"#)
        on("GET", "/api/app/v1/catalog", status: 200, json: """
            {"services": [
               {"key": "service_plomberie", "names": {"fr": "Plomberie", "ln": "Plomberie", "en": "Plumbing"}},
               {"key": "service_autre", "names": {"fr": "Autre service", "ln": "Service mosusu", "en": "Other service"}}],
             "communes": ["Bandalungwa", "Gombe"], "client_excluded_services": ["service_autre"],
             "specialties": {"service_plomberie": [
               {"code": "fuites", "names": {"fr": "Fuites", "ln": "Mai", "en": "Leaks"},
                "position": 1, "is_active": true, "modes": ["sur_place"], "diagnostic": "requis",
                "sheet": {"version": "2026-12-04.3", "content": {
                  "fr": {"description": "Trouver la fuite.", "included": ["Recherche"], "excluded": ["Carrelage"]},
                  "en": {"description": "Find the leak.", "included": ["Search"], "excluded": []}}}},
               {"code": "abime", "names": {"fr": "Abîmé"}, "position": 2, "is_active": true,
                "modes": ["sur_place"], "diagnostic": "sans",
                "sheet": {"version": "v1", "content": {"en": {"description": "No French", "included": ["x"], "excluded": []}}}},
               {"code": "conseil", "names": {"fr": "Conseil", "ln": "Toli", "en": "Advice"},
                "position": 2, "is_active": true, "modes": ["sur_place", "a_distance"], "diagnostic": "sans"},
               {"code": "futur", "names": {"fr": "Futur", "ln": "Futur", "en": "Future"},
                "position": 3, "is_active": true, "modes": ["en_orbite"], "diagnostic": "sans"}]},
             "place_types": ["house", "apartment", "office", "shop", "industrial_site"]}
            """)
        on("GET", "/api/app/v1/legal/documents/cgu", status: 200, json: """
            {"document_key": "cgu", "version": "2026-11-20", "effective_at": "2026-11-20T00:00:00",
             "language": "fr", "text": "Texte", "text_sha256": "x"}
            """)
    }

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let path = request.url?.path ?? ""
        Self.requests[path] = request
        if let stream = request.httpBodyStream {
            stream.open()
            var data = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while stream.hasBytesAvailable {
                let read = stream.read(&buffer, maxLength: buffer.count)
                if read <= 0 { break }
                data.append(buffer, count: read)
            }
            stream.close()
            Self.bodies[path] = data
        } else if let body = request.httpBody {
            Self.bodies[path] = body
        }
        let (status, data) = Self.responses["\(request.httpMethod ?? "GET") \(path)"]
            ?? (404, Data(#"{"detail": {"code": "not_found"}}"#.utf8))
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil, headerFields: nil)!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: data)
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

/// Clé P-256 en mémoire, à la place de la Secure Enclave (le simulateur de la
/// CI n'a pas de trousseau sans signature).
final class MemoryDeviceSigner: DeviceSigner {
    private let key = P256.Signing.PrivateKey()

    var publicKey: P256.Signing.PublicKey { key.publicKey }

    func publicKeyBase64() throws -> String { key.publicKey.derRepresentation.base64EncodedString() }

    func sign(_ message: String) throws -> String {
        try key.signature(for: Data(message.utf8)).derRepresentation.base64EncodedString()
    }
}
