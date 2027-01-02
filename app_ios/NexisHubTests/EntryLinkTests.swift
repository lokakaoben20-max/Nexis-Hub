import CryptoKit
import XCTest
@testable import NexisHub

/// L'entrée par le lien du bot (WhatsApp, Telegram), sans numéro ni code.
@MainActor
final class EntryLinkTests: XCTestCase {
    private let token = "abcdefghijklmnopqrstuvwxyz012345"
    private let challenges = "/api/app/v1/auth/challenges"
    private let suite = "com.nexishub.tests.lien"
    private var vault: MemorySessionVault!
    private var signer: MemoryDeviceSigner!
    private var store: PendingLinkStore!

    private let tokens = """
        {"access_token": "acc", "access_expires_at": "2099-01-01T00:00:00",
         "refresh_token": "ref", "refresh_expires_at": "2099-01-01T00:00:00",
         "device_id": 7, "new_device": true, "phone": "+243812345678"}
        """

    override func setUp() async throws {
        FakeServer.reset()
        FakeServer.prepared()
        FakeServer.on("GET", "/api/app/v1/config", status: 200, json: """
            {"min_version": "1.0.0", "channels": ["whatsapp", "telegram", "sms"], "link_channels": ["whatsapp", "telegram"]}
            """)
        vault = MemorySessionVault()
        signer = MemoryDeviceSigner()
        let defaults = try XCTUnwrap(UserDefaults(suiteName: suite))
        defaults.removePersistentDomain(forName: suite)
        store = PendingLinkStore(defaults: defaults)
    }

    /// Une app neuve à chaque appel : seuls le coffre et la demande restent.
    private func makeRepo() -> ServerRepository {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [FakeServer.self]
        let key: MemoryDeviceSigner = signer
        let api = ApiClient(baseURL: URL(string: "https://nexis.test/")!, vault: vault,
                            urlSession: URLSession(configuration: configuration), signer: { key })
        return ServerRepository(api: api, linkStore: store)
    }

    private func refusal(_ block: () async throws -> Void) async -> String {
        do {
            try await block()
            return "accepted"
        } catch let refusal as NexisRefusal {
            return refusal.code
        } catch is InvalidRequest {
            return "invalid_request"
        } catch {
            return "\(error)"
        }
    }

    func testTheTokenIsReadFromBothFormsOfTheLinkAndNothingElse() throws {
        func read(_ text: String) -> String? { URL(string: text).flatMap(EntryLink.token) }
        XCTAssertEqual(read("nexishub://entrer?t=\(token)"), token)
        XCTAssertEqual(read("https://app.nexis.test/entrer?l=fr#\(token)"), token)
        XCTAssertNil(read("nexishub://autre?t=\(token)"))
        XCTAssertNil(read("https://app.nexis.test/autre#\(token)"))
        // Dans l'adresse envoyée au site, jamais : seul le fragment compte.
        XCTAssertNil(read("https://app.nexis.test/entrer?t=\(token)"))
        XCTAssertNil(read("http://app.nexis.test/entrer#\(token)"))
        XCTAssertNil(read("nexishub://entrer?t=court"))
        XCTAssertNil(read("nexishub://entrer?t=\(token)%20x"))
    }

    func testTheRequestCarriesNoNumberAndTheLinkOpensTheSession() async throws {
        let repo = makeRepo()
        try await repo.prepare()
        XCTAssertEqual(repo.linkChannels, [.whatsapp, .telegram])
        FakeServer.on("POST", challenges, status: 200, json: """
            {"public_id": "ch1", "proof": "link", "whatsapp_link": "https://wa.me/243?text=x"}
            """)
        let request = try await repo.startLink(channel: .whatsapp, login: false)
        XCTAssertEqual(request.url?.absoluteString, "https://wa.me/243?text=x")
        let sent = try XCTUnwrap(FakeServer.body(of: challenges))
        XCTAssertNil(sent["phone"])
        XCTAssertEqual(sent["proof"] as? String, "link")
        XCTAssertEqual(sent["channel"] as? String, "whatsapp")

        FakeServer.on("POST", "\(challenges)/ch1/verify", status: 200, json: tokens)
        FakeServer.on("GET", "/api/app/v1/me", status: 200, json: """
            {"profile": {"first_name": "Ana", "pseudo": "Maman Ana", "needs": ["service_plomberie"]}}
            """)
        let entry = try await repo.verifyLink(token)
        XCTAssertEqual(entry, LinkEntry(phone: "+243812345678", hasProfile: true))
        let verify = try XCTUnwrap(FakeServer.body(of: "\(challenges)/ch1/verify"))
        XCTAssertEqual(verify["link"] as? String, token)
        XCTAssertNil(verify["code"])
        let signature = try P256.Signing.ECDSASignature(
            derRepresentation: try XCTUnwrap(Data(base64Encoded: verify["signature"] as? String ?? "")))
        XCTAssertTrue(signer.publicKey.isValidSignature(signature, for: Data("nexis-app-login-v1\nch1".utf8)))
        // Le numéro prouvé par la messagerie est gardé pour le profil.
        XCTAssertEqual(vault.load()?.phone, "+243812345678")
        XCTAssertEqual(repo.savedChoices, SavedChoices(pseudo: "Maman Ana", services: ["plomberie"]))
        XCTAssertNil(repo.pendingLink)
    }

    func testTheRequestSurvivesTheAppBeingClosedWhileInTheMessenger() async throws {
        FakeServer.on("POST", challenges, status: 200, json: """
            {"public_id": "ch1", "telegram_link": "https://t.me/NexisHubBot?start=app_x"}
            """)
        _ = try await makeRepo().startLink(channel: .telegram, login: true)

        let reopened = makeRepo()
        XCTAssertEqual(reopened.pendingLink, PendingLink(challengeId: "ch1", channel: .telegram, login: true))
        FakeServer.on("POST", "\(challenges)/ch1/verify", status: 200, json: tokens)
        FakeServer.on("GET", "/api/app/v1/me", status: 200, json: #"{"profile": null}"#)
        let entry = try await reopened.verifyLink(token)
        XCTAssertEqual(entry, LinkEntry(phone: "+243812345678", hasProfile: false))
    }

    func testARefusedLinkOpensNothingAndTheRequestStays() async throws {
        let repo = makeRepo()
        FakeServer.on("POST", challenges, status: 200, json: #"{"public_id": "ch1", "whatsapp_link": "https://wa.me/243"}"#)
        _ = try await repo.startLink(channel: .whatsapp, login: false)
        FakeServer.on("POST", "\(challenges)/ch1/verify", status: 400, json: #"{"detail": {"code": "login_link_expired"}}"#)
        let code = await refusal { _ = try await repo.verifyLink(token) }
        XCTAssertEqual(code, "login_link_expired")
        XCTAssertNil(vault.load())
        XCTAssertEqual(repo.pendingLink?.challengeId, "ch1")
    }

    func testALinkThisPhoneNeverAskedForIsRefused() async {
        let repo = makeRepo()
        let code = await refusal { _ = try await repo.verifyLink(token) }
        XCTAssertEqual(code, "login_link_invalid")
    }

    func testAnOlderServerAndSmsKeepTheCode() async throws {
        let sms = await refusal { _ = try await makeRepo().startLink(channel: .sms, login: false) }
        XCTAssertEqual(sms, "invalid_request")
        FakeServer.prepared()
        let repo = makeRepo()
        try await repo.prepare()
        XCTAssertTrue(repo.linkChannels.isEmpty)
        let code = await refusal { _ = try await repo.startLink(channel: .whatsapp, login: false) }
        XCTAssertEqual(code, "invalid_request")
        XCTAssertNil(FakeServer.body(of: challenges))
    }

    func testSignupSendsTheNicknameAndTheNeeds() async throws {
        let repo = makeRepo()
        try await repo.prepare()
        vault.save(FakeServer.session)
        FakeServer.on("PUT", "/api/app/v1/me/profile", status: 200, json: #"{"profile": {"first_name": "Ana"}}"#)
        try await repo.registerClient(phone: "+243812345678", firstName: "Ana", lastName: "K", commune: "Gombe",
                                      acceptedTermsVersion: repo.signupTermsVersion,
                                      pseudo: " Maman Ana ", services: ["plomberie"])
        let body = try XCTUnwrap(FakeServer.body(of: "/api/app/v1/me/profile"))
        XCTAssertEqual(body["pseudo"] as? String, "Maman Ana")
        XCTAssertEqual(body["needs"] as? [String], ["service_plomberie"])
    }

    func testTheDemoOpensTheSampleAccountOrANewOne() async throws {
        let demo = DemoRepository()
        let known = try await demo.startLink(channel: .telegram, login: true)
        XCTAssertNil(known.url)
        let sample = try await demo.verifyLink(try XCTUnwrap(known.demoToken))
        XCTAssertTrue(sample.hasProfile)
        let started = try await demo.startLink(channel: .whatsapp, login: false)
        let fresh = try await demo.verifyLink(try XCTUnwrap(started.demoToken))
        XCTAssertFalse(fresh.hasProfile)
        // Le lien ne sert qu'une fois.
        let again = await refusal { _ = try await demo.verifyLink(try XCTUnwrap(started.demoToken)) }
        XCTAssertEqual(again, "login_link_invalid")
    }
}
