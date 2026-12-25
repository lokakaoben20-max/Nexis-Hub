import Foundation

// Espace équipe (admins NexisHub) : la console d'équipe s'ouvre sur un
// ordinateur, et chaque décision d'argent qu'elle prépare se confirme sur ce
// téléphone (backend/app/console.py). Le téléphone ne prend jamais seul une
// décision : il confirme celle que l'admin voit sur l'ordinateur.

/// Le code scanné sur l'écran de connexion de la console.
struct ConsoleCode: Hashable {
    let loginId: String
    let code: String

    private static let prefix = "nexishub://console?"

    /// Rien d'autre qu'un code de la console NexisHub n'est accepté.
    static func parse(_ text: String?) -> ConsoleCode? {
        guard let value = text?.trimmingCharacters(in: .whitespacesAndNewlines), value.hasPrefix(prefix) else { return nil }
        var params: [String: String] = [:]
        for part in value.dropFirst(prefix.count).split(separator: "&") {
            guard let index = part.firstIndex(of: "="), index != part.startIndex else { continue }
            params[String(part[..<index])] = String(part[part.index(after: index)...])
        }
        guard let id = params["l"], let code = params["c"],
              valid(id, min: 8, max: 64), valid(code, min: 4, max: 32) else { return nil }
        return ConsoleCode(loginId: id, code: code)
    }

    private static func valid(_ text: String, min: Int, max: Int) -> Bool {
        (min...max).contains(text.count) && text.unicodeScalars.allSatisfy {
            CharacterSet.alphanumerics.contains($0) && $0.isASCII || $0 == "-" || $0 == "_"
        }
    }
}

/// L'ordinateur qui demande à ouvrir la console.
struct ConsoleLoginRequest: Hashable {
    let code: ConsoleCode
    let browser: String
    let sessionHours: Int
}

/// Un ordinateur où la console est ouverte.
struct ConsoleComputer: Identifiable, Hashable {
    let id: Int
    let browser: String
    let since: Date
    let closesAt: Date
    /// Ses décisions se confirment sur ce téléphone-ci.
    let confirmsHere: Bool
}

/// Interrupteur rouvert depuis la console (backend/app/interrupteurs.py).
enum SwitchName: String, Hashable {
    case collections, payouts
    /// Mode maintenance : rouvrir remet NexisHub en service.
    case service
}

/// Ce que l'admin confirme, lu au serveur au moment de confirmer.
enum TeamDecision: Hashable {
    case payout(approve: Bool, name: String, net: Money?, mobile: String, phone: String, reason: String?)
    case dispute(missionId: Int, decision: String, client: String, provider: String,
                 paid: Money?, providerShare: Money?, percentage: Int?)
    case mismatch(toWallet: Bool, client: String, missionId: Int?, asked: Money?, received: Money?, from: String)
    case switchOpen(SwitchName, reason: String)
    /// Taux du dollar en francs, pour les diagnostics payants.
    case rate(new: DollarRate, current: DollarRate?, reason: String)
    /// Diagnostic payé, arrêté par « Ce n'est pas lui » : rembourser le client
    /// ou payer le prestataire.
    case heldDiagnostic(refund: Bool, missionId: Int, client: String, provider: String, amount: Money)
    /// L'élément a changé depuis l'ordinateur : seul le refus reste.
    case unavailable
}

struct TeamConfirmation: Identifiable, Hashable {
    let id: String
    let decision: TeamDecision
    /// Trois nombres : l'admin choisit celui que montre l'ordinateur.
    let choices: [Int]
    let browser: String?
    let expiresAt: Date
}

/// Fin d'une confirmation. `failed` : la règle métier a refusé (code du serveur).
enum TeamOutcome: Hashable {
    case done
    case failed(String)
}

/// Taux « 1 $ = 2 850,50 FC », fixé par le serveur (backend/app/taux.py).
/// Gardé en centièmes de franc : l'app l'affiche, elle ne calcule rien avec.
struct DollarRate: Hashable {
    let hundredths: Int

    /// « 2850.00 » du serveur ; nil si ce n'est pas un taux lisible.
    init?(server text: String?) {
        guard let text, let value = Decimal(string: text, locale: Locale(identifier: "en_US_POSIX")),
              value > 0, value < 10_000_000 else { return nil }
        var scaled = value * 100
        var rounded = Decimal()
        NSDecimalRound(&rounded, &scaled, 0, .plain)
        guard rounded == scaled else { return nil }
        hundredths = NSDecimalNumber(decimal: rounded).intValue
    }

    func formatted(_ language: String) -> String {
        let francs = Money(hundredths / 100, .cdf).formatted(language)
        let cents = hundredths % 100
        guard cents > 0 else { return "1 $ = \(francs)" }
        let digits = francs.replacingOccurrences(of: " FC", with: "")
        return "1 $ = \(digits)\(language == "en" ? "." : ",")\(cents < 10 ? "0" : "")\(cents) FC"
    }
}

/// Montant écrit par le serveur (« 44100.00 ») dans l'unité de l'app.
func serverMoney(_ amount: String?, _ currency: String?) -> Money? {
    guard let amount, let value = Decimal(string: amount, locale: Locale(identifier: "en_US_POSIX")),
          let unit = Currency(rawValue: currency?.lowercased() ?? "") else { return nil }
    var minor = unit == .usd ? value * 100 : value
    var rounded = Decimal()
    NSDecimalRound(&rounded, &minor, 0, .plain)
    guard rounded == minor else { return nil }
    return Money(NSDecimalNumber(decimal: rounded).intValue, unit)
}
