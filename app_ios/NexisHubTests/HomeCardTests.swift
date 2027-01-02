import XCTest
@testable import NexisHub

final class HomeCardTests: XCTestCase {
    func testCardsOnlyPromiseWhatWorks() {
        let all: Set<AppFeature> = [.requests, .money, .provider, .bell]
        XCTAssertEqual(HomeCard.visible(features: all, canBecomeProvider: true), [.safePayment, .trade])
        // Déjà prestataire, ou demande envoyée : plus d'annonce « métier ».
        XCTAssertEqual(HomeCard.visible(features: all, canBecomeProvider: false), [.safePayment])
        // Argent pas encore branché : rien ne promet le paiement gardé.
        XCTAssertEqual(HomeCard.visible(features: all.subtracting([.money]), canBecomeProvider: true), [.trade])
        XCTAssertEqual(HomeCard.visible(features: [.bell], canBecomeProvider: true), [])
    }
}
