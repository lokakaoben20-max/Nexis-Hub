import Foundation

/// Ce que les écrans lisent. Une seule source : le serveur Nexis.
///
/// Aujourd'hui seule l'implémentation de démonstration existe (données
/// fictives, aucun appel réseau, aucun argent). La connexion au serveur
/// (/api/app/v1) la remplacera sans changer les écrans.
@MainActor
protocol NexisRepository: DiagnosticRepository {
    /// Ce que ce dépôt sait vraiment faire. Un écran dont la fonction n'y est
    /// pas est masqué : jamais de données fictives à côté de vraies données.
    var features: Set<AppFeature> { get }
    /// Canaux par lesquels le serveur envoie réellement un code. Un canal
    /// absent n'est pas montré : jamais d'option qui fait semblant.
    var codeChannels: [CodeChannel] { get }
    /// Canaux dont le bot répond par un lien à toucher, sans numéro ni code à
    /// taper. Les autres gardent le code.
    var linkChannels: [CodeChannel] { get }
    /// La demande de lien en cours sur ce téléphone, même après une fermeture
    /// de l'app.
    var pendingLink: PendingLink? { get }
    /// Pseudo et besoins du profil, lus au serveur à la connexion ; `nil` tant
    /// qu'aucun profil n'a été lu.
    var savedChoices: SavedChoices? { get }
    var communes: [String] { get }
    var signupTermsVersion: Date { get }
    /// Version en vigueur des conditions des prestataires.
    var providerTermsVersion: Date { get }

    /// Charge ce qui sert avant la connexion (canaux, communes, version des
    /// CGU). À rappeler si une liste est vide : le réseau a pu manquer.
    func prepare() async throws
    /// NexisHub est-il en maintenance (interrupteur « service » de l'équipe) ?
    /// Lu à l'ouverture, au retour dans l'app et par « Réessayer ».
    func serviceInMaintenance() async throws -> Bool
    /// Vrai quand la personne va chercher son code dans Telegram ou WhatsApp
    /// (lien ouvert par l'app) plutôt que de le recevoir directement.
    var codeComesFromChannelLink: Bool { get }
    /// Une session est gardée sur ce téléphone (le code NexisHub reste alors).
    var hasStoredSession: Bool { get }
    /// Reprend la session gardée sur ce téléphone. Vrai si elle est valable.
    func restoreSession() async -> Bool
    /// Demande au serveur d'envoyer le code de connexion par ce canal. Le
    /// lien rendu ouvre Telegram ou WhatsApp, où la personne reçoit le code ;
    /// `nil` quand il n'y a rien à ouvrir.
    func sendCode(phone: String, channel: CodeChannel) async throws -> URL?
    /// Vérifie le code reçu et ouvre la session. Vrai si le compte a déjà un
    /// profil client ; faux s'il reste à s'inscrire.
    func verifyCode(phone: String, code: String) async throws -> Bool
    /// Prépare une entrée par lien : l'adresse rendue ouvre le bot. Une
    /// nouvelle demande remplace la précédente.
    func startLink(channel: CodeChannel, login: Bool) async throws -> LinkRequest
    /// Ouvre la session avec le lien touché dans la messagerie.
    func verifyLink(_ token: String) async throws -> LinkEntry
    /// Crée le profil seulement si les conditions en vigueur sont acceptées.
    func registerClient(phone: String, firstName: String, lastName: String,
                        commune: String, acceptedTermsVersion: Date?,
                        pseudo: String, services: [String]) async throws
    /// Ferme la session de ce téléphone (serveur compris).
    func signOut() async
    /// Fait vérifier ce téléphone par Apple, si besoin (jamais en
    /// démonstration). Ne lève pas : sans réseau, on réessaiera plus tard.
    func verifyDevice() async

    func profile() async throws -> Profile
    /// État de la photo de profil de la personne.
    func profilePhotoState() async throws -> ProfilePhotoState
    /// Le fichier de sa photo (JPEG), ou `nil` sans photo.
    func profilePhoto() async throws -> Data?
    /// Nouvelle photo (JPEG). Elle remplace la précédente ; celle d'un
    /// prestataire attend l'équipe.
    func setProfilePhoto(_ jpeg: Data) async throws -> ProfilePhotoState
    /// Retire la photo. Refusé pour un prestataire (`provider_photo_required`).
    func removeProfilePhoto() async throws -> ProfilePhotoState
    func wallet() async throws -> Wallet
    func missions() async throws -> [Mission]
    func movements() async throws -> [Movement]
    /// Une page de la cloche, les plus récentes d'abord. `before` : le
    /// `nextBefore` de la page précédente (nil pour la première).
    func notifications(before: Int?) async throws -> NotificationPage
    /// Marque une notification comme lue ; sans effet si elle l'est déjà.
    func markNotificationRead(id: Int) async throws -> AppNotification
    /// Le catalogue des services, dans l'ordre voulu par le serveur.
    func serviceCatalog() async throws -> [CatalogService]
    /// Crée une mission en attente de devis : spécialité, mode, type de lieu
    /// et lieu exact quand le service en a. Seuls les prestataires qui y
    /// correspondent sont prévenus (règle du serveur).
    func requestService(_ draft: ServiceRequestDraft) async throws
    /// « Décrire mon besoin » : une demande libre transmise à l'équipe.
    /// `key` : la même à chaque nouvel essai de la même demande.
    func sendFreeRequest(title: String, text: String, key: String) async throws
    /// Spécialité absente de la liste d'un service : le texte part à l'équipe,
    /// sans mission, sans prestataire prévenu, sans paiement.
    func reportMissingSpecialty(service: CatalogService, specialty: String, text: String, key: String) async throws

    // --- Profil et compte ---

    /// Prénom, nom et commune. Le numéro ne change pas ici : il sert à se
    /// connecter.
    func updateProfile(firstName: String, lastName: String, commune: String) async throws -> Profile
    /// Les téléphones reliés au compte, celui-ci d'abord.
    func devices() async throws -> [AppDevice]
    /// Coupe un autre téléphone, pour toujours : il devra se reconnecter par
    /// code. Ce téléphone-ci se déconnecte par « Se déconnecter ».
    func signOutDevice(id: Int) async throws

    // --- Espace équipe (admins NexisHub) ---

    /// Vrai pour un admin NexisHub : le profil montre l'Espace équipe.
    func isTeamMember() async -> Bool
    /// Code scanné : l'ordinateur qui demande la console. Rien n'est accordé.
    func lookConsoleLogin(_ code: ConsoleCode) async throws -> ConsoleLoginRequest
    /// Après le code NexisHub ou Face ID : la console s'ouvre sur l'ordinateur.
    func approveConsoleLogin(_ code: ConsoleCode) async throws
    func refuseConsoleLogin(_ code: ConsoleCode) async throws
    func consoleComputers() async throws -> [ConsoleComputer]
    func closeConsole(id: Int) async throws
    /// Décisions préparées sur l'ordinateur qui attendent ce téléphone.
    func teamConfirmations() async throws -> [TeamConfirmation]
    /// Le nombre choisi, après le code NexisHub ou Face ID. Un mauvais nombre
    /// refuse la décision et déconnecte l'ordinateur (`wrong_number`).
    func confirmTeamDecision(id: String, number: Int) async throws -> TeamOutcome
    /// « Refuser, ce n'est pas moi » : l'ordinateur est déconnecté.
    func refuseTeamDecision(id: String) async throws

    /// Les documents en vigueur pour les rôles de la personne.
    func legalDocuments() async throws -> [LegalDocument]
    func legalText(_ key: LegalDocumentKey) async throws -> LegalText
    /// Demande à devenir prestataire. Le profil reste en vérification jusqu'à
    /// la décision de l'équipe NexisHub. Le recto, le verso et la vidéo ne
    /// servent qu'à cette vérification. Les preuves de réalisations sont
    /// facultatives (`Portfolio()` si aucune) et revues par l'équipe avant
    /// d'être montrées aux clients.
    func applyAsProvider(services: [String], communes: [String], identity: IdentityCapture,
                         portfolio: Portfolio, acceptedTermsVersion: Date?) async throws
    /// Les services de la demande prestataire (vide pour un client seulement).
    func providerServices() async throws -> [String]
    /// Les preuves de réalisations envoyées, avec la décision de l'équipe
    /// pour chaque service.
    func portfolio() async throws -> Portfolio
    /// Une demande de preuves faite par l'équipe, s'il y en a une en cours.
    func portfolioRequest() async throws -> PortfolioRequest?
    /// Remplace les preuves envoyées (prestataire en vérification ou
    /// vérifié). Répond aussi à la demande de l'équipe, s'il y en a une. Un
    /// service modifié repasse par l'équipe avant d'être remontré. Refusé
    /// (`portfolio_locked`) pendant la vérification du prestataire, sauf
    /// demande de l'équipe.
    func sendPortfolio(_ portfolio: Portfolio) async throws

    // --- Client : devis, paiement, suivi, litige ---

    func mission(_ id: Int) async throws -> Mission
    /// Les devis reçus pour une mission, le mieux noté en premier.
    func quotes(missionId: Int) async throws -> [Quote]
    /// Les réalisations approuvées du prestataire d'un devis (`nil` s'il n'en
    /// a pas). Jamais ses diplômes : seulement le fait qu'ils sont vérifiés.
    func providerShowcase(quoteId: Int) async throws -> ProviderShowcase?
    func payAccounts() async throws -> [PayAccount]
    /// Demande le paiement du devis choisi à l'opérateur. Le montant est celui
    /// du devis enregistré sur le serveur, jamais un calcul de l'app.
    func pay(missionId: Int, quoteId: Int, mobileOperator: MobileOperator) async throws -> Mission
    /// Le client confirme que le travail est fait : le serveur verse l'argent
    /// sécurisé au prestataire.
    func confirmDone(missionId: Int) async throws -> Mission
    /// Le client note la mission terminée, une seule fois : le serveur garde
    /// l'avis (1 à 5, commentaire facultatif) et recalcule la note du
    /// prestataire. Refusé si la mission n'est pas terminée ou déjà notée.
    func reviewMission(missionId: Int, rating: Int, comment: String) async throws -> Mission
    /// Le litige de la mission, s'il y en a un.
    func dispute(missionId: Int) async throws -> Dispute?
    /// Le client signale un problème : le serveur ouvre le litige et bloque
    /// l'argent sécurisé jusqu'à la décision. Refusé si la mission n'a pas
    /// d'argent sécurisé.
    func reportProblem(missionId: Int, reason: DisputeReason, text: String) async throws -> Dispute

    // --- Espace prestataire ---

    func providerHome() async throws -> ProviderHome
    /// « En service » : reçoit ou non les nouvelles demandes.
    func setInService(_ value: Bool) async throws
    func providerRequest(missionId: Int) async throws -> ProviderRequest
    /// Calcule le devis sans rien envoyer (« Vérifier le devis ») : totaux des
    /// lignes, total, commission NexisHub et net du prestataire. L'app
    /// n'additionne jamais elle-même.
    func previewQuote(missionId: Int, draft: QuoteDraft) async throws -> QuotePreview
    /// Envoie un devis en lignes. Le serveur refuse une ligne invalide, un
    /// devis sans ligne ou de plus de 30 lignes, ou une mission qui n'est
    /// plus ouverte.
    func sendQuote(missionId: Int, draft: QuoteDraft) async throws
    /// Corrige le devis envoyé : une nouvelle version remplace l'ancienne, que
    /// le client ne peut plus accepter. Refusé une fois le devis accepté ou
    /// refusé, ou après 5 versions.
    func reviseQuote(missionId: Int, draft: QuoteDraft) async throws
    func providerJob(missionId: Int) async throws -> ProviderJob
    func setSharing(missionId: Int, _ value: Bool) async throws -> ProviderJob
    /// « Je suis parti ».
    func leaveForJob(missionId: Int) async throws -> ProviderJob
    /// « Je suis arrivé » : prévient le client, ne confirme rien seul.
    func signalArrival(missionId: Int) async throws -> ProviderJob
    /// Le code de présence du client, tapé par le prestataire. Cinq essais au
    /// plus ; ensuite seul l'appui du client confirme.
    func enterPresenceCode(missionId: Int, code: String) async throws -> PresenceResult
    /// « J'ai terminé » : le client a 48 h pour confirmer ou signaler.
    func finishJob(missionId: Int) async throws -> ProviderJob

    // --- Espace entreprise ---

    /// Version en vigueur des conditions entreprises.
    var orgTermsVersion: Date { get }
    /// Les entreprises de la personne, ouvertes ou en cours de demande.
    func organizations() async throws -> [Organization]
    func organization(id: Int) async throws -> Organization
    /// Demande l'ouverture d'un espace entreprise. Le serveur refuse si les
    /// conditions entreprises en vigueur ne sont pas acceptées, si un document
    /// manque, ou si le représentant n'a pas d'identité (vérifiée ou envoyée).
    /// Une personne déjà vérifiée n'est jamais revérifiée : `identity` est
    /// alors `nil`.
    func createOrganization(_ draft: OrgDraft, acceptedTermsVersion: Date?,
                            identity: IdentityCapture?) async throws -> Organization
    /// Remplace le document refusé par l'équipe.
    func replaceDocument(orgId: Int, kind: OrgDocKind) async throws
    /// Les missions de l'entreprise (pour un intervenant : les siennes).
    func orgMissions(orgId: Int) async throws -> [Mission]
    /// Les mouvements du portefeuille de l'entreprise ; vide pour un rôle qui
    /// ne voit pas le solde.
    func orgMovements(orgId: Int) async throws -> [Movement]
    /// Invite une personne par son numéro. Réservé au représentant.
    func inviteMember(orgId: Int, phone: String, role: OrgRole) async throws
    /// Les invitations reçues, pas encore répondues.
    func invitations() async throws -> [OrgInvitation]
    func answerInvitation(id: Int, accept: Bool) async throws
    /// Envoie la vérification d'identité d'une personne jamais vérifiée (pièce,
    /// puis vidéo). Une personne déjà vérifiée n'appelle jamais ceci.
    func submitIdentity(_ capture: IdentityCapture) async throws
    /// Enregistre un numéro Mobile Money marchand. Réservé au représentant, et
    /// l'app ne l'appelle qu'après le code ou Face ID ; le numéro attend 72 h.
    func addWithdrawNumber(orgId: Int, mobileOperator: MobileOperator, number: String) async throws
    /// Retire de l'argent de l'entreprise vers un numéro enregistré et actif.
    /// Réservé au représentant ; l'app ne l'appelle qu'après le code ou
    /// Face ID, et le serveur refuse tout autre numéro.
    func requestOrgWithdrawal(orgId: Int, amount: Money, numberId: Int) async throws
    /// Adapte ce qu'une personne de l'équipe peut voir ou faire. Réservé au
    /// représentant ; seuls les droits adaptables changent (jamais les
    /// retraits, les numéros ni l'équipe).
    func setMemberRights(orgId: Int, memberId: Int, rights: Set<OrgRight>) async throws
    /// Choisit qui va sur une mission : plusieurs intervenants possibles, tous
    /// vérifiés. Réservé à qui a le droit d'affecter.
    func assignMembers(orgId: Int, missionId: Int, memberIds: [Int]) async throws
}

struct InvalidRequest: Error {}

extension NexisRepository {
    /// Inscription sans pseudo ni besoins.
    func registerClient(phone: String, firstName: String, lastName: String,
                        commune: String, acceptedTermsVersion: Date?) async throws {
        try await registerClient(phone: phone, firstName: firstName, lastName: lastName, commune: commune,
                                 acceptedTermsVersion: acceptedTermsVersion, pseudo: "", services: [])
    }
}

/// Les parties de l'app qui ont besoin du serveur au-delà du compte
/// (connexion, profil, catalogue, téléphones, textes juridiques, toujours là).
enum AppFeature: CaseIterable, Hashable {
    /// Demander un service, suivre ses missions, devis.
    case requests
    /// Portefeuille, paiements, retraits.
    case money
    /// Devenir prestataire, espace prestataire.
    case provider
    /// Espaces entreprise.
    case organizations
    /// La cloche de l'accueil : les notifications de la personne.
    case bell
    /// Réglages des notifications du téléphone (push : après le compte Apple Developer).
    case notifications
    /// Aide et litiges.
    case help
}

extension NexisRepository {
    func verifyDevice() async {}

    // Espace équipe : seulement sur le vrai serveur, jamais en démonstration.
    func isTeamMember() async -> Bool { false }
    func lookConsoleLogin(_ code: ConsoleCode) async throws -> ConsoleLoginRequest { throw NexisRefusal(code: "not_available") }
    func approveConsoleLogin(_ code: ConsoleCode) async throws { throw NexisRefusal(code: "not_available") }
    func refuseConsoleLogin(_ code: ConsoleCode) async throws { throw NexisRefusal(code: "not_available") }
    func consoleComputers() async throws -> [ConsoleComputer] { [] }
    func closeConsole(id: Int) async throws { throw NexisRefusal(code: "not_available") }
    func teamConfirmations() async throws -> [TeamConfirmation] { [] }
    func confirmTeamDecision(id: String, number: Int) async throws -> TeamOutcome { throw NexisRefusal(code: "not_available") }
    func refuseTeamDecision(id: String) async throws { throw NexisRefusal(code: "not_available") }
}

/// Données FICTIVES de l'aperçu, reprises de l'app Flutter
/// (app_mobile/lib/data/demo_repository.dart).
@MainActor
final class DemoRepository: NexisRepository {
    private let now: Date
    private static let samplePhone = "+243812345412"
    private var activePhone = DemoRepository.samplePhone
    private var registered: [String: Profile] = [:]
    private var requested: [String: [Mission]] = [:]
    private var nextRequestId = 1000

    /// Horloge du diagnostic de démonstration (remplaçable dans les tests).
    private let clock: () -> Date

    init(now: Date = .now, clock: @escaping () -> Date = { .now }) {
        self.now = now
        self.clock = clock
    }

    /// Démonstration : tout est montré, avec des données fictives.
    let features = Set(AppFeature.allCases)

    let codeChannels: [CodeChannel] = [.whatsapp, .telegram, .sms]
    let linkChannels: [CodeChannel] = [.whatsapp, .telegram]
    private(set) var pendingLink: PendingLink?
    private var choices: [String: SavedChoices] = [:]
    var savedChoices: SavedChoices? { choices[activePhone] }

    /// Le numéro d'un compte neuf entré par lien, en démonstration.
    private static let demoNewPhone = "+243990000001"
    private static let demoLink = "demonstration-sans-messagerie"

    /// Démonstration : aucune messagerie ne s'ouvre ; le lien « arrive » au
    /// bout d'un moment, comme si la personne l'avait touché.
    func startLink(channel: CodeChannel, login: Bool) async throws -> LinkRequest {
        guard linkChannels.contains(channel) else { throw InvalidRequest() }
        pendingLink = PendingLink(challengeId: "demo", channel: channel, login: login)
        try await Task.sleep(for: .milliseconds(1500))
        return LinkRequest(demoToken: Self.demoLink)
    }

    /// Démonstration : « J'ai déjà un compte » ouvre le compte d'exemple,
    /// « Commencer » un compte neuf.
    func verifyLink(_ token: String) async throws -> LinkEntry {
        guard let pending = pendingLink, token == Self.demoLink else { throw NexisRefusal(code: "login_link_invalid") }
        pendingLink = nil
        let phone = pending.login ? Self.samplePhone : Self.demoNewPhone
        return LinkEntry(phone: phone, hasProfile: openAccount(phone: phone))
    }

    func prepare() async throws {}

    func serviceInMaintenance() async throws -> Bool { demoMaintenance }

    let hasStoredSession = false
    let codeComesFromChannelLink = false

    /// Démonstration : aucune session ne survit à l'app.
    func restoreSession() async -> Bool { false }

    /// Démonstration : aucun message ne part. L'envoi réel prend un moment ;
    /// ce délai le reproduit pour que l'attente (pictogrammes qui se relaient)
    /// se voie et se teste dans l'aperçu.
    func sendCode(phone: String, channel: CodeChannel) async throws -> URL? {
        guard DrcPhone.parse(phone).isValid, codeChannels.contains(channel) else { throw InvalidRequest() }
        try await Task.sleep(for: .milliseconds(1500))
        return nil
    }

    /// Démonstration : tout code à 6 chiffres est accepté.
    func verifyCode(phone: String, code: String) async throws -> Bool {
        guard code.count == 6, code.allSatisfy(\.isNumber) else { throw NexisRefusal(code: "invalid_code") }
        return openAccount(phone: phone)
    }

    func signOut() async {}

    let communes = [
        "Bandalungwa", "Barumbu", "Bumbu", "Gombe", "Kalamu", "Kasa-Vubu",
        "Kimbanseke", "Kinshasa", "Kintambo", "Kisenso", "Lemba", "Limete",
        "Lingwala", "Makala", "Maluku", "Masina", "Matete", "Mont-Ngafula",
        "N'djili", "Ngaba", "Ngaliema", "Ngiri-Ngiri", "N'sele", "Selembao",
    ]

    let signupTermsVersion = DateComponents(
        calendar: Calendar(identifier: .gregorian), year: 2026, month: 11, day: 20
    ).date!

    private var isSample: Bool { activePhone == Self.samplePhone }

    private func openAccount(phone: String) -> Bool {
        guard phone == Self.samplePhone || registered[phone] != nil else { return false }
        activePhone = phone
        return true
    }

    func registerClient(phone: String, firstName: String, lastName: String,
                        commune: String, acceptedTermsVersion: Date?,
                        pseudo: String, services: [String]) async throws {
        let first = firstName.trimmingCharacters(in: .whitespacesAndNewlines)
        let last = lastName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard phone != Self.samplePhone, registered[phone] == nil,
              !first.isEmpty, !last.isEmpty, communes.contains(commune),
              acceptedTermsVersion == signupTermsVersion else { throw NexisRefusal(code: "signup_refused") }
        let name = pseudo.trimmingCharacters(in: .whitespacesAndNewlines)
        choices[phone] = SavedChoices(pseudo: name.isEmpty ? nil : name, services: services)
        registered[phone] = Profile(firstName: first, lastName: last, phone: phone,
                                    commune: commune, termsVersion: acceptedTermsVersion)
        activePhone = phone
    }

    private lazy var sampleProfile = Profile(
        firstName: "Grâce", lastName: "Nsimba", phone: Self.samplePhone,
        commune: "Limete", providerStatus: .verified, termsVersion: signupTermsVersion)

    func profile() async throws -> Profile {
        registered[activePhone] ?? sampleProfile
    }

    // Démonstration : la photo reste dans l'app tant qu'elle tourne, comme
    // une photo de personne qui n'est pas prestataire.
    private var demoPhoto: Data?

    func profilePhotoState() async throws -> ProfilePhotoState {
        ProfilePhotoState(status: demoPhoto == nil ? nil : .unchecked)
    }

    func profilePhoto() async throws -> Data? { demoPhoto }

    func setProfilePhoto(_ jpeg: Data) async throws -> ProfilePhotoState {
        demoPhoto = jpeg
        return try await profilePhotoState()
    }

    func removeProfilePhoto() async throws -> ProfilePhotoState {
        demoPhoto = nil
        return try await profilePhotoState()
    }

    private func store(_ profile: Profile) {
        if isSample { sampleProfile = profile } else { registered[activePhone] = profile }
    }

    func wallet() async throws -> Wallet {
        guard isSample else { return .empty }
        return Wallet(
            available: [.cdf: Money(45_000 - diagnosticPaid(.cdf), .cdf), .usd: Money(1_250 - diagnosticPaid(.usd), .usd)],
            secured: [.cdf: Money(35_000 + diagnosticHeld(.cdf), .cdf), .usd: Money(500 + diagnosticHeld(.usd), .usd)])
    }

    private func ago(minutes: Double = 0, hours: Double = 0, days: Double = 0) -> Date {
        now.addingTimeInterval(-(minutes * 60 + hours * 3600 + days * 86_400))
    }

    private func quote(_ id: Int, _ name: String, _ initials: String, _ color: UInt32,
                       _ rating: Double, _ reviews: Int, _ price: Money, _ slot: Date,
                       lines: [QuoteDraftLine]? = nil) -> Quote {
        let drafted = lines ?? [QuoteDraftLine(description: "Travail complet", quantityHundredths: nil, unitPrice: price)]
        let computed = drafted.map { DemoQuoteMath.line($0) }
        return Quote(id: id, providerName: name, initials: initials, avatarColor: color,
                     rating: rating, reviews: reviews,
                     price: Money(computed.reduce(0) { $0 + $1.total.minorUnits }, price.currency), slot: slot,
                     lines: computed, number: 1, version: 1, validUntil: ago(hours: 3).addingTimeInterval(72 * 3600))
    }

    private lazy var sampleMissions: [Mission] = [
        Mission(id: 51, service: .plomberie, commune: "Gombe", status: .inProgress,
                payment: .secured, amount: Money(500, .usd), providerName: "Jean M.",
                when: ago(hours: 1),
                chosen: quote(511, "Jean M.", "JM", 0x1E7A5C, 4.8, 92, Money(500, .usd),
                              now.addingTimeInterval(40 * 60)),
                distanceKm: 2.4,
                steps: [.paid: ago(minutes: 30), .onTheWay: ago(minutes: 19)]),
        Mission(id: 52, service: .nettoyage, commune: "Limete", status: .quoted,
                payment: .none, quotesCount: 3, when: ago(hours: 3), detail: "3 pièces",
                wanted: "Samedi matin"),
        Mission(id: 49, service: .coiffure, commune: "Limete", status: .awaitingConfirmation,
                payment: .secured, amount: Money(15_000, .cdf), providerName: "Nadia K.",
                when: ago(hours: 5),
                chosen: quote(491, "Nadia K.", "NK", 0xC2416B, 4.9, 57, Money(15_000, .cdf),
                              ago(hours: 3)),
                steps: [.paid: ago(hours: 5), .onTheWay: ago(hours: 3.5), .onSite: ago(hours: 3),
                        .workDone: ago(minutes: 20)]),
        Mission(id: 47, service: .climatisation, commune: "Bandal", status: .disputed,
                payment: .blocked, amount: Money(6_000, .usd), providerName: "Rodrigue T.",
                when: ago(days: 1)),
        Mission(id: 44, service: .jardinage, commune: "Ngaliema", status: .disputed,
                payment: .blocked, amount: Money(30_000, .cdf), providerName: "Patrick B.",
                when: ago(days: 4)),
        Mission(id: 53, service: .electricite, commune: "Ngaliema", status: .pending,
                payment: .none, when: ago(minutes: 30)),
        Mission(id: 54, service: .climatisation, commune: "Lingwala", status: .pending,
                payment: .none, diagnosticOffers: 3, when: ago(minutes: 25), detail: "Climatiseur qui coule",
                wanted: "Aujourd'hui"),
        Mission(id: 41, service: .plomberie, commune: "Gombe", status: .completed,
                payment: .released, amount: Money(4_500, .usd), providerName: "Jean M.",
                when: ago(days: 2), rated: true, providerRating: 4.8, providerReviews: 92),
        Mission(id: 38, service: .nettoyage, commune: "Limete", status: .completed,
                payment: .released, amount: Money(25_000, .cdf), providerName: "Prisca K.",
                when: ago(days: 6), rated: true, providerRating: 4.9, providerReviews: 212),
        Mission(id: 33, service: .electricite, commune: "Limete", status: .completed,
                payment: .released, amount: Money(18_000, .cdf), providerName: "Alain L.",
                when: ago(days: 12), providerRating: 4.6, providerReviews: 58),
    ]

    private lazy var sampleMovements: [Movement] = [
        Movement(kind: .payment, label: "Plomberie · Gombe", amount: Money(-500, .usd),
                 when: ago(hours: 1), state: .secured),
        Movement(kind: .refund, label: "Visite annulée", amount: Money(10_000, .cdf),
                 when: ago(days: 1), state: .refunded),
        Movement(kind: .release, label: "Plomberie · Gombe", amount: Money(-4_500, .usd),
                 when: ago(days: 2), state: .released),
        Movement(kind: .release, label: "Nettoyage · Limete", amount: Money(-25_000, .cdf),
                 when: ago(days: 6), state: .released),
    ]

    private lazy var disputes: [Int: Dispute] = [
        47: Dispute(missionId: 47, reason: .badWork, text: "Le climatiseur coule encore dans la chambre.",
                    photos: 2, openedAt: ago(hours: 20),
                    providerReply: "Je peux repasser demain matin.", providerRepliedAt: ago(hours: 17)),
        44: Dispute(missionId: 44, reason: .notFinished, text: "La haie du fond n'a pas été taillée.",
                    photos: 1, openedAt: ago(days: 3), outcome: .refund, decidedAt: ago(hours: 2),
                    clientAmount: Money(30_000, .cdf), providerAmount: Money(0, .cdf),
                    contestUntil: ago(hours: 2).addingTimeInterval(3 * 86_400)),
    ]

    /// Le prochain jour de la semaine (1 = dimanche … 7 = samedi) à cette heure.
    private func next(weekday: Int, hour: Int) -> Date {
        let calendar = Calendar(identifier: .gregorian)
        let today = calendar.component(.weekday, from: now)
        var days = (weekday - today + 7) % 7
        if days == 0 { days = 7 }
        let day = calendar.date(byAdding: .day, value: days, to: now)!
        return calendar.date(bySettingHour: hour, minute: 0, second: 0, of: day)!
    }

    private lazy var quotesByMission: [Int: [Quote]] = [
        52: [
            quote(521, "Prisca K.", "PK", 0x494C95, 4.9, 128, Money(25_000, .cdf), next(weekday: 7, hour: 9),
                  lines: [
                      QuoteDraftLine(description: "Main d'œuvre, 3 pièces", quantityHundredths: nil, unitPrice: Money(18_000, .cdf)),
                      QuoteDraftLine(description: "Produits d'entretien", quantityHundredths: 200, unitPrice: Money(2_500, .cdf)),
                      QuoteDraftLine(description: "Déplacement", quantityHundredths: nil, unitPrice: Money(2_000, .cdf)),
                  ]),
            quote(522, "Joël M.", "JM", 0x1E7A5C, 4.7, 64, Money(22_000, .cdf), next(weekday: 7, hour: 10),
                  lines: [
                      QuoteDraftLine(description: "Main d'œuvre", quantityHundredths: nil, unitPrice: Money(17_000, .cdf)),
                      QuoteDraftLine(description: "Produits d'entretien", quantityHundredths: nil, unitPrice: Money(5_000, .cdf)),
                  ]),
            quote(523, "Aline L.", "AL", 0xC98200, 4.6, 31, Money(28_000, .cdf), next(weekday: 7, hour: 8)),
        ],
    ]

    /// Captures de la CI : compte sans mission, ou demande sans devis encore.
    private var demoNoMissions = false
    private var demoNoProviderWork = false
    private var demoNoQuotes = false
    /// Capture « notifications-offline » : le réseau manque.
    private var demoOffline = false
    private var demoMaintenance = false

    func missions() async throws -> [Mission] {
        if demoNoMissions { return [] }
        return (requested[activePhone] ?? []) + (isSample ? sampleMissions.map(diagnosticView) : [])
    }

    /// Démonstration : aucune notification (la cloche vient du serveur).
    func notifications(before: Int?) async throws -> NotificationPage {
        if demoOffline { throw NexisRefusal(code: "offline") }
        return .empty
    }

    func markNotificationRead(id: Int) async throws -> AppNotification {
        throw NexisRefusal(code: "notification_not_found")
    }

    func movements() async throws -> [Movement] {
        isSample ? sampleMovements : []
    }

    /// Fictif : « Peinture » et « Déménagement » montrent seulement comment
    /// un service tout juste approuvé apparaît.
    func serviceCatalog() async throws -> [CatalogService] {
        [
            CatalogService(id: "plomberie", baseName: "Plomberie", color: 0x0350E6,
                           service: .plomberie, lastRequested: isSample ? ago(days: 2) : nil,
                           specialties: Self.demoPlumbing,
                           category: "Maison"),
            CatalogService(id: "nettoyage", baseName: "Nettoyage", color: 0x1E8A4C,
                           service: .nettoyage, lastRequested: isSample ? ago(days: 6) : nil,
                           category: "Maison"),
            CatalogService(id: "electricite", baseName: "Électricité", color: 0xC98200,
                           service: .electricite, recommended: true,
                           category: "Maison"),
            CatalogService(id: "climatisation", baseName: "Climatisation", color: 0x0A84D6,
                           service: .climatisation,
                           category: "Maison"),
            CatalogService(id: "informatique", baseName: "Informatique", color: 0x021937,
                           service: .informatique, specialties: Self.demoComputing,
                           category: "Digital"),
            CatalogService(id: "peinture", baseName: "Peinture", color: 0xB4531A,
                           translations: ["en": "Painting", "ln": "Kopakola langi"],
                           isNew: true,
                           category: "Maison"),
            CatalogService(id: "coiffure", baseName: "Coiffure", color: 0xC2416B,
                           service: .coiffure,
                           category: "Beauté"),
            CatalogService(id: "graphisme", baseName: "Graphisme", color: 0x494C95,
                           service: .graphisme,
                           category: "Digital"),
            CatalogService(id: "jardinage", baseName: "Jardinage", color: 0x4F8A10,
                           service: .jardinage,
                           category: "Maison"),
            CatalogService(id: "demenagement", baseName: "Déménagement", color: 0x2B6CB0,
                           translations: ["en": "Moving", "ln": "Kokende kofanda esika mosusu"],
                           isNew: true,
                           category: "Maison"),
        ]
    }

    /// Aperçu : quelques spécialités du catalogue proposé, pour montrer le
    /// parcours (sur place seulement, ou sur place et à distance) et une
    /// fiche « i ».
    static let demoPlumbing = [
        CatalogSpecialty(code: "fuites", names: ["fr": "Recherche et réparation de fuites",
                                                 "en": "Leak detection and repair",
                                                 "ln": "Koluka mpe kobongisa esika mai ebimi"],
                         modes: [.onSite], sheet: DemoRepository.demoLeakSheet),
        CatalogSpecialty(code: "debouchage", names: ["fr": "Débouchage de canalisations",
                                                     "en": "Drain unblocking",
                                                     "ln": "Kofungola bapipe ekangami"],
                         modes: [.onSite]),
    ]
    static let demoComputing = [
        CatalogSpecialty(code: "depannage_logiciel", names: ["fr": "Dépannage logiciel d’ordinateurs",
                                                             "en": "Computer software troubleshooting"],
                         modes: [.onSite, .remote]),
        CatalogSpecialty(code: "depannage_materiel", names: ["fr": "Dépannage matériel d’ordinateurs",
                                                             "en": "Computer hardware repair"],
                         modes: [.onSite]),
    ]
    /// Fiche relue (docs/fiches_specialites.json), en français et en anglais.
    static let demoLeakSheet = SpecialtySheet(version: "2026-12-04.3", texts: [
        "fr": SheetText(
            description: "De l’eau s’échappe d’un tuyau, d’un raccord ou d’un équipement de plomberie. "
                + "Le prestataire cherche l’origine de la fuite et vous propose une réparation adaptée.",
            included: ["Repérage du point de fuite sur une installation accessible",
                       "Réparation localisée du raccord ou du tuyau selon le diagnostic"],
            excluded: ["Débouchage d’une évacuation",
                       "Recherche d’une fuite encastrée nécessitant une ouverture importante sans accord préalable"]),
        "en": SheetText(
            description: "Water is leaking from a pipe, fitting or plumbing fixture. "
                + "The provider finds the source and recommends a suitable repair.",
            included: ["Find the source of the leak on accessible plumbing",
                       "Repair the affected fitting or pipe section as indicated by the assessment"],
            excluded: ["Clear a blocked drain",
                       "Investigate a concealed leak that requires major opening-up work without prior agreement"]),
    ])

    func requestService(_ draft: ServiceRequestDraft) async throws {
        let detail = draft.description.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let item = try await serviceCatalog().first(where: { $0.id == draft.service.id }),
              communes.contains(draft.commune), (10...500).contains(detail.count),
              draft.isComplete else {
            throw InvalidRequest()
        }
        let commune = draft.commune
        let mission = Mission(id: nextRequestId, service: item.service ?? .autre,
                              catalogService: item, commune: commune, status: .pending,
                              payment: .none, when: .now, detail: detail)
        nextRequestId += 1
        requested[activePhone, default: []].insert(mission, at: 0)
    }

    /// Aperçu : la demande n'est envoyée nulle part.
    func sendFreeRequest(title: String, text: String, key: String) async throws {}
    func reportMissingSpecialty(service: CatalogService, specialty: String, text: String, key: String) async throws {}

    // MARK: Profil et compte

    let providerTermsVersion = DateComponents(
        calendar: Calendar(identifier: .gregorian), year: 2026, month: 11, day: 20
    ).date!

    func updateProfile(firstName: String, lastName: String, commune: String) async throws -> Profile {
        let first = firstName.trimmingCharacters(in: .whitespacesAndNewlines)
        let last = lastName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !first.isEmpty, first.count <= 60, !last.isEmpty, last.count <= 60,
              communes.contains(commune) else { throw NexisRefusal(code: "profile_invalid") }
        let current = try await profile()
        let updated = Profile(firstName: first, lastName: last, phone: current.phone, commune: commune,
                              providerStatus: current.providerStatus, termsVersion: current.termsVersion)
        store(updated)
        return updated
    }

    private lazy var sampleDevices: [AppDevice] = [
        AppDevice(id: 1, label: "iPhone 12", platform: .ios, addedAt: ago(days: 58), lastSeenAt: now,
                  moneyUnlockedAt: ago(days: 58), isCurrent: true),
        AppDevice(id: 2, label: "Tecno Spark 10", platform: .android, addedAt: ago(hours: 20),
                  lastSeenAt: ago(hours: 3), moneyUnlockedAt: ago(hours: 20).addingTimeInterval(72 * 3600),
                  isCurrent: false),
    ]

    func devices() async throws -> [AppDevice] {
        guard isSample else {
            return [AppDevice(id: 1, label: "iPhone", platform: .ios, addedAt: now, lastSeenAt: now,
                              moneyUnlockedAt: now, isCurrent: true)]
        }
        return sampleDevices
    }

    func signOutDevice(id: Int) async throws {
        guard let device = try await devices().first(where: { $0.id == id }) else {
            throw NexisRefusal(code: "device_not_found")
        }
        guard !device.isCurrent else { throw NexisRefusal(code: "use_sign_out") }
        sampleDevices.removeAll { $0.id == id }
    }

    func legalDocuments() async throws -> [LegalDocument] {
        let profile = try await profile()
        var documents = [LegalDocument(key: .cgu, version: signupTermsVersion,
                                       acceptedAt: profile.termsVersion.map { _ in signupTermsVersion })]
        if profile.providerStatus != nil {
            documents.append(LegalDocument(key: .providerTerms, version: providerTermsVersion,
                                           acceptedAt: providerTermsAcceptedAt ?? providerTermsVersion))
        }
        return documents
    }

    private var providerTermsAcceptedAt: Date?

    /// Aperçu : aucune version n'est publiée, donc pas de texte.
    func legalText(_ key: LegalDocumentKey) async throws -> LegalText {
        LegalText(key: key, version: {
            switch key {
            case .cgu: return signupTermsVersion
            case .providerTerms: return providerTermsVersion
            case .orgTerms: return orgTermsVersion
            }
        }(), text: nil)
    }

    private var chosenServices: [String] = []
    private var sentPortfolio = Portfolio()
    private var pendingPortfolioRequest: PortfolioRequest?

    func applyAsProvider(services: [String], communes chosen: [String], identity: IdentityCapture,
                         portfolio: Portfolio, acceptedTermsVersion: Date?) async throws {
        let current = try await profile()
        let catalog = Set(try await serviceCatalog().map(\.id))
        guard current.providerStatus == nil,
              !services.isEmpty, services.count <= 50, Set(services).isSubset(of: catalog),
              !chosen.isEmpty, chosen.count <= 50, Set(chosen).isSubset(of: Set(communes)),
              identity.isComplete,
              portfolio.isValid(services: Set(services)),
              acceptedTermsVersion == providerTermsVersion
        else { throw NexisRefusal(code: "provider_application_invalid") }
        // Aperçu : le recto, le verso et la vidéo ne sont gardés nulle part ;
        // les preuves restent en mémoire, sur ce téléphone.
        try await Task.sleep(for: .seconds(1))
        providerTermsAcceptedAt = .now
        chosenServices = services
        sentPortfolio = portfolio.resubmitted(over: Portfolio())
        store(Profile(firstName: current.firstName, lastName: current.lastName, phone: current.phone,
                      commune: current.commune, providerStatus: .pending, termsVersion: current.termsVersion))
    }

    func providerServices() async throws -> [String] { chosenServices }

    func portfolio() async throws -> Portfolio { sentPortfolio }

    func portfolioRequest() async throws -> PortfolioRequest? { pendingPortfolioRequest }

    func sendPortfolio(_ portfolio: Portfolio) async throws {
        guard try await profile().providerStatus != nil, portfolio.isValid(services: Set(chosenServices)) else {
            throw NexisRefusal(code: "portfolio_invalid")
        }
        guard Portfolio.isEditable(status: try await profile().providerStatus, requested: pendingPortfolioRequest != nil) else {
            throw NexisRefusal(code: "portfolio_locked")
        }
        try await Task.sleep(for: .seconds(1))
        sentPortfolio = portfolio.resubmitted(over: sentPortfolio)
        pendingPortfolioRequest = nil
    }

    /// Démonstration et tests : la décision de l'équipe sur un service.
    func demoReview(serviceId: String, _ review: ProofReview) {
        sentPortfolio.works = sentPortfolio.works.map { work in
            var reviewed = work
            if work.serviceId == serviceId { reviewed.review = review }
            return reviewed
        }
    }

    /// Démonstration et tests : l'équipe a vérifié les diplômes.
    func demoVerifyCertificates() {
        sentPortfolio.certificatesVerified = !sentPortfolio.certificates.isEmpty
    }

    /// Démonstration et tests : l'équipe a accepté le prestataire.
    func demoVerifyProvider() {
        let current = registered[activePhone] ?? sampleProfile
        store(Profile(firstName: current.firstName, lastName: current.lastName, phone: current.phone,
                      commune: current.commune, providerStatus: .verified, termsVersion: current.termsVersion))
    }

    /// Démonstration et tests : l'équipe demande des preuves.
    func demoAskPortfolio(services: [String]) {
        pendingPortfolioRequest = PortfolioRequest(services: services, askedAt: .now)
    }

    // MARK: Client : devis, paiement, suivi, litige

    func mission(_ id: Int) async throws -> Mission {
        guard let found = try await missions().first(where: { $0.id == id }) else {
            throw NexisRefusal(code: "mission_not_found")
        }
        return found
    }

    func quotes(missionId: Int) async throws -> [Quote] {
        if demoNoQuotes { return [] }
        if let quote = diagnosticQuote(missionId) { return [quote] }
        return (quotesByMission[missionId] ?? []).sorted { $0.rating > $1.rating }
    }

    func providerShowcase(quoteId: Int) async throws -> ProviderShowcase? {
        demoPortfolios[quoteId]?.showcase
    }

    /// Ce que l'équipe a reçu de Prisca et de Joël : un service approuvé, un
    /// refusé, un en attente. Seul l'approuvé arrive chez le client ; les
    /// diplômes ne quittent jamais l'équipe.
    private lazy var demoPortfolios: [Int: Portfolio] = [
        521: Portfolio(works: [
            WorkProof(serviceId: "nettoyage",
                      photos: ["sparkles", "bubbles.and.sparkles.fill", "sofa.fill"].map { DemoPictures.jpeg(symbol: $0) },
                      note: "Salon et cuisine après travaux, Limete, 2025", review: .approved),
            WorkProof(serviceId: "jardinage", photos: [DemoPictures.jpeg(symbol: "leaf.fill")],
                      note: "", review: .rejected),
        ], certificates: [DemoPictures.jpeg(symbol: "doc.text.fill")], certificatesVerified: true),
        522: Portfolio(works: [
            WorkProof(serviceId: "nettoyage", photos: [DemoPictures.jpeg(symbol: "sparkles")],
                      note: "", review: .pending),
        ]),
    ]

    func payAccounts() async throws -> [PayAccount] {
        [
            PayAccount(mobileOperator: .mpesa, maskedNumber: "+243 81 •• •• 412"),
            PayAccount(mobileOperator: .orange, maskedNumber: "+243 89 •• •• 207"),
            PayAccount(mobileOperator: .airtel, maskedNumber: nil),
        ]
    }

    private func replace(_ mission: Mission) {
        guard let index = sampleMissions.firstIndex(where: { $0.id == mission.id }) else { return }
        sampleMissions[index] = mission
    }

    func pay(missionId: Int, quoteId: Int, mobileOperator: MobileOperator) async throws -> Mission {
        var mission = try await mission(missionId)
        guard mission.status == .quoted,
              let quote = try await quotes(missionId: missionId).first(where: { $0.id == quoteId }),
              try await payAccounts().contains(where: { $0.mobileOperator == mobileOperator && $0.maskedNumber != nil })
        else { throw NexisRefusal(code: "payment_refused") }
        // Démonstration : l'opérateur accepte après quelques secondes.
        try await Task.sleep(for: .seconds(3))
        mission.status = .confirmed
        mission.payment = .secured
        mission.amount = quote.price
        mission.providerName = quote.providerName
        mission.chosen = quote
        mission.steps = [.paid: .now]
        replace(mission)
        sampleMovements.insert(
            Movement(kind: .payment, label: "\(mission.service.name("fr")) · \(mission.commune)",
                     amount: Money(-quote.price.minorUnits, quote.price.currency),
                     when: .now, state: .secured), at: 0)
        return mission
    }

    func confirmDone(missionId: Int) async throws -> Mission {
        var mission = try await mission(missionId)
        guard mission.status == .awaitingConfirmation, mission.payment == .secured else {
            throw NexisRefusal(code: "mission_not_awaiting_confirmation")
        }
        mission.status = .completed
        mission.payment = .released
        mission.steps[.confirmed] = .now
        replace(mission)
        return mission
    }

    func reviewMission(missionId: Int, rating: Int, comment: String) async throws -> Mission {
        var mission = try await mission(missionId)
        guard mission.status == .completed, !mission.rated,
              (1...5).contains(rating), comment.count <= 500 else {
            throw NexisRefusal(code: "review_not_allowed")
        }
        mission.rated = true
        replace(mission)
        return mission
    }

    func dispute(missionId: Int) async throws -> Dispute? { disputes[missionId] }

    func reportProblem(missionId: Int, reason: DisputeReason, text: String) async throws -> Dispute {
        var mission = try await mission(missionId)
        let words = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard [.confirmed, .inProgress, .awaitingConfirmation].contains(mission.status),
              mission.payment == .secured, !words.isEmpty, words.count <= 500 else {
            throw NexisRefusal(code: "dispute_not_allowed")
        }
        let dispute = Dispute(missionId: missionId, reason: reason, text: words,
                              photos: 0, openedAt: .now)
        disputes[missionId] = dispute
        mission.status = .disputed
        mission.payment = .blocked
        replace(mission)
        return dispute
    }

    // MARK: Espace prestataire (fictif)

    private var inService = true

    /// Code de présence de la cliente dans l'aperçu. Sur le vrai serveur, il
    /// n'est donné qu'au client et n'est jamais enregistré.
    static let demoPresenceCode = "2580"

    private lazy var requests: [ProviderRequest] = [
        ProviderRequest(missionId: 71, service: .nettoyage, commune: "Limete",
                        summary: "Samedi matin · 3 pièces",
                        description: "Appartement de 3 pièces, cuisine et salle de bain comprises. Produits à apporter.",
                        wanted: "Samedi matin", photos: 3, receivedAt: ago(minutes: 3),
                        slotChoices: [next(weekday: 7, hour: 8), next(weekday: 7, hour: 9),
                                      next(weekday: 7, hour: 10)]),
        ProviderRequest(missionId: 72, service: .jardinage, commune: "Ngaliema",
                        summary: "Dimanche · petit jardin",
                        description: "Petit jardin devant la maison : tondre et tailler la haie.",
                        wanted: "Dimanche", photos: 1, receivedAt: ago(minutes: 12),
                        slotChoices: [next(weekday: 1, hour: 9), next(weekday: 1, hour: 14)]),
        ProviderRequest(missionId: 73, service: .plomberie, commune: "Gombe",
                        summary: "Aujourd'hui · fuite sous l'évier",
                        description: "L'eau coule sous l'évier de la cuisine depuis ce matin.",
                        wanted: "Aujourd'hui", photos: 2, receivedAt: ago(minutes: 6),
                        slotChoices: [next(weekday: 2, hour: 9), next(weekday: 2, hour: 14)],
                        diagnostic: RequestDiagnostic(policy: .required)),
    ]

    private lazy var jobs: [ProviderJob] = [
        ProviderJob(missionId: 61, service: .nettoyage, commune: "Limete", clientName: "Esther M.",
                    clientInitials: "EM", clientColor: 0xC2416B,
                    place: "Limete, 7e rue · près de l'école", amount: Money(25_000, .cdf),
                    steps: [.clientPaid: ago(minutes: 40), .leftHome: ago(minutes: 12)],
                    sharing: true),
        ProviderJob(missionId: 62, service: .electricite, commune: "Kintambo", clientName: "David L.",
                    clientInitials: "DL", clientColor: 0x494C95,
                    place: "Kintambo, avenue Kasa-Vubu 18", amount: Money(14_300, .cdf),
                    steps: [.clientPaid: ago(minutes: 15)],
                    diagnostic: JobDiagnostic(fee: Money(14_300, .cdf))),
    ]

    func providerHome() async throws -> ProviderHome {
        let securedFrancs = jobs
            .filter { $0.releasedAt == nil && $0.amount.currency == .cdf }
            .reduce(0) { $0 + $1.amount.minorUnits }
        return ProviderHome(inService: inService, communes: ["Limete", "Gombe"],
                            available: Money(120_000, .cdf), secured: Money(securedFrancs, .cdf),
                            requests: demoNoProviderWork ? [] : requests,
                            jobs: demoNoProviderWork ? [] : jobs)
    }

    func setInService(_ value: Bool) async throws { inService = value }

    func providerRequest(missionId: Int) async throws -> ProviderRequest {
        guard let request = requests.first(where: { $0.missionId == missionId }) else {
            throw NexisRefusal(code: "mission_not_open")
        }
        return request
    }

    func previewQuote(missionId: Int, draft: QuoteDraft) async throws -> QuotePreview {
        try checkDiagnostic(try await providerRequest(missionId: missionId), draft)
        return try DemoQuoteMath.preview(draft)
    }

    func sendQuote(missionId: Int, draft: QuoteDraft) async throws {
        guard let index = requests.firstIndex(where: { $0.missionId == missionId }) else {
            throw NexisRefusal(code: "mission_not_open")
        }
        guard !requests[index].quoted else { throw NexisRefusal(code: "quote_already_sent") }
        try checkDiagnostic(requests[index], draft)
        _ = try DemoQuoteMath.preview(draft)
        guard draft.slot > .now else { throw NexisRefusal(code: "slot_in_the_past") }
        // Le constat part avec ce premier devis : une correction ne le redonne pas.
        let reported = requests[index].diagnostic?.needsFindings == true
        var sent = draft
        sent.findings = nil
        requests[index].quoted = true
        requests[index].sentQuote = SentQuote(number: 1, version: 1, draft: sent)
        requests[index].diagnostic?.needsFindings = false
        if reported, var job = jobs.first(where: { $0.missionId == missionId }) {
            job.steps[.finished] = .now
            save(job)
        }
    }

    func reviseQuote(missionId: Int, draft: QuoteDraft) async throws {
        guard let index = requests.firstIndex(where: { $0.missionId == missionId }) else {
            throw NexisRefusal(code: "mission_not_open")
        }
        guard let sent = requests[index].sentQuote else { throw NexisRefusal(code: "quote_not_revisable") }
        try checkDiagnostic(requests[index], draft)
        guard sent.version < 5 else { throw NexisRefusal(code: "quote_versions_exhausted") }
        _ = try DemoQuoteMath.preview(draft)
        guard draft.slot > .now else { throw NexisRefusal(code: "slot_in_the_past") }
        requests[index].sentQuote = SentQuote(number: sent.number, version: sent.version + 1, draft: draft)
    }

    func providerJob(missionId: Int) async throws -> ProviderJob {
        guard let job = jobs.first(where: { $0.missionId == missionId }) else {
            throw NexisRefusal(code: "mission_not_found")
        }
        return job
    }

    @discardableResult
    private func save(_ job: ProviderJob) -> ProviderJob {
        if let index = jobs.firstIndex(where: { $0.missionId == job.missionId }) { jobs[index] = job }
        return job
    }

    func setSharing(missionId: Int, _ value: Bool) async throws -> ProviderJob {
        var job = try await providerJob(missionId: missionId)
        job.sharing = value
        return save(job)
    }

    func leaveForJob(missionId: Int) async throws -> ProviderJob {
        var job = try await providerJob(missionId: missionId)
        guard job.steps[.leftHome] == nil else { return job }
        job.steps[.leftHome] = .now
        return save(job)
    }

    func signalArrival(missionId: Int) async throws -> ProviderJob {
        var job = try await providerJob(missionId: missionId)
        guard job.steps[.leftHome] != nil else { throw NexisRefusal(code: "not_on_the_way") }
        job.arrivalSignaled = true
        return save(job)
    }

    func enterPresenceCode(missionId: Int, code: String) async throws -> PresenceResult {
        var job = try await providerJob(missionId: missionId)
        if job.steps[.arrived] != nil { return .confirmed }
        guard job.arrivalSignaled else { throw NexisRefusal(code: "arrival_not_signaled") }
        guard job.codeAttemptsLeft > 0 else { return .locked }
        guard code.trimmingCharacters(in: .whitespaces) == Self.demoPresenceCode else {
            job.codeAttemptsLeft -= 1
            save(job)
            return job.codeAttemptsLeft == 0 ? .locked : .wrongCode
        }
        job.steps[.arrived] = .now
        save(job.diagnostic == nil ? job : diagnosticStarted(job))
        return .confirmed
    }

    func finishJob(missionId: Int) async throws -> ProviderJob {
        var job = try await providerJob(missionId: missionId)
        guard job.diagnostic == nil else { throw NexisRefusal(code: "diagnostic_not_a_job") }
        guard job.steps[.arrived] != nil else { throw NexisRefusal(code: "arrival_not_confirmed") }
        guard job.steps[.finished] == nil else { return job }
        job.steps[.finished] = .now
        return save(job)
    }

    // MARK: - Diagnostic (fictif, mêmes règles que backend/app/diagnostic.py)

    private var myDiagnostic: DiagnosticChoice? = .paid(Money(500, .usd))
    /// Le diagnostic choisi par le client de l'aperçu, et quand.
    private var demoBookings: [Int: (offer: DiagnosticOffer, at: Date)] = [:]
    /// Captures de la CI : l'heure du diagnostic arrêtée sur l'état montré.
    private var frozenDiagnostic: Date?
    private var diagnosticNow: Date { frozenDiagnostic ?? clock() }

    /// Les prix en francs ou en dollars des diagnostics payés, sans les remboursés.
    private func paidBookings(_ currency: Currency) -> [(fee: Int, at: Date)] {
        demoBookings.compactMap { id, booking in
            guard let fee = booking.offer.fee, fee.currency == currency,
                  sampleMissions.first(where: { $0.id == id })?.payment != .refunded else { return nil }
            return (fee.minorUnits, booking.at)
        }
    }

    private func diagnosticPaid(_ currency: Currency) -> Int {
        paidBookings(currency).reduce(0) { $0 + $1.fee }
    }

    /// La part encore gardée par NexisHub : payée, diagnostic pas fait.
    private func diagnosticHeld(_ currency: Currency) -> Int {
        paidBookings(currency)
            .filter { diagnosticNow < $0.at.addingTimeInterval(DiagnosticStory.doneAfter) }
            .reduce(0) { $0 + $1.fee }
    }

    func diagnosticChoice() async throws -> DiagnosticChoice? { myDiagnostic }

    func setDiagnosticChoice(_ choice: DiagnosticChoice) async throws {
        if case .paid(let fee) = choice, !DiagnosticRules.allows(fee) { throw NexisRefusal(code: "diagnostic_fee_invalid") }
        myDiagnostic = choice
    }

    func diagnosticFee(missionId: Int) async throws -> Money? {
        _ = try await providerRequest(missionId: missionId)
        guard case .paid(let fee)? = myDiagnostic else { return nil }
        return DemoDiagnosticMath.inFrancs(fee)
    }

    func offerDiagnostic(missionId: Int) async throws {
        guard let index = requests.firstIndex(where: { $0.missionId == missionId }),
              let asked = requests[index].diagnostic else { throw NexisRefusal(code: "diagnostic_not_expected") }
        guard myDiagnostic != nil else { throw NexisRefusal(code: "diagnostic_choice_required") }
        guard !asked.proposed, !asked.needsFindings, !requests[index].quoted else {
            throw NexisRefusal(code: "diagnostic_already_offered")
        }
        requests[index].diagnostic?.proposed = true
    }

    /// Un devis respecte-t-il le diagnostic de la demande ?
    private func checkDiagnostic(_ request: ProviderRequest, _ draft: QuoteDraft) throws {
        guard request.quoteOpen else { throw NexisRefusal(code: "diagnostic_required") }
        if request.diagnostic?.needsFindings == true {
            guard let findings = draft.findings, DiagnosticRules.findings(findings) != nil else {
                throw NexisRefusal(code: "diagnostic_findings_invalid")
            }
        } else if draft.findings != nil {
            throw NexisRefusal(code: "diagnostic_findings_not_expected")
        }
    }

    /// Arrivée confirmée : le diagnostic est payé, et le devis s'ouvre.
    private func diagnosticStarted(_ job: ProviderJob) -> ProviderJob {
        requests.insert(
            ProviderRequest(missionId: job.missionId, service: job.service, commune: job.commune,
                            summary: "Panne dans le salon",
                            description: "Les prises du salon ne marchent plus depuis hier soir.",
                            wanted: "Cette semaine", photos: 1, receivedAt: ago(minutes: 50),
                            slotChoices: [next(weekday: 2, hour: 9), next(weekday: 3, hour: 9)],
                            diagnostic: RequestDiagnostic(policy: .required, needsFindings: true)), at: 0)
        var started = job
        started.amount = Money(0, job.amount.currency)
        started.diagnostic?.paidOut = job.diagnostic?.fee != nil
        return started
    }

    private lazy var demoDiagnosticOffers: [DiagnosticOffer] = {
        let until = ago(minutes: 10).addingTimeInterval(72 * 3600)
        return [
            DiagnosticOffer(id: 541, providerName: "Rodrigue T.", initials: "RT", avatarColor: 0x1E7A5C,
                            rating: 4.9, reviews: 87, fee: Money(14_300, .cdf), validUntil: until),
            DiagnosticOffer(id: 542, providerName: "Blaise N.", initials: "BN", avatarColor: 0x494C95,
                            rating: 4.7, reviews: 45, fee: nil, validUntil: until),
            DiagnosticOffer(id: 543, providerName: "Mireille S.", initials: "MS", avatarColor: 0xC2416B,
                            rating: 4.6, reviews: 29, fee: Money(22_800, .cdf), validUntil: until),
        ]
    }()

    func diagnosticOffers(missionId: Int) async throws -> [DiagnosticOffer] {
        let mission = try await mission(missionId)
        return mission.diagnosticOffers == nil || mission.status != .pending ? [] : demoDiagnosticOffers
    }

    func chooseDiagnostic(missionId: Int, offerId: Int, mobileOperator: MobileOperator?) async throws -> Mission {
        guard let offer = try await diagnosticOffers(missionId: missionId).first(where: { $0.id == offerId }) else {
            throw NexisRefusal(code: "diagnostic_offer_closed")
        }
        if offer.fee != nil {
            guard try await payAccounts().contains(where: { $0.mobileOperator == mobileOperator && $0.maskedNumber != nil })
            else { throw NexisRefusal(code: "payment_refused") }
            // Démonstration : l'opérateur accepte après quelques secondes.
            try await Task.sleep(for: .seconds(3))
            guard demoBookings[missionId] == nil else { throw NexisRefusal(code: "diagnostic_offer_closed") }
        }
        guard var mission = sampleMissions.first(where: { $0.id == missionId }) else {
            throw NexisRefusal(code: "mission_not_found")
        }
        demoBookings[missionId] = (offer, clock())
        if let fee = offer.fee {
            sampleMovements.insert(
                Movement(kind: .payment, label: "Diagnostic · \(mission.commune)",
                         amount: Money(-fee.minorUnits, fee.currency), when: clock(), state: .secured), at: 0)
        }
        mission.status = .diagnosticBooked
        mission.providerName = offer.providerName
        replace(mission)
        return diagnosticView(mission)
    }

    func diagnosticBooking(missionId: Int) async throws -> DiagnosticBooking? { demoBooking(missionId) }

    private func demoBooking(_ missionId: Int) -> DiagnosticBooking? {
        guard let (offer, at) = demoBookings[missionId] else { return nil }
        let nowAt = diagnosticNow
        let done = at.addingTimeInterval(DiagnosticStory.doneAfter)
        let report = at.addingTimeInterval(DiagnosticStory.quoteAfter)
        var booking = DiagnosticBooking(offer: offer, chosenAt: at)
        if nowAt >= done { booking.doneAt = done }
        if nowAt >= report {
            booking.reportedAt = report
            booking.findings = "Le tuyau d'évacuation est bouché et le filtre est encrassé. Il faut le déboucher, nettoyer le filtre et remettre du gaz."
        }
        if offer.fee != nil { booking.money = booking.doneAt == nil ? .heldUntilDone : .paidOut }
        return booking
    }

    func endDiagnostic(missionId: Int, end: DiagnosticEnd) async throws -> Mission {
        var mission = try await mission(missionId)
        let open: Set<MissionStatus> = [.diagnosticBooked, .diagnosing, .quoted]
        guard let booking = demoBooking(missionId), open.contains(mission.status) else {
            throw NexisRefusal(code: "diagnostic_not_cancellable")
        }
        guard booking.possibleEnd == end else { throw NexisRefusal(code: "diagnostic_state_changed") }
        let fee = booking.offer.fee
        if end == .cancel, let fee {
            sampleMovements.insert(
                Movement(kind: .refund, label: "Diagnostic · \(mission.commune)", amount: fee,
                         when: clock(), state: .refunded), at: 0)
        }
        mission.status = .cancelled
        mission.amount = fee
        if fee == nil { mission.payment = .none } else { mission.payment = end == .cancel ? .refunded : .released }
        replace(mission)
        return mission
    }

    /// L'état d'une mission de l'aperçu dont le diagnostic est choisi.
    private func diagnosticView(_ base: Mission) -> Mission {
        guard base.status == .diagnosticBooked, let booking = demoBooking(base.id) else { return base }
        var view = base
        if booking.reportedAt != nil {
            view.status = .quoted
            view.quotesCount = 1
            return view
        }
        let fee = booking.offer.fee
        view.amount = fee
        if booking.doneAt != nil { view.status = .diagnosing }
        if fee == nil { view.payment = .none } else { view.payment = booking.doneAt == nil ? .secured : .released }
        return view
    }

    /// Le devis qui suit le diagnostic, une fois envoyé avec le constat.
    private func diagnosticQuote(_ missionId: Int) -> Quote? {
        guard let booking = demoBooking(missionId), let sentAt = booking.reportedAt else { return nil }
        let offer = booking.offer
        return quote(missionId * 10 + 9, offer.providerName, offer.initials, offer.avatarColor, offer.rating,
                     offer.reviews, Money(38_000, .cdf), sentAt.addingTimeInterval(86_400),
                     lines: [
                         QuoteDraftLine(description: "Débouchage et nettoyage", quantityHundredths: nil, unitPrice: Money(20_000, .cdf)),
                         QuoteDraftLine(description: "Recharge de gaz", quantityHundredths: nil, unitPrice: Money(18_000, .cdf)),
                     ])
    }

    // MARK: - Espace entreprise (démonstration)

    let orgTermsVersion = DateComponents(
        calendar: Calendar(identifier: .gregorian), year: 2026, month: 11, day: 27
    ).date!

    private var orgsByPhone: [String: [Organization]] = [:]
    private var invitesByPhone: [String: [OrgInvitation]] = [:]
    private var orgMovementsStore: [Int: [Movement]] = [:]
    private var identitySent = false
    private var nextOrgId = 1
    private var nextMemberId = 100
    private var nextNumberId = 10

    private var orgs: [Organization] {
        get { orgsByPhone[activePhone] ?? [] }
        set { orgsByPhone[activePhone] = newValue }
    }

    private var invites: [OrgInvitation] {
        get { invitesByPhone[activePhone] ?? [] }
        set { invitesByPhone[activePhone] = newValue }
    }

    func organizations() async throws -> [Organization] { orgs }

    func organization(id: Int) async throws -> Organization {
        guard let org = orgs.first(where: { $0.id == id }) else {
            throw NexisRefusal(code: "organization_not_found")
        }
        return org
    }

    private func change(_ id: Int, _ edit: (inout Organization) throws -> Void) throws {
        guard let index = orgs.firstIndex(where: { $0.id == id }) else {
            throw NexisRefusal(code: "organization_not_found")
        }
        var org = orgs[index]
        try edit(&org)
        orgs[index] = org
    }

    func createOrganization(_ draft: OrgDraft, acceptedTermsVersion: Date?,
                            identity: IdentityCapture?) async throws -> Organization {
        let me = try await profile()
        guard draft.step1Ready, draft.step3Ready,
              let commune = draft.commune, communes.contains(commune),
              let form = draft.form, let activity = draft.activity,
              acceptedTermsVersion == orgTermsVersion
        else { throw NexisRefusal(code: "organization_invalid") }
        // Une personne déjà vérifiée n'est jamais revérifiée ; sinon, il faut
        // la pièce et la vidéo, ou une vérification déjà envoyée.
        if draft.representativeIsMe {
            guard me.isIdentityVerified || identitySent || identity?.isComplete == true else {
                throw NexisRefusal(code: "identity_required")
            }
        } else {
            guard DrcPhone.parse(draft.representativePhone).isValid else {
                throw NexisRefusal(code: "organization_invalid")
            }
        }
        try await Task.sleep(for: .seconds(1))
        if draft.representativeIsMe, !me.isIdentityVerified, identity?.isComplete == true {
            identitySent = true
        }
        let name = draft.name.trimmingCharacters(in: .whitespaces)
        let formName = form.rawValue.uppercased()
        let withForm = ["SARL", "SARLU", "SA"].contains(formName) && !name.uppercased().hasSuffix(formName)
        let fullName = withForm ? "\(name) \(formName)" : name
        let myName = "\(me.firstName) \(me.lastName)"
        let mine = OrgMember(id: nextMemberId, name: myName, initials: me.initials, color: 0x0A63F0,
                             role: draft.representativeIsMe ? .representative : .manager,
                             status: me.isIdentityVerified ? .verified : .toVerify, isMe: true)
        nextMemberId += 1
        let org = Organization(
            id: nextOrgId, name: fullName, shortName: Organization.shortName(of: fullName), rccm: draft.rccm,
            activity: activity, status: .reviewing, myRole: mine.role, sentAt: .now,
            documents: OrgDocKind.allCases.map { OrgDocument(kind: $0, state: .received) },
            members: [mine],
            representative: draft.representativeIsMe ? myName : draft.representativePhone,
            email: draft.email.trimmingCharacters(in: .whitespaces))
        nextOrgId += 1
        orgs.append(org)
        return org
    }

    func replaceDocument(orgId: Int, kind: OrgDocKind) async throws {
        try await Task.sleep(for: .seconds(1))
        try change(orgId) { org in
            guard org.status == .correction,
                  let index = org.documents.firstIndex(where: { $0.kind == kind && $0.state == .toRedo }) else {
                throw NexisRefusal(code: "document_not_requested")
            }
            org.documents[index].state = .received
            org.status = .reviewing
            org.correctionNote = nil
        }
    }

    func orgMissions(orgId: Int) async throws -> [Mission] {
        let org = try await organization(id: orgId)
        guard org.isOpen else { return [] }
        let calendar = Calendar.current
        let today = calendar.date(bySettingHour: 15, minute: 0, second: 0, of: now) ?? now
        let tomorrow = calendar.date(bySettingHour: 9, minute: 0, second: 0,
                                     of: now.addingTimeInterval(86_400)) ?? now
        return [
            Mission(id: 91, service: .electricite, commune: "Gombe", status: .inProgress,
                    payment: .secured, amount: Money(45_000, .cdf), providerName: "Jean Kalala", when: today),
            Mission(id: 92, service: .electricite, commune: "Limete", status: .confirmed,
                    payment: .secured, amount: Money(30_000, .cdf), providerName: "Jean Kalala", when: tomorrow),
            Mission(id: 93, service: .plomberie, commune: "Gombe", status: .completed,
                    payment: .released, amount: Money(180_000, .cdf), providerName: "Patrick Mavungu",
                    when: ago(days: 2)),
        ]
    }

    func orgMovements(orgId: Int) async throws -> [Movement] {
        let org = try await organization(id: orgId)
        guard org.isOpen, org.myRole.can(.seeBalance) else { return [] }
        if let stored = orgMovementsStore[orgId] { return stored }
        return [
            Movement(kind: .release, label: "Électricité · Gombe", amount: Money(180_000, .cdf),
                     when: ago(days: 1), state: .released),
            Movement(kind: .withdrawal, label: "Retrait Airtel Money", amount: Money(-500_000, .cdf),
                     when: ago(days: 3), state: .none),
            Movement(kind: .release, label: "Prises · Limete", amount: Money(95_000, .cdf),
                     when: ago(days: 4), state: .released),
        ]
    }

    func inviteMember(orgId: Int, phone: String, role: OrgRole) async throws {
        let digits = DrcPhone.parse(phone)
        let label = "+243 \(digits.formatted)"
        try await Task.sleep(for: .milliseconds(800))
        let memberId = nextMemberId
        try change(orgId) { org in
            guard org.isOpen, org.myRole.can(.manageMembers), digits.isValid, OrgRole.invitable.contains(role),
                  !org.members.contains(where: { $0.name == label })
            else { throw NexisRefusal(code: "invitation_refused") }
            org.members.append(OrgMember(id: memberId, name: label, initials: "+",
                                         color: 0x5B667A, role: role, status: .invited))
        }
        nextMemberId += 1
    }

    func invitations() async throws -> [OrgInvitation] { invites }

    func answerInvitation(id: Int, accept: Bool) async throws {
        guard let invitation = invites.first(where: { $0.id == id }) else {
            throw NexisRefusal(code: "invitation_not_found")
        }
        try await Task.sleep(for: .milliseconds(800))
        invites.removeAll { $0.id == id }
        guard accept else { return }
        let me = try await profile()
        let member = OrgMember(id: nextMemberId, name: "\(me.firstName) \(me.lastName)", initials: me.initials,
                               color: 0x0A63F0, role: invitation.role,
                               status: me.isIdentityVerified ? .verified : .toVerify, isMe: true)
        orgs.append(Organization(
            id: nextOrgId, name: invitation.orgName, shortName: Organization.shortName(of: invitation.orgName),
            rccm: "", activity: .provides, status: .open, myRole: invitation.role, sentAt: ago(days: 30),
            documents: OrgDocKind.allCases.map { OrgDocument(kind: $0, state: .received) },
            members: [member],
            wallet: invitation.role.can(.seeBalance) ? orgDemoWallet : .empty,
            representative: invitation.inviterName))
        nextOrgId += 1
        nextMemberId += 1
    }

    func submitIdentity(_ capture: IdentityCapture) async throws {
        let me = try await profile()
        guard !me.isIdentityVerified, capture.isComplete else {
            throw NexisRefusal(code: "identity_not_needed")
        }
        // Aperçu : la pièce et la vidéo ne sont gardées nulle part.
        try await Task.sleep(for: .seconds(1))
        identitySent = true
        for i in orgs.indices {
            for j in orgs[i].members.indices where orgs[i].members[j].isMe {
                orgs[i].members[j].status = .toVerify
            }
        }
    }

    func addWithdrawNumber(orgId: Int, mobileOperator: MobileOperator, number: String) async throws {
        let digits = DrcPhone.parse(number)
        try await Task.sleep(for: .milliseconds(800))
        let numberId = nextNumberId
        try change(orgId) { org in
            guard org.isOpen, org.myRole.can(.manageNumbers), digits.isValid, org.numbers.count < 4,
                  !org.numbers.contains(where: { $0.number == digits.digits })
            else { throw NexisRefusal(code: "number_refused") }
            org.numbers.append(WithdrawNumber(id: numberId, mobileOperator: mobileOperator,
                                              number: digits.digits,
                                              usableAt: Date.now.addingTimeInterval(72 * 3600)))
        }
        nextNumberId += 1
    }

    func requestOrgWithdrawal(orgId: Int, amount: Money, numberId: Int) async throws {
        let org = try await organization(id: orgId)
        guard org.isOpen, org.myRole.can(.withdraw), amount.minorUnits > 0,
              let number = org.numbers.first(where: { $0.id == numberId }), number.isActive(),
              let available = org.wallet.available[amount.currency], available.minorUnits >= amount.minorUnits
        else { throw NexisRefusal(code: "withdrawal_refused") }
        try await Task.sleep(for: .seconds(1))
        try change(orgId) { org in
            var money = org.wallet.available
            money[amount.currency] = Money(available.minorUnits - amount.minorUnits, amount.currency)
            org.wallet = Wallet(available: money, secured: org.wallet.secured)
        }
        var list = try await orgMovements(orgId: orgId)
        list.insert(Movement(kind: .withdrawal, label: "Retrait \(number.mobileOperator.displayName)",
                             amount: Money(-amount.minorUnits, amount.currency), when: .now, state: .none), at: 0)
        orgMovementsStore[orgId] = list
    }

    func setMemberRights(orgId: Int, memberId: Int, rights: Set<OrgRight>) async throws {
        try await Task.sleep(for: .milliseconds(500))
        try change(orgId) { org in
            guard org.isOpen, org.myRole.can(.manageMembers),
                  rights.allSatisfy(\.isEditable),
                  let index = org.members.firstIndex(where: { $0.id == memberId }),
                  org.members[index].role != .representative
            else { throw NexisRefusal(code: "rights_refused") }
            org.members[index].rights = rights
        }
    }

    func assignMembers(orgId: Int, missionId: Int, memberIds: [Int]) async throws {
        try await Task.sleep(for: .milliseconds(500))
        try change(orgId) { org in
            let verified = Set(org.members.filter { $0.status == .verified }.map(\.id))
            guard org.isOpen, org.can(.assignMissions), !memberIds.isEmpty,
                  Set(memberIds).isSubset(of: verified)
            else { throw NexisRefusal(code: "assignment_refused") }
            org.assignments[missionId] = memberIds
        }
    }

    private var orgDemoWallet: Wallet {
        Wallet(available: [.cdf: Money(1_240_000, .cdf), .usd: Money(64_000, .usd)],
               secured: [.cdf: Money(320_000, .cdf)])
    }

    /// Captures de la CI : l'état de départ d'un écran entreprise.
    func demoPreset(_ capture: String) {
        if ["org-rep-unverified", "org-invited-unverified"].contains(capture) {
            sampleProfile = Profile(firstName: sampleProfile.firstName, lastName: sampleProfile.lastName,
                                    phone: sampleProfile.phone, commune: sampleProfile.commune,
                                    providerStatus: nil, termsVersion: sampleProfile.termsVersion)
        }
        switch capture {
        case "missions-empty": demoNoMissions = true
        case "provider-empty": demoNoProviderWork = true
        case "quotes-empty": demoNoQuotes = true
        case "notifications-offline": demoOffline = true
        case "job-code":
            jobs[0].arrivalSignaled = true
        case "job-onsite", "job-finished", "job-released":
            var job = jobs[0]
            job.steps[.arrived] = ago(minutes: 7)
            if capture != "job-onsite" { job.steps[.finished] = ago(minutes: 3) }
            if capture == "job-released" { job.releasedAt = ago(minutes: 1) }
            jobs[0] = job
        case "diagnostic-booked", "diagnostic-ongoing", "diagnostic-report":
            let since: TimeInterval = capture == "diagnostic-booked" ? 0 : (capture == "diagnostic-ongoing" ? 25 : 45)
            guard let index = sampleMissions.firstIndex(where: { $0.id == 54 }) else { return }
            let offer = demoDiagnosticOffers[0]
            let shownAt = clock()
            frozenDiagnostic = shownAt
            demoBookings[54] = (offer, shownAt.addingTimeInterval(-since))
            sampleMissions[index].status = .diagnosticBooked
            sampleMissions[index].providerName = offer.providerName
        case "diagnostic-job-done", "diagnostic-findings":
            guard var job = jobs.first(where: { $0.missionId == 62 }) else { return }
            job.arrivalSignaled = true
            job.steps[.leftHome] = ago(minutes: 12)
            job.steps[.arrived] = ago(minutes: 2)
            save(diagnosticStarted(job))
        case "maintenance", "wallet-maintenance": demoMaintenance = true
        case "org-pending": orgs = [demoOrg(role: .representative, status: .reviewing)]
        case "org-correction": orgs = [demoOrg(role: .representative, status: .correction)]
        case "org-approved": orgs = [demoOrg(role: .representative, status: .open, numbers: false)]
        case "org-accountant": orgs = [demoOrg(role: .accountant, status: .open)]
        case "org-worker": orgs = [demoOrg(role: .worker, status: .open)]
        case "org-invited-verified", "org-invited-unverified":
            invites = [OrgInvitation(id: 1, orgName: "Kasa Services SARLU", inviterName: "Alain Mukendi",
                                     role: .worker)]
        default:
            if OrgDemo.representativeCaptures.contains(capture) {
                orgs = [demoOrg(role: .representative, status: .open)]
            }
        }
    }

    private func demoOrg(role: OrgRole, status: OrgStatus, numbers: Bool = true) -> Organization {
        let me = sampleProfile
        let myName = "\(me.firstName) \(me.lastName)"
        func member(_ id: Int, _ name: String, _ initials: String, _ color: UInt32, _ memberRole: OrgRole,
                    _ state: OrgMemberStatus, _ service: Service? = nil) -> OrgMember {
            let isMe = memberRole == role
            return OrgMember(id: id, name: isMe ? myName : name, initials: isMe ? me.initials : initials,
                             color: isMe ? 0x0A63F0 : color, role: memberRole,
                             status: isMe ? .verified : state, service: service, isMe: isMe)
        }
        var org = Organization(
            id: 1, name: "Kasa Services SARLU", shortName: "Kasa Services", rccm: "CD/KIN/RCCM/25-B-01234",
            activity: .both, status: status, myRole: role, sentAt: ago(hours: 2),
            documents: [
                OrgDocument(kind: .rccm, state: .received),
                OrgDocument(kind: .idnat, state: .received),
                OrgDocument(kind: .nif, state: status == .correction ? .toRedo : .received),
            ],
            correctionNote: status == .correction
                ? "Le NIF est coupé en bas. Photographiez le document entier, bien à plat." : nil,
            members: [
                member(1, "Alain Mukendi", "AM", 0x0A63F0, .representative, .verified),
                member(2, "Nadine Bope", "NB", 0x1E7A5C, .accountant, .verified),
                member(3, "Jean Kalala", "JK", 0xC98200, .worker, .verified, .electricite),
                OrgMember(id: 6, name: "Paul Ilunga", initials: "PI", color: 0x0F7C8C, role: .worker,
                          status: .verified, service: .electricite),
                OrgMember(id: 4, name: "Patrick Mavungu", initials: "PM", color: 0x494C95, role: .worker,
                          status: .toVerify, service: .plomberie),
                OrgMember(id: 5, name: "Sarah Lutete", initials: "SL", color: 0xC2416B, role: .manager,
                          status: .invited),
            ],
            representative: "Alain Mukendi",
            email: "contact@kasaservices.cd")
        org.assignments = [91: [3, 6], 92: [3], 93: [4]]
        if status == .open {
            if role.can(.seeBalance) { org.wallet = orgDemoWallet }
            if numbers {
                org.numbers = [
                    WithdrawNumber(id: 1, mobileOperator: .airtel, number: "991234567", usableAt: ago(days: 5)),
                    WithdrawNumber(id: 2, mobileOperator: .orange, number: "897654321",
                                   usableAt: now.addingTimeInterval(71 * 3600 - 600)),
                ]
            }
        }
        return org
    }
}

/// Le calcul du devis dans la démonstration, aux mêmes règles que le serveur
/// (`backend/app/devis.py`) : total de ligne = quantité × prix unitaire,
/// arrondi au centime (demi vers le haut) ; commission de 10 % arrondie de
/// même. En mode serveur, seul le serveur calcule.
enum DemoQuoteMath {
    static let commissionPercent = 10

    static func line(_ draft: QuoteDraftLine) -> QuoteLine {
        let hundredths = draft.quantityHundredths ?? 100
        let total = (hundredths * draft.unitPrice.minorUnits + 50) / 100
        return QuoteLine(description: draft.description, quantityHundredths: draft.quantityHundredths,
                         unitPrice: draft.unitPrice, total: Money(total, draft.unitPrice.currency))
    }

    static func preview(_ draft: QuoteDraft) throws -> QuotePreview {
        guard !draft.lines.isEmpty else { throw NexisRefusal(code: "quote_lines_empty") }
        guard draft.lines.count <= QuoteRules.maxLines else { throw NexisRefusal(code: "quote_too_many_lines") }
        var lines: [QuoteLine] = []
        for drafted in draft.lines {
            let length = drafted.description.trimmingCharacters(in: .whitespacesAndNewlines).count
            guard QuoteRules.descriptionLength.contains(length) else {
                throw NexisRefusal(code: "quote_line_description")
            }
            if let quantity = drafted.quantityHundredths, quantity <= 0 {
                throw NexisRefusal(code: "quote_line_quantity")
            }
            guard drafted.unitPrice.minorUnits > 0, drafted.unitPrice.currency == draft.currency else {
                throw NexisRefusal(code: "quote_line_price")
            }
            // Les francs congolais n'ont pas de centimes : la quantité doit
            // donner un total entier.
            if draft.currency == .cdf, ((drafted.quantityHundredths ?? 100) * drafted.unitPrice.minorUnits) % 100 != 0 {
                throw NexisRefusal(code: "quote_line_price")
            }
            lines.append(line(drafted))
        }
        let total = lines.reduce(0) { $0 + $1.total.minorUnits }
        let commission = (total * commissionPercent + 50) / 100
        return QuotePreview(lines: lines, total: Money(total, draft.currency),
                            commission: Money(commission, draft.currency),
                            net: Money(total - commission, draft.currency))
    }
}
