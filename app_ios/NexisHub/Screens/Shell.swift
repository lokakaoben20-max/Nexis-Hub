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
    /// Hauteur de la barre d'onglets, pour poser le bouton juste au-dessus.
    @State private var barHeight: CGFloat = 76
    /// Hauteur du bloc du bas (bouton et onglets), pour que le voile de
    /// la carte des services s'arrête au-dessus.
    @State private var blockHeight: CGFloat = 76
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var showsRequestButton: Bool {
        (tab == .home || tab == .missions) && !app.providerSpace && app.orgSpaceId == nil
            && !app.openFlowTabs.contains(tab)
            && !(tab == .home && (app.firstRequestCardShown || app.notificationsOpen))
    }

    /// Le bouton est là, et pas rangé par un défilement vers le bas.
    private var requestButtonShown: Bool {
        showsRequestButton && (!app.requestButtonTucked || app.serviceFanOpen)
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
                // Un seul bloc blanc en bas, avec un trait fin en haut : le grand
                // bouton « Demander un service » au-dessus des onglets, comme le
                // bouton « Jouer » de Chess.com (choix de Ben du 2026-12-26). Le
                // bouton se range en douceur quand on descend et revient quand on
                // remonte ; le bloc redevient alors les onglets seuls. La page
                // s'arrête toujours au-dessus du bloc : rien ne reste caché dessous.
                VStack(spacing: 0) {
                    if requestButtonShown {
                        // Au toucher, il se replie en « × » rond au bord droit
                        // et la carte des services s'ouvre au-dessus (overlay plus bas).
                        RequestServiceButton()
                            // Replié en « × », il reste au bord droit, sous la carte.
                            .frame(maxWidth: .infinity, alignment: .trailing)
                            .padding(.horizontal, 16)
                            .padding(.top, RequestServiceButton.gap)
                            .padding(.bottom, RequestServiceButton.toTabs)
                            .transition(reduceMotion ? .opacity : .move(edge: .bottom).combined(with: .opacity))
                    }
                    NexisTabBar(tab: $tab, items: tabItems, navy: app.orgSpaceId != nil, topLine: false) { tapped in
                        // Deux touchers sur le Profil : « Changer de profil »,
                        // comme sur Facebook.
                        if tapped == .profile && app.profileSpaces.count > 1 { app.openProfileSwitch(from: "tab-profile") }
                    }
                    .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { barHeight = $0 }
                }
                .clipped()
                .background {
                    if app.orgSpaceId == nil { Nexis.surface.ignoresSafeArea(edges: .bottom) }
                }
                .overlay(alignment: .top) {
                    if app.orgSpaceId == nil { Rectangle().fill(Nexis.line).frame(height: 0.5) }
                }
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { blockHeight = $0 }
                .animation(reduceMotion ? .easeInOut(duration: 0.2) : .smooth(duration: 0.38), value: requestButtonShown)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        // « Demander un service » en grand bouton au-dessus de la barre (choix
        // de Ben du 2026-12-26) : côté client, sur l'Accueil et Missions seulement.
        // Au toucher du « × », le fond s'assombrit, la recherche s'allonge à
        // gauche et la carte des services s'ouvre au-dessus (choix de Ben du
        // 2026-12-26, variante B « Liste », à la place de l'éventail en arc).
        .overlay {
            if showsRequestButton && app.serviceFanOpen {
                Rectangle().fill(Color.black.opacity(0.32))
                    .background(.ultraThinMaterial.opacity(0.5))
                    .ignoresSafeArea(edges: .top)
                    // Le bloc du bas reste net : le « × » s'y trouve.
                    .padding(.bottom, blockHeight)
                    .onTapGesture { app.serviceFanOpen = false }
                    .accessibilityLabel(app.t("close"))
                    .accessibilityAddTraits(.isButton)
                    .transition(.opacity)
            }
        }
        .overlay(alignment: .bottom) {
            // La carte et la recherche, à gauche du « × » dans le bloc du bas.
            if requestButtonShown {
                ServiceCard()
                    .padding(.horizontal, 16)
                    .padding(.bottom, barHeight + RequestServiceButton.toTabs + RequestServiceButton.rim)
                    .transition(.opacity)
            }
        }
        .animation(.smooth(duration: 0.3), value: app.serviceFanOpen)
        .onChange(of: tab) {
            app.serviceFanOpen = false
            app.requestButtonTucked = false
        }
        .onChange(of: app.contentScrolls) { if app.serviceFanOpen { app.serviceFanOpen = false } }
        .animation(reduceMotion ? .easeInOut(duration: 0.2) : .smooth(duration: 0.38), value: requestButtonShown)
        .onChange(of: showsRequestButton) { if !showsRequestButton { app.serviceFanOpen = false } }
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
            case "wallet", "wallet-maintenance": tab = .wallet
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
            case "fan", "fan-search", "fan-nomatch":
                Task { try? await Task.sleep(for: .seconds(1.5)); app.serviceFanOpen = true }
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
        .onChange(of: app.orgCreateRequested || app.providerCreateRequested) { _, requested in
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

/// « Demander un service » (choix de Ben du 2026-12-26, variante B de la
/// maquette « Bouton Demander NexisHub ») : un grand bouton bleu à rebord sur
/// toute la largeur, au-dessus de la barre, qui s'enfonce à l'appui comme les
/// autres boutons. Au toucher, il se replie en « × » rond au bord droit, le
/// « + » tourne, et l'éventail des services s'ouvre (choix du 2026-12-25).
/// Une demande laissée en route se reprend du même bouton.
private struct RequestServiceButton: View {
    @Environment(AppModel.self) private var app
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var plusTaps = 0

    /// Hauteur de la face, du rebord, écart avec le trait du bloc au-dessus
    /// et avec les onglets en dessous.
    static let face: CGFloat = 58
    static let rim: CGFloat = 4
    static let gap: CGFloat = 12
    static let toTabs: CGFloat = 2

    var body: some View {
        let narrow = app.serviceFanOpen
        Button {
            plusTaps += 1
            if let kept = app.keptRequest, app.has(.requests) {
                app.pickService(resuming: .kept(kept))
            } else if app.has(.requests) {
                // Le « + » tourne et devient « × » ; le même doigt referme.
                app.serviceFanOpen.toggle()
            } else {
                app.pickService()
            }
        } label: {
            HStack(spacing: 10) {
                Group {
                    // Le plus « Bulle de verre » tourne d'un demi-tour au toucher.
                    if symbol == "plus" || narrow {
                        BulleAnimee(joue: plusTaps) { t in
                            BulleIcone(bulle: .plus, t: t, size: 20, style: Color.white)
                        }
                    } else {
                        Image(systemName: symbol).font(.system(size: 18, weight: .bold))
                    }
                }
                .rotationEffect(.degrees(narrow ? 135 : 0))
                .animation(reduceMotion ? nil : .spring(response: 0.42, dampingFraction: 0.78), value: narrow)
                if !narrow {
                    Text(title)
                        .font(.body(16, .bold, relativeTo: .headline))
                        .lineLimit(1)
                        .transition(.opacity)
                }
            }
            .foregroundStyle(.white)
            .frame(maxWidth: narrow ? Self.face : .infinity)
            .frame(width: narrow ? Self.face : nil, height: Self.face)
        }
        .buttonStyle(RequestButtonStyle(round: narrow))
        .accessibilityLabel(narrow ? app.t("close") : title)
        .animation(reduceMotion ? nil : .smooth(duration: 0.32), value: narrow)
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

/// Face bleue sur son rebord plus foncé, qui s'enfonce de 3 points à l'appui.
private struct RequestButtonStyle: ButtonStyle {
    let round: Bool

    func makeBody(configuration: Configuration) -> some View {
        let radius: CGFloat = round ? RequestServiceButton.face / 2 : 14
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        let down = configuration.isPressed
        return configuration.label
            .background(shape.fill(Nexis.brand))
            .clipShape(shape)
            .offset(y: down ? 3 : 0)
            .background(alignment: .top) {
                shape.fill(Color(hex: 0x0645B8))
                    .frame(height: RequestServiceButton.face)
                    .offset(y: RequestServiceButton.rim)
            }
            .padding(.bottom, RequestServiceButton.rim)
            .contentShape(shape)
            .animation(.easeOut(duration: 0.08), value: down)
    }
}

/// Le grand bouton se range quand on descend dans la page et revient dès
/// qu'on remonte (choix de Ben du 2026-12-26). En douceur : il faut avoir
/// glissé d'une petite distance dans le même sens pour qu'il bouge, afin qu'un
/// doigt qui hésite ne le fasse pas clignoter.
struct TucksRequestButton: ViewModifier {
    @Environment(AppModel.self) private var app
    /// Distance parcourue dans le sens actuel du défilement.
    @State private var run: CGFloat = 0

    /// Ce qu'il faut glisser dans un sens pour ranger ou ressortir le bouton.
    static let threshold: CGFloat = 24

    func body(content: Content) -> some View {
        content.onScrollGeometryChange(for: CGFloat.self) { geo in
            geo.contentOffset.y + geo.contentInsets.top
        } action: { old, new in
            // En haut de page, le bouton est toujours là.
            if new <= 4 { run = 0; app.requestButtonTucked = false; return }
            let step = new - old
            run = (run >= 0) == (step >= 0) ? run + step : step
            if run > Self.threshold { app.requestButtonTucked = true }
            else if run < -Self.threshold { app.requestButtonTucked = false }
        }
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

/// La carte des services du « × » (choix de Ben du 2026-12-26, variante B
/// « Liste » de la maquette « Carte des services au-dessus de la recherche
/// NexisHub ») : elle remplace l'éventail en arc. Une carte s'ouvre juste
/// au-dessus de la recherche, avec une ligne par service : les quatre que la
/// personne a demandés le plus récemment, et un service nouveau marqué
/// « Nouveau » ; sans historique, les premiers du catalogue. « Tout voir »
/// ouvre la page « Tous les services ». Ce qu'on tape remplace la liste par ce
/// qui correspond ; « Décrire mon besoin » reste toujours en bas.
private struct ServiceCard: View {
    @Environment(AppModel.self) private var app
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var catalog: [CatalogService] = []
    @State private var query = ""
    @FocusState private var searching: Bool

    /// Écart entre la carte et la recherche.
    static let gap: CGFloat = 10

    var body: some View {
        let open = app.serviceFanOpen
        VStack(alignment: .trailing, spacing: Self.gap) {
            card
                .opacity(open ? 1 : 0)
                .scaleEffect(open || reduceMotion ? 1 : 0.97, anchor: .bottom)
                .offset(y: open || reduceMotion ? 0 : 16)
                .animation(reduceMotion ? .easeInOut(duration: 0.2) : .smooth(duration: 0.34), value: open)
                .allowsHitTesting(open)
            searchField
                .padding(.trailing, RequestServiceButton.face + 10)
                .scaleEffect(x: open ? 1 : 0.1, y: 1, anchor: .trailing)
                .opacity(open ? 1 : 0)
                .animation(reduceMotion ? nil : .smooth(duration: 0.4), value: open)
                .allowsHitTesting(open)
                .frame(height: RequestServiceButton.face)
        }
        .task {
            catalog = (try? await app.repository.serviceCatalog()) ?? []
            captureQuery()
        }
        .onChange(of: open) {
            if !open { query = ""; searching = false } else { captureQuery() }
        }
    }

    private func captureQuery() {
        if app.capture == "fan-search" { query = "fuite" }
        if app.capture == "fan-nomatch" { query = "zzzz" }
    }

    private var needle: String { query.trimmingCharacters(in: .whitespaces) }

    /// Ce que la carte montre : les résultats de la recherche, sinon les
    /// services récents et un nouveau.
    private var items: [CatalogService] {
        guard !needle.isEmpty else { return ServiceFanOrder.pick(catalog) }
        return Array(catalog.filter {
            $0.name(app.language).localizedStandardContains(needle)
                || $0.baseName.localizedStandardContains(needle)
                || $0.specialties.contains { $0.name(app.language).localizedStandardContains(needle) }
        }.prefix(4))
    }

    private var card: some View {
        let shown = items
        return VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .firstTextBaseline) {
                Text(app.t(!needle.isEmpty ? (shown.isEmpty ? "noServiceMatches" : "searchResults") : "yourServices"))
                    .font(.title(14, relativeTo: .subheadline))
                    .foregroundStyle(Nexis.ink)
                Spacer(minLength: 8)
                if needle.isEmpty {
                    Button {
                        app.serviceFanOpen = false
                        app.pickService()
                    } label: {
                        HStack(spacing: 2) {
                            Text(app.t("seeAll"))
                            Image(systemName: "chevron.right").font(.system(size: 11, weight: .bold))
                        }
                        .font(.body(13, .semibold, relativeTo: .footnote))
                        .foregroundStyle(Nexis.accent)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(.horizontal, 2)
            ForEach(Array(shown.enumerated()), id: \.element.id) { index, item in
                if index > 0 { Rectangle().fill(Nexis.line).frame(height: 0.5) }
                row(item)
            }
            describeRow.padding(.top, shown.isEmpty ? 4 : 10)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .nxCard(padding: 14)
        .shadow(color: .black.opacity(0.16), radius: 18, y: 10)
        .animation(reduceMotion ? nil : .snappy, value: needle)
    }

    private func row(_ item: CatalogService) -> some View {
        let name = item.name(app.language)
        return Button {
            app.serviceFanOpen = false
            app.pickService(resuming: .service(item.id))
        } label: {
            HStack(spacing: 12) {
                ServiceTile(item, size: 42)
                VStack(alignment: .leading, spacing: 1) {
                    HStack(spacing: 6) {
                        Text(name)
                            .font(.body(15, .semibold, relativeTo: .subheadline))
                            .foregroundStyle(Nexis.ink)
                            .lineLimit(1)
                        if item.isNew { NewTag() }
                    }
                    if let detail = detail(item) {
                        Text(detail)
                            .font(.body(12.5, relativeTo: .caption1))
                            .foregroundStyle(Nexis.muted)
                            .lineLimit(1)
                    }
                }
                Spacer(minLength: 4)
                Image(systemName: "chevron.right")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(Nexis.muted)
            }
            .padding(.vertical, 7)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
        .accessibilityLabel(item.isNew ? app.t("fanNewService", ["service": name]) : name)
    }

    /// Sous le nom : quand on l'a demandé, ou qu'il est nouveau ; la
    /// spécialité trouvée pendant une recherche.
    private func detail(_ item: CatalogService) -> String? {
        if !needle.isEmpty, !item.name(app.language).localizedStandardContains(needle),
           !item.baseName.localizedStandardContains(needle),
           let match = item.specialties.lazy.map({ $0.name(self.app.language) })
               .first(where: { $0.localizedStandardContains(self.needle) }) {
            return app.t("searchMatchSpecialty", ["name": match])
        }
        if let date = item.lastRequested { return RequestedWhen.text(date, language: app.language) }
        if item.isNew { return app.t("serviceJustAdded") }
        return nil
    }

    private var describeRow: some View {
        Button {
            app.serviceFanOpen = false
            app.pickService(resuming: .describe)
        } label: {
            HStack(spacing: 10) {
                Image(systemName: "square.and.pencil")
                    .font(.system(size: 17, weight: .semibold))
                    .foregroundStyle(Nexis.accent)
                Text(app.t("describeNeed"))
                    .font(.body(14, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Nexis.ink)
                Spacer(minLength: 4)
                Image(systemName: "chevron.right")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(Nexis.muted)
            }
            .padding(.horizontal, 12)
            .frame(minHeight: 46)
            .background(Nexis.brand.opacity(0.1), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private var searchField: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass")
                .font(.system(size: 16, weight: .semibold))
                .foregroundStyle(Nexis.muted)
            TextField(app.t("searchService"), text: $query)
                .font(.body(15, .medium))
                .foregroundStyle(Nexis.ink)
                .focused($searching)
                .submitLabel(.search)
                .onSubmit {
                    app.serviceFanOpen = false
                    if let first = items.first { app.pickService(resuming: .service(first.id)) }
                    else { app.pickService(resuming: .describe) }
                }
            if !query.isEmpty {
                Button { query = "" } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(Nexis.muted)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(app.t("close"))
            }
        }
        .padding(.horizontal, 16)
        .frame(height: 52)
        .frame(maxWidth: .infinity)
        .modifier(FanBubbleGlass(capsule: true))
    }
}

/// L'étiquette rouge « Nouveau » d'un service tout juste approuvé.
struct NewTag: View {
    @Environment(AppModel.self) private var app
    var body: some View {
        Text(app.t("newPill"))
            .font(.body(10.5, .bold, relativeTo: .caption2))
            .foregroundStyle(.white)
            .padding(.horizontal, 7).padding(.vertical, 2)
            .background(Nexis.danger, in: Capsule())
            .accessibilityHidden(true)
    }
}

/// « Il y a 2 jours » : quand un service a été demandé, dans la langue de l'app.
enum RequestedWhen {
    static func text(_ date: Date, language: String, now: Date = .now) -> String {
        let formatter = RelativeDateTimeFormatter()
        formatter.locale = Locale(identifier: language)
        formatter.unitsStyle = .full
        formatter.dateTimeStyle = .named
        let text = formatter.localizedString(for: date, relativeTo: now)
        return text.prefix(1).uppercased() + text.dropFirst()
    }
}

/// Le verre d'iOS 26 et 27 sur les bulles de l'éventail ; avant, une carte pleine.
private struct FanBubbleGlass: ViewModifier {
    var capsule = false
    func body(content: Content) -> some View {
        if #available(iOS 26.0, *) {
            content.glassEffect(Glass.regular.interactive(), in: Capsule())
        } else {
            content
                .background(Nexis.surface, in: Capsule())
                .shadow(color: .black.opacity(0.18), radius: 10, y: 4)
        }
    }
}

/// Le verre bleu d'iOS 26 et 27 sur le bouton ; avant, le bleu Nexis plein.
/// L'ordre des services de l'éventail et des pastilles de l'accueil.
enum ServiceFanOrder {
    static func pick(_ catalog: [CatalogService]) -> [CatalogService] {
        let recent = catalog.filter { $0.lastRequested != nil }
            .sorted { ($0.lastRequested ?? .distantPast) > ($1.lastRequested ?? .distantPast) }
        let fresh = catalog.first { item in item.isNew && !recent.prefix(4).contains { $0.id == item.id } }
        let room = fresh == nil ? 4 : 3
        var list = Array(recent.prefix(room))
        for item in catalog where list.count < room
            && !list.contains(where: { $0.id == item.id }) && item.id != fresh?.id {
            list.append(item)
        }
        if let fresh { list.append(fresh) }
        return list
    }
}
