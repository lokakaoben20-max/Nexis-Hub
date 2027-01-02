import XCTest
@testable import NexisHub

final class UsernameTests: XCTestCase {
    func testIdeasFollowFirstAndLastName() {
        XCTAssertEqual(
            Username.ideas(firstName: "Bénédicte", lastName: "Lokakao"),
            ["benedicte.lokakao", "benedictelokakao", "benedicte_lokakao", "benedicte.l40", "benedictel", "lokakao.benedicte"]
        )
        XCTAssertEqual(Username.ideas(firstName: "Grâce", lastName: ""), ["grace", "grace67", "grace.67", "grace_kin"])
        XCTAssertEqual(Username.ideas(firstName: "  ", lastName: "Mbuyi"), [])
        XCTAssertEqual(Username.ideas(firstName: "Jean-Pierre", lastName: "N'Sele Mbuyi").first, "jeanpierre.nselembuy")
    }

    func testOwnTextIsCleaned() {
        XCTAssertEqual(Username.clean("Mon Nom!É"), "monnome")
        XCTAssertEqual(Username.clean("A.B_C"), "a.b_c")
        XCTAssertEqual(Username.clean(String(repeating: "x", count: 30)).count, 20)
    }
}
