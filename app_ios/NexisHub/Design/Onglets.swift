import SwiftUI

/// Barre d'onglets de Nexis (choix de Ben du 2026-12-23, maquette
/// « Barre d'onglets NexisHub, version 2 ») : une barre blanche simple avec
/// les icônes de l'app d'avant (SF Symbols), pleines dans la teinte de
/// l'espace quand l'onglet est ouvert, au trait gris sinon. Une bulle de verre
/// glisse d'un onglet à l'autre en s'étirant, comme la barre Liquid Glass de
/// l'iPhone : le bord qui part devant arrive le premier, l'autre suit. Elle
/// remplace la barre du système. Avec « Réduire les animations », la bulle
/// saute directement sur l'onglet choisi. Même barre sur Android (ui/Onglets.kt).
enum Onglet {
    case accueil, missions, portefeuille, profil

    /// Le symbole de l'onglet fermé ; l'onglet ouvert prend sa version pleine.
    var symbole: String {
        switch self {
        case .accueil: return "house"
        case .missions: return "list.bullet.clipboard"
        case .portefeuille: return "wallet.bifold"
        case .profil: return "person.crop.circle"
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
        Image(systemName: on ? onglet.symbole + ".fill" : onglet.symbole)
            .font(.system(size: 21, weight: on ? .semibold : .regular))
            .foregroundStyle(on ? tint : Nexis.muted)
            .frame(width: 28, height: 26)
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
    @Environment(\.colorScheme) private var scheme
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
            .overlay(Capsule().strokeBorder(Color.white.opacity(scheme == .dark ? 0.14 : 0.9), lineWidth: 1))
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
                    .foregroundStyle(on ? tint : Nexis.muted)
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
