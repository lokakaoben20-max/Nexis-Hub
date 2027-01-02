import Foundation

/// Nom d'utilisateur proposé à partir du prénom (choix de Ben du 2026-12-29,
/// maquette « NexisHub, parcours d'entrée ») : minuscules, sans accents,
/// lettres, chiffres, point et tiret bas, 20 au plus. Mêmes idées que l'app
/// Android (Username.kt) et que la maquette.
enum Username {
    static let max = 20

    private static func plain(_ text: String) -> String {
        text.lowercased().folding(options: .diacriticInsensitive, locale: Locale(identifier: "en_US_POSIX"))
    }

    private static func keep(_ text: String, _ allowed: String) -> String {
        String(text.unicodeScalars.filter { allowed.unicodeScalars.contains($0) }.map(Character.init))
    }

    private static let letters = "abcdefghijklmnopqrstuvwxyz0123456789"

    /// Ce que la personne écrit elle-même, nettoyé.
    static func clean(_ text: String) -> String {
        String(keep(plain(text), letters + "._").prefix(max))
    }

    /// Les idées, dans l'ordre : la première est proposée d'office, la flèche
    /// ronde passe à la suivante. Vide tant que le prénom est vide.
    static func ideas(firstName: String, lastName: String) -> [String] {
        let a = String(keep(plain(firstName), letters).prefix(14))
        let b = String(keep(plain(lastName), letters).prefix(14))
        guard !a.isEmpty else { return [] }
        var h = 0
        for ch in (a + b).unicodeScalars { h = (h * 31 + Int(ch.value)) % 997 }
        let d = String(10 + h % 90)
        let list: [String]
        if let b0 = b.first {
            list = ["\(a).\(b)", "\(a)\(b)", "\(a)_\(b)", "\(a).\(b0)\(d)", "\(a)\(b0)", "\(b).\(a)"]
        } else {
            list = [a, "\(a)\(d)", "\(a).\(d)", "\(a)_kin"]
        }
        var seen = Set<String>()
        return list.map { String($0.prefix(max)) }.filter { seen.insert($0).inserted }
    }
}
