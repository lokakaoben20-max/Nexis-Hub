import XCTest
@testable import NexisHub

final class LegalBlocksTests: XCTestCase {
    func testRecognisesTitlePartsArticlesParagraphsAndLists() {
        let text = """
        CONDITIONS GÉNÉRALES

        Préambule

        NexisHub met en relation
        des clients et des prestataires.

        TITRE I. DISPOSITIONS GÉNÉRALES

        Article 1. Objet

        Il est notamment interdit de
        - mentir ;
        - tricher.
        """
        XCTAssertEqual(LegalBlock.parse(text), [
            .title("CONDITIONS GÉNÉRALES"),
            .heading("Préambule"),
            .paragraph("NexisHub met en relation des clients et des prestataires."),
            .part("TITRE I. DISPOSITIONS GÉNÉRALES"),
            .heading("Article 1. Objet"),
            .paragraph("Il est notamment interdit de"),
            .item("mentir ;"),
            .item("tricher."),
        ])
    }

    func testAShortSentenceStaysAParagraphAndNothingIsLost() {
        XCTAssertEqual(LegalBlock.parse("Texte.\r\n\r\nUne phrase courte.\n\n\n- seul"),
                       [.paragraph("Texte."), .paragraph("Une phrase courte."), .item("seul")])
        XCTAssertEqual(LegalBlock.parse("  \n\n "), [])
    }

    /// Les projets joints au paquet de l'app (docs/juridique) : CGU,
    /// conditions des prestataires et politique de confidentialité.
    func testTheDraftTextsAreInTheAppBundleWithTheirArticlesInOrder() throws {
        let drafts = DemoRepository.bundledLegalDrafts(Bundle(for: NexisHub.AppModel.self))
        for key in [LegalDocumentKey.cgu, .providerTerms, .privacy] {
            let text = try XCTUnwrap(drafts[key], key.rawValue)
            let blocks = LegalBlock.parse(text)
            guard case .title = blocks.first else { return XCTFail("titre attendu pour \(key.rawValue)") }
            let articles = blocks.compactMap { block -> String? in
                if case let .heading(text) = block, text.hasPrefix("Article ") { return text }
                return nil
            }
            XCTAssertGreaterThanOrEqual(articles.count, 10, key.rawValue)
            XCTAssertEqual(articles.map { String($0.prefix { $0 != "." }) }, (1...articles.count).map { "Article \($0)" },
                           key.rawValue)
            XCTAssertFalse(text.contains("—"), key.rawValue)
        }
    }

    @MainActor
    func testDemoShowsTheDraftOnlyWhenOneIsJoined() async throws {
        let empty = DemoRepository(legalDrafts: [:])
        let none = try await empty.legalText(.cgu).text
        XCTAssertNil(none)
        let demo = DemoRepository(legalDrafts: [.cgu: "Projet"])
        let cgu = try await demo.legalText(.cgu).text
        let provider = try await demo.legalText(.providerTerms).text
        XCTAssertEqual(cgu, "Projet")
        XCTAssertNil(provider)
    }
}
