import SwiftUI

/// Accueil client, d'après la maquette validée du 22 novembre : salutation,
/// une seule carte de portefeuille, quatre actions rapides, puis les
/// prestations (En cours d'abord, Terminées ensuite).
struct HomeView: View {
    @Environment(AppModel.self) private var app
    let onPickService: () -> Void
    let onTab: (AppTab) -> Void

    @State private var profile: Profile?
    @State private var wallet: Wallet = .empty
    @State private var missions: [Mission] = []
    @State private var loaded = false
    @State private var showDone = false
    @State private var comingSoon: SheetTitle?
    @State private var notifications: NotificationPage = .empty
    @State private var showingNotifications = false
    @State private var flow = MissionFlow()

    /// Missions montrées ici ; le reste est dans l'onglet Missions.
    private let shown = 2

    var body: some View {
        NavigationStack(path: $flow.path) {
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    if app.has(.money) {
                        // Retirer est sur la carte du solde, comme Winix : plus
                        // de rangée d'actions rapides en double.
                        WalletCard(wallet: wallet) { comingSoon = SheetTitle(app.t("actionWithdraw")) }
                    }
                    // Les cartes qui défilent ; sans annonce, rien ne reste à leur
                    // place. Le compte des captures est déjà prestataire : on y montre tout.
                    if !cards.isEmpty { HomeCards(cards: cards) }
                    // Les services en pastilles de couleur, les plus récents
                    // d'abord : un toucher ouvre la demande (modèles de Ben du 2026-12-25).
                    if app.has(.requests) { ServicePills() }
                    if !app.has(.requests) {
                        servicesSoon
                    } else if !loaded {
                        lastServicesPlaceholder
                    } else if missions.isEmpty, app.outgoing == nil {
                        firstRequest
                    } else {
                        lastServices
                    }
                }
                .padding(.horizontal, 18)
                .padding(.bottom, 24)
            }
            .onScrollPhaseChange { _, phase in if phase.isScrolling { app.contentScrolls &+= 1 } }
            .modifier(TucksRequestButton())
            .background(Nexis.bg)
            // Le titre « Accueil » reste à gauche, même quand on fait défiler
            // (choix de Ben) : une barre à nous à la place du grand titre.
            .greetingHeader(greeting) {
                if !ShellView.hasAccessory {
                    HeaderIconButton(systemImage: "plus", label: app.t("requestService"), action: onPickService)
                }
                // La cloche : un point rouge quand une notification n'a pas été lue.
                if app.has(.bell) {
                    HeaderIconButton(systemImage: "bell", label: app.t("notifications"),
                                     dot: notifications.unreadCount > 0) {
                        showingNotifications = true
                    }
                }
                // Le rond du profil (initiales tant qu'il n'y a pas de photo) :
                // il ouvre « Changer de profil » quand la personne en a
                // plusieurs, le Profil sinon.
                if let profile {
                    Button {
                        if app.profileSpaces.count > 1 { app.openProfileSwitch(from: "home-avatar") } else { onTab(.profile) }
                    } label: {
                        InitialsAvatar(initials: profile.initials, size: 38, photoKey: "me")
                            .profileSwitchSource("home-avatar")
                            .overlay(alignment: .topTrailing) {
                                if app.otherSpacesNews > 0 {
                                    Circle().fill(Nexis.newBadge)
                                        .frame(width: 12, height: 12)
                                        .overlay(Circle().strokeBorder(Nexis.surface, lineWidth: 2))
                                        .offset(x: 2, y: -2)
                                }
                            }
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(app.t(app.profileSpaces.count > 1 ? "profileSwitchTitle" : "navProfile"))
                    .task { await app.loadProfileSpaces() }
                }
            }
            .onAppear { if app.capture == "notifications-empty" || app.capture == "notifications-offline" { showingNotifications = true } }
            .navigationDestination(isPresented: $showingNotifications) {
                NotificationsView(page: $notifications)
            }
            .onChange(of: showingNotifications) { app.notificationsOpen = showingNotifications }
            .sheet(item: $comingSoon) { item in ComingSoonView(title: item.id) }
            .missionDestinations()
            .liveRefresh { await load() }
        }
        .missionFlow(flow, tab: .home)
    }

    private var cards: [HomeCard] {
        HomeCard.visible(features: app.repository.features, canBecomeProvider: app.canBecomeProvider || app.capture != nil)
    }

    /// Le titre de l'accueil reprend le nom de l'onglet, sans salutation
    /// (choix de Ben du 2026-12-26).
    private var greeting: String { app.t("navHome") }

    private func load() async {
        let repo = app.repository
        profile = try? await repo.profile()
        if app.has(.money) { wallet = (try? await repo.wallet()) ?? .empty }
        if app.has(.requests) { missions = (try? await repo.missions()) ?? [] }
        // Hors ligne : la cloche garde ce qu'elle montrait.
        if app.has(.bell), let page = try? await repo.notifications(before: nil) { notifications = page }
        loaded = true
    }

    /// Les deux dernières prestations, pendant la première lecture.
    private var lastServicesPlaceholder: some View {
        VStack(alignment: .leading, spacing: 12) {
            NexisSectionHeader(title: app.t("lastServices"))
            VStack(spacing: 0) { MissionRowsPlaceholder(count: shown, padded: true) }
                .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        }
    }

    private var quickActions: some View {
        HStack(alignment: .top, spacing: 0) {
            QuickAction(symbol: "square.grid.2x2.fill", label: app.t("actionServices"),
                        action: onPickService)
            QuickAction(symbol: "arrow.up.to.line", label: app.t("actionWithdraw")) {
                comingSoon = SheetTitle(app.t("actionWithdraw"))
            }
            QuickAction(symbol: "clock.arrow.circlepath", label: app.t("actionHistory")) {
                onTab(.wallet)
            }
            QuickAction(symbol: "ellipsis", label: app.t("actionMore")) {
                comingSoon = SheetTitle(app.t("actionMore"))
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel(app.t("quickActions"))
    }

    /// Demandes pas encore branchées au serveur : le catalogue se regarde, et
    /// la personne sait où demander en attendant.
    private var servicesSoon: some View {
        VStack(spacing: 14) {
            Text(app.t("comingSoon"))
                .font(.title(20))
                .foregroundStyle(Nexis.ink)
                .multilineTextAlignment(.center)
            Text(app.t("servicesComingSoon"))
                .font(.body(15)).foregroundStyle(Nexis.muted)
                .multilineTextAlignment(.center)
            Button(action: onPickService) {
                WideLabel(text: app.t("actionServices"), systemImage: "square.grid.2x2")
            }
            .nxProminentButton()
        }
        .frame(maxWidth: .infinity)
        .nxCard(padding: 22)
    }

    private var firstRequest: some View {
        VStack(spacing: 14) {
            Text(app.t("firstRequestTitle"))
                .font(.title(20))
                .foregroundStyle(Nexis.ink)
                .multilineTextAlignment(.center)
            Text(app.t("pickServiceHint"))
                .font(.body(15)).foregroundStyle(Nexis.muted)
                .multilineTextAlignment(.center)
            Button(action: onPickService) {
                WideLabel(text: app.t("requestService"), systemImage: "plus")
            }
            .nxProminentButton()
        }
        .frame(maxWidth: .infinity)
        .nxCard(padding: 22)
        // Cette carte porte déjà « Demander un service » : le bouton du bas se cache.
        .onAppear { app.firstRequestCardShown = true }
        .onDisappear { app.firstRequestCardShown = false }
    }

    private var lastServices: some View {
        let ongoing = missions.filter(\.isActive)
        let done = missions.filter { $0.status == .completed }
        let list = showDone ? done : ongoing
        return VStack(alignment: .leading, spacing: 12) {
            NexisSectionHeader(title: app.t("lastServices")) { onTab(.missions) }
            NexisChoix(app.t("lastServices"), selection: $showDone, options: [(false, app.t("tabOngoing")), (true, app.t("tabDone"))])
            let outgoing = showDone ? nil : app.outgoing
            if list.isEmpty, outgoing == nil {
                VStack(spacing: 6) {
                    Illustration.aucuneMission.image(height: 170)
                    Text(app.t("noMissions"))
                        .font(.body(15)).foregroundStyle(Nexis.muted)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 8)
            } else {
                // Une carte par mission, comme Winix (choix de Ben du 2026-12-25).
                VStack(spacing: 8) {
                    if let outgoing {
                        OutgoingRow(outgoing: outgoing)
                            .nxCard(padding: 10)
                            .transition(.move(edge: .top).combined(with: .opacity))
                    }
                    ForEach(list.prefix(shown)) { mission in
                        Button { flow.open(mission, app: app) } label: {
                            MissionRow(mission: mission)
                                .nxCard(padding: 6)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .missionMenu(mission, flow: flow)
                    }
                }
                .animation(.snappy, value: app.outgoing)
                .animation(.snappy, value: list.map(\.id))
                if list.count > shown {
                    Button(app.t("seeMissions", ["count": String(list.count)])) { onTab(.missions) }
                        .font(.body(15, .semibold))
                        .frame(maxWidth: .infinity)
                }
            }
        }
    }
}

struct QuickAction: View {
    let symbol: String
    let label: String
    let action: () -> Void
    @Environment(\.nexisOrgSpace) private var org
    /// Change à chaque toucher : la bulle rejoue son geste.
    @State private var taps = 0

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 18, style: .continuous)
        Button {
            taps += 1
            action()
        } label: {
            VStack(spacing: 8) {
                // « Bulle de verre » (choix de Ben du 2026-12-23) : la bulle
                // rebondit, un reflet passe, l'icône fait son geste.
                BulleAnimee(joue: taps) { t in
                    if org {
                        // Espace entreprise : carré marine plat, icône blanche (style Winix).
                        icon(t)
                            .frame(width: 54, height: 54)
                            .background(Nexis.orgGradient, in: shape)
                            .modifier(BulleGelee(t: t))
                    } else {
                        icon(t)
                            .frame(width: 54, height: 54)
                            .modifier(BulleReflet(t: t, shape: shape))
                            .nxGlass(tint: Nexis.brand.opacity(0.10), interactive: true, in: shape)
                            .modifier(BulleGelee(t: t))
                    }
                }
                Text(label)
                    .font(.body(12, .medium, relativeTo: .caption1))
                    .foregroundStyle(Nexis.ink)
                    .lineLimit(2)
                    .multilineTextAlignment(.center)
                    .minimumScaleFactor(0.85)
            }
            .frame(maxWidth: .infinity)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }

    @ViewBuilder
    private func icon(_ t: Double) -> some View {
        if let bulle = Bulle(symbol: symbol) {
            if org {
                BulleIcone(bulle: bulle, t: t, size: 24, style: Color.white)
            } else {
                BulleIcone(bulle: bulle, t: t, size: 24)
            }
        } else {
            Image(systemName: symbol)
                .font(.system(size: 19, weight: .semibold))
                .foregroundStyle(org ? Color.white : Nexis.accent)
        }
    }
}

/// La carte du portefeuille, partagée par l'accueil et l'onglet
/// Portefeuille : devise au choix, montants masquables, et l'explication
/// de l'argent bloqué pour les missions en cours.
struct WalletCard: View {
    @Environment(AppModel.self) private var app
    let wallet: Wallet
    /// Légende au-dessus du montant (« Disponible » par défaut).
    var title: String? = nil
    /// Dans l'espace entreprise, les accents passent au marine.
    var org = false
    /// La tuile « Retirer » sous le montant, quand l'écran en donne une.
    var onWithdraw: (() -> Void)? = nil
    @State private var explaining = false

    var body: some View {
        @Bindable var model = app
        // Le solde sur une carte au bleu Nexis, marine dans l'espace entreprise
        // (maquette « Nexis en bleu », choix de Ben du 2026-12-25).
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text(title ?? app.t("available"))
                    .font(.body(14, .medium, relativeTo: .subheadline))
                    .foregroundStyle(Color.white.opacity(0.85))
                Spacer()
                CurrencySwitch(selection: $model.walletCurrency, label: app.t("currency"))
                Button {
                    app.amountsHidden.toggle()
                } label: {
                    Image(systemName: app.amountsHidden ? "eye.slash" : "eye")
                        .font(.system(size: 16, weight: .semibold))
                        .foregroundStyle(.white)
                        .frame(width: 34, height: 34)
                }
                .accessibilityLabel(app.amountsHidden ? app.t("showAmounts") : app.t("hideAmounts"))
            }
            Text(shown(wallet.available[app.walletCurrency]))
                .font(.title(30, .semibold, relativeTo: .largeTitle))
                .foregroundStyle(.white)
                .monospacedDigit()
                .contentTransition(.numericText())
                .lineLimit(1)
                .minimumScaleFactor(0.6)
            let secured = wallet.secured[app.walletCurrency]
            let hasSecured = secured.map { !$0.isZero } ?? false
            if hasSecured || onWithdraw != nil {
                HStack(spacing: 10) {
                    if let secured, hasSecured {
                        Button { explaining = true } label: {
                            HStack(spacing: 6) {
                                Image(systemName: "lock.fill")
                                Text(app.t("heldShort", ["amount": shown(secured)]))
                                    .lineLimit(1).minimumScaleFactor(0.8)
                            }
                            .font(.body(13, .bold, relativeTo: .footnote))
                            .foregroundStyle(.white)
                            .frame(maxWidth: .infinity, minHeight: 44)
                            .background(Color.white.opacity(0.16),
                                        in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                            .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                        }
                        .buttonStyle(.plain)
                        .accessibilityHint(app.t("heldWhy"))
                    }
                    if let onWithdraw {
                        Button(action: onWithdraw) {
                            HStack(spacing: 6) {
                                Image(systemName: "arrow.up.to.line")
                                Text(app.t("actionWithdraw")).lineLimit(1)
                            }
                            .font(.body(13, .bold, relativeTo: .footnote))
                            .foregroundStyle(org ? Color(hex: 0x021937) : Nexis.brand)
                            .frame(maxWidth: .infinity, minHeight: 44)
                            .background(Color.white,
                                        in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                            .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(org ? AnyShapeStyle(Nexis.orgGradient) : AnyShapeStyle(Nexis.brandGradient),
                    in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .sheet(isPresented: $explaining) {
            VStack(alignment: .leading, spacing: 12) {
                Label(app.t("heldWhy"), systemImage: "lock.shield.fill")
                    .font(.title(18)).foregroundStyle(Nexis.ink)
                Text(app.t("heldTip")).font(.body(16)).foregroundStyle(Nexis.ink)
                Text(app.t("walletExplanation")).font(.body(14)).foregroundStyle(Nexis.muted)
                Spacer()
                Button { explaining = false } label: { WideLabel(text: app.t("ok")) }
                    .nxProminentButton()
            }
            .padding(24)
            .presentationDetents([.medium])
            .nexisSheet()
        }
    }

    private func shown(_ money: Money?) -> String {
        if app.amountsHidden { return "••••" }
        return app.money(money ?? Money(0, app.walletCurrency))
    }
}

/// La cloche : les notifications de la personne, les plus récentes d'abord,
/// ou un écran vide tant qu'il n'y en a pas. Toucher une ligne non lue la
/// marque comme lue sur le serveur ; la suite se charge en descendant.
struct NotificationsView: View {
    @Environment(AppModel.self) private var app
    @Binding var page: NotificationPage
    @State private var loading = false
    @State private var failed = false
    /// Échec dû à l'absence de réseau (et non à un refus du serveur).
    @State private var offline = false

    var body: some View {
        Group {
            if page.items.isEmpty && loading {
                ProgressView()
            } else if page.items.isEmpty {
                VStack(spacing: 8) {
                    (offline ? Illustration.pasDeConnexion : Illustration.aucuneNotification).image(height: 200)
                    Text(app.t(offline ? "offlineTitle" : "notifications")).font(.title(20)).foregroundStyle(Nexis.ink)
                    Text(app.t(failed ? "notificationsLoadFailed" : "noNotifications"))
                        .font(.body(15)).foregroundStyle(Nexis.muted)
                    if failed {
                        Button(app.t("retry")) { Task { await reload() } }
                            .padding(.top, 8)
                    }
                }
                .multilineTextAlignment(.center)
                .padding(24)
            } else {
                List {
                    ForEach(page.items) { (item: AppNotification) in
                        Button { Task { await markRead(item) } } label: {
                            NotificationRow(item: item)
                        }
                        .buttonStyle(.plain)
                        .listRowBackground(item.read ? Nexis.surface : Nexis.soft)
                        .onAppear {
                            if item.id == page.items.last?.id { Task { await loadMore() } }
                        }
                    }
                    if failed {
                        Button(app.t("retry")) { Task { await loadMore() } }
                            .listRowBackground(Nexis.surface)
                    } else if page.nextBefore != nil {
                        ProgressView().frame(maxWidth: .infinity).listRowBackground(Nexis.surface)
                    }
                }
                .scrollContentBackground(.hidden)
                .refreshable { await reload() }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Nexis.bg)
        .navigationTitle(app.t("notifications"))
        .navigationBarTitleDisplayMode(.inline)
        .task { await reload() }
    }

    /// Relit la première page (ouverture de l'écran, tirer pour actualiser).
    private func reload() async {
        loading = true
        defer { loading = false }
        do {
            page = try await app.repository.notifications(before: nil)
            failed = false
            offline = false
        } catch {
            // Hors ligne : on garde ce qui est montré, avec « Réessayer ».
            failed = true
            offline = (error as? NexisRefusal)?.code == "offline"
        }
    }

    private func loadMore() async {
        guard let before = page.nextBefore, !loading else { return }
        loading = true
        defer { loading = false }
        do {
            page = page.appending(try await app.repository.notifications(before: before))
            failed = false
        } catch {
            failed = true
        }
    }

    /// Lue sur le serveur d'abord : la ligne ne change que s'il l'a noté.
    private func markRead(_ item: AppNotification) async {
        guard !item.read, let updated = try? await app.repository.markNotificationRead(id: item.id) else { return }
        page = page.marking(updated)
    }
}

private struct NotificationRow: View {
    @Environment(AppModel.self) private var app
    let item: AppNotification

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Circle()
                .fill(item.read ? Color.clear : Nexis.brand)
                .frame(width: 8, height: 8)
                .padding(.top, 6)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 4) {
                Text(item.title).font(.body(15, .semibold, relativeTo: .headline))
                Text(item.message).font(.body(14, relativeTo: .subheadline)).foregroundStyle(Nexis.muted)
                Text(app.day(item.when)).font(.body(12, relativeTo: .caption1)).foregroundStyle(Nexis.muted)
            }
        }
        .padding(.vertical, 4)
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
        .accessibilityValue(item.read ? "" : app.t("notificationUnread"))
    }
}

/// Choix FC / USD sur la carte bleue : la devise choisie en blanc avec le
/// texte bleu, l'autre en blanc sur le fond assombri (le contrôle segmenté
/// du système devenait pâle sur ce bleu).
private struct CurrencySwitch: View {
    @Binding var selection: Currency
    let label: String
    /// La pastille blanche glisse d'une devise à l'autre.
    @Namespace private var pill
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        HStack(spacing: 2) {
            ForEach(Currency.allCases, id: \.self) { currency in
                let isOn = selection == currency
                Button { selection = currency } label: {
                    Text(currency == .cdf ? "FC" : "USD")
                        .font(.body(13, .semibold, relativeTo: .footnote))
                        .foregroundStyle(isOn ? Nexis.brand : Color.white.opacity(0.8))
                        .padding(.horizontal, 12)
                        .frame(minHeight: 30)
                        .background {
                            if isOn {
                                Capsule().fill(Color.white)
                                    .matchedGeometryEffect(id: "pill", in: pill)
                            }
                        }
                        .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(isOn ? .isSelected : [])
            }
        }
        .padding(3)
        .background(Color.white.opacity(0.18), in: Capsule())
        .fixedSize()
        .animation(reduceMotion ? nil : .snappy(duration: 0.25), value: selection)
        .accessibilityElement(children: .contain)
        .accessibilityLabel(label)
    }
}

/// Barre du haut des onglets, plate (choix de Ben du 2026-12-23, sur tous
/// les onglets) : le titre ou la salutation à gauche, toujours à la même
/// place, et les boutons à droite. Elle remplace le grand titre d'iOS, qui
/// se centre quand on fait défiler.
private struct GreetingHeader<Trailing: View>: ViewModifier {
    let title: String
    @ViewBuilder var trailing: Trailing
    @Environment(\.nexisOrgSpace) private var org
    @State private var barId = UUID()
    /// Vrai dès que le contenu a commencé à défiler sous la barre.
    @State private var scrolled = false

    func body(content: Content) -> some View {
        content
            // Un peu d'air entre la barre et la première carte.
            .contentMargins(.top, 14, for: .scrollContent)
            // Le trait sous la barre n'apparaît qu'une fois le contenu parti
            // vers le haut, en fondu (choix de Ben du 2026-12-25).
            .onScrollGeometryChange(for: Bool.self) { geo in
                geo.contentOffset.y + geo.contentInsets.top > 2
            } action: { _, now in
                withAnimation(.easeOut(duration: 0.18)) { scrolled = now }
            }
            .navigationTitle(title)
            .toolbar(.hidden, for: .navigationBar)
            .safeAreaInset(edge: .top, spacing: 0) {
                // Barre plate assortie à la barre d'onglets du bas (choix de
                // Ben du 2026-12-23, maquette « Barre du haut NexisHub ») :
                // même fond sur toute la largeur et un trait fin dessous.
                HStack(spacing: 10) {
                    Text(title)
                        .font(.title(20, .semibold, relativeTo: .title2))
                        .foregroundStyle(org ? Color.white : Nexis.ink)
                        .lineLimit(1)
                        .minimumScaleFactor(0.7)
                        .accessibilityAddTraits(.isHeader)
                    Spacer(minLength: 8)
                    trailing
                }
                .padding(.horizontal, 16)
                .frame(height: 60)
                // Espace entreprise : la barre prend le marine du portefeuille
                // de l'entreprise, sous la barre d'état.
                // Espace entreprise : le marine monte jusqu'en haut de l'écran,
                // l'heure et la batterie passent en blanc (Design/StatusBar.swift).
                .background {
                    if org {
                        Nexis.orgGradient.ignoresSafeArea(edges: .top)
                    } else {
                        Nexis.surface.ignoresSafeArea(edges: .top)
                    }
                }
                .overlay(alignment: .bottom) {
                    Rectangle().fill(org ? Color.clear : Nexis.edge).frame(height: 1)
                        .opacity(scrolled ? 1 : 0)
                }
            }
            .onAppear { StatusBar.navy(barId, shown: org) }
            .onDisappear { StatusBar.navy(barId, shown: false) }
            .onChange(of: org) { _, now in StatusBar.navy(barId, shown: now) }
    }
}

extension View {
    func greetingHeader(_ title: String, @ViewBuilder trailing: () -> some View = { EmptyView() }) -> some View {
        modifier(GreetingHeader(title: title, trailing: trailing))
    }
}

/// Bouton rond de la barre des accueils (cloche, « + »).
struct HeaderIconButton: View {
    let systemImage: String
    let label: String
    var dot = false
    var tint: Color = Nexis.ink
    let action: () -> Void
    /// Change à chaque toucher : l'icône rejoue son geste.
    @State private var taps = 0

    var body: some View {
        Button {
            taps += 1
            action()
        } label: {
            // La cloche sonne seule tant qu'il reste une notification non lue
            // (choix de Ben du 2026-12-23) ; le plus tourne au toucher.
            BulleAnimee(joue: taps, sonne: dot && Bulle(symbol: systemImage) == .cloche) { t in
                icon(t)
                    .frame(width: 40, height: 40)
                    .contentShape(Circle())
                    .overlay(alignment: .topTrailing) {
                        if dot {
                            Circle().fill(Nexis.danger)
                                .frame(width: 9, height: 9)
                                .overlay(Circle().strokeBorder(Nexis.surface, lineWidth: 2))
                                .offset(x: -8, y: 7)
                        }
                    }
            }
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }

    @ViewBuilder
    private func icon(_ t: Double) -> some View {
        if let bulle = Bulle(symbol: systemImage) {
            // Pleine et marine, comme les icônes de la barre d'onglets.
            BulleIcone(bulle: bulle, t: t, size: 24, style: tint)
        } else {
            Image(systemName: systemImage)
                .font(.system(size: 17, weight: .semibold))
                .foregroundStyle(tint)
        }
    }
}


/// Les services en pastilles : un rond de la couleur du service avec son
/// pictogramme, et son nom dans la même couleur. Les plus récents d'abord, un
/// service nouveau avec son point rouge, puis le reste du catalogue.
struct ServicePills: View {
    @Environment(AppModel.self) private var app
    @Environment(\.colorScheme) private var scheme
    @State private var catalog: [CatalogService] = []

    var body: some View {
        if !catalog.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Text(app.t("actionServices"))
                    .font(.title(18)).foregroundStyle(Nexis.ink)
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        ForEach(ordered) { item in
                            // Toutes les pastilles en bleu Nexis, comme Plomberie (choix de Ben du 2026-12-25).
                            let tint = Nexis.brand
                            let chosen = mine.contains { $0.id == item.id }
                            Button { app.pickService(resuming: .service(item.id)) } label: {
                                HStack(spacing: 8) {
                                    ServiceTile(item, size: 30, fill: .white)
                                    Text(item.name(app.language))
                                        .font(.body(14, .semibold, relativeTo: .subheadline))
                                        .foregroundStyle(chosen ? Color.white : scheme == .dark ? Nexis.ink : tint)
                                        .lineLimit(1)
                                }
                                .padding(.leading, 4).padding(.trailing, 14).padding(.vertical, 4)
                                .background(chosen ? tint : tint.opacity(scheme == .dark ? 0.3 : 0.12), in: Capsule())
                                .overlay(alignment: .topTrailing) {
                                    if item.isNew {
                                        Circle().fill(Nexis.danger).frame(width: 10, height: 10)
                                            .overlay(Circle().stroke(Nexis.bg, lineWidth: 2))
                                            .offset(x: 2, y: -2)
                                            .accessibilityHidden(true)
                                    }
                                }
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel(item.isNew ? app.t("fanNewService", ["service": item.name(app.language)]) : item.name(app.language))
                        }
                    }
                    .padding(.horizontal, 18)
                    .padding(.vertical, 2)
                }
                .padding(.horizontal, -18)
            }
        } else {
            Color.clear.frame(height: 0)
                .task { catalog = (try? await app.repository.serviceCatalog()) ?? [] }
        }
    }

    /// Les services choisis à l'inscription passent en premier, en bleu plein
    /// (parcours d'entrée, choix de Ben du 2026-12-28).
    private var mine: [CatalogService] {
        EntryChoices.services.compactMap { id in catalog.first { $0.id == id } }
    }

    private var ordered: [CatalogService] {
        let chosen = mine
        let first = chosen + ServiceFanOrder.pick(catalog).filter { item in !chosen.contains { $0.id == item.id } }
        return first + catalog.filter { item in !first.contains { $0.id == item.id } }
    }
}
