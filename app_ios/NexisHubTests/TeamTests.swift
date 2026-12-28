import XCTest
@testable import NexisHub

/// Espace équipe : code de la console, décisions lues au serveur, confirmation.
@MainActor
final class TeamTests: XCTestCase {
    private var vault: MemorySessionVault!
    private var repo: ServerRepository!

    override func setUp() async throws {
        FakeServer.reset()
        vault = MemorySessionVault()
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [FakeServer.self]
        let key = MemoryDeviceSigner()
        let api = ApiClient(baseURL: URL(string: "https://nexis.test/")!, vault: vault,
                            urlSession: URLSession(configuration: configuration), signer: { key })
        repo = ServerRepository(api: api)
        vault.save(FakeServer.session)
    }

    func testOnlyTheConsoleCodeIsAccepted() {
        XCTAssertEqual(ConsoleCode.parse("nexishub://console?l=AbCdEfGhIjKlMnOpQrStUv&c=zyXwVuTsRqPoNmLkJiHgFe"),
                       ConsoleCode(loginId: "AbCdEfGhIjKlMnOpQrStUv", code: "zyXwVuTsRqPoNmLkJiHgFe"))
        XCTAssertNil(ConsoleCode.parse("https://exemple.com/?l=AbCdEfGhIjKl&c=zyXwVuTs"))
        XCTAssertNil(ConsoleCode.parse("nexishub://console?l=AbCdEfGhIjKl"))
        XCTAssertNil(ConsoleCode.parse("nexishub://console?l=<script>&c=zyXwVuTs"))
        XCTAssertNil(ConsoleCode.parse(nil))
    }

    func testTheTeamSpaceIsShownToAdminsOnly() async {
        FakeServer.on("GET", "/api/app/v1/me", status: 200, json: #"{"profile": null, "admin": true}"#)
        let admin = await repo.isTeamMember()
        XCTAssertTrue(admin)
        FakeServer.on("GET", "/api/app/v1/me", status: 200, json: #"{"profile": null}"#)
        let other = await repo.isTeamMember()
        XCTAssertFalse(other)
    }

    func testADecisionIsReadAsTheServerDescribesIt() async throws {
        FakeServer.on("GET", "/api/app/v1/admin/confirmations", status: 200, json: #"""
            {"confirmations": [
              {"id": "c1", "action": "payout_approve", "choices": [12, 47, 83], "browser": "Chrome · Windows",
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"payout": {"requested_by_name": "Grâce Mbuyi", "net": "44100.00", "currency": "CDF",
                                      "operator": "mpesa", "phone": "+243812345678"}, "reason": null}},
              {"id": "c2", "action": "dispute_decide", "choices": [20, 31, 64], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"dispute": {"mission_id": 42, "decision": "split", "client_name": "Ana",
                                       "provider_name": "Paul", "total_client": "50.00", "net_provider": "40.00",
                                       "currency": "USD", "provider_percentage": 60}}},
              {"id": "c3", "action": "payout_reject", "choices": [11, 22, 33], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"unavailable": "payout_not_found"}}
            ]}
            """#)
        let list = try await repo.teamConfirmations()
        XCTAssertEqual(list.count, 3)
        XCTAssertEqual(list[0].choices, [12, 47, 83])
        XCTAssertEqual(list[0].decision, .payout(approve: true, name: "Grâce Mbuyi", net: Money(44_100, .cdf),
                                                 mobile: "mpesa", phone: "+243812345678", reason: nil))
        XCTAssertEqual(list[1].decision, .dispute(missionId: 42, decision: "split", client: "Ana", provider: "Paul",
                                                  paid: Money(5_000, .usd), providerShare: Money(4_000, .usd),
                                                  percentage: 60))
        XCTAssertEqual(list[2].decision, .unavailable)
        XCTAssertNotNil(FakeServer.header("X-Request-Signature", of: "/api/app/v1/admin/confirmations"))
    }

    func testTheRateAndAHeldDiagnosticAreConfirmedOnThePhone() async throws {
        FakeServer.on("GET", "/api/app/v1/admin/confirmations", status: 200, json: #"""
            {"confirmations": [
              {"id": "r1", "action": "rate_set", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"rate": {"currency": "CDF", "new_rate": "2850.50", "current_rate": "2800.00", "reason": "Marché"}}},
              {"id": "r2", "action": "rate_set", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"rate": {"currency": "CDF", "new_rate": "2850.00", "current_rate": null, "reason": "Premier taux"}}},
              {"id": "r3", "action": "rate_set", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"rate": {"currency": "CDF", "new_rate": "beaucoup", "current_rate": null, "reason": "?"}}},
              {"id": "d1", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": "22800", "currency": "CDF", "decision": "refund"}}},
              {"id": "d2", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": "22800.00", "currency": "CDF", "decision": "release"}}},
              {"id": "d3", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": null, "currency": "CDF", "decision": "release"}}},
              {"id": "d4", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": "22800", "currency": "CDF", "decision": "split"}}}
            ]}
            """#)
        let decisions = try await repo.teamConfirmations().map(\.decision)
        let first = try XCTUnwrap(DollarRate(server: "2850.50"))
        XCTAssertEqual(decisions, [
            .rate(new: first, current: DollarRate(server: "2800.00"), reason: "Marché"),
            .rate(new: try XCTUnwrap(DollarRate(server: "2850")), current: nil, reason: "Premier taux"),
            .unavailable,
            .heldDiagnostic(refund: true, missionId: 42, client: "Ana", provider: "Paul", amount: Money(22_800, .cdf)),
            .heldDiagnostic(refund: false, missionId: 42, client: "Ana", provider: "Paul", amount: Money(22_800, .cdf)),
            .unavailable,
            .unavailable,
        ])
        XCTAssertEqual(first.formatted("fr"), "1 $ = 2\u{202F}850,50 FC")
        XCTAssertEqual(DollarRate(server: "2850.00")?.formatted("en"), "1 $ = 2,850 FC")
        XCTAssertNil(DollarRate(server: "0"))
        XCTAssertNil(DollarRate(server: "2850.505"))
    }

    func testConfirmingSendsTheChosenNumber() async throws {
        let path = "/api/app/v1/admin/confirmations/c1/confirm"
        FakeServer.on("POST", path, status: 200, json: #"{"status": "done", "result_code": null}"#)
        let done = try await repo.confirmTeamDecision(id: "c1", number: 47)
        XCTAssertEqual(done, .done)
        XCTAssertEqual(FakeServer.body(of: path)?["number"] as? Int, 47)
        XCTAssertNotNil(FakeServer.header("X-Request-Signature", of: path))
        FakeServer.on("POST", path, status: 200, json: #"{"status": "failed", "result_code": "own_payout"}"#)
        let failed = try await repo.confirmTeamDecision(id: "c1", number: 47)
        XCTAssertEqual(failed, .failed("own_payout"))
        FakeServer.on("POST", path, status: 403, json: #"{"detail": {"code": "wrong_number"}}"#)
        do {
            _ = try await repo.confirmTeamDecision(id: "c1", number: 12)
            XCTFail("un mauvais nombre est refusé")
        } catch let refusal as NexisRefusal {
            XCTAssertEqual(refusal.code, "wrong_number")
        }
    }
}
