import SwiftUI

enum AppTab: Hashable {
    case home, missions, wallet, profile
}

/// Les quatre onglets dans la barre Liquid Glass du système. « Demander
/// un service » est l'action principale de l'app : sur iOS 26 et 27 elle
/// vit dans l'accessoire en verre posé au-dessus de la barre, la barre se
/// réduit quand on fait défiler ; avant iOS 26, l'accueil la porte.
struct ShellView: View {
    @Environment(AppModel.self) private var app
    @State private var tab: AppTab = .home

    var body: some View {
        @Bindable var app = app
        TabView(selection: $tab) {
            Tab(app.t("navHome"), systemImage: "house", value: AppTab.home) {
                if let orgId = app.orgSpaceId {
                    OrgHomeView(orgId: orgId, onTab: { tab = $0 })
                } else if app.providerSpace {
                    ProviderHomeView(onTab: { tab = $0 })
                } else {
                    HomeView(onPickService: { app.pickService() }, onTab: { tab = $0 })
                }
            }
            // Onglets dont la partie n'est pas encore branchée au serveur :
            // masqués, jamais remplis de données fictives.
            if app.has(.requests) {
                Tab(app.t("navMissions"), systemImage: "list.bullet.clipboard", value: AppTab.missions) {
                    if let orgId = app.orgSpaceId {
                        OrgMissionsView(orgId: orgId)
                    } else if app.providerSpace {
                        ProviderMissionsView()
                    } else {
                        MissionsView()
                    }
                }
            }
            if app.has(.money) {
                Tab(app.t("navWallet"), systemImage: "wallet.bifold", value: AppTab.wallet) {
                    if let orgId = app.orgSpaceId { OrgWalletView(orgId: orgId) } else { WalletView() }
                }
            }
            Tab(app.t("navProfile"), systemImage: "person.crop.circle", value: AppTab.profile) {
                if let orgId = app.orgSpaceId { OrgProfileView(orgId: orgId) } else { ProfileView() }
            }
        }
        // L'espace entreprise a sa teinte, sa carte marine et son profil :
        // on sent qu'on n'est plus dans son compte personnel.
        .tint(spaceTint)
        .modifier(RequestServiceAccessory(tab: tab))
        .onAppear {
            switch app.capture {
            case "missions", "missions-empty": tab = .missions
            case "wallet": tab = .wallet
            case "profile": tab = .profile
            case "org-accountant": tab = .wallet
            case "org-worker", "org-assign": tab = .missions
            case "org-space-profile": tab = .profile
            case "org-switch", "org-profile": tab = .profile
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

    /// Vrai quand l'accessoire de la barre porte « Demander un service ».
    static var hasAccessory: Bool {
        if #available(iOS 26.0, *) { return true }
        return false
    }
}

private struct RequestServiceAccessory: ViewModifier {
    @Environment(AppModel.self) private var app
    let tab: AppTab
    @State private var plusTaps = 0

    /// Côté prestataire, rien à demander ; dans un écran de mission (paiement,
    /// suivi…), l'accessoire se range avec la barre d'onglets.
    private var shown: Bool {
        !app.providerSpace && app.orgSpaceId == nil && !app.openFlowTabs.contains(tab)
    }

    func body(content: Content) -> some View {
        if #available(iOS 26.1, *) {
            content
                .tabBarMinimizeBehavior(.onScrollDown)
                .tabViewBottomAccessory(isEnabled: shown) { button }
        } else if #available(iOS 26.0, *) {
            if app.providerSpace || app.orgSpaceId != nil {
                content.tabBarMinimizeBehavior(.onScrollDown)
            } else {
                content
                    .tabBarMinimizeBehavior(.onScrollDown)
                    .tabViewBottomAccessory { button }
            }
        } else {
            content
        }
    }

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
                        BulleIcone(bulle: .plus, t: t, size: 17, style: Nexis.accent)
                    }
                } else {
                    Image(systemName: symbol)
                }
            }
                .font(.body(15, .semibold, relativeTo: .subheadline))
                .foregroundStyle(Nexis.accent)
                .lineLimit(1)
                .minimumScaleFactor(0.8)
                .frame(maxWidth: .infinity)
                .contentTransition(.opacity)
        }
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
