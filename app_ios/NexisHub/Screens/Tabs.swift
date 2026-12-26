import SwiftUI

// MARK: - Missions

struct MissionsView: View {
    @Environment(AppModel.self) private var app
    @State private var missions: [Mission] = []
    @State private var loaded = false
    @State private var showDone = false
    @State private var flow = MissionFlow()
    /// La mission qui vient d'arriver au serveur, mise en avant un instant.
    @State private var highlighted: Int?
    /// Demandes arrivées déjà vues par cette liste.
    @State private var seenDeliveries: Int?

    var body: some View {
        let list = showDone ? missions.filter { $0.status == .completed } : missions.filter(\.isActive)
        NavigationStack(path: $flow.path) {
            List {
                Section {
                    NexisChoix(app.t("myMissions"), selection: $showDone, options: [(false, app.t("tabOngoing")), (true, app.t("tabDone"))])
                    .listRowBackground(Color.clear)
                    .listRowInsets(EdgeInsets())
                }
                Section {
                    if !showDone, let outgoing = app.outgoing {
                        OutgoingRow(outgoing: outgoing)
                            .transition(.move(edge: .top).combined(with: .opacity))
                    }
                    if !loaded {
                        MissionRowsPlaceholder()
                    } else if list.isEmpty, showDone || app.outgoing == nil {
                        VStack(spacing: 6) {
                            Illustration.aucuneMission.image(height: 190)
                            Text(app.t("noMissions"))
                                .font(.body(15)).foregroundStyle(Nexis.muted)
                        }
                        .frame(maxWidth: .infinity)
                        .listRowBackground(Color.clear)
                    }
                    // Une carte par mission, comme Winix (choix de Ben du 2026-12-25).
                    ForEach(list) { mission in
                        Button { flow.open(mission, app: app) } label: {
                            MissionRow(mission: mission)
                                .padding(6)
                                .background(highlighted == mission.id ? Nexis.accent.opacity(0.10) : Nexis.surface,
                                            in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                                .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous)
                                    .strokeBorder(Nexis.line, lineWidth: 1))
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .missionMenu(mission, flow: flow)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                        .listRowInsets(EdgeInsets(top: 4, leading: 18, bottom: 4, trailing: 18))
                    }
                }
            }
            .onScrollPhaseChange { _, phase in if phase.isScrolling { app.contentScrolls &+= 1 } }
            .modifier(TucksRequestButton())
            .scrollContentBackground(.hidden)
            .background(Nexis.bg)
            .greetingHeader(app.t("myMissions"))
            .missionDestinations()
            .animation(.snappy, value: list.map(\.id))
            .animation(.snappy, value: app.outgoing)
            .animation(.easeOut(duration: 0.6), value: highlighted)
            .refreshable { await load() }
            .liveRefresh { await load() }
        }
        .missionFlow(flow, tab: .missions)
        .onChange(of: app.deliveries) { flow.say(app.t("requestSent")) }
        .onAppear {
            if let routes = MissionRoute.forCapture(app.capture), flow.path.isEmpty,
               !MissionRoute.providerCaptures.contains(app.capture ?? "") {
                flow.path = routes
            }
        }
    }

    private func load() async {
        guard let fresh = try? await app.repository.missions() else {
            loaded = true
            return
        }
        let known = Set(missions.map(\.id))
        let arrived = seenDeliveries.map { app.deliveries > $0 } ?? false
        seenDeliveries = app.deliveries
        missions = fresh
        loaded = true
        // La demande arrivée prend la place de sa ligne « Envoi… ».
        if arrived, let new = fresh.first(where: { !known.contains($0.id) && $0.isActive }) {
            highlighted = new.id
            try? await Task.sleep(for: .seconds(2.5))
            if highlighted == new.id { highlighted = nil }
        }
    }
}

// MARK: - Portefeuille

struct WalletView: View {
    @Environment(AppModel.self) private var app
    @State private var wallet: Wallet = .empty
    @State private var movements: [Movement] = []
    @State private var comingSoon: SheetTitle?

    var body: some View {
        NavigationStack {
            List {
                Section {
                    WalletCard(wallet: wallet) { comingSoon = SheetTitle(app.t("actionWithdraw")) }
                        .listRowBackground(Color.clear)
                        .listRowInsets(EdgeInsets())
                }
                Section {
                    if movements.isEmpty {
                        Text(app.t("noMissions"))
                            .font(.body(15)).foregroundStyle(Nexis.muted)
                    }
                    ForEach(movements) { movement in
                        MovementRow(movement: movement)
                    }
                } header: {
                    Text(app.t("recentMovements")).font(.title(18)).foregroundStyle(Nexis.ink).textCase(nil)
                }
            }
            .scrollContentBackground(.hidden)
            .background(Nexis.bg)
            .greetingHeader(app.t("navWallet"))
            .moneyScreen()
            .sheet(item: $comingSoon) { item in ComingSoonView(title: item.id) }
            .task(id: app.revision) {
                wallet = (try? await app.repository.wallet()) ?? .empty
                movements = (try? await app.repository.movements()) ?? []
            }
        }
    }
}

struct MovementRow: View {
    @Environment(AppModel.self) private var app
    let movement: Movement

    var body: some View {
        HStack(spacing: 14) {
            Image(systemName: symbol)
                .font(.system(size: 16, weight: .semibold))
                .foregroundStyle(tint)
                .frame(width: 40, height: 40)
                .background(tint.opacity(0.12), in: Circle())
            VStack(alignment: .leading, spacing: 3) {
                Text(movement.label)
                    .font(.body(15, .semibold)).foregroundStyle(Nexis.ink).lineLimit(1)
                Text([app.day(movement.when), app.paymentLabel(movement.state)]
                        .compactMap { $0 }.joined(separator: " · "))
                    .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                    .lineLimit(1).truncationMode(.tail)
            }
            .layoutPriority(1)
            Spacer(minLength: 6)
            Text(app.amountsHidden ? "•••" : (movement.amount.minorUnits > 0 ? "+" : "")
                 + app.money(movement.amount))
                .font(.title(14, .semibold, relativeTo: .subheadline))
                // Les « + » en vert, les « − » en rouge (choix de Ben du 2026-12-25).
                .foregroundStyle(movement.amount.minorUnits > 0 ? Nexis.ok : movement.amount.minorUnits < 0 ? Nexis.danger : Nexis.ink)
                .monospacedDigit()
                .fixedSize()
        }
        .accessibilityElement(children: .combine)
    }

    private var symbol: String {
        switch movement.kind {
        case .payment: return "lock.shield.fill"
        case .refund: return "arrow.uturn.backward"
        case .release: return "checkmark.seal.fill"
        case .deposit: return "arrow.down.to.line"
        case .withdrawal: return "arrow.up.to.line"
        }
    }

    private var tint: Color {
        switch movement.state {
        case .secured: return Nexis.accent
        case .refunded, .available: return Nexis.ok
        case .blocked: return Nexis.danger
        case .released, .none: return Nexis.muted
        }
    }
}

// MARK: - Profil

struct ProfileView: View {
    @Environment(AppModel.self) private var app
    @State private var profile: Profile?
    @State private var devicesCount = 1
    @State private var worksAsked = false
    @State private var diagnosticChoice: DiagnosticChoice?
    @State private var orgs: [Organization] = []
    @State private var invites: [OrgInvitation] = []
    @State private var team = false
    @State private var flow = MissionFlow()

    var body: some View {
        NavigationStack(path: $flow.path) {
            ScrollViewReader { proxy in
            List {
                if let profile {
                    // Le haut du Profil sur le modèle choisi par Ben (2026-12-23) :
                    // grand avatar, étiquettes, « Changer de profil » et « Modifier »,
                    // puis les chiffres.
                    Section {
                        ProfileHero(profile: profile, onEdit: { flow.push(.profileInfo) },
                                    onPhoto: { flow.push(.photo("me")) })
                        ProfileStats()
                            .listRowSeparator(.hidden)
                    }
                    if profile.providerStatus == .pending {
                        Section {
                            InfoNote(text: app.t("providerPendingHint"), systemImage: "hourglass")
                                .listRowBackground(Color.clear)
                                .listRowInsets(EdgeInsets())
                        }
                    }
                }
                if team {
                    // Admins NexisHub seulement : la console d'équipe et ses confirmations.
                    Section {
                        row("person.badge.shield.checkmark", app.t("teamSpace"), app.t("teamSpaceSub"), .team)
                    }
                }
                if !app.has(.provider) {
                    // Devenir prestataire : pas encore branché au serveur.
                } else if let profile, profile.providerStatus == nil {
                    Section {
                        row("briefcase", app.t("becomeProvider"), app.t("becomeProviderSub"), .becomeProvider)
                    }
                } else if profile != nil {
                    Section {
                        // Preuves de réalisations : vues seulement par l'équipe ; un point si elle en demande.
                        row("photo.stack", app.t("myWorks"), app.t(worksAsked ? "worksAskedShort" : "myWorksSub"), .portfolio)
                            .badge(worksAsked ? 1 : 0)
                        // Diagnostic offert ou payant : au choix du prestataire.
                        row("magnifyingglass", app.t("diagSetting"), app.diagnosticChoiceText(diagnosticChoice), .diagnosticSetting)
                    }
                }
                if profile != nil && app.has(.organizations) {
                    orgSection
                }
                // À propos est dans la roue, sous Aide et informations (style Winix).
                // Langue, notifications, appareils et sécurité sont dans les
                // réglages (la roue en haut). Aide et litiges tout en bas :
                // le casque du haut y mène déjà.
                if app.has(.help) {
                    Section {
                        row("questionmark.bubble", app.t("helpDisputes"), app.t("helpDisputesSub"), .help)
                    }
                }
                // Se déconnecter est dans la roue, sous Session (style Winix).
            }
            .scrollContentBackground(.hidden)
            .background(Nexis.bg)
            .greetingHeader(app.t("navProfile")) {
                if app.has(.help) {
                    HeaderIconButton(systemImage: "headphones", label: app.t("help")) { flow.push(.help) }
                }
                HeaderIconButton(systemImage: "gearshape", label: app.t("settingsTitle")) { app.settingsOpen = true }
            }
            .missionDestinations()
            .sheet(isPresented: Binding(get: { app.settingsOpen }, set: { app.settingsOpen = $0 })) {
                ProfileSettingsSheet(isProvider: profile?.isProvider == true, devicesCount: devicesCount) { route in
                    Task { @MainActor in
                        try? await Task.sleep(for: .milliseconds(350))
                        flow.push(route)
                    }
                }
            }
            .task(id: app.revision) {
                profile = try? await app.repository.profile()
                devicesCount = (try? await app.repository.devices())?.count ?? 1
                team = await app.repository.isTeamMember()
                if app.has(.provider) {
                    worksAsked = ((try? await app.repository.portfolioRequest()) ?? nil) != nil
                    diagnosticChoice = (try? await app.repository.diagnosticChoice()) ?? nil
                }
                if app.has(.organizations) {
                    orgs = (try? await app.repository.organizations()) ?? []
                    invites = (try? await app.repository.invitations()) ?? []
                }
            }
            .task {
                // Capture de la CI : la ligne « Créer un espace entreprise » au milieu de l'écran.
                guard app.capture == "org-profile" else { return }
                try? await Task.sleep(for: .milliseconds(700))
                proxy.scrollTo("org-create", anchor: .center)
            }
            }
        }
        .missionFlow(flow, tab: .profile)
        .onChange(of: app.orgCreateRequested, initial: true) { _, requested in
            guard requested else { return }
            app.orgCreateRequested = false
            flow.path = [.orgCreate]
        }
        .onChange(of: app.providerCreateRequested, initial: true) { _, requested in
            guard requested else { return }
            app.providerCreateRequested = false
            flow.path = [.becomeProvider]
        }
        .onAppear {
            if app.capture == "org-switch" || app.capture == "profile-switch" { app.switchingProfile = true }
            if app.capture == "profile-settings" { app.settingsOpen = true }
            if let capture = app.capture, MissionRoute.profileCaptures.contains(capture), flow.path.isEmpty,
               let routes = MissionRoute.forCapture(capture) {
                flow.path = routes
            }
        }
    }

    /// Espace entreprise : invitations reçues, entreprises de la personne,
    /// changer d'espace, créer un espace.
    @ViewBuilder
    private var orgSection: some View {
        Section {
            ForEach(invites) { invite in
                row("envelope.badge", app.t("orgInviteRow", ["name": Organization.shortName(of: invite.orgName)]),
                    app.t("orgInviteRowSub"), .orgInvitation(invite.id))
            }
            ForEach(orgs) { org in
                if org.isOpen {
                    Button { app.openOrgSpace(org.id) } label: {
                        HStack {
                            rowLabel("building.2", org.shortName, app.roleName(org.myRole))
                            Spacer()
                            if app.orgSpaceId == org.id {
                                Image(systemName: "checkmark").foregroundStyle(Nexis.accent)
                            }
                        }
                        .contentShape(Rectangle())
                    }
                } else {
                    row("building.2", org.shortName, app.t(org.status == .correction ? "orgFixTitle" : "orgTimeReview"),
                        .orgStatus(org.id))
                }
            }
            // « Changer d'espace » faisait doublon avec la carte « Changer de profil ».
            row("building.2.crop.circle", app.t("orgCreateRow"), app.t("orgCreateRowSub"), .orgCreate)
                .id("org-create")
        }
    }

    private func row(_ symbol: String, _ title: String, _ subtitle: String?, _ route: MissionRoute) -> some View {
        Button { flow.push(route) } label: {
            HStack {
                rowLabel(symbol, title, subtitle)
                Spacer()
                Image(systemName: "chevron.right")
                    .font(.system(size: 14, weight: .bold))
                    .foregroundStyle(Nexis.ink)
            }
            .contentShape(Rectangle())
        }
    }

    private func rowLabel(_ symbol: String, _ title: String, _ subtitle: String?) -> some View {
        HStack(spacing: 12) {
            NexisRowIcon(symbol: symbol)
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.body(16, .semibold)).foregroundStyle(Nexis.ink)
                if let subtitle {
                    Text(subtitle).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                }
            }
        }
    }
}
