import XCTest
@testable import NexisHub

/// Une horloge que les tests avancent.
private final class TestClock {
    var now = Date.now
    func advance(_ seconds: TimeInterval) { now = now.addingTimeInterval(seconds) }
}

@MainActor
final class DiagnosticTests: XCTestCase {
    private func refusal(_ block: () async throws -> Void) async -> String? {
        do { try await block(); return nil } catch let refusal as NexisRefusal { return refusal.code } catch { return "\(error)" }
    }

    private func draft(_ findings: String? = nil) -> QuoteDraft {
        QuoteDraft(currency: .cdf,
                   lines: [QuoteDraftLine(description: "Travail", quantityHundredths: nil, unitPrice: Money(20_000, .cdf))],
                   slot: Date.now.addingTimeInterval(86_400), findings: findings)
    }

    func testFeeStaysWithinTheServerLimits() {
        XCTAssertFalse(DiagnosticRules.allows(Money(499, .usd)))
        XCTAssertTrue(DiagnosticRules.allows(Money(500, .usd)))
        XCTAssertTrue(DiagnosticRules.allows(Money(1_000_000, .usd)))
        XCTAssertFalse(DiagnosticRules.allows(Money(1_000_001, .usd)))
        XCTAssertFalse(DiagnosticRules.allows(Money(14_300, .cdf)))
    }

    func testFrancsRoundUpToTheNextHundred() {
        XCTAssertEqual(DemoDiagnosticMath.inFrancs(Money(500, .usd)), Money(14_300, .cdf))
        XCTAssertEqual(DemoDiagnosticMath.inFrancs(Money(1_000, .usd)), Money(28_500, .cdf))
    }

    func testFindingsAreCountedLikeTheServer() {
        XCTAssertNil(DiagnosticRules.findings("   a   b  "))
        XCTAssertEqual(DiagnosticRules.findings("  Le tuyau \n est   percé "), "Le tuyau est percé")
        XCTAssertNil(DiagnosticRules.findings(String(repeating: "a", count: 2_001)))
    }

    func testARequiredDiagnosticClosesTheQuote() {
        func open(_ diagnostic: RequestDiagnostic?) -> Bool {
            ProviderRequest(missionId: 1, service: .plomberie, commune: "Gombe", summary: "Fuite", description: "Fuite",
                            wanted: "Aujourd'hui", photos: 0, receivedAt: .now, slotChoices: [],
                            diagnostic: diagnostic).quoteOpen
        }
        XCTAssertTrue(open(nil))
        XCTAssertFalse(open(RequestDiagnostic(policy: .required)))
        XCTAssertTrue(open(RequestDiagnostic(policy: .required, needsFindings: true)))
        XCTAssertTrue(open(RequestDiagnostic(policy: .optional)))
        XCTAssertFalse(open(RequestDiagnostic(policy: .optional, proposed: true)))
    }

    func testAFreeDiagnosticNeverMovesMoney() async throws {
        let repo = DemoRepository()
        let before = try await repo.wallet()
        let movements = try await repo.movements().count
        let chosen = try await repo.chooseDiagnostic(missionId: 54, offerId: 542, mobileOperator: nil)
        XCTAssertEqual(chosen.status, .diagnosticBooked)
        let booking = try await repo.diagnosticBooking(missionId: 54)
        XCTAssertNotNil(booking)
        XCTAssertNil(booking?.money)
        let ended = try await repo.endDiagnostic(missionId: 54, end: .cancel)
        XCTAssertTrue(ended.payment == PaymentState.none)
        let after = try await repo.wallet()
        XCTAssertEqual(after, before)
        let count = try await repo.movements().count
        XCTAssertEqual(count, movements)
    }

    func testAPaidDiagnosticNeedsAPayment() async throws {
        let repo = DemoRepository()
        let unpaid = await refusal { _ = try await repo.chooseDiagnostic(missionId: 54, offerId: 541, mobileOperator: nil) }
        XCTAssertEqual(unpaid, "payment_refused")
        let closed = await refusal { _ = try await repo.chooseDiagnostic(missionId: 54, offerId: 999, mobileOperator: .mpesa) }
        XCTAssertEqual(closed, "diagnostic_offer_closed")
        let status = try await repo.mission(54).status
        XCTAssertEqual(status, .pending)
    }

    func testCancellingBeforeTheDiagnosticRefunds() async throws {
        let repo = DemoRepository()
        let before = try await repo.wallet()
        _ = try await repo.chooseDiagnostic(missionId: 54, offerId: 541, mobileOperator: .mpesa)
        let money = try await repo.diagnosticBooking(missionId: 54)?.money
        XCTAssertEqual(money, .heldUntilDone)
        let twice = await refusal { _ = try await repo.chooseDiagnostic(missionId: 54, offerId: 541, mobileOperator: .mpesa) }
        XCTAssertEqual(twice, "diagnostic_offer_closed")
        let early = await refusal { _ = try await repo.endDiagnostic(missionId: 54, end: .stop) }
        XCTAssertEqual(early, "diagnostic_state_changed")
        let ended = try await repo.endDiagnostic(missionId: 54, end: .cancel)
        XCTAssertEqual(ended.status, .cancelled)
        XCTAssertEqual(ended.payment, .refunded)
        let last = try await repo.movements().first?.kind
        XCTAssertEqual(last, .refund)
        let after = try await repo.wallet()
        XCTAssertEqual(after, before)
        let again = await refusal { _ = try await repo.endDiagnostic(missionId: 54, end: .cancel) }
        XCTAssertEqual(again, "diagnostic_not_cancellable")
    }

    func testStoppingAfterTheDiagnosticKeepsItsPrice() async throws {
        let clock = TestClock()
        let repo = DemoRepository(clock: { clock.now })
        _ = try await repo.chooseDiagnostic(missionId: 54, offerId: 541, mobileOperator: .mpesa)
        clock.advance(25)
        let money = try await repo.diagnosticBooking(missionId: 54)?.money
        XCTAssertEqual(money, .paidOut)
        // Annuler n'est plus possible : jamais transformé en « ne pas poursuivre ».
        let late = await refusal { _ = try await repo.endDiagnostic(missionId: 54, end: .cancel) }
        XCTAssertEqual(late, "diagnostic_state_changed")
        let status = try await repo.mission(54).status
        XCTAssertEqual(status, .diagnosing)
        let ended = try await repo.endDiagnostic(missionId: 54, end: .stop)
        XCTAssertEqual(ended.payment, .released)
        let refunds = try await repo.movements().filter { $0.kind == .refund && $0.label.hasPrefix("Diagnostic") }
        XCTAssertTrue(refunds.isEmpty)
    }

    func testFindingsArriveWithTheQuote() async throws {
        let clock = TestClock()
        let repo = DemoRepository(clock: { clock.now })
        _ = try await repo.chooseDiagnostic(missionId: 54, offerId: 542, mobileOperator: nil)
        clock.advance(25)
        let early = try await repo.diagnosticBooking(missionId: 54)?.findings
        XCTAssertNil(early)
        let none = try await repo.quotes(missionId: 54)
        XCTAssertTrue(none.isEmpty)
        clock.advance(20)
        let status = try await repo.mission(54).status
        XCTAssertEqual(status, .quoted)
        let findings = try await repo.diagnosticBooking(missionId: 54)?.findings
        XCTAssertNotNil(findings)
        let quotes = try await repo.quotes(missionId: 54)
        XCTAssertEqual(quotes.map(\.providerName), ["Blaise N."])
    }

    func testARequiredDiagnosticIsProposedOnce() async throws {
        let repo = DemoRepository()
        let direct = await refusal { try await repo.sendQuote(missionId: 73, draft: self.draft()) }
        XCTAssertEqual(direct, "diagnostic_required")
        let fee = try await repo.diagnosticFee(missionId: 73)
        XCTAssertEqual(fee, Money(14_300, .cdf))
        try await repo.offerDiagnostic(missionId: 73)
        let waiting = try await repo.providerRequest(missionId: 73).waitsForClient
        XCTAssertTrue(waiting)
        let twice = await refusal { try await repo.offerDiagnostic(missionId: 73) }
        XCTAssertEqual(twice, "diagnostic_already_offered")
        let still = await refusal { try await repo.sendQuote(missionId: 73, draft: self.draft()) }
        XCTAssertEqual(still, "diagnostic_required")
        let other = await refusal { try await repo.offerDiagnostic(missionId: 71) }
        XCTAssertEqual(other, "diagnostic_not_expected")
    }

    func testTheSettingRefusesAPriceTooLow() async throws {
        let repo = DemoRepository()
        let low = await refusal { try await repo.setDiagnosticChoice(.paid(Money(499, .usd))) }
        XCTAssertEqual(low, "diagnostic_fee_invalid")
        try await repo.setDiagnosticChoice(.offered)
        let choice = try await repo.diagnosticChoice()
        XCTAssertEqual(choice, .offered)
        let fee = try await repo.diagnosticFee(missionId: 73)
        XCTAssertNil(fee)
    }

    func testArrivalPaysTheDiagnosticThenTheQuoteCarriesTheFindings() async throws {
        let repo = DemoRepository()
        let secured = try await repo.providerHome().secured.minorUnits
        _ = try await repo.leaveForJob(missionId: 62)
        let signaled = try await repo.signalArrival(missionId: 62)
        XCTAssertEqual(signaled.diagnostic?.paidOut, false)
        let result = try await repo.enterPresenceCode(missionId: 62, code: DemoRepository.demoPresenceCode)
        XCTAssertEqual(result, .confirmed)
        let arrived = try await repo.providerJob(missionId: 62)
        XCTAssertEqual(arrived.diagnostic?.paidOut, true)
        let after = try await repo.providerHome().secured.minorUnits
        XCTAssertEqual(after, secured - 14_300)
        // Un diagnostic ne se termine pas comme un travail : il finit par un devis.
        let finish = await refusal { _ = try await repo.finishJob(missionId: 62) }
        XCTAssertEqual(finish, "diagnostic_not_a_job")
        let missing = await refusal { try await repo.sendQuote(missionId: 62, draft: self.draft()) }
        XCTAssertEqual(missing, "diagnostic_findings_invalid")
        let short = await refusal { _ = try await repo.previewQuote(missionId: 62, draft: self.draft("court")) }
        XCTAssertEqual(short, "diagnostic_findings_invalid")
        try await repo.sendQuote(missionId: 62, draft: draft("Le disjoncteur du salon est grillé."))
        let sent = try await repo.providerJob(missionId: 62)
        XCTAssertNotNil(sent.steps[.finished])
        // Une correction ne redonne pas le constat.
        let again = await refusal { try await repo.reviseQuote(missionId: 62, draft: self.draft("Un autre constat ici.")) }
        XCTAssertEqual(again, "diagnostic_findings_not_expected")
        try await repo.reviseQuote(missionId: 62, draft: draft())
        let version = try await repo.providerRequest(missionId: 62).sentQuote?.version
        XCTAssertEqual(version, 2)
        let extra = await refusal { _ = try await repo.previewQuote(missionId: 71, draft: self.draft("Un constat de trop ici.")) }
        XCTAssertEqual(extra, "diagnostic_findings_not_expected")
    }
}
