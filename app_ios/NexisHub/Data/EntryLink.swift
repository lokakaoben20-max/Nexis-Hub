import Foundation

/// Le lien reçu du bot, touché dans WhatsApp ou Telegram.
///
/// Deux formes, le même jeton : `https://…/entrer?l=fr#JETON` quand l'iPhone
/// ouvre l'app directement, `nexishub://entrer?t=JETON` depuis le bouton de la
/// page. Le jeton seul n'ouvre rien : le serveur demande aussi la signature
/// de l'iPhone qui a fait la demande. Mêmes règles que l'app Android.
enum EntryLink {
    static func token(_ url: URL) -> String? {
        guard let parts = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return nil }
        let raw: String?
        switch parts.scheme?.lowercased() {
        case "nexishub":
            raw = parts.host == "entrer" ? parts.queryItems?.first { $0.name == "t" }?.value : nil
        case "https":
            raw = ["/entrer", "/entrer/"].contains(parts.path) ? parts.fragment : nil
        default:
            raw = nil
        }
        guard let raw, (20...64).contains(raw.count),
              raw.unicodeScalars.allSatisfy({ allowed.contains($0) }) else { return nil }
        return raw
    }

    private static let allowed = CharacterSet(
        charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
}

/// La demande de lien en cours : ce qu'il faut pour finir l'entrée quand la
/// personne revient de sa messagerie. Rien de secret : sans le lien du bot ni
/// la clé de cet iPhone, elle n'ouvre rien.
struct PendingLink: Equatable {
    let challengeId: String
    let channel: CodeChannel
    let login: Bool
}

/// Où la demande attend : iOS peut fermer l'app pendant que la personne est
/// dans WhatsApp ou Telegram.
@MainActor
struct PendingLinkStore {
    var defaults: UserDefaults = .standard
    private static let key = "lienEnCours"

    func load() -> PendingLink? {
        guard let parts = defaults.stringArray(forKey: Self.key), parts.count == 3,
              let channel = CodeChannel(rawValue: parts[1]) else { return nil }
        return PendingLink(challengeId: parts[0], channel: channel, login: parts[2] == "login")
    }

    func save(_ pending: PendingLink?) {
        guard let pending else { return defaults.removeObject(forKey: Self.key) }
        defaults.set([pending.challengeId, pending.channel.rawValue, pending.login ? "login" : "start"], forKey: Self.key)
    }
}

/// Ce que rend la demande de lien : l'adresse qui ouvre la messagerie. En
/// démonstration, rien à ouvrir : le jeton revient tout de suite.
struct LinkRequest: Equatable {
    var url: URL?
    var demoToken: String?
}

/// L'entrée par lien : le numéro que la messagerie a prouvé, et si le compte
/// a déjà son profil.
struct LinkEntry: Equatable {
    let phone: String
    let hasProfile: Bool
}

/// Pseudo et besoins gardés par le serveur, dans l'ordre choisi.
struct SavedChoices: Equatable {
    let pseudo: String?
    let services: [String]
}
