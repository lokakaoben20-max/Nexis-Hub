import SwiftUI

/// Barre d'onglets de Nexis (choix de Ben du 2026-12-23, maquette
/// « Barre plate NexisHub ») : une barre plate tout en bas, la même que sur
/// Android, avec des icônes pleines dessinées pour Nexis (la maison avec sa
/// porte, la mallette, le portefeuille, la personne). Marine au repos, dans
/// la teinte de l'espace quand l'onglet est ouvert, sur une pastille claire
/// qui glisse et gonfle un instant comme du verre quand on touche. Elle
/// remplace la barre du système. Avec « Réduire les animations », rien ne
/// bouge. Même barre sur Android (ui/Onglets.kt).
enum Onglet {
    case accueil, missions, portefeuille, profil

    /// Tracés de la grille 24 × 24 (0 = départ, 1 = ligne, 2 = courbe,
    /// 3 = fermeture) : la forme pleine, les parties évidées (porte de la
    /// mallette, fermoir, tête…), puis les petits points remis par-dessus.
    var calques: (plein: [Double], creux: [Double], points: [Double]) {
        switch self {
        case .accueil: return ([0, 12, 3.4, 2, 12.5, 3.4, 13, 3.6, 13.4, 3.9, 1, 19.5, 8.9, 2, 20.1, 9.4, 20.5, 10.2, 20.5, 11, 1, 20.5, 19, 2, 20.5, 20.325, 19.425, 21.4, 18.1, 21.4, 1, 14.5, 21.4, 1, 14.5, 16.3, 2, 14.5, 14.919, 13.381, 13.8, 12, 13.8, 2, 10.619, 13.8, 9.5, 14.919, 9.5, 16.3, 1, 9.5, 21.4, 1, 5.9, 21.4, 2, 4.575, 21.4, 3.5, 20.325, 3.5, 19, 1, 3.5, 11, 2, 3.5, 10.2, 3.9, 9.4, 4.5, 8.9, 1, 10.6, 3.9, 2, 11, 3.6, 11.5, 3.4, 12, 3.4, 3],
                           [],
                           [])
        case .missions: return ([0, 10.1, 2.6, 1, 13.9, 2.6, 2, 14.404, 2.6, 14.887, 2.8, 15.244, 3.156, 2, 15.6, 3.513, 15.8, 3.996, 15.8, 4.5, 1, 15.8, 5.9, 2, 15.8, 6.404, 15.6, 6.887, 15.244, 7.244, 2, 14.887, 7.6, 14.404, 7.8, 13.9, 7.8, 1, 10.1, 7.8, 2, 9.596, 7.8, 9.113, 7.6, 8.756, 7.244, 2, 8.4, 6.887, 8.2, 6.404, 8.2, 5.9, 1, 8.2, 4.5, 2, 8.2, 3.996, 8.4, 3.513, 8.756, 3.156, 2, 9.113, 2.8, 9.596, 2.6, 10.1, 2.6, 3, 0, 5.6, 6.6, 1, 18.4, 6.6, 2, 19.946, 6.6, 21.2, 7.854, 21.2, 9.4, 1, 21.2, 17.8, 2, 21.2, 18.543, 20.905, 19.255, 20.38, 19.78, 2, 19.855, 20.305, 19.143, 20.6, 18.4, 20.6, 1, 5.6, 20.6, 2, 4.857, 20.6, 4.145, 20.305, 3.62, 19.78, 2, 3.095, 19.255, 2.8, 18.543, 2.8, 17.8, 1, 2.8, 9.4, 2, 2.8, 7.854, 4.054, 6.6, 5.6, 6.6, 3],
                           [0, 10.8, 4.4, 1, 13.2, 4.4, 2, 13.412, 4.4, 13.616, 4.484, 13.766, 4.634, 2, 13.916, 4.784, 14, 4.988, 14, 5.2, 1, 14, 5.8, 2, 14, 6.012, 13.916, 6.216, 13.766, 6.366, 2, 13.616, 6.516, 13.412, 6.6, 13.2, 6.6, 1, 10.8, 6.6, 2, 10.588, 6.6, 10.384, 6.516, 10.234, 6.366, 2, 10.084, 6.216, 10, 6.012, 10, 5.8, 1, 10, 5.2, 2, 10, 4.988, 10.084, 4.784, 10.234, 4.634, 2, 10.384, 4.484, 10.588, 4.4, 10.8, 4.4, 3, 0, 2.8, 11.9, 1, 10, 11.9, 1, 10, 13.3, 1, 2.8, 13.3, 3, 0, 14, 11.9, 1, 21.2, 11.9, 1, 21.2, 13.3, 1, 14, 13.3, 3, 0, 11, 11, 1, 13, 11, 2, 13.552, 11, 14, 11.448, 14, 12, 1, 14, 13.2, 2, 14, 13.752, 13.552, 14.2, 13, 14.2, 1, 11, 14.2, 2, 10.448, 14.2, 10, 13.752, 10, 13.2, 1, 10, 12, 2, 10, 11.448, 10.448, 11, 11, 11, 3],
                           [0, 11.2, 11.7, 1, 12.8, 11.7, 2, 13.076, 11.7, 13.3, 11.924, 13.3, 12.2, 1, 13.3, 13, 2, 13.3, 13.276, 13.076, 13.5, 12.8, 13.5, 1, 11.2, 13.5, 2, 10.924, 13.5, 10.7, 13.276, 10.7, 13, 1, 10.7, 12.2, 2, 10.7, 11.924, 10.924, 11.7, 11.2, 11.7, 3])
        case .portefeuille: return ([0, 5, 6.9, 1, 15.3, 3.8, 2, 15.778, 3.647, 16.297, 3.701, 16.734, 3.947, 2, 17.171, 4.194, 17.485, 4.612, 17.6, 5.1, 1, 18.1, 6.9, 3, 0, 5.8, 6.8, 1, 18.2, 6.8, 2, 18.996, 6.8, 19.759, 7.116, 20.321, 7.679, 2, 20.884, 8.241, 21.2, 9.004, 21.2, 9.8, 1, 21.2, 18, 2, 21.2, 19.657, 19.857, 21, 18.2, 21, 1, 5.8, 21, 2, 4.143, 21, 2.8, 19.657, 2.8, 18, 1, 2.8, 9.8, 2, 2.8, 9.004, 3.116, 8.241, 3.679, 7.679, 2, 4.241, 7.116, 5.004, 6.8, 5.8, 6.8, 3],
                           [0, 16.7, 11.4, 1, 19.3, 11.4, 2, 20.681, 11.4, 21.8, 12.519, 21.8, 13.9, 1, 21.8, 13.9, 2, 21.8, 15.281, 20.681, 16.4, 19.3, 16.4, 1, 16.7, 16.4, 2, 15.319, 16.4, 14.2, 15.281, 14.2, 13.9, 1, 14.2, 13.9, 2, 14.2, 12.519, 15.319, 11.4, 16.7, 11.4, 3],
                           [0, 16.7, 12.8, 2, 16.992, 12.8, 17.272, 12.916, 17.478, 13.122, 2, 17.684, 13.328, 17.8, 13.608, 17.8, 13.9, 2, 17.8, 14.192, 17.684, 14.472, 17.478, 14.678, 2, 17.272, 14.884, 16.992, 15, 16.7, 15, 2, 16.092, 15, 15.6, 14.508, 15.6, 13.9, 2, 15.6, 13.292, 16.092, 12.8, 16.7, 12.8, 3])
        case .profil: return ([0, 12, 2.6, 2, 17.191, 2.6, 21.4, 6.809, 21.4, 12, 2, 21.4, 17.191, 17.191, 21.4, 12, 21.4, 2, 6.809, 21.4, 2.6, 17.191, 2.6, 12, 2, 2.6, 6.809, 6.809, 2.6, 12, 2.6, 3],
                           [0, 12, 6.3, 2, 13.712, 6.3, 15.1, 7.688, 15.1, 9.4, 2, 15.1, 11.112, 13.712, 12.5, 12, 12.5, 2, 10.288, 12.5, 8.9, 11.112, 8.9, 9.4, 2, 8.9, 7.688, 10.288, 6.3, 12, 6.3, 3, 0, 6.6, 17.9, 2, 7.7, 15.7, 9.6, 14.5, 12, 14.5, 2, 14.4, 14.5, 16.3, 15.7, 17.4, 17.9, 2, 14.362, 20.745, 9.638, 20.745, 6.6, 17.9, 3],
                           [])
        }
    }
}

struct NexisTabItem: Identifiable {
    let tab: AppTab
    let title: String
    let onglet: Onglet
    var id: AppTab { tab }
}

/// Le geste de chaque icône quand on ouvre son onglet (choix de Ben du
/// 2026-12-23, maquette « Changements NexisHub ») : la porte de la maison
/// s'ouvre, la poignée de la mallette se lève, un billet sort du
/// portefeuille, la tête fait oui. Les parties qui bougent sont des
/// sous-tracés des calques, repérés par leur rang.
struct GesteOnglet {
    var pleinMobile: Set<Int> = []
    var creuxMobile: Set<Int> = []
    /// Montée de la partie mobile, en unités de la grille 24 × 24.
    var montee: Double = 0
    /// Rotation de la partie mobile, en degrés, autour de `pivot`.
    var angle: Double = 0
    var pivot = UnitPoint.center
    /// La maison : une porte qui apparaît puis s'ouvre.
    var porte = false
}

extension Onglet {
    var geste: GesteOnglet {
        switch self {
        case .accueil: return GesteOnglet(porte: true)
        case .missions: return GesteOnglet(pleinMobile: [0], creuxMobile: [0], montee: 2.2)
        case .portefeuille: return GesteOnglet(pleinMobile: [0], montee: 3, angle: -8, pivot: UnitPoint(x: 5 / 24, y: 6.9 / 24))
        case .profil: return GesteOnglet(creuxMobile: [0], montee: 1.7)
        }
    }

    /// La porte de la maison, dans l'ouverture du calque.
    static let porte: [Double] = [0, 9.5, 21.4, 1, 9.5, 16.3, 2, 9.5, 14.919, 10.619, 13.8, 12, 13.8,
                                  2, 13.381, 13.8, 14.5, 14.919, 14.5, 16.3, 1, 14.5, 21.4, 3]
}

/// Découpe un tracé en sous-tracés (chacun finit par une fermeture).
func sousTraces(_ data: [Double]) -> [[Double]] {
    var parts: [[Double]] = []
    var current: [Double] = []
    var i = 0
    while i < data.count {
        let op = Int(data[i])
        let n = op == 2 ? 7 : op == 3 ? 1 : 3
        current.append(contentsOf: data[i ..< min(i + n, data.count)])
        i += n
        if op == 3 { parts.append(current); current = [] }
    }
    if !current.isEmpty { parts.append(current) }
    return parts
}

/// Les sous-tracés d'un calque gardés (`mobile` vrai) ou laissés (faux).
private func choisir(_ data: [Double], _ rangs: Set<Int>, mobile: Bool) -> [Double] {
    sousTraces(data).enumerated().filter { rangs.contains($0.offset) == mobile }.flatMap(\.element)
}

/// Les valeurs du geste : le rebond de l'icône et l'avancée du geste.
private struct ValeursGeste {
    var scale = 1.0
    var phase = 1.0
}

/// L'icône d'un onglet : un petit rebond et son geste quand on l'ouvre. Les
/// parties évidées laissent voir la pastille derrière.
struct OngletIcone: View {
    let onglet: Onglet
    let on: Bool
    let tint: Color
    /// La couleur des onglets fermés (blanc sur la barre marine).
    var off: Color = Nexis.ink
    @State private var gestes = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let couleur = on ? tint : off
        KeyframeAnimator(initialValue: ValeursGeste(), trigger: gestes) { v in
            dessin(couleur, phase: v.phase)
                .scaleEffect(v.scale)
        } keyframes: { _ in
            KeyframeTrack(\.scale) {
                CubicKeyframe(0.85, duration: 0.08)
                SpringKeyframe(1.12, duration: 0.18)
                SpringKeyframe(1.0, duration: 0.22)
            }
            KeyframeTrack(\.phase) {
                LinearKeyframe(0, duration: 0.01)
                CubicKeyframe(1, duration: 0.8)
            }
        }
        .frame(width: 27, height: 27)
        .onChange(of: on) { _, now in
            if now && !reduceMotion { gestes += 1 }
        }
        .accessibilityHidden(true)
    }

    private func dessin(_ couleur: Color, phase: Double) -> some View {
        let c = onglet.calques
        let g = onglet.geste
        let k = 27.0 / 24
        let lift = sin(.pi * phase)
        // La porte apparaît, pivote sur son bord gauche, puis s'efface.
        let porteVue = phase < 0.25 ? phase / 0.25 : phase > 0.85 ? max(0, (1 - phase) / 0.15) : 1
        let porteLargeur = phase < 0.25 ? 1 : max(0.1, 1 - (phase - 0.25) / 0.55 * 0.9)
        return ZStack {
            BulleForme(data: choisir(c.plein, g.pleinMobile, mobile: false)).fill(couleur)
            BulleForme(data: choisir(c.plein, g.pleinMobile, mobile: true)).fill(couleur)
                .rotationEffect(.degrees(g.angle * lift), anchor: g.pivot)
                .offset(y: -g.montee * lift * k)
            BulleForme(data: choisir(c.creux, g.creuxMobile, mobile: false)).fill(Color.black).blendMode(.destinationOut)
            BulleForme(data: choisir(c.creux, g.creuxMobile, mobile: true)).fill(Color.black).blendMode(.destinationOut)
                .offset(y: -g.montee * lift * k)
            BulleForme(data: c.points).fill(couleur)
            if g.porte {
                BulleForme(data: Onglet.porte).fill(couleur)
                    .opacity(porteVue)
                    .scaleEffect(x: porteLargeur, y: 1, anchor: UnitPoint(x: 9.5 / 24, y: 0.5))
            }
        }
        .compositingGroup()
    }
}

struct NexisTabBar: View {
    @Environment(\.colorScheme) private var scheme
    @Binding var tab: AppTab
    let items: [NexisTabItem]
    let tint: Color
    /// Espace entreprise : la barre prend le marine de la barre du haut, les
    /// icônes en blanc et l'onglet ouvert en blanc léger avec un petit trait
    /// dessous (choix de Ben du 2026-12-24, maquette « Barre du bas marine NexisHub »).
    var navy = false
    /// Deux touchers rapides sur un onglet (le Profil ouvre « Changer de profil »).
    var onDoubleTap: ((AppTab) -> Void)? = nil
    @State private var lastTap: (tab: AppTab, at: Date)? = nil
    /// Bords gauche et droit de la bulle de verre.
    @State private var left: CGFloat = 0
    @State private var right: CGFloat = 0
    /// Vrai pendant le petit gonflement de la pastille.
    @State private var pressed = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        GeometryReader { geo in
            let width = geo.size.width / CGFloat(max(items.count, 1))
            ZStack(alignment: .topLeading) {
                lens
                    .frame(width: max(right - left, 0), height: 60)
                    .offset(x: left, y: 3)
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
        .background {
            if navy {
                Nexis.orgGradient.ignoresSafeArea(edges: .bottom)
            } else {
                Nexis.surface.ignoresSafeArea(edges: .bottom)
            }
        }
        .overlay(alignment: .top) { Rectangle().fill(navy ? Color.clear : Nexis.line).frame(height: 0.5) }
    }

    /// Sur la barre marine, l'onglet ouvert est blanc, les autres blanc passé.
    private var onColor: Color { navy ? Color.white : tint }
    private var offColor: Color { navy ? Color.white.opacity(0.62) : Nexis.ink }

    /// La pastille de l'onglet ouvert : bleu clair, elle gonfle un instant
    /// comme du verre quand on touche un onglet, puis se pose.
    private var lens: some View {
        let shape = RoundedRectangle(cornerRadius: 24, style: .continuous)
        return shape
            .fill(navy ? Color.white.opacity(pressed ? 0.2 : 0.14) : tint.opacity(pressed ? 0.16 : (scheme == .dark ? 0.18 : 0.10)))
            .overlay(shape.strokeBorder(Color.white.opacity(pressed && scheme != .dark ? 0.9 : 0), lineWidth: 1))
            .shadow(color: tint.opacity(pressed ? 0.22 : 0), radius: 10, y: 6)
            .scaleEffect(x: pressed ? 1.12 : 1, y: pressed ? 1.2 : 1)
            .allowsHitTesting(false)
    }

    private func button(_ item: NexisTabItem, width: CGFloat) -> some View {
        let on = item.tab == tab
        return Button {
            let now = Date.now
            if let last = lastTap, last.tab == item.tab, now.timeIntervalSince(last.at) < 0.4 {
                lastTap = nil
                onDoubleTap?(item.tab)
            } else {
                lastTap = (item.tab, now)
            }
            tab = item.tab
        } label: {
            VStack(spacing: 4) {
                OngletIcone(onglet: item.onglet, on: on, tint: onColor, off: offColor)
                Text(item.title)
                    .font(.body(12, .semibold, relativeTo: .caption2))
                    .foregroundStyle(on ? onColor : offColor)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                if navy {
                    // Le petit trait blanc sous l'onglet ouvert.
                    Capsule().fill(Color.white).frame(width: 18, height: 3).opacity(on ? 1 : 0)
                }
            }
            .frame(width: width, height: 66)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        // Deux touchers sur le Profil : « Changer de profil » sort de l'onglet.
        .profileSwitchSource("tab-\(item.tab)")
        .accessibilityLabel(item.title)
        .accessibilityAddTraits(on ? [.isSelected, .isButton] : .isButton)
    }

    private func edges(_ index: Int, _ width: CGFloat) -> (CGFloat, CGFloat) {
        (CGFloat(index) * width + 6, CGFloat(index + 1) * width - 6)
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
        // L'onglet glissant (choix de Ben du 2026-12-24) : le bord arrière part
        // un instant après l'avant, puis le rattrape.
        let slow = Animation.spring(response: 0.46, dampingFraction: 0.62).delay(0.07)
        if to > from {
            withAnimation(fast) { right = r }
            withAnimation(slow) { left = l }
        } else {
            withAnimation(fast) { left = l }
            withAnimation(slow) { right = r }
        }
        // La pastille gonfle un instant comme du verre, puis se pose.
        withAnimation(.spring(response: 0.18, dampingFraction: 0.6)) { pressed = true }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) {
            withAnimation(.spring(response: 0.36, dampingFraction: 0.55)) { pressed = false }
        }
    }
}
