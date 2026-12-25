import Foundation

/// Demande commencée puis laissée en route (feuille baissée, retour à la
/// liste des services, demande annulée) : gardée sur ce téléphone pour la
/// reprendre là où elle s'était arrêtée. Le lieu exact n'est jamais gardé :
/// il se redemande au moment de reprendre.
struct KeptRequest: Codable, Equatable {
    /// Même clé de création que la demande laissée : un envoi repris ne
    /// crée jamais deux missions.
    let creationKey: String
    let serviceId: String
    let serviceKey: String?
    /// Nom du service dans chaque langue, pour l'accessoire « Reprendre ma
    /// demande de… » sans relire le catalogue.
    let serviceNames: [String: String]
    let specialty: String?
    let mode: String?
    let place: String?
    let commune: String
    let description: String

    init(_ draft: ServiceRequestDraft) {
        creationKey = draft.creationKey
        serviceId = draft.service.id
        serviceKey = draft.service.serverKey
        serviceNames = Dictionary(uniqueKeysWithValues: ["fr", "ln", "en"].map { ($0, draft.service.name($0)) })
        specialty = draft.specialty?.code
        mode = draft.mode?.rawValue
        place = draft.place?.rawValue
        commune = draft.commune
        description = draft.description
    }

    func serviceName(_ language: String) -> String {
        serviceNames[language] ?? serviceNames["fr"] ?? serviceId
    }

    /// La demande refaite sur le catalogue du jour : une spécialité retirée
    /// ou un mode qu'elle ne propose plus se choisissent de nouveau. `nil`
    /// quand le service n'est plus au catalogue.
    func draft(in catalog: [CatalogService]) -> ServiceRequestDraft? {
        guard let item = catalog.first(where: { $0.id == serviceId })
                ?? catalog.first(where: { serviceKey != nil && $0.serverKey == serviceKey }) else { return nil }
        var draft = ServiceRequestDraft(service: item, commune: commune, creationKey: creationKey)
        let chosen = specialty.flatMap { code in item.specialties.first { $0.code == code } }
        draft.specialty = chosen
        if let chosen, let mode = mode.flatMap(InterventionMode.init(rawValue:)), chosen.modes.contains(mode) {
            draft.mode = mode
        }
        if draft.effectiveMode == .onSite { draft.place = place.flatMap(PlaceKind.init(rawValue:)) }
        draft.description = description
        return draft
    }

    /// Une demande où rien n'a encore été choisi ni écrit ne se garde pas.
    static func worthKeeping(_ draft: ServiceRequestDraft) -> Bool {
        draft.specialty != nil || draft.mode != nil || draft.place != nil
            || !draft.description.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }
}

/// Où la demande gardée attend : les réglages de ce téléphone. Elle part
/// avec la session (déconnexion).
struct KeptRequestStore {
    let defaults: UserDefaults
    static let key = "nexis.demandeGardee"

    func load() -> KeptRequest? {
        defaults.data(forKey: Self.key).flatMap { try? JSONDecoder().decode(KeptRequest.self, from: $0) }
    }

    func save(_ request: KeptRequest?) {
        if let request, let data = try? JSONEncoder().encode(request) {
            defaults.set(data, forKey: Self.key)
        } else {
            defaults.removeObject(forKey: Self.key)
        }
    }
}

/// Demande envoyée depuis le récapitulatif : elle attend quelques secondes
/// sur le téléphone, le temps d'un « Annuler », puis part au serveur.
struct OutgoingRequest: Equatable {
    enum Stage: Equatable {
        /// « Annuler » reste possible jusqu'à `until`.
        case waiting(until: Date)
        case sending
        /// Refus du serveur (son code) ou `network` quand rien n'a répondu.
        case failed(String)
    }

    var draft: ServiceRequestDraft
    var stage: Stage
}

/// Ce que « Reprendre » rouvre dans la feuille des services.
enum RequestResumption: Equatable {
    /// La demande gardée sur ce téléphone.
    case kept(KeptRequest)
    /// La demande qui n'a pas pu partir, avec le refus à expliquer.
    case failed(ServiceRequestDraft, refusal: String)
    /// Un service touché dans l'éventail du bouton : sa demande s'ouvre directement.
    case service(String)
    /// « Décrire mon besoin », quand la recherche de l'éventail ne trouve rien.
    case describe
}
