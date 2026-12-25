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

    private var showsRequestButton: Bool {
        (tab == .home || tab == .missions) && !app.providerSpace && app.orgSpaceId == nil
            && !app.openFlowTabs.contains(tab)
    }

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
                    NexisTabBar(tab: $tab, items: tabItems, tint: barTint, navy: app.orgSpaceId != nil) { tapped in
                        // Deux touchers sur le Profil : « Changer de profil »,
                        // comme sur Facebook.
                        if tapped == .profile && app.profileSpaces.count > 1 { app.openProfileSwitch(from: "tab-profile") }
                    }
                }
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        // « Demander un service » en bas à droite (choix de Ben du 2026-12-25,
        // maquette « Bouton en bas à droite NexisHub ») : côté client, sur
        // l'Accueil et Missions seulement, en verre bleu d'iOS.
        .overlay(alignment: .bottomTrailing) {
            if showsRequestButton {
                RequestServiceButton(tab: tab)
                    .padding(.trailing, 16)
                    .padding(.bottom, 88)
                    .transition(.scale(scale: 0.6).combined(with: .opacity))
            }
        }
        .animation(.snappy, value: showsRequestButton)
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

/// « Demander un service » en bas à droite : d'habitude le « + » seul ; à
/// l'arrivée sur l'écran, puis de temps en temps, il s'allonge 3 secondes pour
/// montrer son texte, et il se replie dès qu'on fait défiler. Une demande
/// laissée en route le garde allongé, pour la reprendre.
private struct RequestServiceButton: View {
    @Environment(AppModel.self) private var app
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    let tab: AppTab
    @State private var open = false
    @State private var plusTaps = 0
    @State private var titleWidth: CGFloat = 0
    @State private var lastScroll = Date.distantPast

    var body: some View {
        let expanded = open || app.keptRequest != nil
        Button {
            plusTaps += 1
            if let kept = app.keptRequest, app.has(.requests) {
                app.pickService(resuming: .kept(kept))
            } else {
                app.pickService()
            }
        } label: {
            // Le « + » reste à la même place, collé au bord droit : seule la
            // largeur s'ouvre vers la gauche, et le texte arrive en fondu dans
            // l'espace qui s'ouvre. Rien n'est ajouté ni retiré de la mise en
            // page, pour que le verre se déforme au lieu d'être recréé
            // (retour de Ben du 25/12 sur iPhone : le bouton « sautait »).
            HStack(spacing: 0) {
                Text(title)
                    .font(.body(15, .bold, relativeTo: .headline))
                    .lineLimit(1)
                    .fixedSize()
                    .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { titleWidth = $0 }
                    .frame(width: expanded ? titleWidth : 0, alignment: .trailing)
                    .clipped()
                    // Le fondu a sa propre courbe ; la largeur suit celle du bouton.
                    .animation(reduceMotion ? nil : .easeOut(duration: expanded ? 0.28 : 0.12).delay(expanded ? 0.08 : 0)) {
                        $0.opacity(expanded ? 1 : 0)
                    }
                    .padding(.leading, expanded ? 20 : 0)
                    .accessibilityHidden(true)
                Group {
                    // Le plus « Bulle de verre » tourne d'un demi-tour au toucher.
                    if symbol == "plus" {
                        BulleAnimee(joue: plusTaps) { t in
                            BulleIcone(bulle: .plus, t: t, size: 20, style: Color.white)
                        }
                    } else {
                        Image(systemName: symbol).font(.system(size: 18, weight: .bold))
                    }
                }
                .frame(width: 58, height: 58)
            }
            .foregroundStyle(.white)
            .modifier(RequestGlass())
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(title)
        .animation(reduceMotion ? nil : .smooth(duration: 0.38), value: expanded)
        // À chaque arrivée sur l'Accueil ou Missions : 3 secondes allongé, puis
        // encore trois fois, toutes les 90 secondes. Pas d'allongement juste
        // après un défilement, pour qu'il ne clignote pas.
        .task(id: tab) {
            for round in 0..<4 {
                try? await Task.sleep(for: .seconds(round == 0 ? 0.6 : 90))
                if Task.isCancelled { return }
                if Date().timeIntervalSince(lastScroll) < 2 { continue }
                open = true
                try? await Task.sleep(for: .seconds(3))
                if Task.isCancelled { return }
                open = false
            }
        }
        .onChange(of: app.contentScrolls) {
            lastScroll = Date()
            if open { open = false }
        }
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

/// Le verre bleu d'iOS 26 et 27 sur le bouton ; avant, le bleu Nexis plein.
private struct RequestGlass: ViewModifier {
    func body(content: Content) -> some View {
        if #available(iOS 26.0, *) {
            content.glassEffect(Glass.regular.tint(Nexis.brand.opacity(0.85)).interactive(), in: Capsule())
        } else {
            content
                .background(Nexis.brand, in: Capsule())
                .shadow(color: Nexis.brand.opacity(0.3), radius: 10, y: 5)
        }
    }
}

