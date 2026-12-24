import SwiftUI

enum AppTab: Hashable {
    case home, missions, wallet, profile
}

/// Les quatre onglets dans la barre Nexis (choix de Ben du 2026-12-23) :
/// une barre blanche à icônes épaisses, avec une bulle de verre qui glisse
/// d'un onglet à l'autre (Design/Onglets.swift). Elle remplace la barre
/// Liquid Glass du système, cachée dans chaque onglet. « Demander un
/// service » est l'action principale de l'app : un bouton en verre posé
/// au-dessus de la barre, sur toutes les versions d'iOS.
struct ShellView: View {
    @Environment(AppModel.self) private var app
    @State private var tab: AppTab = .home
    /// La fenêtre « Changer de profil » sort de ce qu'on a touché (choix de Ben
    /// du 2026-12-24, maquette « Transitions NexisHub »).
    @Namespace private var profileZoom

    var body: some View {
        @Bindable var app = app
        TabView(selection: $tab) {
            Tab(app.t("navHome"), systemImage: "house", value: AppTab.home) {
                Group {
                    if let orgId = app.orgSpaceId {
                        OrgHomeView(orgId: orgId, onTab: { tab = $0 })
                    } else if app.providerSpace {
                        ProviderHomeView(onTab: { tab = $0 })
                    } else {
                        HomeView(onPickService: { app.pickService() }, onTab: { tab = $0 })
                    }
                }
                .toolbar(.hidden, for: .tabBar)
            }
            // Onglets dont la partie n'est pas encore branchée au serveur :
            // masqués, jamais remplis de données fictives.
            if app.has(.requests) {
                Tab(app.t("navMissions"), systemImage: "list.bullet.clipboard", value: AppTab.missions) {
                    Group {
                        if let orgId = app.orgSpaceId {
                            OrgMissionsView(orgId: orgId)
                        } else if app.providerSpace {
                            ProviderMissionsView()
                        } else {
                            MissionsView()
                        }
                    }
                    .toolbar(.hidden, for: .tabBar)
                }
            }
            if app.has(.money) {
                Tab(app.t("navWallet"), systemImage: "wallet.bifold", value: AppTab.wallet) {
                    Group {
                        if let orgId = app.orgSpaceId { OrgWalletView(orgId: orgId) } else { WalletView() }
                    }
                    .toolbar(.hidden, for: .tabBar)
                }
            }
            Tab(app.t("navProfile"), systemImage: "person.crop.circle", value: AppTab.profile) {
                Group {
                    if let orgId = app.orgSpaceId { OrgProfileView(orgId: orgId) } else { ProfileView() }
                }
                .toolbar(.hidden, for: .tabBar)
            }
        }
        // Dans un écran de mission (paiement, suivi…), la barre se range :
        // l'écran a toute la place.
        .safeAreaInset(edge: .bottom, spacing: 0) {
            if !app.openFlowTabs.contains(tab) {
                VStack(spacing: 0) {
                    if !app.providerSpace && app.orgSpaceId == nil {
                        // Le fond s'éclaircit vers le haut : ce qui défile dessous
                        // s'efface au lieu de passer derrière le bouton.
                        RequestServiceButton()
                            .padding(.horizontal, 16)
                            .padding(.top, 18)
                            .padding(.bottom, 10)
                            .background(
                                LinearGradient(colors: [Nexis.bg.opacity(0), Nexis.bg, Nexis.bg],
                                               startPoint: .top, endPoint: .bottom)
                                    .allowsHitTesting(false)
                            )
                    }
                    NexisTabBar(tab: $tab, items: tabItems, tint: barTint, navy: app.orgSpaceId != nil) { tapped in
                        // Deux touchers sur le Profil : « Changer de profil »,
                        // comme sur Facebook.
                        if tapped == .profile && app.profileSpaces.count > 1 { app.openProfileSwitch(from: "tab-profile") }
                    }
                }
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .animation(.snappy, value: app.openFlowTabs.contains(tab))
        // L'espace entreprise a sa teinte, sa carte marine et son profil :
        // on sent qu'on n'est plus dans son compte personnel.
        .tint(spaceTint)
        .environment(\.nexisOrgSpace, app.orgSpaceId != nil)
        .environment(\.profileZoom, profileZoom)
        .onAppear {
            switch app.capture {
            case "missions", "missions-empty": tab = .missions
            case "wallet": tab = .wallet
            case "profile": tab = .profile
            case "org-accountant": tab = .wallet
            case "org-worker", "org-assign": tab = .missions
            case "org-space-profile": tab = .profile
            case "org-switch", "org-profile", "profile-switch", "profile-settings": tab = .profile
            case "profile-pass":
                tab = .profile
                Task { @MainActor in
                    await app.loadProfileSpaces()
                    app.profilePassing = app.profileSpaces.first { $0.space == .provider } ?? app.profileSpaces.first
                }
            // Écrans de l'espace entreprise : l'accueil de l'espace les ouvre.
            case let capture? where OrgDemo.spaceCaptures.contains(capture): break
            case "services", "services-search", "services-nomatch": app.pickService()
            #if DEBUG
            case "outgoing":
                tab = .missions
                Task { if let draft = await CaptureRequest.draft(app) { app.holdOutgoingForCapture(draft) } }
            case "kept":
                Task { if let draft = await CaptureRequest.draft(app) { app.keep(draft) } }
            case "services-kept":
                Task {
                    if let draft = await CaptureRequest.draft(app) { app.keep(draft) }
                    app.pickService()
                }
            #endif
            case let capture? where MissionRoute.profileCaptures.contains(capture): tab = .profile
            case "provider-empty":
                app.providerSpace = true
                app.requestedTab = .missions
            case let capture? where MissionRoute.providerCaptures.contains(capture):
                app.providerSpace = true
            case let capture? where MissionRoute.forCapture(capture) != nil: tab = .missions
            default: break
            }
        }
        // Changer d'espace ramène à son accueil.
        .onChange(of: app.providerSpace) { tab = .home }
        .onChange(of: app.orgSpaceId) { tab = .home }
        .onChange(of: app.requestedTab) { _, requested in
            guard let requested else { return }
            if requested == .missions && !app.has(.requests) || requested == .wallet && !app.has(.money) {
                app.requestedTab = nil
                return
            }
            tab = requested
            app.requestedTab = nil
        }
        // « Changer de profil » : la même fenêtre depuis la carte du Profil,
        // l'avatar des accueils et le double toucher sur l'onglet Profil.
        .sheet(isPresented: $app.switchingProfile, onDismiss: { app.profileSwitchSource = "" }) {
            if app.profileSwitchSource.isEmpty {
                ProfileSwitchSheet()
            } else {
                ProfileSwitchSheet()
                    .navigationTransition(.zoom(sourceID: app.profileSwitchSource, in: profileZoom))
            }
        }
        // Les profils de la personne, pour l'avatar, le point rouge et le double toucher.
        .task(id: app.revision) { await app.loadProfileSpaces() }
        .overlay {
            if let passing = app.profilePassing {
                ProfilePassView(item: passing)
                    .transition(.opacity)
            }
        }
        .overlay(alignment: .top) {
            if let toast = app.profileToast {
                ProfileToastView(text: toast, tint: barTint)
                    .padding(.top, 6)
                    .transition(.move(edge: .top).combined(with: .opacity))
            }
        }
        .animation(.easeInOut(duration: 0.22), value: app.profilePassing)
        .animation(.spring(response: 0.4, dampingFraction: 0.8), value: app.profileToast)
        .onChange(of: app.orgCreateRequested) { _, requested in
            guard requested else { return }
            // « Créer un espace entreprise » se fait depuis le Profil du compte.
            Task { @MainActor in
                if app.orgSpaceId != nil || app.providerSpace {
                    app.openClientSpace()
                    try? await Task.sleep(for: .milliseconds(80))
                }
                tab = .profile
            }
        }
        .sheet(isPresented: $app.pickingService) {
            ServicePickerView(onRequested: {
                app.pickingService = false
                if app.has(.requests) { tab = .missions }
            })
        }
        // La demande qui part, puis celle qui arrive au serveur, se sentent.
        .sensoryFeedback(.impact(weight: .light), trigger: app.outgoing?.draft.creationKey) { _, key in key != nil }
        .sensoryFeedback(.success, trigger: app.deliveries)
    }

    /// Marine dans l'espace entreprise ; sinon la teinte de l'app.
    private var spaceTint: Color? { app.orgSpaceId == nil ? nil : Nexis.orgTint }

    /// La barre d'onglets prend la couleur du profil ouvert : bleu client,
    /// le même bleu pour le prestataire, marine entreprise.
    private var barTint: Color {
        app.currentSpace == .client ? Nexis.brand : app.currentSpace.tint
    }

    /// Vrai quand le bouton au-dessus de la barre porte « Demander un
    /// service » : c'est toujours le cas avec la barre Nexis.
    static var hasAccessory: Bool { true }

    /// Les onglets montrés, dans l'ordre de la barre.
    private var tabItems: [NexisTabItem] {
        var items = [NexisTabItem(tab: .home, title: app.t("navHome"), onglet: .accueil)]
        if app.has(.requests) { items.append(NexisTabItem(tab: .missions, title: app.t("navMissions"), onglet: .missions)) }
        if app.has(.money) { items.append(NexisTabItem(tab: .wallet, title: app.t("navWallet"), onglet: .portefeuille)) }
        items.append(NexisTabItem(tab: .profile, title: app.t("navProfile"), onglet: .profil))
        return items
    }
}

/// « Demander un service », dans un bouton en verre au-dessus de la barre.
private struct RequestServiceButton: View {
    @Environment(AppModel.self) private var app
    @State private var plusTaps = 0

    var body: some View { button }

    private var button: some View {
        Button {
            plusTaps += 1
            if let kept = app.keptRequest, app.has(.requests) {
                app.pickService(resuming: .kept(kept))
            } else {
                app.pickService()
            }
        } label: {
            // Sans demandes branchées, l'accessoire ouvre seulement le catalogue ;
            // une demande laissée en route se reprend d'ici.
            Label {
                Text(title)
            } icon: {
                // Le plus « Bulle de verre » tourne d'un demi-tour au toucher.
                if symbol == "plus" {
                    BulleAnimee(joue: plusTaps) { t in
                        BulleIcone(bulle: .plus, t: t, size: 17, style: Color.white)
                    }
                } else {
                    Image(systemName: symbol)
                }
            }
                .lineLimit(1)
                .minimumScaleFactor(0.8)
                .contentTransition(.opacity)
        }
        // Le bouton principal Nexis, bleu et en relief (maquette « Les pièces
        // de l'app NexisHub »).
        .buttonStyle(NexisButtonStyle(kind: .primary))
        .animation(.snappy, value: app.keptRequest?.serviceId)
    }

    private var title: String {
        guard app.has(.requests) else { return app.t("actionServices") }
        if let kept = app.keptRequest {
            return app.t("reqResumeKept", ["service": kept.serviceName(app.language)])
        }
        return app.t("requestService")
    }

    private var symbol: String {
        guard app.has(.requests) else { return "square.grid.2x2" }
        return app.keptRequest == nil ? "plus" : "arrow.uturn.forward"
    }
}

#if DEBUG
/// Captures de la CI : une demande de plomberie prête à partir.
@MainActor
enum CaptureRequest {
    static func draft(_ app: AppModel) async -> ServiceRequestDraft? {
        guard let item = try? await app.repository.serviceCatalog().first(where: { !$0.specialties.isEmpty }),
              let specialty = item.specialties.first else { return nil }
        var draft = ServiceRequestDraft(service: item, commune: "Limete")
        draft.specialty = specialty
        draft.mode = specialty.modes.first
        draft.place = .house
        draft.location = RequestLocation(latitude: -4.33, longitude: 15.32, landmark: "Près du marché")
        draft.description = "Fuite sous l’évier de la cuisine depuis ce matin."
        return draft
    }
}
#endif
