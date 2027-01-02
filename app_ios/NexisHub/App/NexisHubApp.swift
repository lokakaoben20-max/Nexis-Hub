import SwiftUI
import UIKit

@main
struct NexisHubApp: App {
    @State private var app = NexisHubApp.makeModel()

    /// Avec une adresse de serveur (`NEXIS_API_BASE_URL` à la construction),
    /// l'app parle au vrai serveur ; sans, elle reste en démonstration.
    @MainActor
    private static func makeModel() -> AppModel {
        guard let url = ServerConfig.baseURL else { return AppModel(repository: DemoRepository()) }
        let api = ApiClient(baseURL: url)
        let model = AppModel(repository: ServerRepository(api: api))
        api.onSessionLost = { [weak model] in
            guard let model, model.signedIn else { return }
            model.signOut()
        }
        // Relu plutôt que posé : un admin connecté n'est jamais couvert
        // (une demande sans session, comme le catalogue, est refusée même
        // à un admin).
        api.onMaintenance = { [weak model] in
            Task { await model?.checkService() }
        }
        return model
    }

    init() {
        #if DEBUG
        // Captures d'écran de la CI : -capture home -language fr
        let defaults = UserDefaults.standard
        if let capture = defaults.string(forKey: "capture") {
            let repository = DemoRepository()
            repository.demoPreset(capture)
            // Réglages à part, vidés à chaque capture : une demande gardée par
            // une capture n'apparaît pas dans la suivante.
            let suite = "com.nexishub.captures"
            let captureDefaults = UserDefaults(suiteName: suite) ?? .standard
            captureDefaults.removePersistentDomain(forName: suite)
            let model = AppModel(repository: repository,
                                 security: AppSecurity(vault: MemoryCodeVault()),
                                 language: defaults.string(forKey: "language"),
                                 defaults: captureDefaults)
            model.capture = capture
            // Espace entreprise ouvert d'emblée pour ses écrans.
            if OrgDemo.spaceCaptures.contains(capture) { model.orgSpaceId = 1 }
            if ["maintenance", "wallet-maintenance"].contains(capture) { model.maintenance = true }
            if !["welcome", "channel", "link", "link-expired", "phone", "code", "validated", "signup", "signup-photo", "signup-commune", "signup-needs"].contains(capture) { model.signIn() }
            // Le simulateur n'a pas Face ID : les captures font comme si.
            switch capture {
            case "protect": break
            case "protect-bio":
                model.security.presetForCapture(code: "482916", biometry: .faceID, on: false)
                model.finishingProtection = true
            case "lock":
                model.security.presetForCapture(code: "482916", biometry: .faceID, on: true)
                model.locked = true
            default:
                model.security.presetForCapture(code: "482916", biometry: .faceID, on: true)
            }
            _app = State(initialValue: model)
        }
        #endif
        // Barres de navigation plates de Nexis (choix de Ben du 2026-12-23) :
        // fond plein et trait fin, comme les barres des onglets, titres en
        // Unbounded marine (charte gardée par Ben le 2026-12-25). Le retour d'iOS (flèche et glissement) reste.
        let look = UINavigationBarAppearance()
        look.configureWithOpaqueBackground()
        look.backgroundColor = UIColor(Nexis.surface)
        look.shadowColor = UIColor(Nexis.edge)
        look.titleTextAttributes = [
            .font: NexisFont.ui("Unbounded", 17, .semibold, relativeTo: .headline),
            .foregroundColor: UIColor(Nexis.ink),
        ]
        look.largeTitleTextAttributes = [
            .font: NexisFont.ui("Unbounded", 30, .semibold, relativeTo: .largeTitle),
            .foregroundColor: UIColor(Nexis.ink),
        ]
        let bar = UINavigationBar.appearance()
        bar.standardAppearance = look
        // Tout en haut de la page, pas de trait : il apparaît en fondu dès
        // que le contenu défile sous la barre (choix de Ben du 2026-12-25).
        let atTop = look.copy()
        atTop.shadowColor = .clear
        bar.scrollEdgeAppearance = atTop
        bar.compactAppearance = look
        bar.tintColor = UIColor(Nexis.ink)
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(app)
                .environment(\.locale, app.locale)
                .tint(Nexis.accent)
                // Interrupteurs Nexis partout (maquette « Les pièces de l'app NexisHub »).
                .toggleStyle(NexisToggleStyle())
                .onOpenURL { app.open(link: $0) }
        }
    }
}

/// Lancement, puis l'accueil ou la bienvenue selon la session. Le
/// lancement ne revient pas quand la langue ou la session change.
struct RootView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase
    @State private var launched = false

    var body: some View {
        ZStack {
            // Rien avant la fin du lancement : l'ouverture du N ne doit pas
            // jouer derrière un autre écran (demande de Ben du 29/12/2026).
            if !launched {
                Nexis.bg.ignoresSafeArea()
            } else if app.signedIn {
                if app.needsProtection || app.finishingProtection {
                    ProtectView().transition(.opacity)
                } else {
                    // Derrière le verrou, VoiceOver ne lit rien.
                    ShellView().transition(.opacity)
                        .accessibilityHidden(app.locked || app.covered || app.maintenanceCovers)
                }
            } else {
                WelcomeView().transition(.opacity).accessibilityHidden(app.maintenanceCovers)
            }
            if app.maintenanceCovers {
                MaintenanceView().transition(.opacity).zIndex(1)
            }
            if app.signedIn && app.locked {
                LockView().transition(.opacity).zIndex(2)
            }
            if app.covered {
                LaunchView().zIndex(3)
            }
        }
        .animation(reduceMotion ? nil : .smooth(duration: 0.35), value: app.signedIn)
        .animation(reduceMotion ? nil : .smooth(duration: 0.3), value: app.locked)
        .animation(reduceMotion ? nil : .smooth(duration: 0.3), value: app.maintenanceCovers)
        .animation(reduceMotion ? nil : .smooth(duration: 0.3), value: app.needsProtection || app.finishingProtection)
        .sheet(item: Binding(get: { app.gate }, set: { if $0 == nil { app.finishGate(false) } })) { gate in
            GateSheet(gate: gate)
        }
        .onChange(of: scenePhase) { _, phase in
            switch phase {
            case .background: app.left()
            case .active:
                app.came()
                Task { await app.checkService() }
            default: break
            }
        }
        .task {
            if app.capture != nil { launched = true; return }
            // Plus d'écran de chargement : dès que la session est relue, l'app
            // s'affiche. La maintenance se vérifie à côté et couvre l'écran
            // si besoin.
            Task { await app.checkService() }
            await app.restoreSession()
            launched = true
        }
    }
}

/// Cache l'écran quand l'app passe en arrière-plan : les pictogrammes des
/// services se relaient, en blanc sur le bleu.
struct LaunchView: View {
    var body: some View {
        ZStack {
            Nexis.heroGradient.ignoresSafeArea()
            PictoLoader(size: 84, color: .white, label: "Nexis Hub")
        }
    }
}
