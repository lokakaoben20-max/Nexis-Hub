import Foundation
import UIKit

/// Le dépôt branché au vrai serveur (`/api/app/v1`).
///
/// Lot 1 : connexion par code (Telegram ou WhatsApp), inscription avec la
/// case des CGU, profil, catalogue, téléphones et textes juridiques. Tout le
/// reste refuse avec `not_available` et son écran est masqué
/// (`features`) : jamais une donnée fictive à côté d'une vraie.
@MainActor
final class ServerRepository: NexisRepository {
    private let api: ApiClient

    private(set) var codeChannels: [CodeChannel] = []
    private(set) var communes: [String] = []
    private var catalog: [CatalogService] = []
    /// Les CGU en vigueur : leur date pour l'écran, leur nom de version pour
    /// la case cochée envoyée au serveur.
    private var cgu: (version: String, effectiveAt: Date)?
    /// Demande de code en cours (une seule à la fois).
    private var challengeId: String?

    init(api: ApiClient) {
        self.api = api
    }

    let features: Set<AppFeature> = []

    var signupTermsVersion: Date { cgu?.effectiveAt ?? .distantPast }
    /// Pas encore branché : l'écran « Devenir prestataire » est masqué.
    var providerTermsVersion: Date { .distantPast }
    var orgTermsVersion: Date { .distantPast }

    var hasStoredSession: Bool { api.session != nil }
    let codeComesFromChannelLink = true

    // MARK: Avant la connexion

    func prepare() async throws {
        let config: ConfigBody = try await api.get("/config")
        codeChannels = config.channels.compactMap(CodeChannel.init(rawValue:))
        let body: CatalogBody = try await api.get("/catalog")
        communes = body.communes
        catalog = body.services
            .filter { !body.clientExcludedServices.contains($0.key) }
            .map(Self.catalogService)
        let terms: LegalBody = try await api.get("/legal/documents/cgu")
        cgu = (terms.version, terms.effectiveAt)
    }

    func restoreSession() async -> Bool {
        guard api.session != nil else { return false }
        do {
            let me: MeBody = try await api.get("/me", authorized: true)
            if me.profile == nil {
                // Inscription laissée en route : on repart de l'accueil, par code.
                await api.signOut()
                return false
            }
            return true
        } catch let refusal as NexisRefusal where refusal.code == "offline" {
            // Pas de réseau : la session reste ; les écrans réessaieront.
            return true
        } catch {
            return api.session != nil
        }
    }

    func sendCode(phone: String, channel: CodeChannel) async throws -> URL? {
        guard DrcPhone.parse(phone).isValid, codeChannels.contains(channel) else { throw InvalidRequest() }
        let key = try DeviceKey.loadOrCreate()
        let body: ChallengeBody = try await api.send("POST", "/auth/challenges", body: ChallengeRequest(
            phone: phone, channel: channel.rawValue, publicKey: try key.publicKeyBase64(),
            language: Self.serverLanguage))
        challengeId = body.publicId
        guard let link = body.telegramLink ?? body.whatsappLink else { return nil }
        return URL(string: link)
    }

    func verifyCode(phone: String, code: String) async throws -> Bool {
        guard let challengeId else { throw NexisRefusal(code: "code_expired") }
        let key = try DeviceKey.loadOrCreate()
        let tokens: TokensBody = try await api.send("POST", "/auth/challenges/\(challengeId)/verify", body: VerifyRequest(
            code: code, publicKey: try key.publicKeyBase64(),
            signature: try key.sign(SignedMessage.login(challengeId)),
            platform: "ios", label: UIDevice.current.model))
        self.challengeId = nil
        var session = tokens.session
        session.phone = phone
        api.store(session)
        let me: MeBody = try await api.get("/me", authorized: true)
        return me.profile != nil
    }

    func registerClient(phone: String, firstName: String, lastName: String,
                        commune: String, acceptedTermsVersion: Date?) async throws {
        // Seule la version en vigueur, montrée à la personne, est envoyée :
        // le serveur refuse toute autre (et tout profil sans case cochée).
        let terms = acceptedTermsVersion != nil && acceptedTermsVersion == cgu?.effectiveAt
            ? cgu.map { [TermsItem(documentKey: LegalDocumentKey.cgu.rawValue, version: $0.version)] } : nil
        let _: MeBody = try await api.send("PUT", "/me/profile", body: ProfileRequest(
            firstName: firstName, lastName: lastName, commune: commune, terms: terms), authorized: true)
    }

    func signOut() async {
        challengeId = nil
        await api.signOut()
    }

    // MARK: Profil et compte

    func profile() async throws -> Profile {
        let me: MeBody = try await api.get("/me", authorized: true)
        guard let profile = me.profile else { throw NexisRefusal(code: "profile_missing") }
        return Profile(firstName: profile.firstName, lastName: profile.lastName ?? "",
                       phone: api.session?.phone ?? "", commune: profile.commune ?? "",
                       termsVersion: nil)
    }

    func updateProfile(firstName: String, lastName: String, commune: String) async throws -> Profile {
        let _: MeBody = try await api.send("PUT", "/me/profile", body: ProfileRequest(
            firstName: firstName, lastName: lastName, commune: commune, terms: nil), authorized: true)
        return try await profile()
    }

    func serviceCatalog() async throws -> [CatalogService] {
        if catalog.isEmpty { try await prepare() }
        return catalog
    }

    func devices() async throws -> [AppDevice] {
        let body: DevicesBody = try await api.get("/me/devices", authorized: true)
        return body.devices.filter { $0.revokedAt == nil }.map { device in
            let platform = DevicePlatform(rawValue: device.platform) ?? .android
            return AppDevice(
                id: device.id, label: device.label ?? (platform == .ios ? "iPhone" : "Android"),
                platform: platform, addedAt: device.createdAt, lastSeenAt: device.lastSeenAt,
                // Toujours donnée par le serveur : sans elle, la réponse est refusée.
                moneyUnlockedAt: device.moneyUnlockedAt, isCurrent: device.current)
        }
        .sorted { $0.isCurrent && !$1.isCurrent }
    }

    func signOutDevice(id: Int) async throws {
        let _: StatusBody = try await api.signed("DELETE", "/me/devices/\(id)", key: try DeviceKey.loadOrCreate())
    }

    func legalDocuments() async throws -> [LegalDocument] {
        let body: MyLegalBody = try await api.get("/me/legal", authorized: true)
        return body.documents.compactMap { item in
            guard let key = LegalDocumentKey(rawValue: item.documentKey) else { return nil }
            return LegalDocument(key: key, version: item.effectiveAt, acceptedAt: item.acceptedAt)
        }
    }

    func legalText(_ key: LegalDocumentKey) async throws -> LegalText {
        let body: LegalBody = try await api.get("/legal/documents/\(key.rawValue)")
        return LegalText(key: key, version: body.effectiveAt, text: body.text)
    }

    // MARK: Pas encore branché (écrans masqués)

    private func notYet() -> NexisRefusal { NexisRefusal(code: "not_available") }

    func wallet() async throws -> Wallet { throw notYet() }
    func missions() async throws -> [Mission] { throw notYet() }
    func movements() async throws -> [Movement] { throw notYet() }
    func notifications() async throws -> [AppNotification] { throw notYet() }
    func requestService(serviceId: String, commune: String, description: String) async throws { throw notYet() }
    func sendFreeRequest(title: String, text: String) async throws { throw notYet() }
    func applyAsProvider(services: [String], communes: [String], identity: IdentityCapture,
                         portfolio: Portfolio, acceptedTermsVersion: Date?) async throws { throw notYet() }
    func providerServices() async throws -> [String] { throw notYet() }
    func portfolio() async throws -> Portfolio { throw notYet() }
    func portfolioRequest() async throws -> PortfolioRequest? { throw notYet() }
    func sendPortfolio(_ portfolio: Portfolio) async throws { throw notYet() }
    func mission(_ id: Int) async throws -> Mission { throw notYet() }
    func quotes(missionId: Int) async throws -> [Quote] { throw notYet() }
    func providerShowcase(quoteId: Int) async throws -> ProviderShowcase? { throw notYet() }
    func payAccounts() async throws -> [PayAccount] { throw notYet() }
    func pay(missionId: Int, quoteId: Int, mobileOperator: MobileOperator) async throws -> Mission { throw notYet() }
    func confirmDone(missionId: Int) async throws -> Mission { throw notYet() }
    func dispute(missionId: Int) async throws -> Dispute? { throw notYet() }
    func reportProblem(missionId: Int, reason: DisputeReason, text: String) async throws -> Dispute { throw notYet() }
    func providerHome() async throws -> ProviderHome { throw notYet() }
    func setInService(_ value: Bool) async throws { throw notYet() }
    func providerRequest(missionId: Int) async throws -> ProviderRequest { throw notYet() }
    func sendQuote(missionId: Int, price: Money, slot: Date) async throws { throw notYet() }
    func providerJob(missionId: Int) async throws -> ProviderJob { throw notYet() }
    func setSharing(missionId: Int, _ value: Bool) async throws -> ProviderJob { throw notYet() }
    func leaveForJob(missionId: Int) async throws -> ProviderJob { throw notYet() }
    func signalArrival(missionId: Int) async throws -> ProviderJob { throw notYet() }
    func enterPresenceCode(missionId: Int, code: String) async throws -> PresenceResult { throw notYet() }
    func finishJob(missionId: Int) async throws -> ProviderJob { throw notYet() }
    func organizations() async throws -> [Organization] { throw notYet() }
    func organization(id: Int) async throws -> Organization { throw notYet() }
    func createOrganization(_ draft: OrgDraft, acceptedTermsVersion: Date?,
                            identity: IdentityCapture?) async throws -> Organization { throw notYet() }
    func replaceDocument(orgId: Int, kind: OrgDocKind) async throws { throw notYet() }
    func orgMissions(orgId: Int) async throws -> [Mission] { throw notYet() }
    func orgMovements(orgId: Int) async throws -> [Movement] { throw notYet() }
    func inviteMember(orgId: Int, phone: String, role: OrgRole) async throws { throw notYet() }
    func invitations() async throws -> [OrgInvitation] { throw notYet() }
    func answerInvitation(id: Int, accept: Bool) async throws { throw notYet() }
    func submitIdentity(_ capture: IdentityCapture) async throws { throw notYet() }
    func addWithdrawNumber(orgId: Int, mobileOperator: MobileOperator, number: String) async throws { throw notYet() }
    func requestOrgWithdrawal(orgId: Int, amount: Money, numberId: Int) async throws { throw notYet() }
    func setMemberRights(orgId: Int, memberId: Int, rights: Set<OrgRight>) async throws { throw notYet() }
    func assignMembers(orgId: Int, missionId: Int, memberIds: [Int]) async throws { throw notYet() }

    // MARK: Conversion

    /// Langue du message déjà écrit dans WhatsApp : celle de l'app.
    private static var serverLanguage: String {
        let preferred = Locale.preferredLanguages.first.map { String($0.prefix(2)) } ?? "fr"
        return ["fr", "ln", "en"].contains(preferred) ? preferred : "fr"
    }

    /// Couleur du carré de chaque service : un choix de design de l'app,
    /// pas une donnée du serveur.
    private static let colors: [Service: UInt32] = [
        .plomberie: 0x0350E6, .nettoyage: 0x1E8A4C, .electricite: 0xC98200, .climatisation: 0x0A84D6,
        .informatique: 0x021937, .coiffure: 0xC2416B, .graphisme: 0x494C95, .jardinage: 0x4F8A10,
        .autre: 0x5B6475,
    ]

    private static func catalogService(_ item: CatalogBody.Item) -> CatalogService {
        let id = item.key.hasPrefix("service_") ? String(item.key.dropFirst("service_".count)) : item.key
        let service = Service(rawValue: id)
        return CatalogService(id: id, baseName: item.names["fr"] ?? id,
                              color: service.flatMap { colors[$0] } ?? 0x5B6475,
                              translations: item.names, service: service)
    }
}

// MARK: - Corps des réponses et des demandes

private struct ConfigBody: Decodable {
    let channels: [String]
}

private struct CatalogBody: Decodable {
    struct Item: Decodable {
        let key: String
        let names: [String: String]
    }

    let services: [Item]
    let communes: [String]
    let clientExcludedServices: [String]

    enum CodingKeys: String, CodingKey {
        case services, communes
        case clientExcludedServices = "client_excluded_services"
    }
}

private struct LegalBody: Decodable {
    let version: String
    let effectiveAt: Date
    let text: String?

    enum CodingKeys: String, CodingKey {
        case version, text
        case effectiveAt = "effective_at"
    }
}

private struct MyLegalBody: Decodable {
    struct Item: Decodable {
        let documentKey: String
        let effectiveAt: Date
        let acceptedAt: Date?

        enum CodingKeys: String, CodingKey {
            case documentKey = "document_key"
            case effectiveAt = "effective_at"
            case acceptedAt = "accepted_at"
        }
    }

    let documents: [Item]
}

private struct MeBody: Decodable {
    struct ProfileBody: Decodable {
        let firstName: String
        let lastName: String?
        let commune: String?

        enum CodingKeys: String, CodingKey {
            case commune
            case firstName = "first_name"
            case lastName = "last_name"
        }
    }

    let profile: ProfileBody?
}

private struct DevicesBody: Decodable {
    struct Item: Decodable {
        let id: Int
        let platform: String
        let label: String?
        let createdAt: Date
        let lastSeenAt: Date?
        let moneyUnlockedAt: Date
        let revokedAt: Date?
        let current: Bool

        enum CodingKeys: String, CodingKey {
            case id, platform, label, current
            case createdAt = "created_at"
            case lastSeenAt = "last_seen_at"
            case moneyUnlockedAt = "money_unlocked_at"
            case revokedAt = "revoked_at"
        }
    }

    let devices: [Item]
}

private struct ChallengeBody: Decodable {
    let publicId: String
    let telegramLink: String?
    let whatsappLink: String?

    enum CodingKeys: String, CodingKey {
        case publicId = "public_id"
        case telegramLink = "telegram_link"
        case whatsappLink = "whatsapp_link"
    }
}

private struct StatusBody: Decodable {
    let status: String
}

private struct ChallengeRequest: Encodable {
    let phone: String
    let channel: String
    let publicKey: String
    let language: String

    enum CodingKeys: String, CodingKey {
        case phone, channel, language
        case publicKey = "public_key"
    }
}

private struct VerifyRequest: Encodable {
    let code: String
    let publicKey: String
    let signature: String
    let platform: String
    let label: String

    enum CodingKeys: String, CodingKey {
        case code, signature, platform, label
        case publicKey = "public_key"
    }
}

private struct TermsItem: Encodable {
    let documentKey: String
    let version: String

    enum CodingKeys: String, CodingKey {
        case version
        case documentKey = "document_key"
    }
}

private struct ProfileRequest: Encodable {
    let firstName: String
    let lastName: String
    let commune: String
    let terms: [TermsItem]?

    enum CodingKeys: String, CodingKey {
        case commune, terms
        case firstName = "first_name"
        case lastName = "last_name"
    }
}
