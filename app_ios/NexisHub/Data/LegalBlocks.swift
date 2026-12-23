import Foundation

/// Un morceau d'un texte juridique (CGU, conditions des prestataires), pour
/// l'afficher lisiblement dans l'app. Le texte publié reste du texte brut,
/// le même pour tous les canaux (Telegram, WhatsApp, Mini App) : l'app ne
/// fait que reconnaître sa forme, sans rien y changer.
///
/// - le premier paragraphe écrit tout en majuscules est le titre du document ;
/// - « TITRE I. … » ouvre une partie ;
/// - une ligne seule, courte et sans ponctuation finale (« Article 1. Objet »,
///   « Préambule ») est un intitulé ;
/// - une ligne qui commence par « - » est un élément de liste ;
/// - le reste est du texte courant, en paragraphes séparés par une ligne vide.
enum LegalBlock: Hashable {
    case title(String)
    case part(String)
    case heading(String)
    case paragraph(String)
    case item(String)

    var text: String {
        switch self {
        case let .title(text), let .part(text), let .heading(text), let .paragraph(text), let .item(text): return text
        }
    }

    private static let headingMax = 80
    private static let finalPunctuation: Set<Character> = [".", ";", ":", ",", "!", "?", "»", ")"]

    static func parse(_ text: String) -> [LegalBlock] {
        var blocks: [LegalBlock] = []
        let normalized = text.replacingOccurrences(of: "\r\n", with: "\n")
        let chunks = normalized.split(separator: "\n", omittingEmptySubsequences: false)
            .reduce(into: [[String]]([[]])) { chunks, line in
                let trimmed = line.trimmingCharacters(in: .whitespaces)
                if trimmed.isEmpty {
                    if chunks.last?.isEmpty == false { chunks.append([]) }
                } else {
                    chunks[chunks.count - 1].append(trimmed)
                }
            }
        for lines in chunks where !lines.isEmpty {
            if lines.count == 1, let line = lines.first {
                if blocks.isEmpty, line.contains(where: \.isLetter), line == line.uppercased() {
                    blocks.append(.title(line)); continue
                }
                if isPart(line) { blocks.append(.part(line)); continue }
                if !line.hasPrefix("- "), line.count <= headingMax, let last = line.last, !finalPunctuation.contains(last) {
                    blocks.append(.heading(line)); continue
                }
            }
            // Texte courant et listes, ligne par ligne : les lignes qui se
            // suivent sans « - » forment un seul paragraphe.
            var paragraph: [String] = []
            for line in lines {
                if line.hasPrefix("- ") {
                    if !paragraph.isEmpty { blocks.append(.paragraph(paragraph.joined(separator: " "))); paragraph = [] }
                    blocks.append(.item(String(line.dropFirst(2)).trimmingCharacters(in: .whitespaces)))
                } else {
                    paragraph.append(line)
                }
            }
            if !paragraph.isEmpty { blocks.append(.paragraph(paragraph.joined(separator: " "))) }
        }
        return blocks
    }

    /// « TITRE » suivi d'un numéro en chiffres romains.
    private static func isPart(_ line: String) -> Bool {
        let words = line.split(separator: " ", maxSplits: 2)
        guard words.count >= 2, words[0] == "TITRE" else { return false }
        let number = words[1].trimmingCharacters(in: CharacterSet(charactersIn: "."))
        return !number.isEmpty && number.allSatisfy { "IVXLC".contains($0) }
    }
}
