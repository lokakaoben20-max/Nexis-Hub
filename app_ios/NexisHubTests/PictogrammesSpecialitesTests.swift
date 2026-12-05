import UIKit
import XCTest
@testable import NexisHub

final class PictogrammesSpecialitesTests: XCTestCase {
    func testToutesLesRessourcesExistent() {
        XCTAssertEqual(PictogrammesSpecialites.ressources.count, 68)
        XCTAssertEqual(Set(PictogrammesSpecialites.ressources.values).count, 68)
        for nom in PictogrammesSpecialites.ressources.values {
            XCTAssertNotNil(UIImage(named: nom), nom)
        }
    }

    func testRechercheEtRepli() {
        XCTAssertEqual(PictogrammesSpecialites.ressource(service: "service_electricite", specialite: "luminaires"), "specialite_2d_electricite_luminaires")
        XCTAssertEqual(PictogrammesSpecialites.ressource(service: "plomberie", specialite: "luminaires"), "service_2d_plomberie_tuyau")
        XCTAssertEqual(PictogrammesSpecialites.ressource(service: "inconnu", specialite: nil), "service_2d_autre_grille")
    }

    func testChaqueSpecialiteASonPictogrammeDeFiche() {
        for (cle, nom) in PictogrammesSpecialites.ressources {
            let (service, specialite) = (String(cle.split(separator: "/")[0]), String(cle.split(separator: "/")[1]))
            let fiche = PictogrammesSpecialites.ressourceFiche(service: "service_" + service, specialite: specialite)
            XCTAssertEqual(fiche, "fiche_2d_" + nom.dropFirst("specialite_2d_".count), cle)
            XCTAssertNotNil(fiche.flatMap { UIImage(named: $0) }, cle)
        }
        XCTAssertNil(PictogrammesSpecialites.ressourceFiche(service: "plomberie", specialite: "luminaires"))
    }

    func testPictogrammeDeFicheAUneVersionSombre() {
        let nom = "fiche_2d_climatisation_entretien"
        let clair = UIImage(named: nom, in: nil, compatibleWith: UITraitCollection(userInterfaceStyle: .light))
        let sombre = UIImage(named: nom, in: nil, compatibleWith: UITraitCollection(userInterfaceStyle: .dark))
        XCTAssertNotNil(clair)
        XCTAssertNotNil(sombre)
        XCTAssertNotEqual(clair?.pngData(), sombre?.pngData())
    }

    func testIconesDuCatalogueOntUneVersionSombre() {
        for nom in ["specialite_2d_climatisation_entretien", "service_2d_plomberie_tuyau", "parcours_bureau"] {
            let clair = UIImage(named: nom, in: nil, compatibleWith: UITraitCollection(userInterfaceStyle: .light))
            let sombre = UIImage(named: nom, in: nil, compatibleWith: UITraitCollection(userInterfaceStyle: .dark))
            XCTAssertNotNil(sombre, nom)
            XCTAssertNotEqual(clair?.pngData(), sombre?.pngData(), nom)
        }
    }
}
