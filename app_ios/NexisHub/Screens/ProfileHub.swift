import SwiftUI

// MARK: - Signe « En service » (choix de Ben du 2026-12-23)
//
// L'interrupteur quitte l'accueil du prestataire : un point vert en haut dit
// qu'il reçoit les demandes. Il le touche pour faire une pause (une heure,
// jusqu'à demain matin) ou arrêter ; l'interrupteur se retrouve dans les
// réglages du Profil. Maquette « Changements NexisHub ».

extension AppModel {
    /// Met le prestataire en service ou en pause, jusqu'à `until` s'il y a
    /// une fin. Le serveur ne garde que « en service » ou non : la fin de la
    /// pause reste sur ce téléphone.
    func setService(_ on: Bool, until: Date? = nil) async {
        do {
            try await repository.setInService(on)
            setServicePause(until: on ? nil : until)
            dataChanged()
        } catch {}
    }

    /// Une pause arrivée à sa fin : les demandes reprennent.
    func resumeServiceIfPauseEnded() async {
        guard let end = servicePausedUntil, end <= .now else { return }
        await setService(true)
    }

    /// Demain à 7 h.
    var tomorrowMorning: Date {
        let calendar = Calendar.current
        let tomorrow = calendar.date(byAdding: .day, value: 1, to: calendar.startOfDay(for: .now)) ?? .now
        return calendar.date(bySettingHour: 7, minute: 0, second: 0, of: tomorrow) ?? tomorrow
    }
}

/// Le signe de la barre du haut : un point vert figé, sans animation, en
/// service (demande de Ben du 2026-12-24), orange pendant une pause, gris hors service. À chaque arrivée
/// sur l'accueil, le mot se montre 2 secondes puis se replie et laisse le
/// point seul (choix de Ben du 2026-12-24, maquette « Signe En service
/// NexisHub »).
struct ServiceSign: View {
    @Environment(AppModel.self) private var app
    let inService: Bool
    let action: () -> Void
    @State private var showsLabel = true

    var body: some View {
        Button(action: action) {
            HStack(spacing: 7) {
                Circle()
                    .fill(dotColor)
                    .frame(width: 10, height: 10)
                if showsLabel {
                    Text(label)
                        .font(.body(13, .semibold, relativeTo: .footnote))
                        .foregroundStyle(Nexis.ink)
                        .lineLimit(1)
                        .fixedSize()
                        .transition(.opacity.combined(with: .move(edge: .leading)))
                }
            }
            .padding(.horizontal, showsLabel ? 12 : 13)
            .frame(height: 36)
            .background(showsLabel ? Nexis.surface : Color.clear, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous)
                .strokeBorder(showsLabel ? Nexis.line : Color.clear, lineWidth: 1))
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
        .onAppear { showsLabel = true }
        .task {
            // Le mot se replie après 2 secondes ; il revient à la prochaine arrivée.
            try? await Task.sleep(for: .seconds(2))
            withAnimation(.spring(response: 0.45, dampingFraction: 0.75)) { showsLabel = false }
        }
    }

    private var dotColor: Color {
        if inService { return Nexis.ok }
        return app.servicePausedUntil != nil ? Nexis.wait : Color(hex: 0xA9B3C2)
    }

    private var label: String {
        if inService { return app.t("inService") }
        if let end = app.servicePausedUntil { return app.t("servicePausedUntil", ["time": app.clock(end)]) }
        return app.t("offService")
    }
}

/// La fenêtre du signe : pause, arrêt, reprise, et le lien vers les réglages.
struct ServicePauseSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let inService: Bool
    let communes: [String]
    let onSettings: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(app.t(inService ? "inService" : "servicePausedTitle"))
                .font(.title(18, .semibold, relativeTo: .title3))
                .foregroundStyle(Nexis.ink)
                .accessibilityAddTraits(.isHeader)
                .padding(.top, 22)
            Text(inService ? app.t("inServiceSub", ["communes": app.communesList(communes)]) : app.t("servicePausedSub"))
                .font(.body(14)).foregroundStyle(Nexis.muted)
            if inService {
                let inOneHour = Date.now.addingTimeInterval(3600)
                option("pause.fill", app.t("servicePauseHour"),
                       app.t("servicePauseHourSub", ["time": app.clock(inOneHour)])) {
                    await app.setService(false, until: inOneHour)
                }
                option("moon.fill", app.t("servicePauseMorning"),
                       app.t("servicePauseMorningSub", ["time": app.clock(app.tomorrowMorning)])) {
                    await app.setService(false, until: app.tomorrowMorning)
                }
                // Maintenir pour confirmer (choix de Ben du 2026-12-24) : on garde
                // le doigt appuyé, la ligne se remplit de rouge ; lâchée trop
                // tôt, elle se vide et rien ne s'arrête.
                HoldToConfirmRow(symbol: "xmark", title: app.t("serviceStop"), subtitle: app.t("serviceStopHold")) {
                    dismiss()
                    Task { await app.setService(false) }
                }
            } else {
                option("play.fill", app.t("serviceResume"), app.t("serviceResumeSub")) {
                    await app.setService(true)
                }
            }
            Button {
                dismiss()
                onSettings()
            } label: {
                Text(app.t("serviceInSettings"))
                    .font(.body(15, .semibold))
                    .foregroundStyle(Nexis.accent)
                    .padding(.vertical, 8)
            }
            .buttonStyle(.plain)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 18)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Nexis.bg)
        .presentationDetents([.height(inService ? 420 : 300)])
        .nexisSheet()
        .presentationBackground(Nexis.bg)
    }

    private func option(_ symbol: String, _ title: String, _ subtitle: String, danger: Bool = false,
                        run: @escaping () async -> Void) -> some View {
        Button {
            dismiss()
            Task { await run() }
        } label: {
            HStack(spacing: 12) {
                Image(systemName: symbol)
                    .font(.system(size: 16, weight: .bold))
                    .foregroundStyle(danger ? Nexis.danger : Nexis.ink)
                    .frame(width: 40, height: 40)
                    .background(danger ? Nexis.danger.opacity(0.1) : Nexis.soft,
                                in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(.body(15, .semibold)).foregroundStyle(danger ? Nexis.danger : Nexis.ink)
                    Text(subtitle).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                }
                Spacer(minLength: 0)
            }
            .padding(12)
            .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Nexis.line, lineWidth: 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

/// Une ligne rouge qui ne s'active qu'en gardant le doigt appuyé 1,2 seconde.
/// VoiceOver l'active d'un double toucher, comme un bouton.
struct HoldToConfirmRow: View {
    let symbol: String
    let title: String
    let subtitle: String
    let onConfirm: () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var fill: CGFloat = 0
    @State private var pressing = false
    private let duration = 1.2

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 16, style: .continuous)
        HStack(spacing: 12) {
            Image(systemName: symbol)
                .font(.system(size: 16, weight: .bold))
                .foregroundStyle(Nexis.danger)
                .frame(width: 40, height: 40)
                .background(Nexis.danger.opacity(0.1), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.body(15, .semibold)).foregroundStyle(Nexis.danger)
                Text(subtitle).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
            }
            Spacer(minLength: 0)
        }
        .padding(12)
        .background {
            GeometryReader { geo in
                ZStack(alignment: .leading) {
                    Nexis.surface
                    Nexis.danger.opacity(0.16).frame(width: geo.size.width * fill)
                }
            }
        }
        .clipShape(shape)
        .overlay(shape.strokeBorder(Nexis.danger.opacity(pressing ? 0.6 : 0.25), lineWidth: 1))
        .scaleEffect(pressing ? 0.98 : 1)
        .animation(.easeOut(duration: 0.12), value: pressing)
        .contentShape(shape)
        .onLongPressGesture(minimumDuration: duration, maximumDistance: 40) {
            UIImpactFeedbackGenerator(style: .medium).impactOccurred()
            onConfirm()
        } onPressingChanged: { now in
            pressing = now
            if now {
                withAnimation(reduceMotion ? nil : .linear(duration: duration * Double(1 - fill))) { fill = 1 }
            } else {
                withAnimation(.easeOut(duration: 0.25)) { fill = 0 }
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { onConfirm() }
    }
}

// MARK: - Profil sur le modèle de la capture de Ben (2026-12-23)

/// Le haut du Profil : grand avatar avec l'appareil photo, nom, commune,
/// étiquettes, puis « Changer de profil » et « Modifier ».
struct ProfileHero: View {
    @Environment(AppModel.self) private var app
    let profile: Profile
    let onEdit: () -> Void
    let onPhoto: () -> Void


    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(spacing: 16) {
                Button(action: onPhoto) {
                    avatar
                        .overlay(alignment: .bottomTrailing) {
                            Image(systemName: "camera.fill")
                                .font(.system(size: 13, weight: .bold))
                                .foregroundStyle(Nexis.accent)
                                .frame(width: 26, height: 26)
                                .background(Nexis.surface, in: Circle())
                                .overlay(Circle().strokeBorder(Nexis.line, lineWidth: 1))
                                .offset(x: 2, y: 2)
                        }
                }
                .buttonStyle(.plain)
                .accessibilityLabel(app.t("myInfo"))
                VStack(alignment: .leading, spacing: 4) {
                    Text("\(profile.firstName) \(profile.lastName)")
                        .font(.title(19)).foregroundStyle(Nexis.ink)
                    Text(profile.commune).font(.body(14)).foregroundStyle(Nexis.muted)
                    // La ligne d'état en couleur, comme Winix (choix de Ben du 2026-12-25).
                    HStack(spacing: 6) {
                        Text(badge).foregroundStyle(Nexis.accent)
                        if profile.isIdentityVerified {
                            Text("•").foregroundStyle(Nexis.muted)
                            Text(app.t("profileVerified")).foregroundStyle(Nexis.ok)
                        }
                    }
                    .font(.body(13, .semibold, relativeTo: .footnote))
                    .padding(.top, 1)
                }
                Spacer(minLength: 0)
            }
            HStack(spacing: 10) {
                // Toujours là, comme sur les captures : avec un seul profil,
                // la fenêtre propose de devenir prestataire ou de créer un espace.
                Button { app.openProfileSwitch(from: "profile-card") } label: {
                    Label(app.t("profileSwitchTitle"), systemImage: "arrow.left.arrow.right")
                        .font(.body(15, .bold))
                        .foregroundStyle(Nexis.accent)
                        .frame(maxWidth: .infinity, minHeight: 46)
                        .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                        .profileSwitchSource("profile-card")
                        .overlay(alignment: .topTrailing) {
                            if app.otherSpacesNews > 0 { NewsDot(count: app.otherSpacesNews).offset(x: 6, y: -6) }
                        }
                }
                .buttonStyle(.plain)
                Button(action: onEdit) {
                    Text(app.t("editProfile"))
                        .font(.body(15, .bold))
                        .foregroundStyle(Nexis.ink)
                        .frame(maxWidth: 130, minHeight: 46)
                        .background(Nexis.grey, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                }
                .buttonStyle(.plain)
            }
        }
        .padding(.vertical, 8)
        .task { await app.loadProfileSpaces() }
    }

    private var avatar: some View {
        Group {
            if let image = app.photo("me") {
                Image(uiImage: image).resizable().scaledToFill()
            } else {
                Text(profile.initials)
                    .font(.title(24, .semibold))
                    .foregroundStyle(.white)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(app.currentSpace.fill)
            }
        }
        .frame(width: 72, height: 72)
        .clipShape(Circle())
    }

    private var badge: String {
        if profile.providerStatus == .pending { return app.t("providerPending") }
        return app.t(app.providerSpace ? "spaceProvider" : "clientBadge")
    }

    private func tag(_ text: String, _ ink: Color, _ fill: Color) -> some View {
        Text(text)
            .font(.body(12, .semibold, relativeTo: .caption1))
            .foregroundStyle(ink)
            .padding(.horizontal, 9).padding(.vertical, 3)
            .background(fill, in: RoundedRectangle(cornerRadius: 9, style: .continuous))
    }
}

/// Les chiffres du Profil : les missions, l'argent disponible et sécurisé.
struct ProfileStats: View {
    @Environment(AppModel.self) private var app
    @State private var missions: [Mission]?
    @State private var wallet: Wallet?

    var body: some View {
        VStack(spacing: 10) {
            HStack(spacing: 10) {
                if app.has(.requests) {
                    stat(app.t("navMissions"), "\(missions?.count ?? 0)", Nexis.soft, Nexis.accent)
                }
                if app.has(.money), let available = wallet?.available[app.walletCurrency] {
                    stat(app.t("profileStatWallet"), app.amountsHidden ? "•••" : app.money(available), Nexis.grey, Nexis.ink)
                } else if app.has(.requests) {
                    // Sans portefeuille branché : les missions en cours, jamais un montant inventé.
                    stat(app.t("tabOngoing"), "\(ongoing)", Nexis.grey, Nexis.ink)
                }
            }
            if app.has(.money), let secured = wallet?.secured[app.walletCurrency], !secured.isZero {
                Text(app.t("profileStatHeld", ["amount": app.amountsHidden ? "•••" : app.money(secured)]))
                    .font(.body(14, .bold))
                    .foregroundStyle(Color(light: 0x9A5B00, dark: 0xF2C36B))
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .background(Color(light: 0xFFF6E5, dark: 0x2E2412),
                                in: RoundedRectangle(cornerRadius: 16, style: .continuous))
            }
        }
        .task(id: app.revision) {
            if app.has(.requests) { missions = try? await app.repository.missions() }
            if app.has(.money) { wallet = try? await app.repository.wallet() }
        }
    }

    private var ongoing: Int {
        (missions ?? []).filter { ![.completed, .cancelled].contains($0.status) }.count
    }

    /// Un chiffre clé façon Winix (choix de Ben du 2026-12-25) : le mot à
    /// gauche, le chiffre à droite, sur une tuile douce.
    private func stat(_ title: String, _ value: String, _ fill: Color, _ ink: Color) -> some View {
        // Le mot en petit, le chiffre dessous, pour que les mots longs ne se
        // coupent pas (style Winix).
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.body(13, .semibold, relativeTo: .footnote)).foregroundStyle(ink.opacity(0.8))
                .lineLimit(1)
            Text(value).font(.title(18, .semibold)).foregroundStyle(ink).lineLimit(1).minimumScaleFactor(0.6)
        }
        .padding(.horizontal, 14).padding(.vertical, 10)
        .frame(maxWidth: .infinity, minHeight: 58, alignment: .leading)
        .background(fill, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
        .accessibilityElement(children: .combine)
    }
}

/// Les réglages du Profil (la roue en haut) : recevoir des demandes, la
/// langue, les notifications, les appareils, le code et la sécurité.
struct ProfileSettingsSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let isProvider: Bool
    let devicesCount: Int
    let open: (MissionRoute) -> Void
    @State private var inService: Bool?

    var body: some View {
        @Bindable var app = app
        VStack(alignment: .leading, spacing: 14) {
            Text(app.t("settingsTitle"))
                .font(.title(19, .semibold, relativeTo: .title3))
                .foregroundStyle(Nexis.ink)
                .accessibilityAddTraits(.isHeader)
                .padding(.top, 22)
            // Groupes sous de petits titres gris, comme Winix (choix de Ben
            // du 2026-12-25, maquette « Nexis sur Winix »).
            ScrollView {
                VStack(alignment: .leading, spacing: 6) {
                    group(app.t("settingsDisplay")) {
                        if isProvider, app.has(.provider) {
                            HStack(spacing: 12) {
                                NexisRowIcon(symbol: "dot.radiowaves.left.and.right")
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(app.t("receiveRequests")).font(.body(15, .medium)).foregroundStyle(Nexis.ink)
                                    Text(app.t("spaceProvider")).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                                }
                                Spacer(minLength: 8)
                                Toggle(app.t("receiveRequests"), isOn: Binding(
                                    get: { inService ?? true },
                                    set: { value in inService = value; Task { await app.setService(value) } }))
                                    .labelsHidden()
                            }
                            .padding(.horizontal, 14).padding(.vertical, 10)
                            divider
                            // La pause était sur le point vert de l'accueil ; le point est
                            // maintenant sur la photo (choix de Ben du 2026-12-25).
                            Button {
                                dismiss()
                                app.requestedTab = .home
                                app.servicePauseOpen = true
                            } label: {
                                HStack(spacing: 12) {
                                    NexisRowIcon(symbol: "pause.circle")
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(app.t("servicePauseRow")).font(.body(15, .medium)).foregroundStyle(Nexis.ink)
                                        Text(pauseState).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                                    }
                                    Spacer(minLength: 8)
                                    Image(systemName: "chevron.right")
                                        .font(.system(size: 13, weight: .semibold))
                                        .foregroundStyle(Nexis.muted)
                                }
                                .padding(.horizontal, 14).padding(.vertical, 11)
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            divider
                        }
                        HStack(spacing: 12) {
                            NexisRowIcon(symbol: "globe")
                            Text(app.t("language")).font(.body(15, .medium)).foregroundStyle(Nexis.ink)
                            Spacer(minLength: 8)
                            Picker(app.t("language"), selection: $app.language) {
                                Text("Français").tag("fr")
                                Text("Lingála").tag("ln")
                                Text("English").tag("en")
                            }
                            .tint(Nexis.muted)
                        }
                        .padding(.horizontal, 14).padding(.vertical, 6)
                        divider
                        HStack(spacing: 12) {
                            NexisRowIcon(symbol: "speaker.wave.2")
                            VStack(alignment: .leading, spacing: 2) {
                                Text(app.t("moneySound")).font(.body(15, .medium)).foregroundStyle(Nexis.ink)
                                Text(app.t("moneySoundSub")).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                            }
                            Spacer(minLength: 8)
                            Toggle(app.t("moneySound"), isOn: $app.moneySound)
                                .labelsHidden()
                                .onChange(of: app.moneySound) { _, on in if on { NexisSound.shared.moneySecured() } }
                        }
                        .padding(.horizontal, 14).padding(.vertical, 10)
                    }
                    if app.has(.notifications) {
                        group(app.t("notifications")) {
                            row("bell", app.t("notifications"), app.t("notificationsSub"), .notificationSettings)
                        }
                    }
                    group(app.t("settingsSecurity")) {
                        row("iphone", app.t("myDevices"), app.plural("devicesCount", count: devicesCount), .devices)
                        divider
                        row("lock", app.t("securityRow"), app.t("securityRowSub"), .security)
                    }
                    // Aide et litiges reste en bas du Profil (choix de Ben).
                    group(app.t("settingsHelpInfo")) {
                        row("info.circle", app.t("aboutRow"), app.t("aboutRowSub"), .about)
                    }
                    group(app.t("settingsSession")) {
                        Button {
                            dismiss()
                            app.signOut()
                        } label: {
                            HStack(spacing: 12) {
                                Image(systemName: "rectangle.portrait.and.arrow.right")
                                    .font(.system(size: 19)).frame(width: 28, height: 28)
                                Text(app.t("signOut")).font(.body(15, .semibold))
                                Spacer()
                            }
                            .foregroundStyle(Nexis.danger)
                            .padding(.horizontal, 14).padding(.vertical, 12)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding(.bottom, 24)
            }
            .scrollIndicators(.hidden)
        }
        .padding(.horizontal, 18)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Nexis.bg)
        .presentationDetents([.large])
        .nexisSheet()
        .presentationBackground(Nexis.bg)
        .task {
            if isProvider && app.has(.provider) {
                inService = (try? await app.repository.providerHome())?.inService
            }
        }
    }

    private var divider: some View { Divider().overlay(Nexis.line).padding(.leading, 54) }

    private var pauseState: String {
        if inService ?? true { return app.t("inService") }
        if let end = app.servicePausedUntil { return app.t("servicePausedUntil", ["time": app.clock(end)]) }
        return app.t("offService")
    }

    private func group<Content: View>(_ title: String, @ViewBuilder _ content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 7) {
            Text(title.uppercased())
                .font(.body(12, .semibold, relativeTo: .caption1))
                .foregroundStyle(Nexis.accent)
                .padding(.leading, 4).padding(.top, 12)
                .accessibilityAddTraits(.isHeader)
            VStack(spacing: 0) { content() }
                .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Nexis.line, lineWidth: 1))
        }
    }

    private func row(_ symbol: String, _ title: String, _ subtitle: String, _ route: MissionRoute) -> some View {
        Button {
            dismiss()
            open(route)
        } label: {
            HStack(spacing: 12) {
                NexisRowIcon(symbol: symbol)
                VStack(alignment: .leading, spacing: 2) {
                    Text(title).font(.body(15, .medium)).foregroundStyle(Nexis.ink)
                    Text(subtitle).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                }
                Spacer(minLength: 8)
                Image(systemName: "chevron.right")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(Nexis.muted)
            }
            .padding(.horizontal, 14).padding(.vertical, 11)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}
