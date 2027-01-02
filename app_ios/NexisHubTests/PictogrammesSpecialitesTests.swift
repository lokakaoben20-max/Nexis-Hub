import UIKit
import XCTest
@testable import NexisHub

final class PictogrammesSpecialitesTests: XCTestCase {
    func testToutesLesRessourcesExistent() {
        XCTAssertEqual(PictogrammesSpecialites.ressources.count, 118)
        XCTAssertEqual(Set(PictogrammesSpecialites.ressources.values).count, 118)
        for nom in PictogrammesSpecialites.ressources.values {
            XCTAssertNotNil(UIImage(named: nom), nom)
        }
    }

    func testRechercheEtRepli() {
        XCTAssertEqual(PictogrammesSpecialites.ressource(service: "service_electricite", specialite: "luminaires"), "specialite_3d_electricite_luminaires")
        XCTAssertEqual(PictogrammesSpecialites.ressource(service: "plomberie", specialite: "luminaires"), "service_3d_plomberie")
        XCTAssertEqual(PictogrammesSpecialites.ressource(service: "inconnu", specialite: nil), "service_3d_autre")
    }
}
