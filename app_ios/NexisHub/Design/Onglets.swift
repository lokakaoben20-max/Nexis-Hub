import SwiftUI

/// Barre d'onglets de Nexis (choix de Ben du 2026-12-23, maquette
/// « Icônes animées NexisHub ») : une barre blanche simple, des icônes
/// épaisses et arrondies, pleines dans la teinte de l'espace quand
/// l'onglet est ouvert, au trait gris sinon. Une bulle de verre glisse d'un
/// onglet à l'autre en s'étirant, comme la barre Liquid Glass de l'iPhone :
/// le bord qui part devant arrive le premier, l'autre suit. Elle remplace la
/// barre du système. Avec « Réduire les animations », la bulle saute
/// directement sur l'onglet choisi. Même barre sur Android (ui/Onglets.kt).
enum Onglet {
    case accueil, missions, portefeuille, profil

    /// Tracé de la grille 24 × 24 (0 = départ, 1 = ligne, 2 = courbe, 3 = fermeture).
    var trace: [Double] {
        switch self {
        case .accueil: return [0, 12.7, 2.9, 2, 12.294, 2.565, 11.706, 2.565, 11.3, 2.9, 1, 3.4, 9.4, 2, 3.1, 9.6, 3, 10, 3, 10.3, 1, 3, 19, 2, 3, 20.105, 3.895, 21, 5, 21, 1, 9, 21, 1, 9, 15.5, 2, 9, 14.948, 9.448, 14.5, 10, 14.5, 1, 14, 14.5, 2, 14.552, 14.5, 15, 14.948, 15, 15.5, 1, 15, 21, 1, 19, 21, 2, 20.105, 21, 21, 20.105, 21, 19, 1, 21, 10.3, 2, 21, 10, 20.9, 9.6, 20.6, 9.4, 3]
        case .missions: return [0, 9, 2.5, 1, 15, 2.5, 2, 15.552, 2.5, 16, 2.948, 16, 3.5, 1, 16, 5, 1, 17.5, 5, 2, 18.881, 5, 20, 6.119, 20, 7.5, 1, 20, 18.5, 2, 20, 19.881, 18.881, 21, 17.5, 21, 1, 6.5, 21, 2, 5.119, 21, 4, 19.881, 4, 18.5, 1, 4, 7.5, 2, 4, 6.119, 5.119, 5, 6.5, 5, 1, 8, 5, 1, 8, 3.5, 2, 8, 2.948, 8.448, 2.5, 9, 2.5, 3, 0, 8, 10.2, 1, 16, 10.2, 1, 16, 12, 1, 8, 12, 3, 0, 8, 14.2, 1, 13.5, 14.2, 1, 13.5, 16, 1, 8, 16, 3]
        case .portefeuille: return [0, 5.5, 4, 1, 16, 4, 2, 16.552, 4, 17, 4.448, 17, 5, 1, 17, 7, 1, 18.5, 7, 2, 19.881, 7, 21, 8.119, 21, 9.5, 1, 21, 18.5, 2, 21, 19.881, 19.881, 21, 18.5, 21, 1, 5.5, 21, 2, 4.119, 21, 3, 19.881, 3, 18.5, 1, 3, 6.5, 2, 3, 5.119, 4.119, 4, 5.5, 4, 3, 0, 14.5, 14, 2, 14.5, 14.607, 14.824, 15.169, 15.35, 15.472, 2, 15.876, 15.776, 16.524, 15.776, 17.05, 15.472, 2, 17.576, 15.169, 17.9, 14.607, 17.9, 14, 2, 17.9, 13.061, 17.139, 12.3, 16.2, 12.3, 2, 15.261, 12.3, 14.5, 13.061, 14.5, 14, 3]
        case .profil: return [0, 12, 2.8, 2, 9.57, 2.8, 7.6, 4.77, 7.6, 7.2, 2, 7.6, 9.63, 9.57, 11.6, 12, 11.6, 2, 14.43, 11.6, 16.4, 9.63, 16.4, 7.2, 2, 16.4, 4.77, 14.43, 2.8, 12, 2.8, 3, 0, 3.6, 19.6, 2, 3.6, 15.7, 7.3, 13.2, 12, 13.2, 2, 16.7, 13.2, 20.4, 15.7, 20.4, 19.6, 2, 20.4, 20.5, 19.7, 21.2, 18.8, 21.2, 1, 5.2, 21.2, 2, 4.3, 21.2, 3.6, 20.5, 3.6, 19.6, 3]
        }
    }
}

struct NexisTabItem: Identifiable {
    let tab: AppTab
    let title: String
    let onglet: Onglet
    var id: AppTab { tab }
}

/// L'icône d'un onglet : pleine quand il est ouvert, au trait sinon, avec un
/// petit rebond quand on l'ouvre.
struct OngletIcone: View {
    let onglet: Onglet
    let on: Bool
    let tint: Color
    @State private var pops = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let forme = BulleForme(data: onglet.trace)
        ZStack {
            if on {
                forme.fill(tint, style: FillStyle(eoFill: true))
            } else {
                forme.stroke(Nexis.muted, style: StrokeStyle(lineWidth: 2, lineCap: .round, lineJoin: .round))
            }
        }
        .frame(width: 26, height: 26)
        .keyframeAnimator(initialValue: 1.0, trigger: pops) { content, scale in
            content.scaleEffect(scale)
        } keyframes: { _ in
            KeyframeTrack(\Double.self) {
                CubicKeyframe(0.75, duration: 0.08)
                SpringKeyframe(1.18, duration: 0.18)
                SpringKeyframe(1.0, duration: 0.22)
            }
        }
        .onChange(of: on) { _, now in
            if now && !reduceMotion { pops += 1 }
        }
        .accessibilityHidden(true)
    }
}

struct NexisTabBar: View {
    @Binding var tab: AppTab
    let items: [NexisTabItem]
    let tint: Color
    /// Bords gauche et droit de la bulle de verre.
    @State private var left: CGFloat = 0
    @State private var right: CGFloat = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        GeometryReader { geo in
            let width = geo.size.width / CGFloat(max(items.count, 1))
            ZStack(alignment: .topLeading) {
                lens
                    .frame(width: max(right - left, 0), height: 58)
                    .offset(x: left, y: 4)
                HStack(spacing: 0) {
                    ForEach(items) { item in
                        button(item, width: width)
                    }
                }
            }
            .onAppear { snap(width) }
            .onChange(of: geo.size.width) { snap(width) }
            .onChange(of: items.map(\.tab)) { snap(width) }
            .onChange(of: tab) { old, new in move(from: old, to: new, width: width) }
        }
        .frame(height: 66)
        .padding(.horizontal, 8)
        .padding(.top, 6)
        .padding(.bottom, 2)
        .background(Nexis.surface.ignoresSafeArea(edges: .bottom))
        .overlay(alignment: .top) { Rectangle().fill(Nexis.line).frame(height: 0.5) }
    }

    private var lens: some View {
        Capsule()
            .fill(tint.opacity(0.10))
            .nxGlass(tint: tint.opacity(0.08), in: Capsule())
            .overlay(Capsule().strokeBorder(Color.white.opacity(0.9), lineWidth: 1))
            .shadow(color: tint.opacity(0.18), radius: 8, y: 4)
            .allowsHitTesting(false)
    }

    private func button(_ item: NexisTabItem, width: CGFloat) -> some View {
        let on = item.tab == tab
        return Button {
            tab = item.tab
        } label: {
            VStack(spacing: 4) {
                OngletIcone(onglet: item.onglet, on: on, tint: tint)
                Text(item.title)
                    .font(.body(12, on ? .bold : .medium, relativeTo: .caption2))
                    .foregroundStyle(on ? Nexis.ink : Nexis.muted)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
            }
            .frame(width: width, height: 66)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(item.title)
        .accessibilityAddTraits(on ? [.isSelected, .isButton] : .isButton)
    }

    private func edges(_ index: Int, _ width: CGFloat) -> (CGFloat, CGFloat) {
        (CGFloat(index) * width + 4, CGFloat(index + 1) * width - 4)
    }

    private func snap(_ width: CGFloat) {
        guard let i = items.firstIndex(where: { $0.tab == tab }) else { left = 0; right = 0; return }
        (left, right) = edges(i, width)
    }

    private func move(from old: AppTab, to new: AppTab, width: CGFloat) {
        guard let to = items.firstIndex(where: { $0.tab == new }) else { snap(width); return }
        let (l, r) = edges(to, width)
        let from = items.firstIndex(where: { $0.tab == old }) ?? to
        if reduceMotion || from == to {
            left = l
            right = r
            return
        }
        // Le bord qui part devant arrive le premier : la bulle s'étire puis se resserre.
        let fast = Animation.spring(response: 0.26, dampingFraction: 0.72)
        let slow = Animation.spring(response: 0.46, dampingFraction: 0.62)
        if to > from {
            withAnimation(fast) { right = r }
            withAnimation(slow) { left = l }
        } else {
            withAnimation(fast) { left = l }
            withAnimation(slow) { right = r }
        }
    }
}
