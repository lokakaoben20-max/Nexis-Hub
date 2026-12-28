import SwiftUI

/// Étapes du parcours d'entrée.
enum EntryStep: Hashable {
    case phone(login: Bool)
    case code(phone: String, channel: CodeChannel, login: Bool)
    case signup(phone: String)
}

// MARK: - Bienvenue

struct WelcomeView: View {
    @Environment(AppModel.self) private var app
    @State private var path: [EntryStep] = []

    var body: some View {
        NavigationStack(path: $path) {
            ZStack {
                Nexis.heroGradient.ignoresSafeArea()
                VStack(alignment: .leading, spacing: 0) {
                    HStack {
                        // Le nouveau logo, le N validé (28 décembre 2026).
                        Image("LogoBlanc")
                            .resizable()
                            .scaledToFit()
                            .frame(height: 22)
                            .accessibilityLabel("NexisHub")
                            .accessibilityAddTraits(.isHeader)
                        Spacer()
                        LanguageMenu(onBrand: true)
                    }
                    .padding(.horizontal, 20)
                    .padding(.top, 8)
                    Galet()
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                        .padding(.vertical, 12)
                    VStack(spacing: 12) {
                        Button(app.t("start")) { path.append(.phone(login: false)) }
                            .buttonStyle(OnBlueButtonStyle(kind: .filled))

                        Button(app.t("haveAccount")) { path.append(.phone(login: true)) }
                            .buttonStyle(OnBlueButtonStyle(kind: .outlined))
                    }
                    .padding(.horizontal, 24)
                    .padding(.bottom, 12)
                }
            }
            .toolbar(.hidden, for: .navigationBar)
            .onAppear {
                switch app.capture {
                case "phone": path = [.phone(login: false)]
                case "code": path = [.phone(login: false), .code(phone: "+243991112222", channel: .whatsapp, login: false)]
                case "signup": path = [.phone(login: false), .signup(phone: "+243991112222")]
                default: break
                }
            }
            .navigationDestination(for: EntryStep.self) { step in
                switch step {
                case .phone(let login):
                    PhoneView(login: login, path: $path)
                case .code(let phone, let channel, let login):
                    CodeView(phone: phone, channel: channel, login: login, path: $path)
                case .signup(let phone):
                    SignupView(phone: phone)
                }
            }
        }
    }
}

/// Boutons posés sur le bleu de la bienvenue. Des couleurs pleines plutôt que
/// du verre : sur ce bleu vif, le verre prenait une teinte cyan et rendait le
/// texte blanc de « J'ai déjà un compte » difficile à lire.
private struct OnBlueButtonStyle: ButtonStyle {
    enum Kind { case filled, outlined }
    let kind: Kind

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body(17, .semibold, relativeTo: .headline))
            .foregroundStyle(kind == .filled ? Nexis.brand : Color.white)
            .multilineTextAlignment(.center)
            .padding(.horizontal, 20)
            .frame(maxWidth: .infinity, minHeight: 54)
            .background(Capsule().fill(kind == .filled ? Color.white : Color.white.opacity(0.12)))
            .overlay(Capsule().strokeBorder(Color.white.opacity(kind == .filled ? 0 : 0.6), lineWidth: 1))
            .shadow(color: Nexis.navy.opacity(kind == .filled ? 0.18 : 0), radius: 12, y: 6)
            .contentShape(Capsule())
            .opacity(configuration.isPressed ? 0.8 : 1)
            .scaleEffect(configuration.isPressed ? 0.98 : 1)
            .animation(.easeOut(duration: 0.15), value: configuration.isPressed)
    }
}

/// Icônes de l'ouverture : variantes transparentes ouverture_2d_* produites par
/// outils/pictogrammes_ouverture.py. Même liste, même ordre que l'app Android.
enum Ouverture {
    static let services = [
        "plomberie", "electricite", "nettoyage", "coiffure", "climatisation",
        "peinture", "informatique", "jardinage", "demenagement",
    ]
    static let icones = services.map { "ouverture_2d_" + $0 }
}

/// Ouverture « Galet » (maquette A choisie par Ben le 2026-12-12) : une seule
/// grande icône de service, sans carré, posée sur un galet blanc. Toutes les
/// 2,6 secondes l'icône passe au service suivant et le galet se déforme, avec
/// une ombre de galet plus claire qui bouge en décalé. Avec « Réduire les
/// animations », l'icône reste la plomberie et rien ne bouge.
///
private struct Galet: View {
    /// Formes du galet, comme un border-radius CSS : rayons horizontaux des
    /// coins (haut gauche, haut droit, bas droit, bas gauche) en part de la
    /// largeur, puis rayons verticaux en part de la hauteur.
    static let formes: [GaletForme] = [
        GaletForme(0.42, 0.58, 0.63, 0.37, 0.41, 0.44, 0.56, 0.59),
        GaletForme(0.58, 0.42, 0.38, 0.62, 0.52, 0.61, 0.39, 0.48),
        GaletForme(0.36, 0.64, 0.55, 0.45, 0.62, 0.38, 0.62, 0.38),
        GaletForme(0.63, 0.37, 0.48, 0.52, 0.39, 0.55, 0.45, 0.61),
        GaletForme(0.47, 0.53, 0.66, 0.34, 0.55, 0.42, 0.58, 0.45),
        GaletForme(0.55, 0.45, 0.34, 0.66, 0.44, 0.63, 0.37, 0.56),
    ]
    static let angles: [Double] = [-4, 5, -2, 6, -6, 3]
    static let pas: Duration = .milliseconds(2600)
    /// Mesures de la maquette, pour une scène de 390 × 330 points.
    private static let scene = CGSize(width: 390, height: 330)

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var etape = 0

    var body: some View {
        let forme = etape % Self.formes.count
        let angle = Self.angles[forme]
        let decale = etape % 2 == 1
        let icone = Ouverture.icones[etape % Ouverture.icones.count]
        let deformation = Animation.timingCurve(0.45, 0, 0.2, 1, duration: 1.4)
        GeometryReader { geo in
            let k = min(1, geo.size.width / Self.scene.width, geo.size.height / Self.scene.height)
            ZStack {
                GaletShape(forme: Self.formes[(forme + 3) % Self.formes.count])
                    .fill(Color.white.opacity(0.16))
                    .frame(width: 300 * k, height: 290 * k)
                    .rotationEffect(.degrees(-angle * 2))
                    .offset(x: (decale ? 14 : -12) * k, y: (decale ? 10 : -8) * k)
                    .animation(reduceMotion ? nil : deformation, value: etape)
                GaletShape(forme: Self.formes[forme])
                    .fill(Color.white)
                    .frame(width: 262 * k, height: 252 * k)
                    .rotationEffect(.degrees(angle))
                    .shadow(color: Nexis.navy.opacity(0.3), radius: 18 * k, y: 16 * k)
                    .animation(reduceMotion ? nil : deformation, value: etape)
                ZStack {
                    Image(icone)
                        .resizable()
                        .renderingMode(.original)
                        .scaledToFit()
                        .frame(width: 250 * k, height: 250 * k)
                        .id(icone)
                        .transition(.blurReplace)
                }
                .animation(reduceMotion ? nil : .smooth(duration: 0.7), value: icone)
            }
            .frame(width: geo.size.width, height: geo.size.height)
        }
        .accessibilityHidden(true)
        .task(id: reduceMotion) {
            guard !reduceMotion else {
                etape = 0
                return
            }
            while true {
                do { try await Task.sleep(for: Self.pas) } catch { return }
                etape += 1
            }
        }
    }
}

/// Rayons des coins d'un galet (voir Galet.formes), animables d'une forme à l'autre.
private struct GaletForme: VectorArithmetic {
    var rayons: SIMD8<Double>

    init(_ hautGauche: Double, _ hautDroit: Double, _ basDroit: Double, _ basGauche: Double,
         _ hautGaucheV: Double, _ hautDroitV: Double, _ basDroitV: Double, _ basGaucheV: Double) {
        rayons = [hautGauche, hautDroit, basDroit, basGauche, hautGaucheV, hautDroitV, basDroitV, basGaucheV]
    }

    private init(rayons: SIMD8<Double>) { self.rayons = rayons }

    static var zero: GaletForme { GaletForme(rayons: .zero) }
    static func + (a: GaletForme, b: GaletForme) -> GaletForme { GaletForme(rayons: a.rayons + b.rayons) }
    static func - (a: GaletForme, b: GaletForme) -> GaletForme { GaletForme(rayons: a.rayons - b.rayons) }
    mutating func scale(by facteur: Double) { rayons *= facteur }
    var magnitudeSquared: Double { (rayons * rayons).sum() }
}

/// Galet : rectangle aux quatre coins elliptiques, comme un border-radius
/// CSS à huit valeurs. Chaque coin est un quart d'ellipse en courbe de Bézier.
private struct GaletShape: Shape {
    var forme: GaletForme

    var animatableData: GaletForme {
        get { forme }
        set { forme = newValue }
    }

    func path(in rect: CGRect) -> Path {
        let r = forme.rayons
        let w = rect.width, h = rect.height
        let x = rect.minX, y = rect.minY
        // Quart d'ellipse de p0 à p1 autour du coin c.
        let kappa = 0.5523
        func coin(_ path: inout Path, _ p0: CGPoint, _ c: CGPoint, _ p1: CGPoint) {
            path.addCurve(
                to: p1,
                control1: CGPoint(x: p0.x + (c.x - p0.x) * kappa, y: p0.y + (c.y - p0.y) * kappa),
                control2: CGPoint(x: p1.x + (c.x - p1.x) * kappa, y: p1.y + (c.y - p1.y) * kappa))
        }
        let hautGauche0 = CGPoint(x: x, y: y + r[4] * h), hautGauche1 = CGPoint(x: x + r[0] * w, y: y)
        let hautDroit0 = CGPoint(x: x + w - r[1] * w, y: y), hautDroit1 = CGPoint(x: x + w, y: y + r[5] * h)
        let basDroit0 = CGPoint(x: x + w, y: y + h - r[6] * h), basDroit1 = CGPoint(x: x + w - r[2] * w, y: y + h)
        let basGauche0 = CGPoint(x: x + r[3] * w, y: y + h), basGauche1 = CGPoint(x: x, y: y + h - r[7] * h)
        var path = Path()
        path.move(to: hautGauche1)
        path.addLine(to: hautDroit0)
        coin(&path, hautDroit0, CGPoint(x: x + w, y: y), hautDroit1)
        path.addLine(to: basDroit0)
        coin(&path, basDroit0, CGPoint(x: x + w, y: y + h), basDroit1)
        path.addLine(to: basGauche0)
        coin(&path, basGauche0, CGPoint(x: x, y: y + h), basGauche1)
        path.addLine(to: hautGauche0)
        coin(&path, hautGauche0, CGPoint(x: x, y: y), hautGauche1)
        path.closeSubpath()
        return path
    }
}

/// Pastille de langue : FR, LN ou EN, et un menu des trois langues.
struct LanguageMenu: View {
    @Environment(AppModel.self) private var app
    var onBrand = false

    var body: some View {
        Menu {
            Picker(app.t("language"), selection: Binding(
                get: { app.language }, set: { app.language = $0 })) {
                Text("Français").tag("fr")
                Text("Lingála").tag("ln")
                Text("English").tag("en")
            }
        } label: {
            Label(app.language.uppercased(), systemImage: "globe")
                .font(.body(14, .semibold, relativeTo: .subheadline))
                .foregroundStyle(onBrand ? Color.white : Nexis.ink)
                .padding(.horizontal, onBrand ? 12 : 0)
                .frame(minHeight: 36)
                .nxOnBrandPill()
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

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.title(28, .semibold, relativeTo: .largeTitle))
                .foregroundStyle(Nexis.ink)
                .accessibilityAddTraits(.isHeader)
            if let text {
                Text(text).font(.body(15)).foregroundStyle(Nexis.muted).lineSpacing(3)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

private extension View {
    /// Barre des écrans d'entrée : retour à gauche, langue à droite.
    func entryChrome(_ title: String) -> some View {
        self.background(Nexis.bg)
            .navigationTitle(title)
            .toolbar {
                ToolbarItem(placement: .principal) { Color.clear.frame(width: 1, height: 1) }
                ToolbarItem(placement: .topBarTrailing) { LanguageMenu() }
            }
            .navigationBarTitleDisplayMode(.inline)
    }
}

/// Carte blanche aux coins de 20, comme dans les maquettes.
private struct EntryCard<Content: View>: View {
    @ViewBuilder var content: Content

    var body: some View {
        VStack(spacing: 0) { content }
            .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
    }
}

private struct EntryLabel: View {
    let text: String

    var body: some View {
        Text(text).font(.body(13, .semibold, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
    }
}

// MARK: - Numéro (A2)

struct PhoneView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.openURL) private var openURL
    let login: Bool
    @Binding var path: [EntryStep]
    @State private var phone = DrcPhone(digits: "")
    @State private var channel: CodeChannel?
    @State private var sending = false
    @State private var failed = false
    /// Canaux proposés par le serveur (tous ceux de la démonstration).
    @State private var channels: [CodeChannel] = []
    @State private var loading = true
    @FocusState private var focused: Bool

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                EntryHeading(title: login ? app.t("signInTitle") : app.t("yourNumber"), text: app.t("yourNumberIntro"))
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
                .frame(height: 60)
                .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 18, style: .continuous)
                    .strokeBorder(focused ? Nexis.brand : Nexis.line, lineWidth: focused ? 2 : 1))
                .background(RoundedRectangle(cornerRadius: 22, style: .continuous)
                    .fill(Nexis.brand.opacity(focused ? 0.12 : 0)).padding(-4))
                .contentShape(Rectangle())
                .onTapGesture { focused = true }
                .padding(.top, 8)
                .animation(.snappy(duration: 0.2), value: focused)
                if !phone.prefixKnown {
                    Text(app.t("numberNotCongolese"))
                        .font(.body(13)).foregroundStyle(Nexis.danger).padding(.top, 8)
                }
                EntryLabel(text: app.t("receiveCodeBy")).padding(.top, 26)
                EntryCard {
                    ForEach(Array(channels.enumerated()), id: \.element) { index, item in
                        Button { channel = item } label: {
                            HStack(spacing: 14) {
                                ChannelIcon(channel: item)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(channelName(item))
                                        .font(.body(16, .semibold)).foregroundStyle(Nexis.ink)
                                    Text(channelSub(item))
                                        .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                                }
                                Spacer(minLength: 8)
                                if selectedChannel == item {
                                    Image(systemName: "checkmark.circle.fill")
                                        .font(.system(size: 24)).foregroundStyle(Nexis.brand)
                                } else {
                                    Circle().strokeBorder(Color(light: 0xC9D0DB, dark: 0x3A4A66), lineWidth: 2)
                                        .frame(width: 22, height: 22).padding(1)
                                }
                            }
                            .padding(.horizontal, 16)
                            .padding(.vertical, 12)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(selectedChannel == item ? .isSelected : [])
                        if index < channels.count - 1 { Divider().padding(.leading, 66) }
                    }
                }
                .padding(.top, 8)
                if channels.isEmpty && !loading {
                    Text(app.t("noCodeChannel")).font(.body(14)).foregroundStyle(Nexis.muted).padding(.top, 8)
                    Button(app.t("retry")) { Task { await loadChannels() } }
                        .font(.body(14, .semibold)).tint(Nexis.accent).padding(.top, 6)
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
                BusyLabel(text: app.t("receiveCode"), busy: sending)
            }
            .nxProminentButton()
            .disabled(!phone.isValid || selectedChannel == nil || sending)
            .padding(.horizontal, 20)
            .padding(.bottom, 8)
        }
        .onAppear { focused = true }
        .task { await loadChannels() }
    }

    /// Canaux, communes et CGU en vigueur, avant d'aller plus loin.
    private func loadChannels() async {
        loading = true
        try? await app.repository.prepare()
        channels = app.repository.codeChannels
        loading = false
    }

    private var selectedChannel: CodeChannel? { channel ?? channels.first }

    /// Le serveur envoie le code ; on n'avance qu'une fois l'envoi confirmé.
    private func sendCode() {
        guard let selectedChannel, phone.isValid, !sending else { return }
        let number = phone.e164
        sending = true
        failed = false
        focused = false
        Task {
            do {
                let link = try await app.repository.sendCode(phone: number, channel: selectedChannel)
                path.append(.code(phone: number, channel: selectedChannel, login: login))
                // Le code arrive dans Telegram ou WhatsApp : on l'ouvre.
                if let link { openURL(link) }
            } catch {
                failed = true
            }
            sending = false
        }
    }

    private func channelName(_ channel: CodeChannel) -> String { channel.displayName }

    private func channelSub(_ channel: CodeChannel) -> String {
        switch channel {
        case .whatsapp: return app.t("whatsappSub")
        case .telegram: return app.t("telegramSub")
        case .sms: return app.t("smsSub")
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

    var body: some View {
        let (symbol, color): (String, Color) = {
            switch channel {
            case .whatsapp: return ("message.fill", Color(hex: 0x25D366))
            case .telegram: return ("paperplane.fill", Color(hex: 0x229ED9))
            case .sms: return ("text.bubble.fill", Nexis.muted)
            }
        }()
        return Image(systemName: symbol)
            .font(.system(size: 17, weight: .semibold))
            .foregroundStyle(.white)
            .frame(width: 36, height: 36)
            .background(color, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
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
                ForEach(app.repository.codeChannels.filter { $0 != channel }, id: \.self) { other in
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
            Button(app.t("signupCreateProfile")) { path.append(.signup(phone: phone)) }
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
        if app.repository.codeComesFromChannelLink {
            return app.t("codeOpenChannel", ["channel": channel.displayName])
        }
        if channel == .sms { return app.t("codeSentBySms", ["phone": number]) }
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
                if try await app.repository.verifyCode(phone: phone, code: digits) {
                    app.signIn()
                } else if login {
                    noAccount = true
                } else {
                    path.append(.signup(phone: phone))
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

// MARK: - Inscription (A4)

struct SignupView: View {
    @Environment(AppModel.self) private var app
    let phone: String
    @State private var firstName = ""
    @State private var lastName = ""
    @State private var commune: String?
    @State private var accepted = false
    @State private var failed = false
    @State private var sending = false
    @State private var readingTerms = false

    private var complete: Bool {
        !firstName.trimmingCharacters(in: .whitespaces).isEmpty &&
        !lastName.trimmingCharacters(in: .whitespaces).isEmpty &&
        commune != nil && accepted
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                EntryHeading(title: app.t("signupTitle"))
                Label(app.t("numberVerified", ["phone": "+243 \(DrcPhone.parse(phone).formatted)"]),
                      systemImage: "checkmark.circle.fill")
                    .font(.body(13, .semibold, relativeTo: .footnote))
                    .foregroundStyle(Nexis.ok)
                    .padding(.horizontal, 11).padding(.vertical, 6)
                    .background(Color(light: 0xE6F4EC, dark: 0x12301F), in: Capsule())
                    .padding(.top, 12)
                EntryCard {
                    fieldRow(app.t("signupFirstName")) {
                        TextField(app.t("signupFirstName"), text: $firstName)
                            .textContentType(.givenName)
                            .textInputAutocapitalization(.words)
                    }
                    Divider().padding(.leading, 16)
                    fieldRow(app.t("signupLastName")) {
                        TextField(app.t("signupLastName"), text: $lastName)
                            .textContentType(.familyName)
                            .textInputAutocapitalization(.words)
                    }
                    Divider().padding(.leading, 16)
                    NavigationLink {
                        CommunePicker(selection: $commune)
                    } label: {
                        fieldRow(app.t("commune")) {
                            Text(commune ?? "—")
                                .foregroundStyle(commune == nil ? Nexis.muted : Nexis.ink)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            Image(systemName: "chevron.right")
                                .font(.system(size: 14, weight: .semibold))
                                .foregroundStyle(Nexis.muted)
                        }
                    }
                    .buttonStyle(.plain)
                }
                .padding(.top, 22)
                EntryCard {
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
                    Toggle(app.t("signupAcceptTerms"), isOn: $accepted)
                        .font(.body(15))
                        .tint(Nexis.brand)
                        .padding(.horizontal, 16)
                        .frame(minHeight: 54)
                }
                .padding(.top, 16)
                if failed {
                    Text(app.t("signupFailed")).font(.body(14)).foregroundStyle(Nexis.danger).padding(.top, 12)
                }
                Text(app.t("signupDemoNotice"))
                    .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                    .padding(.top, 16)
            }
            .padding(.horizontal, 20)
            .padding(.top, 8)
            .padding(.bottom, 24)
        }
        .scrollDismissesKeyboard(.interactively)
        .entryChrome(app.t("signupTitle"))
        .onChange(of: [firstName, lastName]) { failed = false }
        .safeAreaInset(edge: .bottom) {
            Button(action: submit) { BusyLabel(text: app.t("signupCreateProfile"), busy: sending) }
                .nxProminentButton()
                .disabled(!complete || sending)
                .padding(.horizontal, 20)
                .padding(.bottom, 8)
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

    /// Ligne « Prénom · Grâce » : le libellé à gauche, la valeur à côté.
    private func fieldRow(_ label: String, @ViewBuilder value: () -> some View) -> some View {
        HStack(spacing: 12) {
            Text(label)
                .font(.body(14)).foregroundStyle(Nexis.muted)
                .frame(width: 84, alignment: .leading)
                .accessibilityHidden(true)
            HStack { value() }
                .font(.body(16, .medium))
                .foregroundStyle(Nexis.ink)
        }
        .padding(.horizontal, 16)
        .frame(minHeight: 54)
        .contentShape(Rectangle())
    }

    private var termsDate: String {
        app.repository.signupTermsVersion.formatted(
            .dateTime.day().month(.twoDigits).year().locale(app.locale))
    }

    private func submit() {
        guard complete, let commune, !sending else { return }
        let repo = app.repository
        sending = true
        failed = false
        Task {
            do {
                try await repo.registerClient(
                    phone: phone, firstName: firstName, lastName: lastName, commune: commune,
                    acceptedTermsVersion: accepted ? repo.signupTermsVersion : nil)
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
