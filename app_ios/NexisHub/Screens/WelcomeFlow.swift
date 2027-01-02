import SwiftUI
import UIKit
import PhotosUI

/// Étapes du parcours d'entrée (maquette « NexisHub, parcours d'entrée »,
/// choix de Ben du 2026-12-28) : la page « Recevoir mon code » ; par WhatsApp ou
/// Telegram, le lien du bot ; par SMS, le numéro et le code ; puis le N validé
/// et l'inscription. Tout le monde s'inscrit comme client.
enum EntryStep: Hashable {
    case channel(login: Bool)
    case link(login: Bool, channel: CodeChannel)
    case phone(login: Bool, channel: CodeChannel)
    case code(phone: String, channel: CodeChannel, login: Bool)
    case validated(phone: String, signedIn: Bool)
    case signup(phone: String, page: Int)
}

/// Le slogan reste en anglais dans toutes les langues (choix de Ben du 2026-12-28).
private let slogan = "Where trust meets service."

// MARK: - Bienvenue

struct WelcomeView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.colorScheme) private var scheme
    @State private var path: [EntryStep] = []
    @State private var draft = SignupDraft()
    /// L'ouverture ne joue qu'une fois par lancement de l'app.
    @MainActor private static var openingPlayed = false
    @State private var opening = false
    /// Le lien du bot vient d'être touché : son étape le vérifie.
    @State private var linkToken: String?

    /// Les pages montrées : elles suivent `path` d'une image, le temps de
    /// choisir le sens du glissement.
    @State private var shown: [EntryStep] = []
    @State private var forward = true
    @State private var pageID = 0
    /// Profondeur où la première page de l'inscription a remplacé le N validé :
    /// à partir de là, la bande de N compte une page de plus.
    @State private var liftAt: Int?
    private var depth: Int { shown.count + ((liftAt.map { shown.count >= $0 } ?? false) ? 1 : 0) }
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        // La pile ne sert plus qu'à la liste des communes : les pages du
        // parcours glissent dans notre propre cadre, devant le grand N (choix
        // de Ben du 2026-12-29).
        NavigationStack {
            ZStack {
                EntryBackdrop(depth: depth)
                page(shown.last)
                    .id(pageID)
                    .transition(reduceMotion ? .opacity : (forward ? .entryForward : .entryBack))
                    .zIndex(Double(pageID))
            }
            .background(Nexis.bg.ignoresSafeArea())
            .environment(\.entryBack, shown.isEmpty ? nil : { path.removeLast() })
            .overlay(alignment: .leading) {
                // Retour en glissant depuis le bord gauche, comme l'iPhone.
                if !shown.isEmpty, !isValidated(shown.last) {
                    Color.clear.frame(width: 20).contentShape(Rectangle())
                        .gesture(DragGesture(minimumDistance: 12).onEnded { drag in
                            if drag.translation.width > 70, abs(drag.translation.height) < 80, !path.isEmpty {
                                path.removeLast()
                            }
                        })
                }
            }
            .toolbar(.hidden, for: .navigationBar)
            .overlay {
                if opening {
                    OpeningN {
                        Self.openingPlayed = true
                        opening = false
                    }
                }
            }
            .onChange(of: path) { _, new in
                forward = new.count >= shown.count
                if let at = liftAt, new.count < at { liftAt = nil }
                if new.count == shown.count, new.count > 0, new != shown { liftAt = new.count }
                DispatchQueue.main.async {
                    withAnimation(reduceMotion ? EntryMotion.fade : EntryMotion.page) {
                        shown = new
                        pageID += 1
                    }
                }
            }
            .onAppear {
                if app.capture == nil && !Self.openingPlayed && linkToken == nil { opening = true }
                switch app.capture {
                case "channel": path = [.channel(login: false)]
                case "link": path = [.channel(login: false), .link(login: false, channel: .whatsapp)]
                case "link-expired": path = [.channel(login: false), .link(login: false, channel: .telegram)]
                case "phone": path = [.channel(login: false), .phone(login: false, channel: .sms)]
                case "code": path = [.phone(login: false, channel: .sms), .code(phone: "+243991112222", channel: .sms, login: false)]
                case "validated": path = [.validated(phone: "+243991112222", signedIn: false)]
                case "signup": path = [.signup(phone: "+243991112222", page: 0)]
                case "signup-photo":
                    draft.firstName = "Grâce"; draft.lastName = "Mbuyi"
                    path = (0...1).map { .signup(phone: "+243991112222", page: $0) }
                case "signup-commune":
                    draft.firstName = "Grâce"; draft.lastName = "Mbuyi"
                    path = (0...2).map { .signup(phone: "+243991112222", page: $0) }
                case "signup-needs":
                    draft.firstName = "Grâce"; draft.lastName = "Mbuyi"; draft.commune = "Lemba"
                    path = (0...3).map { .signup(phone: "+243991112222", page: $0) }
                default: break
                }
                // Les captures montrent la page tout de suite, sans glissement.
                shown = path
            }
            .onChange(of: app.entryToken, initial: true) { _, token in
                if let token { touched(token) }
            }
        }
    }

    private func isValidated(_ step: EntryStep?) -> Bool {
        if case .validated = step { return true }
        return false
    }

    @ViewBuilder
    private func page(_ step: EntryStep?) -> some View {
        switch step {
        case nil:
            welcome
        case .channel(let login):
            ChannelView(login: login, path: $path)
        case .link(let login, let channel):
            LinkView(login: login, channel: channel, token: $linkToken, path: $path)
        case .phone(let login, let channel):
            PhoneView(login: login, channel: channel, path: $path)
        case .code(let phone, let channel, let login):
            CodeView(phone: phone, channel: channel, login: login, path: $path)
        case .validated(let phone, let signedIn):
            ValidatedView(phone: phone, signedIn: signedIn, path: $path)
        case .signup(let phone, let page):
            SignupView(phone: phone, page: page, draft: draft, path: $path)
        }
    }

    /// La bienvenue. Le grand N en filigrane (« le logo va en arrière-plan »)
    /// est dans le décor du parcours, derrière.
    private var welcome: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Image(scheme == .dark ? "LogoCouleurSombre" : "LogoCouleurClair")
                    .resizable()
                    .scaledToFit()
                    .frame(height: 22)
                    .accessibilityLabel("Nexis Hub")
                    .accessibilityAddTraits(.isHeader)
                Spacer()
                LanguageMenu(glass: true)
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            Spacer(minLength: 24)
            VStack(alignment: .leading, spacing: 14) {
                Text(slogan)
                    .font(.title(32, .semibold, relativeTo: .largeTitle))
                    .foregroundStyle(Nexis.ink)
                    .tracking(-0.6)
                    .fixedSize(horizontal: false, vertical: true)
                Text(app.t("welcomeIntro"))
                    .font(.body(16)).foregroundStyle(Nexis.muted)
            }
            .padding(.horizontal, 24)
            .background {
                // Un voile du fond sous le slogan : le courant ne gêne jamais la lecture.
                LinearGradient(stops: [.init(color: Nexis.bg.opacity(0), location: 0), .init(color: Nexis.bg, location: 0.55)],
                               startPoint: .top, endPoint: .bottom)
                    .padding(.top, -110).padding(.bottom, -30)
                    .allowsHitTesting(false)
            }
            VStack(spacing: 10) {
                Button(app.t("start")) { path.append(.channel(login: false)) }
                    .nxProminentButton()
                Button(app.t("haveAccount")) { path.append(.channel(login: true)) }
                    .nxSecondaryButton()
            }
            .padding(.horizontal, 20)
            .padding(.top, 26)
            .padding(.bottom, 12)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
    }
}

private extension WelcomeView {
    /// Le lien du bot vient d'être touché : retour à son étape, même si iOS
    /// avait fermé l'app entre-temps.
    func touched(_ token: String) {
        app.entryToken = nil
        // Déjà entré, en pleine inscription : le lien n'apporte rien.
        let entered = path.contains {
            switch $0 {
            case .validated, .signup: return true
            default: return false
            }
        }
        guard !entered else { return }
        Self.openingPlayed = true
        opening = false
        if case .link? = path.last {} else {
            let pending = app.repository.pendingLink
            let login = pending?.login ?? false
            path = [.channel(login: login), .link(login: login, channel: pending?.channel ?? .whatsapp)]
        }
        linkToken = token
    }
}

struct LanguageMenu: View {
    @Environment(AppModel.self) private var app
    var onBrand = false
    /// En verre, posée sur la bienvenue claire (l'iPhone garde ses façons).
    var glass = false

    var body: some View {
        Menu {
            Picker(app.t("language"), selection: Binding(
                get: { app.language }, set: { app.language = $0 })) {
                Text("Français").tag("fr")
                Text("Lingála").tag("ln")
                Text("English").tag("en")
            }
        } label: {
            let pill = Label(app.language.uppercased(), systemImage: "globe")
                .font(.body(14, .semibold, relativeTo: .subheadline))
                .foregroundStyle(onBrand ? Color.white : Nexis.ink)
                .padding(.horizontal, onBrand || glass ? 12 : 0)
                .frame(minHeight: 36)
            if glass {
                pill.nxGlass(interactive: true)
            } else {
                pill.nxOnBrandPill()
            }
        }
        .accessibilityLabel(app.t("language"))
    }
}

// MARK: - Parties communes (maquettes A2 à A4)

/// Titre et phrase d'introduction des écrans d'entrée, dans le contenu
/// (la barre ne garde que le retour et la langue).
private struct EntryHeading: View {
    let title: String
    var text: String? = nil
    var centered = false

    var body: some View {
        VStack(alignment: centered ? .center : .leading, spacing: 8) {
            Text(title)
                .font(.title(28, .semibold, relativeTo: .largeTitle))
                .foregroundStyle(Nexis.ink)
                .accessibilityAddTraits(.isHeader)
            if let text {
                Text(text).font(.body(15)).foregroundStyle(Nexis.muted).lineSpacing(3)
            }
        }
        .multilineTextAlignment(centered ? .center : .leading)
        .frame(maxWidth: .infinity, alignment: centered ? .center : .leading)
    }
}

private extension View {
    /// Barre des écrans d'entrée : retour à gauche, langue à droite.
    /// Pas de fond : le grand N du parcours passe derrière (choix de Ben du 2026-12-29).
    func entryChrome(_ title: String) -> some View {
        self.safeAreaInset(edge: .top, spacing: 0) { EntryTopBar() }
            .navigationTitle(title)
    }
}

private struct EntryLabel: View {
    let text: String

    var body: some View {
        Text(text).font(.body(13, .semibold, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
    }
}

/// Carte blanche au trait fin et au rebord dessous, qui passe en bleu doux
/// quand elle est choisie (style de l'app, choix de Ben du 2026-12-25).
private struct ChoiceCardStyle: ViewModifier {
    var selected: Bool

    func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: 16, style: .continuous)
        return content
            .background {
                ZStack {
                    shape.fill(selected ? Color(hex: 0x0645B8) : Nexis.edgeRim).offset(y: 2)
                    shape.fill(selected ? Nexis.soft : Nexis.surface)
                }
            }
            .overlay(shape.strokeBorder(selected ? Nexis.brand : Nexis.edge, lineWidth: selected ? 1.5 : 1))
    }
}

private extension View {
    func choiceCard(selected: Bool = false) -> some View { modifier(ChoiceCardStyle(selected: selected)) }
}

// MARK: - Recevoir mon code (page à part, choix de Ben du 2026-12-28)

struct ChannelView: View {
    @Environment(AppModel.self) private var app
    let login: Bool
    @Binding var path: [EntryStep]
    /// Canaux proposés par le serveur (tous ceux de la démonstration).
    @State private var channels: [CodeChannel] = []
    @State private var loading = true
    @State private var picked: CodeChannel?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                EntryHeading(title: app.t("receiveMyCode"), text: app.t("receiveMyCodeIntro"))
                VStack(spacing: 10) {
                    ForEach(channels, id: \.self) { item in
                        Button { picked = item } label: {
                            HStack(spacing: 14) {
                                ChannelIcon(channel: item)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(item.displayName).font(.body(16, .semibold)).foregroundStyle(Nexis.ink)
                                    Text(app.t(subtitle(item)))
                                        .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                                        .multilineTextAlignment(.leading)
                                }
                                Spacer(minLength: 8)
                                Circle()
                                    .strokeBorder(picked == item ? Nexis.brand : Nexis.edge, lineWidth: picked == item ? 7 : 2)
                                    .frame(width: 22, height: 22)
                            }
                            .padding(16)
                            .contentShape(Rectangle())
                            .choiceCard(selected: picked == item)
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(picked == item ? .isSelected : [])
                    }
                }
                .padding(.top, 24)
                if channels.isEmpty && !loading {
                    Text(app.t("noCodeChannel")).font(.body(14)).foregroundStyle(Nexis.muted).padding(.top, 8)
                    Button(app.t("retry")) { Task { await loadChannels() } }
                        .font(.body(14, .semibold)).tint(Nexis.accent).padding(.top, 6)
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .entryChrome(app.t("receiveMyCode"))
        .safeAreaInset(edge: .bottom) {
            Button(app.t("entryContinue")) {
                // Un serveur d'avant le lien garde le numéro et le code.
                if let picked {
                    path.append(app.repository.linkChannels.contains(picked)
                                ? .link(login: login, channel: picked) : .phone(login: login, channel: picked))
                }
            }
            .nxProminentButton()
            .disabled(picked.map { !channels.contains($0) } ?? true)
            .padding(.horizontal, 20)
            .padding(.bottom, 8)
        }
        .task { await loadChannels() }
    }

    private func subtitle(_ item: CodeChannel) -> String {
        if item == .sms { return "smsCodeSub" }
        return app.repository.linkChannels.contains(item) ? "botLinkSub" : "botCodeSub"
    }

    /// Canaux, communes et CGU en vigueur, avant d'aller plus loin.
    private func loadChannels() async {
        loading = true
        try? await app.repository.prepare()
        channels = app.repository.codeChannels
        if app.capture == "channel", picked == nil { picked = channels.first }
        loading = false
    }
}

// MARK: - Le lien du bot (WhatsApp et Telegram), sans numéro ni code à taper

struct LinkView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.openURL) private var openURL
    let login: Bool
    let channel: CodeChannel
    @Binding var token: String?
    @Binding var path: [EntryStep]
    @State private var busy = false
    @State private var refusal: String?
    @State private var newPhone: String?

    private var name: [String: String] { ["channel": channel.displayName] }

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                ChannelIcon(channel: channel, size: 68).padding(.top, 12)
                EntryHeading(title: app.t("linkOpenTitle", name),
                             text: app.t(channel == .telegram ? "linkTelegramIntro" : "linkWhatsappIntro"),
                             centered: true)
                VStack(spacing: 8) {
                    step(1, app.t("openChannel", name))
                    step(2, app.t(channel == .telegram ? "linkStepShare" : "linkStepSend"))
                    step(3, app.t("linkStepTap"))
                }
                if let refusal {
                    Text(refusal).font(.body(14)).foregroundStyle(Nexis.danger)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .entryChrome(app.t("linkOpenTitle", name))
        .safeAreaInset(edge: .bottom) {
            Button(action: open) { BusyLabel(text: app.t("openChannel", name), busy: busy) }
                .nxProminentButton()
                .disabled(busy)
                .padding(.horizontal, 20)
                .padding(.bottom, 8)
        }
        .onAppear {
            if app.capture == "link-expired" { refusal = app.t("linkExpired", name) }
        }
        .onChange(of: token, initial: true) { takeToken() }
        .onChange(of: busy) { takeToken() }
        .alert(app.t("noAccountTitle"), isPresented: Binding(
            get: { newPhone != nil }, set: { if !$0 { newPhone = nil } }), presenting: newPhone) { phone in
            Button(app.t("signupCreateProfile")) { path.append(.signup(phone: phone, page: 0)) }
            Button(app.t("cancel"), role: .cancel) { path.removeLast() }
        } message: { _ in
            Text(app.t("linkNoAccountHint", name))
        }
    }

    private func step(_ number: Int, _ text: String) -> some View {
        HStack(spacing: 12) {
            Text("\(number)")
                .font(.title(12, .medium)).foregroundStyle(Nexis.ink)
                .frame(width: 26, height: 26)
                .overlay(Circle().strokeBorder(Nexis.line, lineWidth: 1.5))
            Text(text).font(.body(15)).foregroundStyle(Nexis.ink)
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 12)
        .choiceCard()
        .accessibilityElement(children: .combine)
    }

    /// Le bot s'ouvre avec le message prêt ; le lien ramène ensuite ici.
    private func open() {
        attempt {
            let request = try await app.repository.startLink(channel: channel, login: login)
            if let url = request.url { openURL(url) }
            if let demo = request.demoToken { try await enter(demo) }
        }
    }

    private func takeToken() {
        guard let link = token, !busy else { return }
        token = nil
        attempt { try await enter(link) }
    }

    /// Une demande à la fois ; un refus se lit sous les étapes.
    private func attempt(_ action: @escaping @MainActor () async throws -> Void) {
        guard !busy else { return }
        busy = true
        refusal = nil
        Task {
            do {
                try await action()
            } catch let error as NexisRefusal {
                refuse(refusalText(error.code))
            } catch {
                refuse(app.t("actionFailed"))
            }
            busy = false
        }
    }

    private func enter(_ link: String) async throws {
        let entry = try await app.repository.verifyLink(link)
        if login && !entry.hasProfile {
            // « J'ai déjà un compte », mais ce numéro n'en a pas.
            newPhone = entry.phone
        } else {
            path.append(.validated(phone: entry.phone, signedIn: entry.hasProfile))
        }
    }

    private func refuse(_ text: String) {
        refusal = text
        AccessibilityNotification.Announcement(text).post()
    }

    private func refusalText(_ code: String) -> String {
        switch code {
        case "login_link_invalid", "login_link_expired", "code_expired": return app.t("linkExpired", name)
        case "too_many_attempts", "rate_limited": return app.t("codeTooManyTries")
        default: return app.t("actionFailed")
        }
    }
}

// MARK: - Numéro (A2)

struct PhoneView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.openURL) private var openURL
    let login: Bool
    let channel: CodeChannel
    @Binding var path: [EntryStep]
    @State private var phone = DrcPhone(digits: "")
    @State private var sending = false
    @State private var failed = false
    @FocusState private var focused: Bool

    private var bot: Bool { channel != .sms }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                // WhatsApp et Telegram ne passent ici qu'avec un serveur d'avant
                // le lien : le bot vérifie que ce numéro est celui du compte.
                EntryHeading(title: login ? app.t("signInTitle") : app.t("yourNumber"),
                             text: bot ? app.t("botNumberIntro", ["channel": channel.displayName]) : app.t("yourNumberIntro"))
                EntryLabel(text: app.t("phone")).padding(.top, 24)
                HStack(spacing: 12) {
                    Text("🇨🇩").font(.system(size: 22)).accessibilityHidden(true)
                    Text("+243").font(.body(17, .semibold)).foregroundStyle(Nexis.ink)
                    Rectangle().fill(Nexis.line).frame(width: 1, height: 26)
                    TextField("81 234 5678", text: Binding(
                        get: { phone.formatted },
                        set: { phone = DrcPhone.parse($0) }))
                        .font(.body(19, .medium))
                        .keyboardType(.phonePad)
                        .textContentType(.telephoneNumber)
                        .focused($focused)
                        .accessibilityLabel(app.t("phone"))
                }
                .padding(.horizontal, 16)
                .frame(height: 58)
                .choiceCard(selected: focused)
                .contentShape(Rectangle())
                .onTapGesture { focused = true }
                .padding(.top, 8)
                .animation(.snappy(duration: 0.2), value: focused)
                if !phone.prefixKnown {
                    Text(app.t("numberNotCongolese"))
                        .font(.body(13)).foregroundStyle(Nexis.danger).padding(.top, 8)
                }
                if failed {
                    Text(app.t("actionFailed")).font(.body(14)).foregroundStyle(Nexis.danger).padding(.top, 12)
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .scrollDismissesKeyboard(.interactively)
        .disabled(sending)
        .entryChrome(login ? app.t("signInTitle") : app.t("yourNumber"))
        .safeAreaInset(edge: .bottom) {
            Button(action: sendCode) {
                BusyLabel(text: bot ? app.t("openChannel", ["channel": channel.displayName]) : app.t("receiveCode"), busy: sending)
            }
            .nxProminentButton()
            .disabled(!phone.isValid || sending)
            .padding(.horizontal, 20)
            .padding(.bottom, 8)
        }
        .onAppear { focused = true }
    }

    /// Le serveur envoie le code ; on n'avance qu'une fois l'envoi confirmé.
    private func sendCode() {
        guard phone.isValid, !sending else { return }
        let number = phone.e164
        sending = true
        failed = false
        focused = false
        Task {
            do {
                let link = try await app.repository.sendCode(phone: number, channel: channel)
                path.append(.code(phone: number, channel: channel, login: login))
                // Le code arrive dans Telegram ou WhatsApp : on l'ouvre.
                if let link { openURL(link) }
            } catch {
                failed = true
            }
            sending = false
        }
    }
}

extension CodeChannel {
    var displayName: String {
        switch self {
        case .whatsapp: return "WhatsApp"
        case .telegram: return "Telegram"
        case .sms: return "SMS"
        }
    }
}

private struct ChannelIcon: View {
    let channel: CodeChannel
    var size: CGFloat = 46

    var body: some View {
        switch channel {
        // Logos officiels, tels quels (packs envoyés par Ben le 2026-12-30).
        case .whatsapp: brand("LogoWhatsApp")
        case .telegram: brand("LogoTelegram")
        case .sms:
            Image(systemName: "text.bubble.fill")
            .font(.system(size: size * 0.44, weight: .semibold))
            .foregroundStyle(.white)
            .frame(width: size, height: size)
            .background(Color(hex: 0x5B6680), in: RoundedRectangle(cornerRadius: size * 0.31, style: .continuous))
            .accessibilityHidden(true)
        }
    }

    private func brand(_ name: String) -> some View {
        Image(name).resizable().scaledToFit()
            .frame(width: size - 2, height: size - 2)
            .frame(width: size, height: size)
            .accessibilityHidden(true)
    }
}

// MARK: - Code (A3)

struct CodeView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.openURL) private var openURL
    let phone: String
    let login: Bool
    @Binding var path: [EntryStep]
    @State private var channel: CodeChannel
    @State private var code = ""
    @State private var noAccount = false
    @State private var secondsLeft = CodeView.resendDelay
    @State private var resending = false
    @State private var notice: String?
    @State private var checking = false
    @State private var refusal: String?
    @FocusState private var focused: Bool

    private static let length = 6
    /// Délai avant de pouvoir redemander un code : 60 s (choix de Ben).
    static let resendDelay = 60

    init(phone: String, channel: CodeChannel, login: Bool, path: Binding<[EntryStep]>) {
        self.phone = phone
        self.login = login
        _path = path
        _channel = State(initialValue: channel)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                EntryHeading(title: app.t("enterCode"), text: sentText)
                CodeBoxes(code: code, length: Self.length)
                    .overlay {
                        TextField("", text: $code)
                            .keyboardType(.numberPad)
                            .textContentType(.oneTimeCode)
                            .focused($focused)
                            .foregroundStyle(.clear)
                            .tint(.clear)
                            .accessibilityLabel(app.t("enterCode"))
                            .onChange(of: code) { _, value in
                                let digits = String(value.filter(\.isNumber).prefix(Self.length))
                                if digits != value { code = digits }
                                if digits.count == Self.length { verify(digits) }
                            }
                    }
                    .onTapGesture { focused = true }
                    .disabled(checking)
                if checking {
                    ProgressView().frame(maxWidth: .infinity)
                }
                if let refusal {
                    Text(refusal).font(.body(14)).foregroundStyle(Nexis.danger)
                }
                VStack(alignment: .leading, spacing: 10) {
                    hint("clock", app.t("codeHint"))
                    hint("checkmark.shield", app.t("neverAskCode"))
                }
                HStack {
                    Button(action: resend) {
                        Text(secondsLeft == 0 ? app.t("resendNow")
                             : app.t("resendIn", ["time": String(format: "%d:%02d", secondsLeft / 60, secondsLeft % 60)]))
                            .font(.body(14, secondsLeft == 0 ? .semibold : .regular))
                            .foregroundStyle(secondsLeft == 0 ? Nexis.accent : Nexis.muted)
                            .monospacedDigit()
                    }
                    .disabled(secondsLeft > 0 || resending)
                    Spacer()
                    Button(app.t("changeLoginNumber")) { path.removeLast() }
                        .font(.body(14, .semibold))
                        .tint(Nexis.accent)
                }
                ForEach(app.repository.codeChannels.filter { $0 != channel && !app.repository.linkChannels.contains($0) }, id: \.self) { other in
                    Button(app.t("receiveInstead", ["channel": other.displayName])) { switchTo(other) }
                        .font(.body(14, .semibold))
                        .tint(Nexis.accent)
                        .disabled(resending)
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .entryChrome(app.t("enterCode"))
        .overlay(alignment: .bottom) {
            if let notice {
                Toast(text: notice).padding(.bottom, 20).transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .animation(.spring(response: 0.38, dampingFraction: 0.68), value: notice)
        .task(id: notice) {
            guard let shown = notice else { return }
            AccessibilityNotification.Announcement(shown).post()
            try? await Task.sleep(for: .seconds(2.5))
            if notice == shown { notice = nil }
        }
        .task(id: channel) {
            // Le compte à rebours repart à chaque nouvel envoi.
            while secondsLeft > 0 {
                try? await Task.sleep(for: .seconds(1))
                if Task.isCancelled { return }
                secondsLeft -= 1
            }
        }
        .onAppear { focused = true }
        .alert(app.t("noAccountTitle"), isPresented: $noAccount) {
            Button(app.t("signupCreateProfile")) { path.append(.signup(phone: phone, page: 0)) }
            Button(app.t("changeLoginNumber"), role: .cancel) {
                path.removeLast(path.count - 1)
            }
        } message: {
            Text(app.t("noAccountHint"))
        }
    }

    private func hint(_ symbol: String, _ text: String) -> some View {
        HStack(alignment: .top, spacing: 8) {
            Image(systemName: symbol).font(.system(size: 14)).foregroundStyle(Nexis.muted).padding(.top, 1)
            Text(text).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
        }
        .accessibilityElement(children: .combine)
    }

    private var sentText: String {
        let shown = DrcPhone.parse(phone)
        let number = "+243 \(shown.formatted)"
        if channel == .sms { return app.t("codeSentBySms", ["phone": number]) }
        if app.repository.codeComesFromChannelLink {
            return app.t("codeOpenChannel", ["channel": channel.displayName])
        }
        return app.t("codeSentTo", ["channel": channel.displayName, "phone": number])
    }

    /// Redemande un code par le même canal, une fois le délai passé.
    private func resend() {
        guard secondsLeft == 0 else { return }
        send(by: channel, notice: app.t("codeResentToast", ["channel": channel.displayName]))
    }

    private func switchTo(_ other: CodeChannel) {
        send(by: other, notice: app.t("codeSentToast", ["channel": other.displayName]))
    }

    private func send(by target: CodeChannel, notice text: String) {
        resending = true
        Task {
            do {
                let link = try await app.repository.sendCode(phone: phone, channel: target)
                code = ""
                refusal = nil
                if let link { openURL(link) }
                secondsLeft = Self.resendDelay
                if target == channel {
                    // Même canal : relancer le compte à rebours à la main.
                    channel = target
                    restartCountdown()
                } else {
                    channel = target
                }
                notice = text
            } catch {
                notice = app.t("actionFailed")
            }
            resending = false
        }
    }

    private func restartCountdown() {
        Task {
            while secondsLeft > 0 {
                try? await Task.sleep(for: .seconds(1))
                secondsLeft -= 1
            }
        }
    }

    /// Le serveur vérifie le code et ouvre la session ; ensuite, l'accueil
    /// si le compte a un profil, sinon l'inscription.
    private func verify(_ digits: String) {
        guard !checking else { return }
        focused = false
        checking = true
        refusal = nil
        Task {
            do {
                // Le N et sa coche, avec le son, puis l'accueil ou l'inscription.
                if try await app.repository.verifyCode(phone: phone, code: digits) {
                    path.append(.validated(phone: phone, signedIn: true))
                } else if login {
                    noAccount = true
                } else {
                    path.append(.validated(phone: phone, signedIn: false))
                }
            } catch let error as NexisRefusal {
                code = ""
                refusal = refusalText(error.code)
                focused = true
            } catch {
                code = ""
                refusal = app.t("actionFailed")
                focused = true
            }
            checking = false
        }
    }

    private func refusalText(_ code: String) -> String {
        switch code {
        case "invalid_code": return app.t("codeIncorrect")
        case "code_expired": return app.t("codeExpired")
        case "too_many_attempts", "rate_limited": return app.t("codeTooManyTries")
        default: return app.t("actionFailed")
        }
    }
}

private struct CodeBoxes: View {
    let code: String
    let length: Int

    var body: some View {
        HStack(spacing: 10) {
            ForEach(0..<length, id: \.self) { index in
                let digit = index < code.count ? String(Array(code)[index]) : ""
                Text(digit)
                    .font(.title(24, .semibold))
                    .foregroundStyle(Nexis.ink)
                    .frame(maxWidth: .infinity)
                    .frame(height: 58)
                    .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous)
                        .strokeBorder(index == code.count ? Nexis.accent : Nexis.line,
                                      lineWidth: index == code.count ? 2 : 1))
            }
        }
        .accessibilityHidden(true)
    }
}

// MARK: - Le N validé, après le code

struct ValidatedView: View {
    @Environment(AppModel.self) private var app
    let phone: String
    let signedIn: Bool
    @Binding var path: [EntryStep]

    var body: some View {
        ZStack {
            ValidationN(label: app.t("numberVerifiedA11y")) {
                guard app.capture != "validated" else { return }
                if signedIn {
                    // Le pseudo et les besoins du compte, gardés par le serveur.
                    if let saved = app.repository.savedChoices {
                        EntryChoices.save(pseudo: saved.pseudo ?? "", services: saved.services)
                    }
                    app.signIn()
                } else {
                    // Le N validé ne revient pas au retour : on remplace l'étape.
                    var next = path
                    if !next.isEmpty { next.removeLast() }
                    next.append(.signup(phone: phone, page: 0))
                    path = next
                }
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .navigationBarBackButtonHidden(true)
    }
}

// MARK: - Inscription (quatre pages : qui vous êtes, votre photo, votre commune, vos besoins)

/// Les quatre traits en haut des pages de l'inscription.
private struct SignupProgress: View {
    let page: Int

    var body: some View {
        HStack(spacing: 4) {
            ForEach(0..<4, id: \.self) { i in
                Capsule()
                    .fill(i <= page ? Nexis.brand.opacity(i == page ? 0.55 : 1) : Nexis.grey)
                    .frame(height: 4)
            }
        }
        .padding(.bottom, 18)
        .accessibilityHidden(true)
    }
}

struct SignupView: View {
    @Environment(AppModel.self) private var app
    let phone: String
    let page: Int
    @Bindable var draft: SignupDraft
    @Binding var path: [EntryStep]
    @State private var failed = false
    @State private var sending = false
    @State private var readingTerms = false
    @State private var catalog: [CatalogService] = []
    @FocusState private var field: Int?
    @State private var pickerItem: PhotosPickerItem?
    @State private var camera = false
    @State private var photoProblem: String?
    // « Utiliser ma position » : la commune se cherche sur le téléphone, dans
    // la carte OpenStreetMap rangée dans l'app ; la position ne part nulle part.
    @State private var finder: OneShotLocation?
    @State private var locating = false
    @State private var foundCommune: String?
    @State private var locationProblem: String?

    private var cameraAvailable: Bool { UIImagePickerController.isSourceTypeAvailable(.camera) }

    private var namesDone: Bool {
        !draft.firstName.trimmingCharacters(in: .whitespaces).isEmpty &&
        !draft.lastName.trimmingCharacters(in: .whitespaces).isEmpty
    }

    private var heading: String {
        switch page {
        case 0: return app.t("knowYouTitle")
        case 1: return app.t("photoStepTitle")
        case 2: return app.t("yourCommuneTitle")
        default: return app.t("needsTitle")
        }
    }

    private var locationButton: some View {
        let shown = foundCommune.flatMap { $0 == draft.commune ? $0 : nil }
        return Button { locate() } label: {
            HStack(spacing: 8) {
                if locating {
                    ProgressView()
                } else {
                    Image(systemName: shown == nil ? "location.fill" : "checkmark.circle.fill").foregroundStyle(Nexis.accent)
                }
                Text(locating ? app.t("communeLocating") : shown.map { app.t("communeLocationFound", ["commune": $0]) } ?? app.t("communeUseLocation"))
            }
            .frame(maxWidth: .infinity)
        }
        .nxSecondaryButton()
        .disabled(locating)
    }

    private func locate() {
        locating = true
        locationProblem = nil
        Task {
            let finder = self.finder ?? OneShotLocation()
            self.finder = finder
            do {
                // Une position approximative suffit pour une commune.
                let found = try await finder.current(maxAccuracy: 3000)
                if let name = CommuneMap.commune(latitude: found.coordinate.latitude, longitude: found.coordinate.longitude),
                   app.repository.communes.contains(name) {
                    draft.commune = name
                    foundCommune = name
                } else {
                    locationProblem = "communeOutside"
                }
            } catch {
                locationProblem = "communeLocationFailed"
            }
            locating = false
        }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                switch page {
                case 0:
                    EntryHeading(title: heading, text: app.t("knowYouIntro"))
                    SignupProgress(page: page).padding(.top, 16)
                    nameField(app.t("signupFirstName"), text: $draft.firstName, id: 0, content: .givenName)
                    nameField(app.t("signupLastName"), text: $draft.lastName, id: 1, content: .familyName)
                    pseudoField
                case 1:
                    EntryHeading(title: heading, text: app.t("photoStepIntro"))
                    SignupProgress(page: page).padding(.top, 16)
                    photoPreview
                        .frame(maxWidth: .infinity)
                        .padding(.top, 24)
                    if let photoProblem {
                        Text(app.t(photoProblem)).font(.body(14)).foregroundStyle(Nexis.danger)
                            .frame(maxWidth: .infinity).multilineTextAlignment(.center).padding(.top, 16)
                    }
                case 2:
                    EntryHeading(title: heading, text: app.t("yourCommuneIntro"))
                    SignupProgress(page: page).padding(.top, 16)
                    locationButton.padding(.top, 8)
                    if let locationProblem {
                        Text(app.t(locationProblem)).font(.body(14)).foregroundStyle(Nexis.danger).padding(.top, 10)
                    }
                    HStack(spacing: 12) {
                        Rectangle().fill(Nexis.edge).frame(height: 1)
                        Text(app.t("orLabel")).font(.body(13, .medium)).foregroundStyle(Nexis.muted)
                        Rectangle().fill(Nexis.edge).frame(height: 1)
                    }
                    .padding(.vertical, 14)
                    EntryLabel(text: app.t("communeChoose"))
                    NavigationLink {
                        CommunePicker(selection: $draft.commune)
                    } label: {
                        HStack {
                            Text(draft.commune ?? "—")
                                .font(.body(16, .medium))
                                .foregroundStyle(draft.commune == nil ? Nexis.muted : Nexis.ink)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            Image(systemName: "chevron.right")
                                .font(.system(size: 14, weight: .semibold))
                                .foregroundStyle(Nexis.muted)
                        }
                        .padding(.horizontal, 16)
                        .frame(minHeight: 54)
                        .contentShape(Rectangle())
                        .choiceCard()
                    }
                    .buttonStyle(.plain)
                    .padding(.top, 6)
                    Text(app.t("communeLocationPrivate")).font(.body(13)).foregroundStyle(Nexis.muted).padding(.top, 12)
                    Text(app.t("osmCredit")).font(.body(11)).foregroundStyle(Nexis.muted).padding(.top, 18)
                default:
                    EntryHeading(title: heading, text: app.t("needsIntro"))
                    SignupProgress(page: page).padding(.top, 16)
                    needsChips
                    termsCard.padding(.top, 22)
                    if failed {
                        Text(app.t("signupFailed")).font(.body(14)).foregroundStyle(Nexis.danger).padding(.top, 12)
                    }
                    Text(app.t("signupDemoNotice"))
                        .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                        .padding(.top, 16)
                }
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .scrollDismissesKeyboard(.interactively)
        .entryChrome(heading)
        .safeAreaInset(edge: .bottom) {
            Group {
                switch page {
                case 0:
                    Button(app.t("entryContinue")) { path.append(.signup(phone: phone, page: 1)) }
                        .nxProminentButton()
                        .disabled(!namesDone)
                case 1:
                    photoActions
                case 2:
                    Button(app.t("entryContinue")) { path.append(.signup(phone: phone, page: 3)) }
                        .nxProminentButton()
                        .disabled(draft.commune == nil)
                default:
                    Button(action: submit) { BusyLabel(text: app.t("signupCreateProfile"), busy: sending) }
                        .nxProminentButton()
                        .disabled(!draft.accepted || draft.commune == nil || !namesDone || sending)
                }
            }
            .padding(.horizontal, 20)
            .padding(.bottom, 8)
        }
        .task {
            if page == 3 && catalog.isEmpty {
                catalog = (try? await app.repository.serviceCatalog()) ?? []
                if app.capture == "signup-needs" && draft.services.isEmpty { draft.services = catalog.prefix(2).map(\.id) }
            }
            if page == 2 && app.repository.communes.isEmpty { try? await app.repository.prepare() }
        }
        .onChange(of: [draft.firstName, draft.lastName]) { failed = false }
        .fullScreenCover(isPresented: $camera) {
            CameraPicker { image in keepPhoto(image) }.ignoresSafeArea()
        }
        .onChange(of: pickerItem) { _, picked in
            guard let picked else { return }
            Task {
                if let data = try? await picked.loadTransferable(type: Data.self), let image = UIImage(data: data) {
                    keepPhoto(image)
                } else {
                    photoProblem = "photoSendFailed"
                }
                pickerItem = nil
            }
        }
        .sheet(isPresented: $readingTerms) {
            NavigationStack {
                ScrollView {
                    VStack(alignment: .leading, spacing: 12) {
                        Text(app.t("termsVersion", ["date": termsDate]))
                            .font(.body(13)).foregroundStyle(Nexis.muted)
                        Text(app.t("signupDemoTerms")).font(.body(16)).foregroundStyle(Nexis.ink)
                    }
                    .padding(20)
                }
                .navigationTitle(app.t("legalTerms"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .confirmationAction) {
                        Button(app.t("close")) { readingTerms = false }
                    }
                }
            }
        }
    }

    /// Champ du parcours : étiquette au-dessus, case blanche au trait fin et
    /// au rebord dessous, bleue quand on écrit dedans.
    private func nameField(_ label: String, text: Binding<String>, id: Int, content: UITextContentType) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            EntryLabel(text: label)
            TextField(label, text: text)
                .font(.body(16, .medium))
                .foregroundStyle(Nexis.ink)
                .textContentType(content)
                .textInputAutocapitalization(.words)
                .focused($field, equals: id)
                .padding(.horizontal, 16)
                .frame(minHeight: 52)
                .choiceCard(selected: field == id)
        }
        .padding(.top, 16)
    }

    /// Nom d'utilisateur (choix de Ben du 2026-12-29, à la place du pseudo et
    /// de son bouton « i ») : « @ » devant, proposé d'office à partir du
    /// prénom, la flèche ronde propose une autre idée, une ligne d'aide dessous.
    private var pseudoField: some View {
        let canSuggest = !draft.firstName.trimmingCharacters(in: .whitespaces).isEmpty
        return VStack(alignment: .leading, spacing: 6) {
            EntryLabel(text: app.t("usernameLabel"))
            HStack(spacing: 2) {
                Text("@").font(.body(16, .semibold)).foregroundStyle(Nexis.muted)
                TextField(app.t("usernamePlaceholder"), text: Binding(
                    get: { draft.pseudo },
                    set: { typed in
                        draft.pseudo = Username.clean(typed)
                        draft.usernameMine = !draft.pseudo.isEmpty
                    }))
                    .font(.body(16, .medium))
                    .foregroundStyle(Nexis.ink)
                    .textContentType(.username)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .keyboardType(.asciiCapable)
                    .focused($field, equals: 2)
                    .accessibilityLabel(app.t("usernameLabel"))
                Button {
                    draft.usernameMine = false
                    draft.usernameIdea += 1
                    suggestUsername()
                } label: {
                    Image(systemName: "arrow.clockwise")
                        .font(.system(size: 17, weight: .semibold))
                        .foregroundStyle(canSuggest ? Nexis.accent : Nexis.tileLine)
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .disabled(!canSuggest)
                .accessibilityLabel(app.t("usernameAnother"))
            }
            .padding(.leading, 16)
            .padding(.trailing, 4)
            .frame(minHeight: 52)
            .choiceCard(selected: field == 2)
            Text(app.t("usernameHelp"))
                .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
        }
        .padding(.top, 16)
        .onAppear { suggestUsername() }
        .onChange(of: [draft.firstName, draft.lastName]) { suggestUsername() }
    }

    /// Le nom proposé suit le prénom et le nom tant que la personne ne l'écrit pas elle-même.
    private func suggestUsername() {
        guard !draft.usernameMine else { return }
        let ideas = Username.ideas(firstName: draft.firstName, lastName: draft.lastName)
        draft.pseudo = ideas.isEmpty ? "" : ideas[draft.usernameIdea % ideas.count]
    }

    /// Le rond de la photo : la photo choisie, ou les initiales.
    private var photoPreview: some View {
        ZStack {
            Circle().fill(Nexis.soft)
            if let image = draft.photoImage {
                Image(uiImage: image).resizable().scaledToFill()
                    .accessibilityLabel(app.t("photoProfileTitle"))
            } else {
                let initials = (draft.firstName.prefix(1) + draft.lastName.prefix(1)).uppercased()
                Text(initials.isEmpty ? "?" : initials)
                    .font(.title(56)).foregroundStyle(Nexis.brand)
                    .accessibilityHidden(true)
            }
        }
        .frame(width: 180, height: 180)
        .clipShape(Circle())
        .padding(8)
        .overlay(Circle().strokeBorder(draft.photoImage == nil ? Nexis.edge : Nexis.brand, lineWidth: 2))
    }

    /// Prendre ou choisir la photo, ou la laisser pour plus tard.
    @ViewBuilder
    private var photoActions: some View {
        VStack(spacing: 10) {
            if draft.photoImage == nil {
                if cameraAvailable {
                    Button { photoProblem = nil; camera = true } label: { WideLabel(text: app.t("photoTake"), systemImage: "camera.fill") }
                        .nxProminentButton()
                }
                if cameraAvailable {
                    PhotosPicker(selection: $pickerItem, matching: .images) {
                        WideLabel(text: app.t("photoChoose"), systemImage: "photo.on.rectangle")
                    }
                    .nxSecondaryButton()
                } else {
                    PhotosPicker(selection: $pickerItem, matching: .images) {
                        WideLabel(text: app.t("photoChoose"), systemImage: "photo.on.rectangle")
                    }
                    .nxProminentButton()
                }
                Button(app.t("entryLater")) { path.append(.signup(phone: phone, page: 2)) }
                    .font(.body(15, .semibold))
                    .foregroundStyle(Nexis.muted)
                    .frame(minHeight: 44)
            } else {
                Button(app.t("entryContinue")) { path.append(.signup(phone: phone, page: 2)) }
                    .nxProminentButton()
                PhotosPicker(selection: $pickerItem, matching: .images) {
                    WideLabel(text: app.t("photoStepChange"), systemImage: "photo.on.rectangle")
                }
                .nxSecondaryButton()
            }
        }
    }

    /// Garde la photo recadrée en carré ; elle part une fois le compte créé.
    private func keepPhoto(_ image: UIImage) {
        guard let jpeg = image.profileJPEG() else {
            photoProblem = "photoTooSmall"
            return
        }
        photoProblem = nil
        draft.photo = jpeg
        draft.photoImage = UIImage(data: jpeg) ?? image
    }

    /// Les services en pastilles : touchés, ils passent en bleu plein et
    /// seront en avant sur l'accueil.
    private var needsChips: some View {
        WrapLayout(spacing: 8) {
            ForEach(catalog) { item in
                let on = draft.services.contains(item.id)
                Button {
                    if on { draft.services.removeAll { $0 == item.id } } else { draft.services.append(item.id) }
                } label: {
                    HStack(spacing: 8) {
                        ServiceTile(item, size: 28, fill: .white)
                        Text(item.name(app.language))
                            .font(.body(14, .semibold, relativeTo: .subheadline))
                            .foregroundStyle(on ? Color.white : Nexis.ink)
                            .lineLimit(1)
                    }
                    .padding(.leading, 4).padding(.trailing, 14).padding(.vertical, 4)
                    .background {
                        ZStack {
                            Capsule().fill(on ? Color(hex: 0x0645B8) : Nexis.edgeRim).offset(y: 2)
                            Capsule().fill(on ? Nexis.brand : Nexis.surface)
                        }
                    }
                    .overlay(Capsule().strokeBorder(on ? Nexis.brand : Nexis.edge, lineWidth: 1))
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(on ? .isSelected : [])
            }
        }
    }

    private var termsCard: some View {
        VStack(spacing: 0) {
            HStack(spacing: 12) {
                Image(systemName: "doc.text")
                    .font(.system(size: 18, weight: .medium))
                    .foregroundStyle(Nexis.brand)
                    .frame(width: 38, height: 38)
                    .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 11, style: .continuous))
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(app.t("legalTerms")).font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                    Text(app.t("termsVersion", ["date": termsDate]))
                        .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                }
                Spacer(minLength: 8)
                Button(app.t("signupReadTerms")) { readingTerms = true }
                    .font(.body(14, .semibold))
                    .tint(Nexis.accent)
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 14)
            Divider().padding(.leading, 16)
            Toggle(app.t("signupAcceptTerms"), isOn: $draft.accepted)
                .font(.body(15))
                .tint(Nexis.brand)
                .padding(.horizontal, 16)
                .frame(minHeight: 54)
        }
        .nxCard(padding: 0)
    }

    private var termsDate: String {
        app.repository.signupTermsVersion.formatted(
            .dateTime.day().month(.twoDigits).year().locale(app.locale))
    }

    private func submit() {
        guard namesDone, let commune = draft.commune, draft.accepted, !sending else { return }
        let repo = app.repository
        sending = true
        failed = false
        Task {
            do {
                try await repo.registerClient(
                    phone: phone,
                    firstName: draft.firstName.trimmingCharacters(in: .whitespaces),
                    lastName: draft.lastName.trimmingCharacters(in: .whitespaces),
                    commune: commune, acceptedTermsVersion: repo.signupTermsVersion,
                    pseudo: draft.pseudo, services: draft.services)
                // Gardés aussi sur ce téléphone, pour l'accueil.
                EntryChoices.save(pseudo: draft.pseudo, services: draft.services)
                // La photo part une fois le compte créé. Si elle ne part pas,
                // elle reste à ajouter depuis le Profil.
                if let photo = draft.photo, let state = try? await repo.setProfilePhoto(photo) {
                    app.showMyPhoto(photo, state: state)
                }
                app.signIn()
            } catch {
                failed = true
            }
            sending = false
        }
    }
}

/// La liste des communes, avec une coche sur celle choisie.
struct CommunePicker: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    @Binding var selection: String?

    var body: some View {
        List(app.repository.communes, id: \.self) { item in
            Button {
                selection = item
                dismiss()
            } label: {
                HStack {
                    Text(item).font(.body(16)).foregroundStyle(Nexis.ink)
                    Spacer()
                    if selection == item {
                        Image(systemName: "checkmark").font(.system(size: 15, weight: .semibold)).foregroundStyle(Nexis.accent)
                    }
                }
            }
            .accessibilityAddTraits(selection == item ? .isSelected : [])
        }
        .scrollContentBackground(.hidden)
        .background(Nexis.bg)
        .navigationTitle(app.t("commune"))
        .navigationBarTitleDisplayMode(.inline)
    }
}
