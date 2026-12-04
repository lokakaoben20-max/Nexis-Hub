import XCTest

final class SpecialtyFlowTests: XCTestCase {
    private func catalog(_ service: String, dark: Bool = false) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = ["-capture", "services", "-language", "fr",
                               "-AppleInterfaceStyle", dark ? "Dark" : "Light"]
        app.launch()
        let button = app.buttons.containing(NSPredicate(format: "label CONTAINS %@", service)).firstMatch
        XCTAssertTrue(button.waitForExistence(timeout: 10))
        button.tap()
        return app
    }

    private func capture(_ app: XCUIApplication, _ name: String) {
        let image = XCTAttachment(screenshot: app.screenshot())
        image.name = name
        image.lifetime = .keepAlways
        add(image)
    }

    func testClimateInfoDismissAndChoose() {
        let app = catalog("Climatisation")
        let info = app.buttons["Voir ce qui est inclus dans Entretien et nettoyage"]
        XCTAssertTrue(info.waitForExistence(timeout: 5))
        let infos = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "Voir ce qui est inclus dans "))
        XCTAssertEqual(infos.count, 4)
        info.tap()
        let choose = app.buttons["Choisir cette prestation"]
        XCTAssertTrue(choose.waitForExistence(timeout: 5))
        capture(app, "Climatisation-entretien")
        app.buttons["specialty-sheet-close"].tap()
        XCTAssertTrue(info.waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["Entretien et nettoyage"].isSelected)
        info.tap()
        choose.tap()
        XCTAssertTrue(app.staticTexts["Quel type de bâtiment ?"].waitForExistence(timeout: 5))
        capture(app, "Climatisation-batiment")
    }

    func testClimateSheetDark() {
        let app = catalog("Climatisation", dark: true)
        let info = app.buttons["Voir ce qui est inclus dans Entretien et nettoyage"]
        XCTAssertTrue(info.waitForExistence(timeout: 5))
        info.tap()
        XCTAssertTrue(app.buttons["Choisir cette prestation"].waitForExistence(timeout: 5))
        capture(app, "Climatisation-entretien-sombre")
    }

    func testLeaksDarkAndHybridMode() {
        let plumbing = catalog("Plomberie", dark: true)
        plumbing.buttons["Voir ce qui est inclus dans Recherche et réparation de fuites"].tap()
        XCTAssertTrue(plumbing.buttons["Choisir cette prestation"].waitForExistence(timeout: 5))
        capture(plumbing, "Fuites-sombre")
        plumbing.terminate()
        let computing = catalog("Informatique")
        computing.buttons["Dépannage logiciel d’ordinateurs"].tap()
        XCTAssertTrue(computing.staticTexts["Où se fait la prestation ?"].waitForExistence(timeout: 5))
    }
}
