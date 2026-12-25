import SwiftUI

// MARK: - Liquid Glass

extension View {
    /// Matériau Liquid Glass d'iOS 26 et 27. Les réglages de l'utilisateur
    /// (curseur Liquid Glass d'iOS 27, Réduire la transparence, Augmenter
    /// le contraste) s'appliquent d'eux-mêmes. Avant iOS 26 : matériau
    /// translucide classique.
    @ViewBuilder
    func nxGlass(tint: Color? = nil, interactive: Bool = false,
                 in shape: some Shape = Capsule()) -> some View {
        if #available(iOS 26.0, *) {
            self.glassEffect(Glass.regular.tint(tint).interactive(interactive), in: shape)
        } else {
            self.background(.ultraThinMaterial, in: shape)
        }
    }

    /// Pastille posée sur le bleu Nexis (langue, argent bloqué, devise) : fond
    /// assombri et liseré clair. Le verre clair d'iOS 26 rendait le texte blanc
    /// pâle et peu lisible sur ce bleu vif.
    func nxOnBrandPill(in shape: some Shape = Capsule()) -> some View {
        self
            .background(shape.fill(Nexis.navy.opacity(0.24)))
            .overlay(shape.stroke(Color.white.opacity(0.28), lineWidth: 1))
    }

    /// Bouton principal de l'écran : bleu Nexis en relief (choix de Ben du
    /// 2026-12-23, maquette « Les pièces de l'app NexisHub »).
    func nxProminentButton() -> some View {
        self.buttonStyle(NexisButtonStyle(kind: .primary))
    }

    /// Bouton secondaire : blanc, bordé de marine, en relief.
    func nxSecondaryButton() -> some View {
        self.buttonStyle(NexisButtonStyle(kind: .secondary))
    }

    /// Carte de contenu : surface pleine, coins de 16, contour fin mais
    /// visible et rebord de 2 points dessous (maquette « Nouvel aspect
    /// NexisHub », choix de Ben du 2026-12-25).
    func nxCard(padding: CGFloat = 16) -> some View {
        let shape = RoundedRectangle(cornerRadius: 16, style: .continuous)
        return self.padding(padding)
            .background {
                ZStack {
                    shape.fill(Nexis.edgeRim).offset(y: 2)
                    shape.fill(Nexis.surface)
                }
            }
            .overlay(shape.strokeBorder(Nexis.edge, lineWidth: 1))
    }
}

// MARK: - Boutons Nexis

/// Bouton de Nexis, le même sur iPhone et Android : aux coins doux, avec un
/// rebord plus foncé dessous ; à l'appui, il descend sur son rebord (maquette
/// « Nouvel aspect NexisHub », choix de Ben du 2026-12-25).
struct NexisButtonStyle: ButtonStyle {
    enum Kind { case primary, secondary, danger }

    var kind: Kind = .primary

    func makeBody(configuration: Configuration) -> some View {
        NexisButtonBody(configuration: configuration, kind: kind)
    }
}

/// Le bouton qui devient barre (choix de Ben du 2026-12-24, maquette
/// « Transitions NexisHub ») : pendant l'attente (`BusyLabel` avec busy),
/// le bouton se resserre en une barre de progression, puis revient.
private struct NexisButtonBody: View {
    let configuration: ButtonStyleConfiguration
    let kind: NexisButtonStyle.Kind
    @Environment(\.isEnabled) private var isEnabled
    @Environment(\.nexisOrgSpace) private var org
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var busy = false

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 14, style: .continuous)
        let (fill, rim, text, border) = colors
        let down = configuration.isPressed && isEnabled && !busy
        return configuration.label
            .environment(\.nexisBarMorph, true)
            .font(.body(16, .bold, relativeTo: .headline))
            .foregroundStyle(text)
            .padding(.vertical, 13)
            .padding(.horizontal, 16)
            .frame(maxWidth: .infinity, minHeight: 50)
            .opacity(busy ? 0 : 1)
            .offset(y: down ? 3 : 0)
            .background {
                GeometryReader { geo in
                    let radius: CGFloat = busy ? 6 : 14
                    let face = RoundedRectangle(cornerRadius: radius, style: .continuous)
                    ZStack {
                        face.fill(busy ? barTint.opacity(0.22) : fill)
                        if busy { NexisBarSweep(tint: barTint) }
                    }
                    .overlay(face.strokeBorder(border, lineWidth: busy ? 0 : 1))
                    .clipShape(face)
                    .frame(height: busy ? 12 : geo.size.height)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .offset(y: down ? 3 : 0)
                    .background {
                        if !busy {
                            RoundedRectangle(cornerRadius: 14, style: .continuous).fill(rim).offset(y: 4)
                        }
                    }
                }
            }
            .padding(.bottom, 4)
            .animation(.easeOut(duration: 0.08), value: down)
            .contentShape(shape)
            .onPreferenceChange(NexisBusyKey.self) { value in
                withAnimation(reduceMotion ? nil : .spring(response: 0.4, dampingFraction: 0.8)) { busy = value }
            }
    }

    /// La couleur de la barre : celle du bouton, même s'il est grisé pendant l'attente.
    private var barTint: Color {
        switch kind {
        case .primary: return org ? Color(hex: 0x0E3A78) : Nexis.brand
        case .secondary: return Nexis.ink
        case .danger: return Color(hex: 0xE5484D)
        }
    }

    private var colors: (Color, Color, Color, Color) {
        guard isEnabled else {
            return (Color(light: 0xE6EBF2, dark: 0x1E2B42), Color(light: 0xCED6E1, dark: 0x16223A),
                    Color(light: 0x98A2B3, dark: 0x6B7A93), .clear)
        }
        switch kind {
        case .primary:
            // Dans l'espace entreprise : le marine du portefeuille.
            if org { return (Color(hex: 0x0E3A78), Color(hex: 0x021937), .white, .clear) }
            return (Nexis.brand, Color(hex: 0x0645B8), .white, .clear)
        case .secondary:
            // Bouton blanc : contour fin, comme les cartes.
            return (Nexis.surface, Nexis.edgeRim, Nexis.ink, Nexis.edge)
        case .danger:
            return (Color(hex: 0xE5484D), Color(hex: 0xB3262B), .white, .clear)
        }
    }
}

/// Le trait qui va et vient dans la barre tant que l'attente dure.
private struct NexisBarSweep: View {
    let tint: Color
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var away = false

    var body: some View {
        GeometryReader { geo in
            RoundedRectangle(cornerRadius: 6, style: .continuous)
                .fill(tint)
                .frame(width: geo.size.width * (reduceMotion ? 1 : 0.35))
                .offset(x: away ? geo.size.width * 0.65 : 0)
        }
        .onAppear {
            guard !reduceMotion else { return }
            withAnimation(.easeInOut(duration: 0.8).repeatForever(autoreverses: true)) { away = true }
        }
    }
}

/// `BusyLabel` dit au bouton qu'il attend.
struct NexisBusyKey: PreferenceKey {
    static let defaultValue = false
    static func reduce(value: inout Bool, nextValue: () -> Bool) { value = value || nextValue() }
}

private struct NexisBarMorphKey: EnvironmentKey {
    static let defaultValue = false
}

extension EnvironmentValues {
    /// Vrai dans un bouton Nexis : c'est le bouton qui montre l'attente, en barre.
    var nexisBarMorph: Bool {
        get { self[NexisBarMorphKey.self] }
        set { self[NexisBarMorphKey.self] = newValue }
    }
}

/// Libellé pleine largeur pour les boutons d'action.
struct WideLabel: View {
    let text: String
    var systemImage: String? = nil

    var body: some View {
        HStack(spacing: 8) {
            if let systemImage { Image(systemName: systemImage) }
            Text(text).font(.body(17, .semibold, relativeTo: .headline))
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 4)
    }
}

// MARK: - Services

/// Pastille ronde du service : le pictogramme bicolore, sans carré, dans un
/// rond (bleu doux par défaut, blanc sur les pastilles de l'accueil ; choix
/// de Ben du 2026-12-26). Un changement de `tour` déclenche le défilement
/// des pictogrammes du service et le retour à l'icône principale.
struct ServiceTile: View {
    /// Icône principale d'abord, puis les objets du tour.
    let icons: [String]
    var size: CGFloat = 46
    /// Change pour lancer un tour ; 0 = jamais.
    var tour: Int = 0
    /// Attente avant le premier changement (décalage d'un carré à l'autre).
    var delay: Double = 0
    /// Couleur du rond ; `nil` = bleu doux.
    var fill: Color? = nil

    /// Part du rond occupée par le pictogramme.
    static let pictoInRound: CGFloat = 0.62

    /// Rond des pictogrammes en mode sombre : le bleu clair de l'ancien carré,
    /// qui garde au pictogramme bleu tout son contraste.
    static let roundDark = Color(hex: 0xD9EAFE)

    /// Version sans carré d'un pictogramme du catalogue (rond_*, écrite par
    /// outils/pictogrammes_ronds.py).
    static func rond(_ nom: String) -> String {
        nom.hasPrefix("service_2d_") || nom.hasPrefix("specialite_2d_") ? "rond_" + nom : nom
    }

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    @State private var index = 0

    /// Durée d'affichage de chaque objet pendant le tour.
    static let step: Duration = .milliseconds(3500)

    private struct AnimationRequest: Equatable {
        let tour: Int
        let icons: [String]
        let reduceMotion: Bool
    }

    var body: some View {
        let currentIcon = !reduceMotion && icons.indices.contains(index)
            ? icons[index]
            : (icons.first ?? Pictogrammes.fallback[0])

        let tile = Image(Self.rond(currentIcon))
            .resizable()
            .renderingMode(.original)
            .scaledToFit()
            .frame(width: size * Self.pictoInRound, height: size * Self.pictoInRound)
            .id(currentIcon)

        ZStack {
            if reduceMotion {
                tile
            } else {
                tile.transition(.blurReplace)
            }
        }
        .animation(reduceMotion ? nil : .smooth(duration: 0.84), value: currentIcon)
        .frame(width: size, height: size)
        .background(fill ?? (scheme == .dark ? Self.roundDark : Nexis.brand.opacity(0.12)), in: Circle())
        .accessibilityHidden(true)
        .task(id: AnimationRequest(tour: tour, icons: icons, reduceMotion: reduceMotion)) {
            guard tour > 0, icons.count > 1, !reduceMotion else { return }
            do {
                try await Task.sleep(for: .seconds(delay))
                for next in icons.indices.dropFirst() {
                    index = next
                    try await Task.sleep(for: Self.step)
                }
            } catch {
                // Feuille fermée pendant le tour : on revient à l'icône principale.
            }
            index = 0
        }
    }
}

extension ServiceTile {
    init(_ item: CatalogService, size: CGFloat = 46, tour: Int = 0, delay: Double = 0, fill: Color? = nil) {
        self.init(icons: Pictogrammes.icons(forCatalogId: item.id, service: item.service),
                  size: size, tour: tour, delay: delay, fill: fill)
    }

    init(_ mission: Mission, size: CGFloat = 46) {
        if let item = mission.catalogService {
            self.init(item, size: size)
        } else {
            self.init(icons: Pictogrammes.icons(for: mission.service), size: size)
        }
    }

    init(_ service: Service, size: CGFloat = 46) {
        self.init(icons: Pictogrammes.icons(for: service), size: size)
    }
}

/// Attente Nexis : les pictogrammes des services se relaient au lieu d'un
/// rond qui tourne (choix de Ben du 2026-11-25). Avec « Réduire les
/// animations », la première icône reste fixe.
struct PictoLoader: View {
    var size: CGFloat = 24
    var color: Color = .white
    /// Ce que VoiceOver annonce pendant l'attente.
    let label: String

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var index = 0

    /// Les icônes principales des services, dans l'ordre du catalogue.
    static let icons = ["ph_wrench", "ph_lightning", "ph_snowflake", "ph_laptop", "ph_pen_nib",
                        "ph_scissors", "ph_broom", "ph_plant", "ph_paint_roller", "ph_truck"]
    static let step: Duration = .milliseconds(700)

    var body: some View {
        ZStack {
            Image(Self.icons[index])
                .resizable()
                .renderingMode(.template)
                .scaledToFit()
                .foregroundStyle(color)
                .id(index)
                .transition(.blurReplace)
        }
        .frame(width: size, height: size)
        .animation(.smooth(duration: 0.35), value: index)
        .accessibilityElement()
        .accessibilityLabel(label)
        .accessibilityAddTraits(.updatesFrequently)
        .task {
            guard !reduceMotion else { return }
            while !Task.isCancelled {
                try? await Task.sleep(for: Self.step)
                if Task.isCancelled { break }
                index = (index + 1) % Self.icons.count
            }
        }
    }
}

/// « Nouveau » : petite pastille rouge de la maquette.
/// Un service nouveau : un petit point rouge, sans le mot « Nouveau » (choix
/// de Ben du 2026-12-25). VoiceOver dit toujours « Nouveau ».
struct NewBadge: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Circle().fill(Nexis.danger)
            .frame(width: 12, height: 12)
            .overlay(Circle().stroke(Nexis.surface, lineWidth: 2))
            .accessibilityLabel(app.t("newBadge"))
    }
}

// MARK: - Missions

extension MissionStatus {
    var tint: Color {
        switch self {
        case .pending, .quoted: return Nexis.wait
        case .confirmed, .inProgress, .diagnosticBooked, .diagnosing: return Nexis.accent
        case .awaitingConfirmation: return Nexis.wait
        case .completed: return Nexis.ok
        case .cancelled: return Nexis.muted
        case .disputed: return Nexis.danger
        }
    }
}

extension AppModel {
    func statusLabel(_ mission: Mission) -> String {
        switch mission.status {
        case .pending:
            guard let offers = mission.diagnosticOffers else { return t("statusPending") }
            return offers == 0 ? t("diagOffersNone") : plural("diagOffersReady", count: offers)
        case .diagnosticBooked: return t("diagStatusBooked")
        case .diagnosing: return t("diagStatusOngoing")
        case .quoted: return t("statusQuoted", ["count": String(mission.quotesCount)])
        case .confirmed: return t("statusConfirmed")
        case .inProgress: return t("statusInProgress", ["name": mission.providerName ?? ""])
        case .awaitingConfirmation: return t("statusAwaiting")
        case .completed: return t("statusCompleted")
        case .cancelled: return t("statusCancelled")
        case .disputed: return t("statusDisputed")
        }
    }

    func paymentLabel(_ state: PaymentState) -> String? {
        switch state {
        case .none: return nil
        case .secured: return t("paySecured")
        case .released: return t("payReleased")
        case .refunded: return t("payRefunded")
        case .blocked: return t("payBlocked")
        case .available: return t("payAvailable")
        }
    }

    /// « Aujourd'hui », « Hier », sinon la date en chiffres (les noms de
    /// mois en lingala ne sont pas encore relus).
    func day(_ date: Date) -> String {
        let calendar = Calendar.current
        if calendar.isDateInToday(date) { return t("today") }
        if calendar.isDateInYesterday(date) { return t("yesterday") }
        return date.formatted(.dateTime.day(.twoDigits).month(.twoDigits).year().locale(locale))
    }
}

/// Une mission, façon Winix (choix de Ben du 2026-12-25, maquette « Nexis
/// sur Winix ») : le prix dans un bloc bleu plein à gauche, le service, puis
/// l'état en couleur et la commune. Une mission terminée prend le marine.
struct MissionRow: View {
    @Environment(AppModel.self) private var app
    @Environment(\.nexisOrgSpace) private var org
    let mission: Mission

    var body: some View {
        HStack(spacing: 10) {
            priceBlock
            ServiceTile(mission, size: 38)
            VStack(alignment: .leading, spacing: 1) {
                Text(mission.serviceName(app.language))
                    .font(.body(15, .bold, relativeTo: .headline))
                    .foregroundStyle(Nexis.ink)
                    .lineLimit(1)
                HStack(spacing: 5) {
                    Circle().fill(mission.status.tint).frame(width: 7, height: 7)
                    Text(app.statusLabel(mission))
                        .font(.body(13, .bold, relativeTo: .footnote))
                        .foregroundStyle(mission.status.tint)
                        .lineLimit(1)
                        .layoutPriority(1)
                    Text("· \(mission.commune)")
                        .font(.body(13, .medium, relativeTo: .footnote))
                        .foregroundStyle(Nexis.muted)
                        .lineLimit(1)
                }
            }
            Spacer(minLength: 0)
        }
        .accessibilityElement(children: .combine)
    }

    private var priceBlock: some View {
        let amount = mission.amount
        let fill: Color = {
            if amount == nil { return Nexis.grey }
            if mission.status == .completed || org { return Color(light: 0x021937, dark: 0x2A4F8F) }
            return Nexis.brand
        }()
        let label = amount.map { app.amountsHidden ? "•••" : app.money($0) } ?? "—"
        return Text(label)
            .font(.body(14, .heavy, relativeTo: .subheadline))
            .foregroundStyle(amount == nil ? Nexis.muted : Color.white)
            .monospacedDigit()
            .lineLimit(1)
            .minimumScaleFactor(0.8)
            .padding(.horizontal, 10)
            .frame(minWidth: 92, minHeight: 46)
            .background(fill, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}

/// Écran pas encore construit dans l'app native : on le dit, sans faire
/// semblant (« Bientôt dans l'app »).
struct ComingSoonView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let title: String

    var body: some View {
        VStack(spacing: 14) {
            Image(systemName: "hammer.fill")
                .font(.system(size: 28, weight: .semibold))
                .foregroundStyle(Nexis.ink)
                .frame(width: 64, height: 64)
                .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
            Text(title).font(.title(20)).foregroundStyle(Nexis.ink)
            Text(app.t("comingSoonText"))
                .font(.body(15)).foregroundStyle(Nexis.muted)
                .multilineTextAlignment(.center)
            Button { dismiss() } label: { WideLabel(text: app.t("ok")) }
                .nxProminentButton()
                .padding(.top, 8)
        }
        .padding(24)
        .presentationDetents([.medium])
        .nexisSheet()
    }
}

/// Avatar à initiales, ou la photo de la personne quand elle en a une.
struct InitialsAvatar: View {
    @Environment(AppModel.self) private var app
    let initials: String
    var size: CGFloat = 64
    /// « me » : la photo de profil de la personne.
    var photoKey: String? = nil

    var body: some View {
        if let image = app.photo(photoKey) {
            Image(uiImage: image)
                .resizable().scaledToFill()
                .frame(width: size, height: size)
                .clipShape(Circle())
                .accessibilityHidden(true)
        } else {
            Text(initials)
                .font(.title(size * 0.34, .semibold))
                .foregroundStyle(.white)
                .frame(width: size, height: size)
                .background(Nexis.brandGradient, in: Circle())
                .accessibilityHidden(true)
        }
    }
}

extension View {
    /// Fenêtre du bas Nexis (maquette « Les pièces de l'app NexisHub ») :
    /// grands coins arrondis et poignée, la même que sur Android.
    func nexisSheet() -> some View {
        presentationCornerRadius(28)
            .presentationDragIndicator(.visible)
    }
}

/// Titre d'une feuille ouverte par `.sheet(item:)`.
struct SheetTitle: Identifiable {
    let id: String
    init(_ id: String) { self.id = id }
}

/// Titre de section façon Winix : le titre à gauche, « Tout voir » en gris à droite.
struct NexisSectionHeader: View {
    @Environment(AppModel.self) private var app
    let title: String
    var onSeeAll: (() -> Void)? = nil

    var body: some View {
        HStack {
            Text(title)
                .font(.title(17, relativeTo: .title3))
                .foregroundStyle(Nexis.ink)
                .accessibilityAddTraits(.isHeader)
            Spacer()
            if let onSeeAll {
                Button(action: onSeeAll) {
                    HStack(spacing: 2) {
                        Text(app.t("seeAll")).font(.body(13, .medium))
                        Image(systemName: "chevron.right").font(.system(size: 12, weight: .semibold))
                    }
                    .foregroundStyle(Nexis.accent)
                    .padding(.vertical, 4)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
    }
}
