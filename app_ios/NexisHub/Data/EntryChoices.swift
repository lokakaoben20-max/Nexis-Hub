import Foundation
import Observation
import UIKit

/// Ce que la personne a dit d'elle à l'inscription et que le serveur ne garde
/// pas encore : son pseudo et les services dont elle a souvent besoin. Gardés
/// sur ce téléphone jusqu'à ce que le serveur les prenne (parcours d'entrée,
/// choix de Ben du 2026-12-28). Mêmes clés que l'app Android.
enum EntryChoices {
    private static let pseudoKey = "pseudo"
    private static let servicesKey = "servicesChoisis"

    static var pseudo: String? {
        let value = UserDefaults.standard.string(forKey: pseudoKey)?.trimmingCharacters(in: .whitespaces)
        return value?.isEmpty == false ? value : nil
    }

    /// Les services choisis, dans l'ordre où ils ont été touchés.
    static var services: [String] {
        (UserDefaults.standard.string(forKey: servicesKey) ?? "").split(separator: ",").map(String.init)
    }

    static func save(pseudo: String, services: [String]) {
        let name = pseudo.trimmingCharacters(in: .whitespaces)
        if name.isEmpty { UserDefaults.standard.removeObject(forKey: pseudoKey) } else { UserDefaults.standard.set(name, forKey: pseudoKey) }
        if services.isEmpty { UserDefaults.standard.removeObject(forKey: servicesKey) } else { UserDefaults.standard.set(services.joined(separator: ","), forKey: servicesKey) }
    }
}

/// Ce que la personne remplit pendant les trois pages de l'inscription.
@Observable
final class SignupDraft {
    var firstName = ""
    var lastName = ""
    /// Le nom d'utilisateur (le mot « pseudo » reste dans le code).
    var pseudo = ""
    /// La personne a écrit son nom d'utilisateur elle-même : on ne le propose plus.
    var usernameMine = false
    /// Quelle idée de nom est montrée (la flèche ronde passe à la suivante).
    var usernameIdea = 0
    var commune: String?
    var services: [String] = []
    var accepted = false
    /// La photo choisie (JPEG carré) : elle part au serveur une fois le compte créé.
    var photo: Data?
    var photoImage: UIImage?
}
