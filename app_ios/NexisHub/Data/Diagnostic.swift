import Foundation

// Diagnostic offert ou payant (backend/app/diagnostic.py). Le serveur fixe
// tout : la règle du travail, le prix en francs, qui peut annuler, et où va
// l'argent. L'app montre et demande, elle ne calcule jamais un prix.

/// Ce que le travail demandé impose avant un devis.
enum DiagnosticPolicy: Hashable {
    /// Devis direct.
    case none
    /// Le prestataire choisit : diagnostic ou devis direct.
    case optional
    /// Pas de devis sans diagnostic.
    case required
}

/// Le réglage du prestataire, pour tous ses diagnostics.
enum DiagnosticChoice: Hashable {
    case offered
    /// Prix en dollars ; le serveur donne l'équivalent en francs.
    case paid(Money)
}

/// Les limites du diagnostic, les mêmes que le serveur (qui les revérifie).
enum DiagnosticRules {
    static let minFee = Money(500, .usd)
    static let maxFee = Money(1_000_000, .usd)
    static let findingsLength = 10...2_000

    /// Le constat tel que le serveur le compte : espaces réduits.
    static func findings(_ text: String) -> String? {
        let clean = text.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        return findingsLength.contains(clean.count) ? clean : nil
    }

    /// Le prix d'un diagnostic payant est-il dans les limites ?
    static func allows(_ fee: Money) -> Bool {
        fee.currency == .usd && (minFee.minorUnits...maxFee.minorUnits).contains(fee.minorUnits)
    }
}

/// La proposition d'un prestataire : offert, ou un prix figé par le serveur.
struct DiagnosticOffer: Identifiable, Hashable {
    let id: Int
    let providerName: String
    let initials: String
    let avatarColor: UInt32
    let rating: Double
    let reviews: Int
    /// `nil` : offert.
    let fee: Money?
    let validUntil: Date

    var firstName: String { String(providerName.split(separator: " ").first ?? "") }
}

/// Où est l'argent d'un diagnostic payant.
enum DiagnosticMoney: Hashable {
    case heldUntilDone, paidOut
}

/// Le diagnostic choisi par le client.
struct DiagnosticBooking: Hashable {
    let offer: DiagnosticOffer
    let chosenAt: Date
    /// Arrivée confirmée : le diagnostic a commencé.
    var doneAt: Date? = nil
    /// Envoyé avec le premier devis.
    var findings: String? = nil
    var reportedAt: Date? = nil
    /// `nil` pour un diagnostic offert.
    var money: DiagnosticMoney? = nil

    /// Ce que le client peut encore faire, d'après l'état du serveur.
    var possibleEnd: DiagnosticEnd { doneAt == nil ? .cancel : .stop }
}

/// Annuler avant le diagnostic (remboursé), ou ne pas poursuivre après (le
/// prix reste au prestataire). Le serveur refuse si l'état a changé
/// (`diagnostic_state_changed`) : jamais l'un à la place de l'autre.
enum DiagnosticEnd: String, Hashable {
    case cancel, stop
}

/// Le diagnostic d'une demande, vu par le prestataire.
struct RequestDiagnostic: Hashable {
    let policy: DiagnosticPolicy
    /// Le client compare déjà sa proposition.
    var proposed = false
    /// Diagnostic fait : le premier devis porte le constat.
    var needsFindings = false
}

/// Une mission qui est un diagnostic à faire, vue par le prestataire.
struct JobDiagnostic: Hashable {
    /// `nil` : offert.
    let fee: Money?
    var paidOut = false
}

/// Tout ce qui touche au diagnostic. Refusé tant que ces écrans ne sont pas
/// branchés au serveur (ils y sont masqués avec les missions).
@MainActor
protocol DiagnosticRepository: AnyObject {
    /// `nil` : le prestataire n'a pas encore choisi.
    func diagnosticChoice() async throws -> DiagnosticChoice?
    func setDiagnosticChoice(_ choice: DiagnosticChoice) async throws
    /// Propose son diagnostic pour une demande, au prix de son réglage.
    func offerDiagnostic(missionId: Int) async throws
    /// Ce que le client paierait pour cette demande (`nil` : offert).
    func diagnosticFee(missionId: Int) async throws -> Money?
    func diagnosticOffers(missionId: Int) async throws -> [DiagnosticOffer]
    func diagnosticBooking(missionId: Int) async throws -> DiagnosticBooking?
    /// Choisit une proposition. `mobileOperator` : seulement si elle est
    /// payante ; le montant est celui du serveur.
    func chooseDiagnostic(missionId: Int, offerId: Int, mobileOperator: MobileOperator?) async throws -> Mission
    func endDiagnostic(missionId: Int, end: DiagnosticEnd) async throws -> Mission
}

extension DiagnosticRepository {
    func diagnosticChoice() async throws -> DiagnosticChoice? { throw NexisRefusal(code: "not_available") }
    func setDiagnosticChoice(_ choice: DiagnosticChoice) async throws { throw NexisRefusal(code: "not_available") }
    func offerDiagnostic(missionId: Int) async throws { throw NexisRefusal(code: "not_available") }
    func diagnosticFee(missionId: Int) async throws -> Money? { throw NexisRefusal(code: "not_available") }
    func diagnosticOffers(missionId: Int) async throws -> [DiagnosticOffer] { throw NexisRefusal(code: "not_available") }
    func diagnosticBooking(missionId: Int) async throws -> DiagnosticBooking? { throw NexisRefusal(code: "not_available") }
    func chooseDiagnostic(missionId: Int, offerId: Int, mobileOperator: MobileOperator?) async throws -> Mission {
        throw NexisRefusal(code: "not_available")
    }
    func endDiagnostic(missionId: Int, end: DiagnosticEnd) async throws -> Mission { throw NexisRefusal(code: "not_available") }
}

/// Taux de l'aperçu (fictif). Sur le vrai serveur : backend/app/taux.py.
enum DemoDiagnosticMath {
    private static let francsPerDollar = 2_850

    /// Dollars × taux, arrondi à la centaine de francs au-dessus.
    static func inFrancs(_ fee: Money) -> Money {
        Money((fee.minorUnits * francsPerDollar + 9_999) / 10_000 * 100, .cdf)
    }
}

/// Le rythme d'un diagnostic de démonstration.
enum DiagnosticStory {
    /// Arrivée confirmée, puis constat et devis, après le choix du client.
    static let doneAfter: TimeInterval = 20
    static let quoteAfter: TimeInterval = 40
}
