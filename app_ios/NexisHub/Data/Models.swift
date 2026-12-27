import Foundation

/// Les neuf services de Nexis (mêmes clés que le serveur et le bot).
enum Service: String, CaseIterable, Hashable {
    case plomberie, electricite, climatisation, informatique, graphisme
    case coiffure, nettoyage, jardinage, autre

    /// Noms des services : les mêmes que dans le bot (FR / LN / EN).
    func name(_ language: String) -> String {
        let names: [Service: (fr: String, ln: String, en: String)] = [
            .plomberie: ("Plomberie", "Plomberie", "Plumbing"),
            .electricite: ("Électricité", "Kokotisa mwinda", "Electrical"),
            .climatisation: ("Climatisation", "Climatisation", "Air conditioning"),
            .informatique: ("Informatique", "Informatique", "IT"),
            .graphisme: ("Graphisme", "Graphisme", "Graphic design"),
            .coiffure: ("Coiffure", "Kosala nsuki", "Hairdressing"),
            .nettoyage: ("Nettoyage", "Kopetola", "Cleaning"),
            .jardinage: ("Jardinage", "Jardin", "Gardening"),
            .autre: ("Autre service", "Mosala mosusu", "Other service"),
        ]
        let entry = names[self]!
        switch language {
        case "ln": return entry.ln
        case "en": return entry.en
        default: return entry.fr
        }
    }
}

/// États d'une mission vus par le client (mêmes valeurs que le serveur).
enum MissionStatus: Hashable {
    case pending, quoted, confirmed, inProgress, awaitingConfirmation
    case completed, cancelled, disputed
    /// Diagnostic choisi, pas encore fait.
    case diagnosticBooked
    /// Diagnostic commencé : constat et devis attendus.
    case diagnosing
}

/// Les six états de l'argent de la charte.
enum PaymentState: Hashable {
    case none, secured, released, refunded, blocked, available
}

struct Mission: Identifiable, Hashable {
    let id: Int
    let service: Service
    var catalogService: CatalogService? = nil
    let commune: String
    var status: MissionStatus
    var payment: PaymentState
    var amount: Money? = nil
    var providerName: String? = nil
    var quotesCount: Int = 0
    /// Propositions de diagnostic reçues ; `nil` si ce travail n'en demande pas.
    var diagnosticOffers: Int? = nil
    var when: Date? = nil
    var rated: Bool = false
    var detail: String? = nil
    /// Le moment souhaité par le client, tel qu'il l'a écrit (« Samedi matin »).
    var wanted: String? = nil
    /// Le devis choisi et payé (prestataire, prix, créneau).
    var chosen: Quote? = nil
    /// Distance du prestataire en route, seulement s'il partage sa position.
    var distanceKm: Double? = nil
    /// Heure de chaque étape franchie du suivi.
    var steps: [TrackStep: Date] = [:]
    /// Note et nombre d'avis du prestataire, tels que le serveur les donne.
    var providerRating: Double? = nil
    var providerReviews: Int? = nil

    var rating: Double? { chosen?.rating ?? providerRating }
    var reviews: Int? { chosen?.reviews ?? providerReviews }
    /// Prénom du prestataire, pour « Vous confirmez, Jean reçoit l'argent ».
    var providerFirstName: String {
        chosen?.firstName ?? providerName.map { String($0.split(separator: " ").first ?? "") } ?? ""
    }

    var isActive: Bool {
        switch status {
        case .pending, .quoted, .confirmed, .inProgress, .awaitingConfirmation, .disputed,
             .diagnosticBooked, .diagnosing:
            return true
        case .completed, .cancelled:
            return false
        }
    }

    var reference: String {
        let digits = String(id)
        return "NXH-" + String(repeating: "0", count: max(0, 4 - digits.count)) + digits
    }

    func serviceName(_ language: String) -> String {
        catalogService?.name(language) ?? service.name(language)
    }
}

struct Wallet: Hashable {
    /// Solde disponible, par devise.
    let available: [Currency: Money]
    /// Argent payé pour des missions en cours, protégé par Nexis.
    let secured: [Currency: Money]

    static let empty = Wallet(available: [:], secured: [:])
}

enum MovementKind: Hashable {
    case payment, refund, release, deposit, withdrawal
}

/// Une notification de la cloche : devis reçu, prestataire en route, argent
/// libéré… Titre et phrase courts, rédigés par le serveur dans la langue du
/// compte, sans montant ni numéro : l'écran de la mission relit l'état exact.
/// La démonstration n'en a aucune.
struct AppNotification: Identifiable, Hashable {
    let id: Int
    /// Type de texte du serveur (`quote_received`, `payment_released_client`…).
    let kind: String
    let title: String
    let message: String
    /// La mission dont elle parle, quand il y en a une.
    let missionId: Int?
    let when: Date
    let read: Bool
}

/// Une page de la cloche, les plus récentes d'abord.
struct NotificationPage: Hashable {
    let items: [AppNotification]
    /// Toutes les notifications non lues du compte, pas seulement celles de
    /// la page : c'est lui qui allume le point rouge.
    let unreadCount: Int
    /// À passer pour la page suivante ; nil quand il n'y a plus rien.
    let nextBefore: Int?

    static let empty = NotificationPage(items: [], unreadCount: 0, nextBefore: nil)

    /// La page suivante ajoutée à la suite (une ligne déjà là n'est pas
    /// répétée), avec le compte de non lues le plus récent.
    func appending(_ next: NotificationPage) -> NotificationPage {
        let known = Set(items.map(\.id))
        return NotificationPage(items: items + next.items.filter { !known.contains($0.id) },
                                unreadCount: next.unreadCount, nextBefore: next.nextBefore)
    }

    /// La même page, avec une notification devenue lue.
    func marking(_ updated: AppNotification) -> NotificationPage {
        guard let index = items.firstIndex(where: { $0.id == updated.id }) else { return self }
        var rows = items
        let wasUnread = !rows[index].read
        rows[index] = updated
        let unread = wasUnread && updated.read ? max(0, unreadCount - 1) : unreadCount
        return NotificationPage(items: rows, unreadCount: unread, nextBefore: nextBefore)
    }
}

struct Movement: Identifiable, Hashable {
    let id = UUID()
    let kind: MovementKind
    let label: String
    let amount: Money
    let when: Date
    let state: PaymentState
}

struct Profile: Hashable {
    let firstName: String
    let lastName: String
    let phone: String
    let commune: String
    /// Profil prestataire : `nil` pour un client seulement.
    var providerStatus: ProviderStatus? = nil
    let termsVersion: Date?
    /// Client dont l'identité (pièce et vidéo) a été vérifiée par l'équipe,
    /// sans être prestataire. Donnée du serveur.
    var identityVerified: Bool = false

    /// Prestataire vérifié : il ouvre l'espace prestataire.
    var isProvider: Bool { providerStatus == .verified }

    /// Identité déjà vérifiée (prestataire vérifié ou client vérifié) : elle
    /// n'est JAMAIS revérifiée, ni pour créer un espace entreprise ni pour
    /// rejoindre une équipe.
    var isIdentityVerified: Bool { providerStatus == .verified || identityVerified }

    var initials: String {
        (String(firstName.prefix(1)) + String(lastName.prefix(1))).uppercased()
    }
}

/// État de la photo de profil de la personne, donné par le serveur (le
/// fichier se lit à part). Celle d'un prestataire est comparée à sa pièce
/// d'identité par l'équipe avant d'être montrée à ses clients.
struct ProfilePhotoState: Hashable {
    enum Status: String {
        /// Photo d'une personne qui n'est pas prestataire : montrée tout de suite.
        case unchecked
        /// Photo de prestataire en attente de l'équipe.
        case pending
        /// Photo de prestataire acceptée par l'équipe.
        case approved
    }

    /// Raison d'un refus par l'équipe, telle que le serveur la nomme.
    enum Refusal: String {
        case faceMismatch = "face_mismatch"
        case notAFace = "not_a_face"
        case unclear
        case other
    }

    /// La photo que la personne voit d'elle-même (la plus récente) ; `nil`
    /// sans photo.
    var status: Status?
    /// Dernière photo refusée, si elle est plus récente que celle-ci.
    var refusal: Refusal?

    /// Un prestataire ne supprime pas sa photo : il la remplace (le serveur
    /// le refuse aussi). Seule une photo de prestataire passe par l'équipe.
    var canDelete: Bool { status == .unchecked }
}

/// Un service du catalogue tel que le serveur le publie. L'app ne décide
/// ni de la liste, ni de qui est « nouveau », ni de l'ordre.
struct CatalogService: Identifiable, Hashable {
    let id: String
    /// Nom d'origine du catalogue (français).
    let baseName: String
    /// Couleur du carré du service (série B), donnée par le serveur.
    let color: UInt32
    var translations: [String: String] = [:]
    /// Service connu de l'app (pictogramme de la police Nexis).
    var service: Service? = nil
    var isNew: Bool = false
    var lastRequested: Date? = nil
    var recommended: Bool = false
    /// Clé du service chez le serveur (`service_plomberie`) ; absente dans l'aperçu.
    var serverKey: String? = nil
    /// Spécialités publiées par le serveur, dans son ordre. Vide : le service
    /// se demande sans spécialité.
    var specialties: [CatalogSpecialty] = []
    /// Famille du service, telle que le serveur la publie (`Maison`,
    /// `Digital`, `Beauté`…) : la page « Tous les services » les range ainsi.
    var category: String? = nil

    func name(_ language: String) -> String {
        if let translated = translations[language],
           !translated.trimmingCharacters(in: .whitespaces).isEmpty {
            return translated
        }
        return service?.name(language) ?? baseName
    }
}

/// Façon d'intervenir, proposée par la spécialité (le serveur la vérifie).
enum InterventionMode: String, Hashable, CaseIterable {
    case onSite = "sur_place"
    case remote = "a_distance"
}

/// Type de lieu d'une intervention sur place.
enum PlaceKind: String, Hashable, CaseIterable {
    case house, apartment, office, shop
    case industrialSite = "industrial_site"
}

/// Spécialité d'un service, telle que le serveur la publie.
struct CatalogSpecialty: Identifiable, Hashable {
    let code: String
    let names: [String: String]
    let modes: [InterventionMode]
    /// Fiche « i » publiée par le serveur ; sa version part avec la demande.
    var sheet: SpecialtySheet? = nil
    var id: String { code }

    func name(_ language: String) -> String {
        if let name = names[language], !name.trimmingCharacters(in: .whitespaces).isEmpty { return name }
        return names["fr"] ?? code
    }
}

/// Ce que comprend une spécialité, dans une langue.
struct SheetText: Hashable {
    let description: String
    let included: [String]
    let excluded: [String]
}

/// Fiche d'une spécialité. Une version publiée ne change jamais : la
/// demande garde celle que le client a lue.
struct SpecialtySheet: Hashable {
    let version: String
    /// Toujours avec le français (le serveur l'exige).
    let texts: [String: SheetText]

    /// Le français sert quand la langue de la personne manque.
    func text(_ language: String) -> SheetText? { texts[language] ?? texts["fr"] }
}

/// Lieu exact d'une intervention sur place : position du téléphone et repère écrit.
struct RequestLocation: Hashable {
    let latitude: Double
    let longitude: Double
    let landmark: String
}

/// Demande prête à partir. `creationKey` est tirée une fois par demande :
/// un nouvel essai après une coupure rend la même mission, jamais deux.
struct ServiceRequestDraft: Hashable {
    let creationKey: String
    /// Relu quand le catalogue a changé entre la lecture et l'envoi.
    var service: CatalogService
    var specialty: CatalogSpecialty?
    var mode: InterventionMode?
    var place: PlaceKind?
    var commune: String
    var location: RequestLocation?
    var description: String

    init(service: CatalogService, commune: String, creationKey: String = UUID().uuidString.lowercased()) {
        self.creationKey = creationKey
        self.service = service
        self.commune = commune
        description = ""
    }

    /// Sans spécialité (service qui n'en a pas), l'intervention est sur place.
    var effectiveMode: InterventionMode { mode ?? .onSite }

    /// Les mêmes règles que le serveur (crud.add_mission) : l'app n'envoie
    /// pas une demande qu'il refuserait.
    var isComplete: Bool {
        if service.specialties.isEmpty {
            guard specialty == nil, mode == nil else { return false }
        } else {
            guard let specialty, let mode, specialty.modes.contains(mode) else { return false }
        }
        switch effectiveMode {
        case .remote: return place == nil && location == nil
        case .onSite: return place != nil && location != nil
        }
    }
}

/// Canal par lequel le serveur envoie le code de vérification.
enum CodeChannel: String, CaseIterable, Hashable {
    case whatsapp, telegram, sms
}
