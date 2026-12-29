import Foundation
import UIKit

/// Le dépôt branché au vrai serveur (`/api/app/v1`).
///
/// Lot 1 : connexion par le lien du bot (Telegram ou WhatsApp) ou par un code
/// (SMS), inscription avec la case des CGU, profil, catalogue, téléphones et textes juridiques ; puis
/// la cloche des notifications. Tout le reste refuse avec `not_available`
/// et son écran est masqué (`features`) : jamais une donnée fictive à côté
/// d'une vraie.
@MainActor
final class ServerRepository: NexisRepository {
    private let api: ApiClient

    private(set) var codeChannels: [CodeChannel] = []
    private(set) var linkChannels: [CodeChannel] = []
    private(set) var savedChoices: SavedChoices?
    /// Où la demande de lien attend le retour de la messagerie.
    private let linkStore: PendingLinkStore
    var pendingLink: PendingLink? { linkStore.load() }
    private(set) var communes: [String] = []
    private var catalog: [CatalogService] = []
    /// Les CGU en vigueur : leur date pour l'écran, leur nom de version pour
    /// la case cochée envoyée au serveur.
    private var cgu: (version: String, effectiveAt: Date)?
    /// Demande de code en cours (une seule à la fois).
    private var challengeId: String?

    /// Vérification de cet iPhone par Apple (App Attest).
    private let verification: DeviceVerification

    init(api: ApiClient, verification: DeviceVerification? = nil, linkStore: PendingLinkStore? = nil) {
        self.api = api
        self.linkStore = linkStore ?? PendingLinkStore()
        self.verification = verification ?? DeviceVerification(api: api)
    }

    func verifyDevice() async {
        await verification.ensureVerified()
    }

    /// La cloche est branchée ; le reste viendra lot par lot.
    let features: Set<AppFeature> = [.bell]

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
        // Absent d'un serveur d'avant le lien : tout passe alors par un code.
        linkChannels = (config.linkChannels ?? []).compactMap(CodeChannel.init(rawValue:))
            .filter { codeChannels.contains($0) }
        let body: CatalogBody = try await api.get("/catalog")
        communes = body.communes
        catalog = body.services
            .filter { !body.clientExcludedServices.contains($0.key) }
            .map { Self.catalogService($0, specialties: body.specialties) }
        let terms: LegalBody = try await api.get("/legal/documents/cgu")
        cgu = (terms.version, terms.effectiveAt)
    }

    func serviceInMaintenance() async throws -> Bool {
        let config: ConfigBody = try await api.get("/config")
        return config.maintenance ?? false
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
        let key = try api.deviceKey()
        let body: ChallengeBody = try await api.send("POST", "/auth/challenges", body: ChallengeRequest(
            phone: phone, channel: channel.rawValue, publicKey: try key.publicKeyBase64(),
            language: Self.serverLanguage))
        challengeId = body.publicId
        guard let link = body.telegramLink ?? body.whatsappLink else { return nil }
        return URL(string: link)
    }

    func verifyCode(phone: String, code: String) async throws -> Bool {
        guard let challengeId else { throw NexisRefusal(code: "code_expired") }
        let key = try api.deviceKey()
        let tokens: TokensBody = try await api.send("POST", "/auth/challenges/\(challengeId)/verify", body: VerifyRequest(
            code: code, publicKey: try key.publicKeyBase64(),
            signature: try key.sign(SignedMessage.login(challengeId)),
            platform: "ios", label: UIDevice.current.model))
        self.challengeId = nil
        var session = tokens.session
        session.phone = phone
        api.store(session)
        return try await readProfile()
    }

    func startLink(channel: CodeChannel, login: Bool) async throws -> LinkRequest {
        // App rouverte par un lien : les canaux n'ont pas encore été lus.
        if linkChannels.isEmpty { try await prepare() }
        guard linkChannels.contains(channel) else { throw InvalidRequest() }
        let body: ChallengeBody = try await api.send("POST", "/auth/challenges", body: ChallengeRequest(
            phone: nil, proof: "link", channel: channel.rawValue, publicKey: try api.deviceKey().publicKeyBase64(),
            language: Self.serverLanguage))
        guard let url = (body.telegramLink ?? body.whatsappLink).flatMap(URL.init(string:)) else {
            throw NexisRefusal(code: "unreadable_response")
        }
        linkStore.save(PendingLink(challengeId: body.publicId, channel: channel, login: login))
        return LinkRequest(url: url)
    }

    func verifyLink(_ token: String) async throws -> LinkEntry {
        guard let id = linkStore.load()?.challengeId else { throw NexisRefusal(code: "login_link_invalid") }
        let key = try api.deviceKey()
        let tokens: TokensBody = try await api.send("POST", "/auth/challenges/\(id)/verify", body: VerifyRequest(
            link: token, publicKey: try key.publicKeyBase64(),
            signature: try key.sign(SignedMessage.login(id)),
            platform: "ios", label: UIDevice.current.model))
        // Le numéro que la messagerie a prouvé : l'app ne l'a jamais demandé.
        guard let phone = tokens.phone else { throw NexisRefusal(code: "unreadable_response") }
        linkStore.save(nil)
        var session = tokens.session
        session.phone = phone
        api.store(session)
        return LinkEntry(phone: phone, hasProfile: try await readProfile())
    }

    /// Vrai si le compte a son profil client ; garde son pseudo et ses besoins.
    private func readProfile() async throws -> Bool {
        let me: MeBody = try await api.get("/me", authorized: true)
        guard let profile = me.profile else { return false }
        savedChoices = SavedChoices(pseudo: profile.pseudo, services: (profile.needs ?? []).map {
            $0.hasPrefix("service_") ? String($0.dropFirst("service_".count)) : $0
        })
        return true
    }

    func registerClient(phone: String, firstName: String, lastName: String,
                        commune: String, acceptedTermsVersion: Date?,
                        pseudo: String, services: [String]) async throws {
        // Seule la version en vigueur, montrée à la personne, est envoyée :
        // le serveur refuse toute autre (et tout profil sans case cochée).
        let terms = acceptedTermsVersion != nil && acceptedTermsVersion == cgu?.effectiveAt
            ? cgu.map { [TermsItem(documentKey: LegalDocumentKey.cgu.rawValue, version: $0.version)] } : nil
        let _: MeBody = try await api.send("PUT", "/me/profile", body: ProfileRequest(
            firstName: firstName, lastName: lastName, commune: commune, terms: terms,
            pseudo: pseudo.trimmingCharacters(in: .whitespacesAndNewlines),
            needs: services.map { id in catalog.first { $0.id == id }?.serverKey ?? "service_\(id)" }), authorized: true)
    }

    func signOut() async {
        challengeId = nil
        linkStore.save(nil)
        savedChoices = nil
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

    // MARK: Photo de profil

    func profilePhotoState() async throws -> ProfilePhotoState {
        let me: MeBody = try await api.get("/me", authorized: true)
        return me.profilePhoto?.state ?? ProfilePhotoState()
    }

    func profilePhoto() async throws -> Data? {
        do {
            return try await api.file("/me/profile-photo")
        } catch let refusal as NexisRefusal where refusal.code == "photo_not_found" {
            return nil
        }
    }

    func setProfilePhoto(_ jpeg: Data) async throws -> ProfilePhotoState {
        let body: PhotoBody = try await api.signed("PUT", "/me/profile-photo", body: jpeg, contentType: "image/jpeg")
        return body.profilePhoto?.state ?? ProfilePhotoState()
    }

    func removeProfilePhoto() async throws -> ProfilePhotoState {
        let body: PhotoBody = try await api.signed("DELETE", "/me/profile-photo")
        return body.profilePhoto?.state ?? ProfilePhotoState()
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
        let _: StatusBody = try await api.signed("DELETE", "/me/devices/\(id)")
    }

    // MARK: Cloche

    /// Lignes par page de la cloche (le serveur en accepte 50 au plus).
    static let notificationPageSize = 30

    func notifications(before: Int?) async throws -> NotificationPage {
        // La requête fait partie du chemin signé : nombres seulement, dans
        // l'ordre où le serveur les relit.
        var path = "/me/notifications?limit=\(Self.notificationPageSize)"
        if let before { path += "&before=\(before)" }
        let body: NotificationsBody = try await api.signed("GET", path)
        return NotificationPage(items: body.notifications.map(\.notification),
                                unreadCount: body.unreadCount, nextBefore: body.nextBefore)
    }

    func markNotificationRead(id: Int) async throws -> AppNotification {
        let body: NotificationReadBody = try await api.signed("POST", "/me/notifications/\(id)/read")
        return body.notification.notification
    }

    // MARK: Espace équipe

    func isTeamMember() async -> Bool {
        let me: MeBody? = try? await api.get("/me", authorized: true)
        return me?.admin ?? false
    }

    private func loginBody(_ code: ConsoleCode) throws -> Data {
        try JSONEncoder.nexis.encode(ConsoleLoginBody(loginId: code.loginId, code: code.code))
    }

    func lookConsoleLogin(_ code: ConsoleCode) async throws -> ConsoleLoginRequest {
        let body: ConsoleLookBody = try await api.signed("POST", "/admin/console-logins/look", body: try loginBody(code))
        guard let login = body.login else { throw NexisRefusal(code: "unreadable_response") }
        return ConsoleLoginRequest(code: code, browser: login.browser, sessionHours: login.sessionHours)
    }

    func approveConsoleLogin(_ code: ConsoleCode) async throws {
        let _: ConsoleLookBody = try await api.signed("POST", "/admin/console-logins/approve", body: try loginBody(code))
    }

    func refuseConsoleLogin(_ code: ConsoleCode) async throws {
        let _: ConsoleLookBody = try await api.signed("POST", "/admin/console-logins/refuse", body: try loginBody(code))
    }

    func consoleComputers() async throws -> [ConsoleComputer] {
        let body: ConsoleSessionsBody = try await api.signed("GET", "/admin/console-sessions")
        return body.sessions.map {
            ConsoleComputer(id: $0.id, browser: $0.browser, since: $0.createdAt, closesAt: $0.expiresAt,
                            confirmsHere: $0.confirmsHere)
        }
    }

    func closeConsole(id: Int) async throws {
        let _: StatusBody = try await api.signed("DELETE", "/admin/console-sessions/\(id)")
    }

    func teamConfirmations() async throws -> [TeamConfirmation] {
        let body: ConfirmationsBody = try await api.signed("GET", "/admin/confirmations")
        return body.confirmations.map {
            TeamConfirmation(id: $0.id, decision: $0.decision, choices: $0.choices, browser: $0.browser,
                             expiresAt: $0.expiresAt)
        }
    }

    func confirmTeamDecision(id: String, number: Int) async throws -> TeamOutcome {
        let body: ConfirmedBody = try await api.signed(
            "POST", "/admin/confirmations/\(id)/confirm",
            body: try JSONEncoder.nexis.encode(["number": number]))
        return body.status == "done" ? .done : .failed(body.resultCode ?? "failed")
    }

    func refuseTeamDecision(id: String) async throws {
        let _: StatusBody = try await api.signed("POST", "/admin/confirmations/\(id)/refuse")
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
    func requestService(_ draft: ServiceRequestDraft) async throws {
        guard draft.isComplete, let key = draft.service.serverKey else { throw InvalidRequest() }
        let location = draft.location
        let _: MissionCreatedBody = try await api.send("POST", "/missions", body: MissionRequest(
            creationKey: draft.creationKey, service: key, commune: draft.commune,
            description: draft.description.trimmingCharacters(in: .whitespacesAndNewlines),
            specialtyCode: draft.specialty?.code, sheetVersion: draft.specialty?.sheet?.version,
            mode: draft.mode?.rawValue, placeType: draft.place?.rawValue,
            destination: location.map { MissionRequest.Point(latitude: $0.latitude, longitude: $0.longitude,
                                                             landmark: $0.landmark) }
        ), authorized: true)
    }

    func sendFreeRequest(title: String, text: String, key: String) async throws {
        // Sans service, le serveur ne garde qu'un texte : le type de besoin
        // tapé par la personne en est la première ligne.
        let heading = title.trimmingCharacters(in: .whitespacesAndNewlines)
        let detail = text.trimmingCharacters(in: .whitespacesAndNewlines)
        let _: ServiceRequestBody = try await api.send("POST", "/me/service-requests", body: ServiceNeedRequest(
            serviceKey: nil, requestedSpecialty: nil, description: heading.isEmpty ? detail : heading + "\n" + detail
        ), authorized: true, idempotencyKey: key)
    }

    func reportMissingSpecialty(service: CatalogService, specialty: String, text: String, key: String) async throws {
        guard let serviceKey = service.serverKey else { throw InvalidRequest() }
        let _: ServiceRequestBody = try await api.send("POST", "/me/service-requests", body: ServiceNeedRequest(
            serviceKey: serviceKey, requestedSpecialty: specialty.trimmingCharacters(in: .whitespacesAndNewlines),
            description: text.trimmingCharacters(in: .whitespacesAndNewlines)
        ), authorized: true, idempotencyKey: key)
    }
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
    func reviewMission(missionId: Int, rating: Int, comment: String) async throws -> Mission { throw notYet() }
    func dispute(missionId: Int) async throws -> Dispute? { throw notYet() }
    func reportProblem(missionId: Int, reason: DisputeReason, text: String) async throws -> Dispute { throw notYet() }
    func providerHome() async throws -> ProviderHome { throw notYet() }
    func setInService(_ value: Bool) async throws { throw notYet() }
    func providerRequest(missionId: Int) async throws -> ProviderRequest { throw notYet() }
    func previewQuote(missionId: Int, draft: QuoteDraft) async throws -> QuotePreview { throw notYet() }
    func sendQuote(missionId: Int, draft: QuoteDraft) async throws { throw notYet() }
    func reviseQuote(missionId: Int, draft: QuoteDraft) async throws { throw notYet() }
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

    private static func catalogService(_ item: CatalogBody.Item,
                                       specialties: [String: [CatalogBody.Specialty]]) -> CatalogService {
        let id = item.key.hasPrefix("service_") ? String(item.key.dropFirst("service_".count)) : item.key
        let service = Service(rawValue: id)
        return CatalogService(id: id, baseName: item.names["fr"] ?? id,
                              color: service.flatMap { colors[$0] } ?? 0x5B6475,
                              translations: item.names, service: service, serverKey: item.key,
                              specialties: (specialties[item.key] ?? []).compactMap(Self.specialty),
                              category: item.category)
    }

    /// Une spécialité sans mode que l'app connaît, ou dont la fiche est
    /// illisible, n'est pas proposée : elle ne pourrait pas être demandée (le
    /// serveur attend la version de la fiche que le client a lue).
    private static func specialty(_ item: CatalogBody.Specialty) -> CatalogSpecialty? {
        let modes = item.modes.compactMap(InterventionMode.init(rawValue:))
        guard !modes.isEmpty, modes.count == item.modes.count, !item.sheetUnreadable else { return nil }
        return CatalogSpecialty(code: item.code, names: item.names, modes: modes, sheet: item.sheet)
    }
}

// MARK: - Corps des réponses et des demandes

private struct ConfigBody: Decodable {
    let channels: [String]
    let linkChannels: [String]?
    let maintenance: Bool?

    enum CodingKeys: String, CodingKey {
        case channels, maintenance
        case linkChannels = "link_channels"
    }
}

private struct CatalogBody: Decodable {
    struct Item: Decodable {
        let key: String
        let names: [String: String]
        let category: String?
    }

    struct Specialty: Decodable {
        let code: String
        let names: [String: String]
        let modes: [String]
        let sheet: SpecialtySheet?
        /// Une fiche illisible n'empêche pas de lire le reste du catalogue :
        /// seule sa spécialité est écartée.
        let sheetUnreadable: Bool

        private struct SheetBody: Decodable {
            struct Text: Decodable {
                let description: String
                let included: [String]
                let excluded: [String]
            }

            let version: String
            let content: [String: Text]
        }

        enum CodingKeys: String, CodingKey { case code, names, modes, sheet }

        init(from decoder: Decoder) throws {
            let container = try decoder.container(keyedBy: CodingKeys.self)
            code = try container.decode(String.self, forKey: .code)
            names = try container.decode([String: String].self, forKey: .names)
            modes = try container.decode([String].self, forKey: .modes)
            var present = false
            if container.contains(.sheet) { present = try !container.decodeNil(forKey: .sheet) }
            if !present {
                sheet = nil
                sheetUnreadable = false
            } else if let body = try? container.decode(SheetBody.self, forKey: .sheet),
                      !body.version.isEmpty, body.content["fr"] != nil {
                sheet = SpecialtySheet(version: body.version, texts: body.content.mapValues {
                    SheetText(description: $0.description, included: $0.included, excluded: $0.excluded)
                })
                sheetUnreadable = false
            } else {
                sheet = nil
                sheetUnreadable = true
            }
        }
    }

    let services: [Item]
    let communes: [String]
    let clientExcludedServices: [String]
    let specialties: [String: [Specialty]]

    enum CodingKeys: String, CodingKey {
        case services, communes, specialties
        case clientExcludedServices = "client_excluded_services"
    }
}

private struct MissionRequest: Encodable {
    struct Point: Encodable {
        let latitude: Double
        let longitude: Double
        let landmark: String
    }

    let creationKey: String
    let service: String
    let commune: String
    let description: String
    let specialtyCode: String?
    let sheetVersion: String?
    let mode: String?
    let placeType: String?
    let destination: Point?

    enum CodingKeys: String, CodingKey {
        case service, commune, description, mode, destination
        case creationKey = "creation_key"
        case specialtyCode = "specialty_code"
        case sheetVersion = "sheet_version"
        case placeType = "place_type"
    }
}

private struct MissionCreatedBody: Decodable {
    struct Created: Decodable {
        let missionId: Int
        enum CodingKeys: String, CodingKey { case missionId = "mission_id" }
    }

    let created: Bool
    let mission: Created
}

private struct ServiceNeedRequest: Encodable {
    let serviceKey: String?
    let requestedSpecialty: String?
    let description: String

    enum CodingKeys: String, CodingKey {
        case description
        case serviceKey = "service_key"
        case requestedSpecialty = "requested_specialty"
    }
}

private struct ServiceRequestBody: Decodable {
    struct Entry: Decodable { let id: Int }
    let serviceRequest: Entry
    enum CodingKeys: String, CodingKey { case serviceRequest = "service_request" }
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
        let pseudo: String?
        let needs: [String]?

        enum CodingKeys: String, CodingKey {
            case commune, pseudo, needs
            case firstName = "first_name"
            case lastName = "last_name"
        }
    }

    let profile: ProfileBody?
    /// Admin NexisHub : le profil montre l'Espace équipe.
    let admin: Bool?
    let profilePhoto: PhotoStateBody?

    enum CodingKeys: String, CodingKey {
        case profile, admin
        case profilePhoto = "profile_photo"
    }
}

/// `profile_photo` du serveur : la photo de la personne et le dernier refus.
private struct PhotoStateBody: Decodable {
    struct Photo: Decodable { let status: String }
    struct Refusal: Decodable {
        let reasonCode: String

        enum CodingKeys: String, CodingKey { case reasonCode = "reason_code" }
    }

    let photo: Photo?
    let rejected: Refusal?

    var state: ProfilePhotoState {
        ProfilePhotoState(status: photo.flatMap { ProfilePhotoState.Status(rawValue: $0.status) },
                          refusal: rejected.map { ProfilePhotoState.Refusal(rawValue: $0.reasonCode) ?? .other })
    }
}

private struct PhotoBody: Decodable {
    let profilePhoto: PhotoStateBody?

    enum CodingKeys: String, CodingKey { case profilePhoto = "profile_photo" }
}

private struct ConsoleLoginBody: Encodable {
    let loginId: String
    let code: String

    enum CodingKeys: String, CodingKey {
        case code
        case loginId = "login_id"
    }
}

private struct ConsoleLookBody: Decodable {
    struct Login: Decodable {
        let browser: String
        let sessionHours: Int

        enum CodingKeys: String, CodingKey {
            case browser
            case sessionHours = "session_hours"
        }
    }

    let login: Login?
}

private struct ConsoleSessionsBody: Decodable {
    struct Item: Decodable {
        let id: Int
        let browser: String
        let createdAt: Date
        let expiresAt: Date
        let confirmsHere: Bool

        enum CodingKeys: String, CodingKey {
            case id, browser
            case createdAt = "created_at"
            case expiresAt = "expires_at"
            case confirmsHere = "confirms_here"
        }
    }

    let sessions: [Item]
}

private struct ConfirmedBody: Decodable {
    let status: String
    let resultCode: String?

    enum CodingKeys: String, CodingKey {
        case status
        case resultCode = "result_code"
    }
}

/// Décisions de la console, telles que le serveur les relit.
private struct ConfirmationsBody: Decodable {
    struct Item: Decodable {
        let id: String
        let choices: [Int]
        let browser: String?
        let expiresAt: Date
        let decision: TeamDecision

        enum CodingKeys: String, CodingKey {
            case id, choices, browser, action, details
            case expiresAt = "expires_at"
        }

        init(from decoder: Decoder) throws {
            let container = try decoder.container(keyedBy: CodingKeys.self)
            id = try container.decode(String.self, forKey: .id)
            choices = try container.decode([Int].self, forKey: .choices)
            browser = try container.decodeIfPresent(String.self, forKey: .browser)
            expiresAt = try container.decode(Date.self, forKey: .expiresAt)
            let action = try container.decode(String.self, forKey: .action)
            let details = try container.decode(Details.self, forKey: .details)
            decision = details.teamDecision(action)
        }
    }

    struct Details: Decodable {
        struct Payout: Decodable {
            let requestedByName: String?
            let net: String?
            let currency: String?
            let `operator`: String?
            let phone: String?

            enum CodingKeys: String, CodingKey {
                case net, currency, phone
                case `operator`
                case requestedByName = "requested_by_name"
            }
        }

        struct Dispute: Decodable {
            let missionId: Int
            let decision: String
            let clientName: String?
            let providerName: String?
            let totalClient: String?
            let netProvider: String?
            let currency: String?
            let providerPercentage: Double?

            enum CodingKeys: String, CodingKey {
                case decision, currency
                case missionId = "mission_id"
                case clientName = "client_name"
                case providerName = "provider_name"
                case totalClient = "total_client"
                case netProvider = "net_provider"
                case providerPercentage = "provider_percentage"
            }
        }

        struct Intent: Decodable {
            let clientName: String?
            let missionId: Int?
            let amount: String?
            let currency: String?
            let receivedAmount: String?
            let receivedCurrency: String?
            let `operator`: String?
            let phone: String?

            enum CodingKeys: String, CodingKey {
                case amount, currency, phone
                case `operator`
                case clientName = "client_name"
                case missionId = "mission_id"
                case receivedAmount = "received_amount"
                case receivedCurrency = "received_currency"
            }
        }

        struct Rate: Decodable {
            let newRate: String?
            let currentRate: String?
            let reason: String?

            enum CodingKeys: String, CodingKey {
                case reason
                case newRate = "new_rate"
                case currentRate = "current_rate"
            }
        }

        struct HeldDiagnostic: Decodable {
            let missionId: Int
            let decision: String?
            let clientName: String?
            let providerName: String?
            let amount: String?
            let currency: String?

            enum CodingKeys: String, CodingKey {
                case decision, amount, currency
                case missionId = "mission_id"
                case clientName = "client_name"
                case providerName = "provider_name"
            }
        }

        let unavailable: String?
        let payout: Payout?
        let dispute: Dispute?
        let intent: Intent?
        let reason: String?
        let decision: String?
        let `switch`: String?
        let rate: Rate?
        let diagnostic: HeldDiagnostic?

        enum CodingKeys: String, CodingKey {
            case unavailable, payout, dispute, intent, reason, decision, rate, diagnostic
            case `switch`
        }

        func teamDecision(_ action: String) -> TeamDecision {
            if unavailable != nil { return .unavailable }
            switch action {
            case "payout_approve", "payout_reject":
                guard let payout else { return .unavailable }
                return .payout(approve: action == "payout_approve", name: payout.requestedByName ?? "",
                               net: serverMoney(payout.net, payout.currency), mobile: payout.operator ?? "",
                               phone: payout.phone ?? "", reason: reason)
            case "dispute_decide":
                guard let dispute else { return .unavailable }
                return .dispute(missionId: dispute.missionId, decision: dispute.decision,
                                client: dispute.clientName ?? "", provider: dispute.providerName ?? "",
                                paid: serverMoney(dispute.totalClient, dispute.currency),
                                providerShare: serverMoney(dispute.netProvider, dispute.currency),
                                percentage: dispute.providerPercentage.map { Int($0) })
            case "mismatch_resolve":
                guard let intent else { return .unavailable }
                return .mismatch(toWallet: decision == "credit_wallet", client: intent.clientName ?? "",
                                 missionId: intent.missionId,
                                 asked: serverMoney(intent.amount, intent.currency),
                                 received: serverMoney(intent.receivedAmount, intent.receivedCurrency ?? intent.currency),
                                 from: [intent.operator, intent.phone].compactMap { $0 }.joined(separator: " "))
            case "switch_open":
                // Un interrupteur inconnu de cette version : rien à confirmer à l'aveugle.
                guard let name = self.switch.flatMap(SwitchName.init(rawValue:)) else { return .unavailable }
                return .switchOpen(name, reason: reason ?? "")
            case "rate_set":
                // Un taux illisible ne se confirme pas à l'aveugle.
                guard let rate, let new = DollarRate(server: rate.newRate) else { return .unavailable }
                let current = DollarRate(server: rate.currentRate)
                guard rate.currentRate == nil || current != nil else { return .unavailable }
                return .rate(new: new, current: current, reason: rate.reason ?? "")
            case "diagnostic_held_decide":
                guard let held = diagnostic, let amount = serverMoney(held.amount, held.currency),
                      held.decision == "refund" || held.decision == "release" else { return .unavailable }
                return .heldDiagnostic(refund: held.decision == "refund", missionId: held.missionId,
                                       client: held.clientName ?? "", provider: held.providerName ?? "",
                                       amount: amount)
            default:
                return .unavailable
            }
        }
    }

    let confirmations: [Item]
}

private struct NotificationItem: Decodable {
    let id: Int
    let kind: String
    let title: String
    let body: String
    let missionId: Int?
    let createdAt: Date
    let read: Bool

    enum CodingKeys: String, CodingKey {
        case id, kind, title, body, read
        case missionId = "mission_id"
        case createdAt = "created_at"
    }

    var notification: AppNotification {
        AppNotification(id: id, kind: kind, title: title, message: body, missionId: missionId,
                        when: createdAt, read: read)
    }
}

private struct NotificationsBody: Decodable {
    let notifications: [NotificationItem]
    let nextBefore: Int?
    let unreadCount: Int

    enum CodingKeys: String, CodingKey {
        case notifications
        case nextBefore = "next_before"
        case unreadCount = "unread_count"
    }
}

private struct NotificationReadBody: Decodable {
    let notification: NotificationItem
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
    /// Absents du JSON quand ils sont nuls : pas de numéro pour un lien, pas
    /// de preuve à nommer pour un code.
    let phone: String?
    var proof: String? = nil
    let channel: String
    let publicKey: String
    let language: String

    enum CodingKeys: String, CodingKey {
        case phone, proof, channel, language
        case publicKey = "public_key"
    }
}

private struct VerifyRequest: Encodable {
    /// Le code tapé ou le jeton du lien : l'un des deux.
    var code: String? = nil
    var link: String? = nil
    let publicKey: String
    let signature: String
    let platform: String
    let label: String

    enum CodingKeys: String, CodingKey {
        case code, link, signature, platform, label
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
    /// Absents : le serveur n'y touche pas.
    var pseudo: String? = nil
    var needs: [String]? = nil

    enum CodingKeys: String, CodingKey {
        case commune, terms, pseudo, needs
        case firstName = "first_name"
        case lastName = "last_name"
    }
}
