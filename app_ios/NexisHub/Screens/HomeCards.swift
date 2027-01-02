import SwiftUI

// Les cartes qui défilent sous le solde (maquette « Associer WhatsApp ou
// Telegram », choix de Ben du 2026-12-30). Elles passent au doigt, jamais
// toutes seules. Sans annonce à montrer, la place disparaît. Pour l'instant,
// seulement les annonces de NexisHub : la carte « associer » et les annonces
// des partenaires attendent le serveur.

enum HomeCard: String, CaseIterable, Identifiable {
    /// Comment l'argent est gardé jusqu'à la fin du travail.
    case safePayment
    /// Proposer son métier, pour qui n'est pas encore prestataire.
    case trade

    var id: String { rawValue }

    var titleKey: String { self == .safePayment ? "cardPayTitle" : "cardTradeTitle" }
    var textKey: String { self == .safePayment ? "cardPayText" : "cardTradeText" }
    var actionKey: String { self == .safePayment ? "cardPayAction" : "becomeProvider" }
    var image: String { self == .safePayment ? "CarteCadenas" : "CarteOutils" }
    var ground: Color {
        self == .safePayment ? Color(light: 0xFFCB52, dark: 0xE3B045) : Color(light: 0xA8E6C4, dark: 0x82CBA4)
    }
    /// Le texte s'arrête avant l'image.
    var textWidth: CGFloat { self == .safePayment ? 142 : 160 }
    /// La boîte à outils laisse la place à « Devenir prestataire ».
    var imageSize: CGFloat { self == .safePayment ? 140 : 120 }

    /// Une annonce ne promet que ce qui marche déjà dans cette app.
    static func visible(features: Set<AppFeature>, canBecomeProvider: Bool) -> [HomeCard] {
        allCases.filter { card in
            switch card {
            case .safePayment: features.contains(.money)
            case .trade: features.contains(.provider) && canBecomeProvider
            }
        }
    }
}

struct HomeCards: View {
    @Environment(AppModel.self) private var app
    let cards: [HomeCard]

    /// L'identifiant de la carte au bord gauche, celui que suit `ForEach`.
    @State private var current: HomeCard.ID?
    @State private var atEnd = false
    @State private var explaining = false

    var body: some View {
        Group {
            if cards.count == 1, let card = cards.first {
                HomeCardView(card: card) { open(card) }
            } else {
                VStack(spacing: 10) {
                    // La rangée va jusqu'aux bords de l'écran, comme les pastilles de services.
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 10) {
                            ForEach(cards) { card in
                                HomeCardView(card: card) { open(card) }.frame(width: 284)
                            }
                        }
                        .scrollTargetLayout()
                    }
                    .contentMargins(.horizontal, 18, for: .scrollContent)
                    .scrollTargetBehavior(.viewAligned)
                    .scrollPosition(id: $current, anchor: .leading)
                    // Au bout de la rangée, la dernière carte ne peut pas revenir au
                    // bord gauche : elle compte quand même comme la carte ouverte.
                    .onScrollGeometryChange(for: Bool.self) { geometry in
                        geometry.contentOffset.x + geometry.containerSize.width
                            >= geometry.contentSize.width + geometry.contentInsets.trailing - 4
                    } action: { _, end in atEnd = end }
                    .padding(.horizontal, -18)
                    .accessibilityElement(children: .contain)
                    .accessibilityLabel(app.t("homeCards"))
                    // Repère pour l'œil seulement : VoiceOver lit les cartes une à une.
                    HStack(spacing: 6) {
                        ForEach(cards) { card in
                            Capsule().fill(card == shown ? Nexis.accent : Nexis.line)
                                .frame(width: card == shown ? 26 : 7, height: 7)
                        }
                    }
                    .accessibilityHidden(true)
                }
                .task {
                    guard app.capture == "home-cards" else { return }
                    try? await Task.sleep(for: .seconds(1))
                    withAnimation { current = cards.last?.id }
                }
            }
        }
        .sheet(isPresented: $explaining) {
            VStack(alignment: .leading, spacing: 12) {
                Label(app.t("cardPayTitle"), systemImage: "lock.shield.fill")
                    .font(.title(18)).foregroundStyle(Nexis.ink)
                Text(app.t("cardPayDetail")).font(.body(16)).foregroundStyle(Nexis.ink)
                Text(app.t("cardPayProblem")).font(.body(14)).foregroundStyle(Nexis.muted)
                Spacer()
                Button { explaining = false } label: { WideLabel(text: app.t("ok")) }
                    .nxProminentButton()
            }
            .padding(24)
            .presentationDetents([.medium])
            .nexisSheet()
        }
    }

    private var shown: HomeCard? { atEnd ? cards.last : cards.first { $0.id == current } ?? cards.first }

    private func open(_ card: HomeCard) {
        switch card {
        case .safePayment: explaining = true
        case .trade: app.providerCreateRequested = true
        }
    }
}

/// Une carte : toute sa surface s'ouvre, le bouton dit ce qui va se passer.
private struct HomeCardView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var typeSize
    @ScaledMetric(relativeTo: .body) private var height: CGFloat = 166
    let card: HomeCard
    let onOpen: () -> Void

    var body: some View {
        // Textes agrandis par la personne : la carte grandit, et l'image laisse
        // la place aux mots.
        let large = typeSize >= .accessibility1
        let shape = RoundedRectangle(cornerRadius: 20, style: .continuous)
        Button(action: onOpen) {
            VStack(alignment: .leading, spacing: 3) {
                Text(verbatim: "NexisHub")
                    .font(.body(12, .semibold, relativeTo: .caption1))
                    .foregroundStyle(Nexis.navy.opacity(0.78))
                Text(app.t(card.titleKey))
                    .font(.title(17))
                    .frame(maxWidth: large ? .infinity : 172, alignment: .leading)
                    // Deux lignes plutôt qu'un titre coupé.
                    .fixedSize(horizontal: false, vertical: true)
                Text(app.t(card.textKey))
                    .font(.body(13, .medium, relativeTo: .subheadline))
                    .frame(maxWidth: large ? .infinity : card.textWidth, alignment: .leading)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 0)
                Text(app.t(card.actionKey))
                    .font(.body(14, .bold, relativeTo: .subheadline))
                    .foregroundStyle(.white)
                    .lineLimit(1)
                    .padding(.horizontal, 15)
                    .frame(minHeight: 36)
                    .background(Nexis.navy, in: Capsule())
            }
            .foregroundStyle(Nexis.navy)
            .multilineTextAlignment(.leading)
            .padding(.horizontal, 15).padding(.top, 13).padding(.bottom, 15)
            .frame(maxWidth: .infinity, alignment: .leading)
            .frame(height: max(height, 166))
            .background(alignment: .bottomTrailing) {
                if !large {
                    Image(card.image).resizable().scaledToFit()
                        .frame(width: card.imageSize, height: card.imageSize)
                        .padding(.bottom, 4)
                        .offset(x: 4)
                        .accessibilityHidden(true)
                }
            }
            .background(card.ground.shadow(.inner(color: Nexis.navy.opacity(0.17), radius: 0, y: -4)), in: shape)
            .clipShape(shape)
            .contentShape(shape)
        }
        .buttonStyle(.plain)
    }
}
