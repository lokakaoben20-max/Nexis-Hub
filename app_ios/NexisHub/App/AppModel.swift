import Observation
import SwiftUI
import UIKit

/// État partagé de l'app : langue, session, réglages d'affichage du
/// portefeuille, et accès aux données.
@MainActor
@Observable
final class AppModel {
    let repository: NexisRepository
    /// Code NexisHub et Face ID de ce téléphone.
    let security: AppSecurity
    private let texts: Texts

    /// « fr », « ln » ou « en ». Le français est la langue par défaut.
    var language: String
    var signedIn = false
    /// Le jeton du lien touché dans la messagerie, en attente du parcours
    /// d'entrée (WelcomeView). Oublié si la personne est déjà connectée.
    var entryToken: String?

    /// Ouverte par le lien du bot (« nexishub:// », ou le lien lui-même).
    func open(link: URL) {
        guard !signedIn, let token = EntryLink.token(link) else { return }
        entryToken = token
    }

    var walletCurrency: Currency = .cdf
    var amountsHidden = false
    /// Espace prestataire ouvert (seulement pour un compte prestataire).
    var providerSpace = false
    /// Espace entreprise ouvert (numéro de l'entreprise) ; `nil` = espace
    /// personnel. Jamais en même temps que l'espace prestataire.
    var orgSpaceId: Int?
    /// Photos de profil affichées (clé « me » ou « org-<numéro> »). Celle de
    /// la personne (« me ») vient du serveur (`loadMyPhoto`) ; celle d'une
    /// entreprise reste sur ce téléphone tant que les entreprises ne sont pas
    /// branchées au serveur.
    var photos: [String: Data] = [:]
    /// État de la photo de la personne (en vérification, acceptée, refusée).
    var myPhotoState = ProfilePhotoState()

    /// Relit la photo de la personne sur le serveur. Sans réseau, l'écran
    /// garde ce qu'il montrait.
    func loadMyPhoto() async {
        guard let state = try? await repository.profilePhotoState() else { return }
        let data = state.status == nil ? nil : try? await repository.profilePhoto()
        guard signedIn else { return }
        myPhotoState = state
        photos["me"] = data
    }

    /// Montre tout de suite la photo envoyée ou retirée, avec l'état rendu
    /// par le serveur.
    func showMyPhoto(_ data: Data?, state: ProfilePhotoState) {
        myPhotoState = state
        photos["me"] = data
    }

    func photo(_ key: String?) -> UIImage? {
        guard let key, let data = photos[key] else { return nil }
        return UIImage(data: data)
    }
    /// Onglet demandé par un écran (« Voir mon portefeuille ») ; le cadre
    /// l'ouvre puis l'efface.
    var requestedTab: AppTab?
    /// Onglets dont un écran de mission est ouvert : l'accessoire « Demander
    /// un service » s'y range, comme la barre d'onglets.
    var openFlowTabs: Set<AppTab> = []
    /// L'app demande le code (ou Face ID) avant de montrer quoi que ce soit.
    var locked = false
    /// Cache posé quand l'app passe en arrière-plan : la liste des apps
    /// ouvertes ne montre ni solde ni mission.
    var covered = false
    /// Sortie d'argent en attente de confirmation par le code ou Face ID.
    var gate: MoneyGate?
    /// Écran de protection encore ouvert après la création du code (Face ID,
    /// puis « Votre compte est protégé »).
    var finishingProtection = false
    private var leftAt: Date?

    /// NexisHub en maintenance : l'écran « Maintenance en cours » couvre
    /// l'app. Un écran d'argent ouvert reste à sa place avec un simple
    /// bandeau, sans illustration. Jamais pour un admin : il doit pouvoir
    /// confirmer la réouverture sur ce téléphone.
    var maintenance = false
    /// Écrans d'argent ouverts (portefeuille, devis, paiement, litige,
    /// retrait) : voir `moneyScreen()`.
    private(set) var moneyScreens = 0

    var maintenanceCovers: Bool { maintenance && moneyScreens == 0 }

    func moneyScreenAppeared() { moneyScreens += 1 }
    func moneyScreenGone() { moneyScreens = max(0, moneyScreens - 1) }

    private var checkingService = false

    /// Relit l'état du service. Sans réponse (réseau absent), rien ne change.
    /// Un refus « maintenance » arrivé pendant la lecture ne la relance pas.
    func checkService() async {
        guard !checkingService else { return }
        checkingService = true
        defer { checkingService = false }
        guard let under = try? await repository.serviceInMaintenance() else { return }
        if under, signedIn, await repository.isTeamMember() {
            maintenance = false
        } else {
            maintenance = under
        }
    }

    /// Écran ouvert d'emblée pour les captures de la CI (versions de
    /// débogage seulement) : welcome, phone, signup, home, missions,
    /// wallet, profile, services, et les écrans de mission (tracking,
    /// quotes, pay, pending, confirm, report, dispute, decision, provider,
    /// request, job).
    var capture: String?

    /// Change quand des données changent : les écrans relisent alors le dépôt.
    private(set) var revision = 0

    /// Fenêtre « Changer de profil » ouverte (carte du Profil, avatar de
    /// l'accueil, double toucher sur l'onglet Profil).
    var switchingProfile = false
    /// Ce qui a été touché pour l'ouvrir : la fenêtre sort de là (zoom d'iOS).
    var profileSwitchSource = ""
    /// Augmente quand on fait défiler l'Accueil ou Missions : l'éventail des
    /// services se referme alors.
    var contentScrolls = 0
    /// « Demander un service » rangé pendant qu'on descend dans la page.
    var requestButtonTucked = false
    /// L'éventail des services autour du « × » (choix de Ben du 2026-12-25).
    var serviceFanOpen = false
    /// La carte « De quoi avez-vous besoin ? » est à l'écran : le bouton du bas se cache.
    var firstRequestCardShown = false
    /// L'écran Notifications est ouvert : le bouton du bas se cache.
    var notificationsOpen = false
    /// Les profils de la personne : client, prestataire, entreprises.
    var profileSpaces: [ProfileSpaceItem] = []
    /// Profil vers lequel on passe : l'écran de passage le montre.
    var profilePassing: ProfileSpaceItem?
    /// « Vous êtes dans votre profil … », en haut de l'écran après le passage.
    var profileToast: String?
    /// « Créer un espace entreprise » touché dans la fenêtre des profils.
    var orgCreateRequested = false
    /// « Devenir prestataire » touché dans la fenêtre des profils.
    var providerCreateRequested = false
    /// Le compte n'a pas encore de profil prestataire : la fenêtre des
    /// profils propose d'en créer un.
    var canBecomeProvider = false
    /// Fenêtre « Réglages » du Profil ouverte (roue en haut du Profil, ou
    /// « Changer dans les réglages » depuis le signe « En service »).
    var settingsOpen = false
    /// Demande d'ouvrir la fenêtre de pause du prestataire (depuis la roue).
    var servicePauseOpen = false
    /// Fin d'une pause du prestataire (« Pause d'une heure », « jusqu'à
    /// demain matin ») : gardée sur ce téléphone, les demandes reprennent
    /// à cette heure.
    private(set) var servicePausedUntil: Date?
    private let pauseDefaults: UserDefaults

    /// Le son de l'argent sécurisé ou versé (réglage du Profil, ouvert
    /// par défaut), gardé sur ce téléphone.
    var moneySound: Bool {
        didSet { pauseDefaults.set(moneySound, forKey: "moneySound") }
    }

    /// Joue le son de l'argent sécurisé ou versé, si le réglage le permet.
    /// À n'appeler qu'après la confirmation du serveur.
    func playMoneySound() {
        if moneySound { NexisSound.shared.moneySecured() }
    }

    func setServicePause(until date: Date?) {
        servicePausedUntil = date
        if let date { pauseDefaults.set(date, forKey: "servicePausedUntil") }
        else { pauseDefaults.removeObject(forKey: "servicePausedUntil") }
    }

    /// Feuille « Demander un service » ouverte, et ce qu'elle doit reprendre.
    var pickingService = false
    var resumption: RequestResumption?
    /// Demande commencée puis laissée, gardée sur ce téléphone.
    private(set) var keptRequest: KeptRequest?
    /// Demande qui attend son « Annuler » ou part au serveur.
    private(set) var outgoing: OutgoingRequest?
    /// Monte à chaque demande arrivée au serveur : la liste des missions la
    /// met en avant, une vibration le confirme.
    private(set) var deliveries = 0
    private var outgoingTask: Task<Void, Never>?
    private let keptStore: KeptRequestStore
    /// Le temps laissé pour « Annuler » avant que la demande parte.
    let undoSeconds: Double

    static let languages = ["fr", "ln", "en"]

    init(repository: NexisRepository, security: AppSecurity? = nil, texts: Texts = .shared, language: String? = nil,
         defaults: UserDefaults = .standard, undoSeconds: Double = 5) {
        self.repository = repository
        self.security = security ?? AppSecurity(vault: KeychainCodeVault())
        self.texts = texts
        self.undoSeconds = undoSeconds
        keptStore = KeptRequestStore(defaults: defaults)
        pauseDefaults = defaults
        servicePausedUntil = defaults.object(forKey: "servicePausedUntil") as? Date
        moneySound = defaults.object(forKey: "moneySound") as? Bool ?? true
        keptRequest = keptStore.load()
        let device = Locale.preferredLanguages.first.map { String($0.prefix(2)) }
        self.language = language ?? (device.flatMap { Self.languages.contains($0) ? $0 : nil } ?? "fr")
        // Le code part avec la session : sans session gardée sur ce
        // téléphone, un code resté d'une session précédente ne sert plus.
        if !repository.hasStoredSession { self.security.erase() }
    }

    /// Au lancement : reprend la session gardée sur ce téléphone. Le code
    /// NexisHub (ou Face ID) est demandé avant de montrer quoi que ce soit.
    func restoreSession() async {
        guard !signedIn, repository.hasStoredSession else { return }
        if await repository.restoreSession() {
            if security.hasCode { locked = true }
            signedIn = true
            verifyDevice()
            Task { await loadMyPhoto() }
        } else {
            security.erase()
        }
    }

    /// La partie de l'app est-elle branchée (toujours vrai en démonstration) ?
    func has(_ feature: AppFeature) -> Bool { repository.features.contains(feature) }

    var locale: Locale { Locale(identifier: language == "ln" ? "fr" : language) }

    func t(_ key: String, _ args: [String: String] = [:]) -> String {
        texts.text(key, language, args)
    }

    func plural(_ key: String, count: Int, _ args: [String: String] = [:]) -> String {
        texts.plural(key, language, count: count, args)
    }

    func money(_ value: Money) -> String { value.formatted(language) }

    func dataChanged() { revision += 1 }

    // MARK: Demande de service

    /// Ouvre la feuille des services, sur une demande à reprendre s'il y en a une.
    func pickService(resuming: RequestResumption? = nil) {
        resumption = resuming
        pickingService = true
    }

    /// Garde la demande en cours sur ce téléphone, ou l'oublie avec `nil`.
    /// Une demande où rien n'est encore choisi ne remplace pas celle gardée.
    func keep(_ draft: ServiceRequestDraft?) {
        let request = draft.map { KeptRequest($0) }
        if let draft, !KeptRequest.worthKeeping(draft) { return }
        guard request != keptRequest else { return }
        keptRequest = request
        keptStore.save(request)
    }

    /// « Envoyer la demande » : la feuille se ferme tout de suite et la
    /// demande attend `undoSeconds` sur le téléphone avant de partir.
    func submit(_ draft: ServiceRequestDraft) {
        outgoingTask?.cancel()
        keep(nil)
        outgoing = OutgoingRequest(draft: draft, stage: .waiting(until: .now.addingTimeInterval(undoSeconds)))
        let delay = undoSeconds
        outgoingTask = Task { [weak self] in
            try? await Task.sleep(for: .seconds(delay))
            guard !Task.isCancelled else { return }
            await self?.deliver()
        }
    }

    #if DEBUG
    /// Captures de la CI : la demande reste figée sur son « Annuler ».
    func holdOutgoingForCapture(_ draft: ServiceRequestDraft) {
        outgoing = OutgoingRequest(draft: draft, stage: .waiting(until: .distantFuture))
    }
    #endif

    /// « Annuler » : rien n'est parti, la demande redevient un brouillon.
    func cancelOutgoing() {
        guard let outgoing, case .waiting = outgoing.stage else { return }
        outgoingTask?.cancel()
        outgoingTask = nil
        self.outgoing = nil
        keep(outgoing.draft)
    }

    /// Envoie la demande qui attend. Toujours la même clé de création : un
    /// nouvel essai après une coupure rend la même mission, jamais deux.
    func deliver() async {
        guard var current = outgoing, case .waiting = current.stage else { return }
        outgoingTask = nil
        current.stage = .sending
        outgoing = current
        do {
            // À distance, la commune n'est jamais demandée : celle du profil
            // part avec la demande. Profil illisible : rien n'est envoyé.
            if !repository.communes.contains(current.draft.commune) {
                let commune = try await repository.profile().commune
                guard repository.communes.contains(commune) else {
                    outgoing?.stage = .failed("profile_commune_missing")
                    return
                }
                current.draft.commune = commune
                outgoing = current
            }
            try await repository.requestService(current.draft)
            outgoing = nil
            deliveries += 1
            dataChanged()
        } catch let refusal as NexisRefusal {
            outgoing?.stage = .failed(refusal.code)
        } catch {
            outgoing?.stage = .failed("network")
        }
    }

    /// « Reprendre » une demande qui n'est pas partie : elle revient au
    /// récapitulatif, avec le refus expliqué.
    func resumeFailed() {
        guard let outgoing, case .failed(let refusal) = outgoing.stage else { return }
        self.outgoing = nil
        pickService(resuming: .failed(outgoing.draft, refusal: refusal))
    }

    func signIn() {
        signedIn = true
        entryToken = nil
        verifyDevice()
        Task { await loadMyPhoto() }
    }

    /// Vérification de cet iPhone par Apple, en arrière-plan : elle ne
    /// retarde jamais l'ouverture de l'app.
    private func verifyDevice() {
        let repository = repository
        Task { await repository.verifyDevice() }
    }

    /// Le compte est ouvert mais ce téléphone n'a pas encore de code.
    var needsProtection: Bool { signedIn && !security.hasCode }

    /// L'app passe en arrière-plan.
    func left(at date: Date = .now) {
        guard signedIn else { return }
        leftAt = date
        covered = true
    }

    /// L'app revient : verrou si elle est restée fermée au moins une minute.
    func came(back date: Date = .now) {
        covered = false
        if signedIn, security.hasCode, CodeRules.shouldLock(leftAt: leftAt, now: date) {
            locked = true
            finishGate(false)
        }
        leftAt = nil
    }

    /// Demande le code ou Face ID avant une sortie d'argent. Faux si la
    /// personne annule : rien ne part.
    func confirmMoneyOut(_ reason: String) async -> Bool {
        guard security.hasCode else { return false }
        finishGate(false)
        return await withCheckedContinuation { continuation in
            gate = MoneyGate(reason: reason) { continuation.resume(returning: $0) }
        }
    }

    /// Termine la demande en cours, une seule fois.
    func finishGate(_ confirmed: Bool) {
        guard let pending = gate else { return }
        gate = nil
        pending.resume(confirmed)
    }

    func signOut() {
        let repository = repository
        Task { await repository.signOut() }
        finishGate(false)
        security.erase()
        locked = false
        covered = false
        finishingProtection = false
        leftAt = nil
        signedIn = false
        amountsHidden = false
        walletCurrency = .cdf
        providerSpace = false
        orgSpaceId = nil
        photos = [:]
        myPhotoState = ProfilePhotoState()
        requestedTab = nil
        openFlowTabs = []
        outgoingTask?.cancel()
        outgoingTask = nil
        outgoing = nil
        pickingService = false
        resumption = nil
        keep(nil)
    }
}

/// Une sortie d'argent qui attend le code ou Face ID.
struct MoneyGate: Identifiable {
    let id = UUID()
    let reason: String
    let resume: (Bool) -> Void
}

