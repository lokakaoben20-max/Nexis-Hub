import SwiftUI

/// Barre d'onglets de Nexis (choix de Ben du 2026-12-26, maquette
/// « Onglets NexisHub animés ») : une barre plate tout en bas, la même que
/// sur Android, sans pastille. Un onglet fermé est un contour gris épais et
/// arrondi ; l'onglet ouvert prend la même forme, pleine, en marine (blanc
/// la nuit), avec un détail qui n'apparaît qu'à ce moment : l'ouverture
/// ronde de la maison, la coche sur les cartes de mission, le rabat plein du
/// portefeuille, la cravate du profil. L'icône fait un petit rebond quand on
/// l'ouvre ; avec « Réduire les animations », rien ne bouge. Même barre sur
/// Android (ui/Onglets.kt), mêmes tracés.
enum Onglet {
    case accueil, missions, portefeuille, profil

    /// Les calques de l'icône, dans l'ordre, sur la grille 24 × 24 : fermé
    /// (`ouvert` faux) ou ouvert. Tracés repris de la maquette validée.
    func couches(ouvert: Bool) -> [Couche] {
        switch (self, ouvert) {
        case (.accueil, false): return [
            Couche(.trait, 2.6, [0, 4.2, 11.6, 2, 4.2, 10.4, 4.7, 9.5, 5.6, 8.8, 1, 10.2, 5.2, 2, 11.3, 4.3, 12.7, 4.3, 13.8, 5.2, 1, 18.4, 8.8, 2, 19.3, 9.5, 19.8, 10.4, 19.8, 11.6, 1, 19.8, 16.6, 2, 19.8, 18.9, 18.6, 20.2, 16.4, 20.2, 1, 7.6, 20.2, 2, 5.4, 20.2, 4.2, 18.9, 4.2, 16.6, 3]),
        ]
        case (.accueil, true): return [
            Couche(.plein, 0, [0, 4.2, 11.6, 2, 4.2, 10.4, 4.7, 9.5, 5.6, 8.8, 1, 10.2, 5.2, 2, 11.3, 4.3, 12.7, 4.3, 13.8, 5.2, 1, 18.4, 8.8, 2, 19.3, 9.5, 19.8, 10.4, 19.8, 11.6, 1, 19.8, 16.6, 2, 19.8, 18.9, 18.6, 20.2, 16.4, 20.2, 1, 7.6, 20.2, 2, 5.4, 20.2, 4.2, 18.9, 4.2, 16.6, 3]),
            Couche(.creux, 0, [0, 9.7, 16.9, 1, 9.7, 15.2, 2, 9.7, 13.9, 10.7, 12.9, 12, 12.9, 2, 13.3, 12.9, 14.3, 13.9, 14.3, 15.2, 1, 14.3, 16.9, 2, 14.3, 17.4, 13.9, 17.8, 13.4, 17.8, 1, 10.6, 17.8, 2, 10.1, 17.8, 9.7, 17.4, 9.7, 16.9, 3]),
        ]
        case (.missions, false): return [
            Couche(.trait, 2.6, [0, 4.899, 5.827, 1, 8.797, 4.927, 2, 10.615, 4.507, 11.735, 5.206, 12.155, 7.025, 1, 13.999, 15.015, 2, 14.419, 16.834, 13.72, 17.953, 11.901, 18.373, 1, 8.003, 19.273, 2, 6.185, 19.693, 5.065, 18.994, 4.645, 17.175, 1, 2.801, 9.185, 2, 2.381, 7.366, 3.08, 6.247, 4.899, 5.827, 3]),
            Couche(.creux, 0, [0, 14.596, 4.115, 1, 18.688, 5.059, 2, 20.572, 5.494, 21.297, 6.654, 20.862, 8.538, 1, 18.882, 17.112, 2, 18.447, 18.996, 17.288, 19.72, 15.404, 19.285, 1, 11.312, 18.341, 2, 9.428, 17.906, 8.703, 16.746, 9.138, 14.862, 1, 11.118, 6.288, 2, 11.553, 4.404, 12.712, 3.68, 14.596, 4.115, 3]),
            Couche(.trait, 2.6, [0, 14.596, 4.115, 1, 18.688, 5.059, 2, 20.572, 5.494, 21.297, 6.654, 20.862, 8.538, 1, 18.882, 17.112, 2, 18.447, 18.996, 17.288, 19.72, 15.404, 19.285, 1, 11.312, 18.341, 2, 9.428, 17.906, 8.703, 16.746, 9.138, 14.862, 1, 11.118, 6.288, 2, 11.553, 4.404, 12.712, 3.68, 14.596, 4.115, 3]),
        ]
        case (.missions, true): return [
            Couche(.pale, 0, [0, 4.189, 5.209, 1, 8.476, 4.22, 2, 10.477, 3.758, 11.708, 4.527, 12.17, 6.528, 1, 14.199, 15.317, 2, 14.661, 17.317, 13.892, 18.549, 11.891, 19.011, 1, 7.604, 20, 2, 5.603, 20.462, 4.372, 19.693, 3.91, 17.692, 1, 1.881, 8.903, 2, 1.419, 6.903, 2.188, 5.671, 4.189, 5.209, 3]),
            Couche(.plein, 0, [0, 14.856, 3.326, 1, 19.357, 4.365, 2, 21.429, 4.844, 22.226, 6.119, 21.748, 8.191, 1, 19.57, 17.623, 2, 19.092, 19.695, 17.817, 20.492, 15.744, 20.014, 1, 11.243, 18.975, 2, 9.171, 18.496, 8.374, 17.221, 8.852, 15.149, 1, 11.03, 5.717, 2, 11.508, 3.645, 12.783, 2.848, 14.856, 3.326, 3]),
            Couche(.creuxTrait, 1.76, [0, 14.856, 3.326, 1, 19.357, 4.365, 2, 21.429, 4.844, 22.226, 6.119, 21.748, 8.191, 1, 19.57, 17.623, 2, 19.092, 19.695, 17.817, 20.492, 15.744, 20.014, 1, 11.243, 18.975, 2, 9.171, 18.496, 8.374, 17.221, 8.852, 15.149, 1, 11.03, 5.717, 2, 11.508, 3.645, 12.783, 2.848, 14.856, 3.326, 3]),
            Couche(.creuxTrait, 2.64, [0, 12.39, 11.563, 1, 14.038, 14.201, 1, 18.887, 10.805]),
        ]
        case (.portefeuille, false): return [
            Couche(.trait, 2.2, [0, 6.4, 7.6, 1, 6.4, 7.4, 2, 6.4, 5.667, 7.267, 4.8, 9, 4.8, 1, 18.6, 4.8, 2, 20.333, 4.8, 21.2, 5.667, 21.2, 7.4, 1, 21.2, 10.4]),
            Couche(.creuxTrait, 5, [0, 5.6, 8.4, 1, 14.8, 8.4, 2, 16.8, 8.4, 17.8, 9.4, 17.8, 11.4, 1, 17.8, 17.4, 2, 17.8, 19.4, 16.8, 20.4, 14.8, 20.4, 1, 5.6, 20.4, 2, 3.6, 20.4, 2.6, 19.4, 2.6, 17.4, 1, 2.6, 11.4, 2, 2.6, 9.4, 3.6, 8.4, 5.6, 8.4, 3]),
            Couche(.creux, 0, [0, 5.6, 8.4, 1, 14.8, 8.4, 2, 16.8, 8.4, 17.8, 9.4, 17.8, 11.4, 1, 17.8, 17.4, 2, 17.8, 19.4, 16.8, 20.4, 14.8, 20.4, 1, 5.6, 20.4, 2, 3.6, 20.4, 2.6, 19.4, 2.6, 17.4, 1, 2.6, 11.4, 2, 2.6, 9.4, 3.6, 8.4, 5.6, 8.4, 3]),
            Couche(.trait, 2.2, [0, 5.6, 8.4, 1, 14.8, 8.4, 2, 16.8, 8.4, 17.8, 9.4, 17.8, 11.4, 1, 17.8, 17.4, 2, 17.8, 19.4, 16.8, 20.4, 14.8, 20.4, 1, 5.6, 20.4, 2, 3.6, 20.4, 2.6, 19.4, 2.6, 17.4, 1, 2.6, 11.4, 2, 2.6, 9.4, 3.6, 8.4, 5.6, 8.4, 3]),
            Couche(.creuxTrait, 4.6, [0, 15.4, 11.4, 1, 19.6, 11.4, 2, 20.667, 11.4, 21.2, 11.933, 21.2, 13, 1, 21.2, 15, 2, 21.2, 16.067, 20.667, 16.6, 19.6, 16.6, 1, 15.4, 16.6, 2, 13.667, 16.6, 12.8, 15.733, 12.8, 14, 2, 12.8, 12.267, 13.667, 11.4, 15.4, 11.4, 3]),
            Couche(.creux, 0, [0, 15.4, 11.4, 1, 19.6, 11.4, 2, 20.667, 11.4, 21.2, 11.933, 21.2, 13, 1, 21.2, 15, 2, 21.2, 16.067, 20.667, 16.6, 19.6, 16.6, 1, 15.4, 16.6, 2, 13.667, 16.6, 12.8, 15.733, 12.8, 14, 2, 12.8, 12.267, 13.667, 11.4, 15.4, 11.4, 3]),
            Couche(.trait, 2.2, [0, 15.4, 11.4, 1, 19.6, 11.4, 2, 20.667, 11.4, 21.2, 11.933, 21.2, 13, 1, 21.2, 15, 2, 21.2, 16.067, 20.667, 16.6, 19.6, 16.6, 1, 15.4, 16.6, 2, 13.667, 16.6, 12.8, 15.733, 12.8, 14, 2, 12.8, 12.267, 13.667, 11.4, 15.4, 11.4, 3]),
            Couche(.plein, 0, [0, 15.6, 12.9, 2, 16.208, 12.9, 16.7, 13.392, 16.7, 14, 2, 16.7, 14.608, 16.208, 15.1, 15.6, 15.1, 2, 14.992, 15.1, 14.5, 14.608, 14.5, 14, 2, 14.5, 13.392, 14.992, 12.9, 15.6, 12.9, 3]),
        ]
        case (.portefeuille, true): return [
            Couche(.trait, 2.2, [0, 6.4, 7.6, 1, 6.4, 7.4, 2, 6.4, 5.667, 7.267, 4.8, 9, 4.8, 1, 18.6, 4.8, 2, 20.333, 4.8, 21.2, 5.667, 21.2, 7.4, 1, 21.2, 10.4]),
            Couche(.creuxTrait, 3, [0, 5.6, 8.4, 1, 14.8, 8.4, 2, 16.8, 8.4, 17.8, 9.4, 17.8, 11.4, 1, 17.8, 17.4, 2, 17.8, 19.4, 16.8, 20.4, 14.8, 20.4, 1, 5.6, 20.4, 2, 3.6, 20.4, 2.6, 19.4, 2.6, 17.4, 1, 2.6, 11.4, 2, 2.6, 9.4, 3.6, 8.4, 5.6, 8.4, 3]),
            Couche(.plein, 0, [0, 5.6, 8.4, 1, 14.8, 8.4, 2, 16.8, 8.4, 17.8, 9.4, 17.8, 11.4, 1, 17.8, 17.4, 2, 17.8, 19.4, 16.8, 20.4, 14.8, 20.4, 1, 5.6, 20.4, 2, 3.6, 20.4, 2.6, 19.4, 2.6, 17.4, 1, 2.6, 11.4, 2, 2.6, 9.4, 3.6, 8.4, 5.6, 8.4, 3]),
            Couche(.plein, 0, [0, 15.4, 11.4, 1, 19.6, 11.4, 2, 20.667, 11.4, 21.2, 11.933, 21.2, 13, 1, 21.2, 15, 2, 21.2, 16.067, 20.667, 16.6, 19.6, 16.6, 1, 15.4, 16.6, 2, 13.667, 16.6, 12.8, 15.733, 12.8, 14, 2, 12.8, 12.267, 13.667, 11.4, 15.4, 11.4, 3]),
            Couche(.creuxTrait, 1.6, [0, 15.4, 11.4, 1, 19.6, 11.4, 2, 20.667, 11.4, 21.2, 11.933, 21.2, 13, 1, 21.2, 15, 2, 21.2, 16.067, 20.667, 16.6, 19.6, 16.6, 1, 15.4, 16.6, 2, 13.667, 16.6, 12.8, 15.733, 12.8, 14, 2, 12.8, 12.267, 13.667, 11.4, 15.4, 11.4, 3]),
            Couche(.creux, 0, [0, 15.6, 12.9, 2, 16.208, 12.9, 16.7, 13.392, 16.7, 14, 2, 16.7, 14.608, 16.208, 15.1, 15.6, 15.1, 2, 14.992, 15.1, 14.5, 14.608, 14.5, 14, 2, 14.5, 13.392, 14.992, 12.9, 15.6, 12.9, 3]),
        ]
        case (.profil, false): return [
            Couche(.trait, 2.6, [0, 12, 3.3, 2, 14.154, 3.3, 15.9, 5.046, 15.9, 7.2, 2, 15.9, 9.354, 14.154, 11.1, 12, 11.1, 2, 9.846, 11.1, 8.1, 9.354, 8.1, 7.2, 2, 8.1, 5.046, 9.846, 3.3, 12, 3.3, 3]),
            Couche(.trait, 2.6, [0, 4, 19.4, 2, 4.133, 15.4, 5.933, 13.4, 9.4, 13.4, 1, 14.6, 13.4, 2, 18.067, 13.4, 19.867, 15.4, 20, 19.4, 2, 20, 19.933, 19.733, 20.2, 19.2, 20.2, 1, 4.8, 20.2, 2, 4.267, 20.2, 4, 19.933, 4, 19.4, 3]),
        ]
        case (.profil, true): return [
            Couche(.plein, 0, [0, 12, 2.6, 2, 14.43, 2.6, 16.4, 4.57, 16.4, 7, 2, 16.4, 9.43, 14.43, 11.4, 12, 11.4, 2, 9.57, 11.4, 7.6, 9.43, 7.6, 7, 2, 7.6, 4.57, 9.57, 2.6, 12, 2.6, 3]),
            Couche(.plein, 0, [0, 3.2, 19.4, 2, 3.333, 15.533, 5.2, 13.2, 8.8, 12.4, 1, 15.2, 12.4, 2, 18.8, 13.2, 20.667, 15.533, 20.8, 19.4, 2, 20.8, 20.333, 20.333, 20.8, 19.4, 20.8, 1, 4.6, 20.8, 2, 3.667, 20.8, 3.2, 20.333, 3.2, 19.4, 3]),
            Couche(.creux, 0, [0, 9, 12.4, 1, 12, 20.4, 1, 15, 12.4, 3]),
            Couche(.plein, 0, [0, 11, 12.9, 1, 13, 12.9, 1, 12.7, 14.3, 1, 11.3, 14.3, 3]),
            Couche(.plein, 0, [0, 11.3, 14.8, 1, 12.7, 14.8, 1, 13.2, 18.4, 1, 12, 19.8, 1, 10.8, 18.4, 3]),
        ]
        }
    }
}

/// Un calque d'icône d'onglet. Les tracés : 0 = départ, 1 = ligne,
/// 2 = courbe, 3 = fermeture.
struct Couche {
    enum Genre {
        /// Rempli de la couleur de l'onglet.
        case plein
        /// Rempli d'un ton clair de la couleur (la carte de derrière).
        case pale
        /// Un trait arrondi de la couleur.
        case trait
        /// Évidé : laisse voir la barre derrière.
        case creux
        /// Un trait évidé, qui sépare deux parties.
        case creuxTrait
    }

    let genre: Genre
    /// Épaisseur du trait, en unités de la grille.
    let largeur: Double
    let data: [Double]

    init(_ genre: Genre, _ largeur: Double, _ data: [Double]) {
        self.genre = genre
        self.largeur = largeur
        self.data = data
    }
}

struct NexisTabItem: Identifiable {
    let tab: AppTab
    let title: String
    let onglet: Onglet
    var id: AppTab { tab }
}

/// L'icône d'un onglet, fermée ou ouverte, avec un petit rebond à l'ouverture.
struct OngletIcone: View {
    let onglet: Onglet
    let on: Bool
    let couleur: Color
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let couches = onglet.couches(ouvert: on)
        Canvas { ctx, size in
            let rect = CGRect(origin: .zero, size: size)
            let k = size.width / 24
            for c in couches {
                let path = BulleForme(data: c.data).path(in: rect)
                let style = StrokeStyle(lineWidth: c.largeur * k, lineCap: .round, lineJoin: .round)
                switch c.genre {
                case .plein:
                    ctx.blendMode = .normal
                    ctx.fill(path, with: .color(couleur))
                case .pale:
                    ctx.blendMode = .normal
                    ctx.fill(path, with: .color(couleur.opacity(0.38)))
                case .trait:
                    ctx.blendMode = .normal
                    ctx.stroke(path, with: .color(couleur), style: style)
                case .creux:
                    ctx.blendMode = .destinationOut
                    ctx.fill(path, with: .color(.black))
                case .creuxTrait:
                    ctx.blendMode = .destinationOut
                    ctx.stroke(path, with: .color(.black), style: style)
                }
            }
        }
        .frame(width: 28, height: 28)
        .keyframeAnimator(initialValue: 1.0, trigger: on) { vue, echelle in
            vue.scaleEffect(echelle)
        } keyframes: { _ in
            if on && !reduceMotion {
                CubicKeyframe(0.78, duration: 0.01)
                SpringKeyframe(1.12, duration: 0.2, spring: .snappy)
                SpringKeyframe(1.0, duration: 0.22, spring: .smooth)
            } else {
                LinearKeyframe(1.0, duration: 0.01)
            }
        }
        .accessibilityHidden(true)
    }
}

struct NexisTabBar: View {
    @Binding var tab: AppTab
    let items: [NexisTabItem]
    /// Espace entreprise : la barre prend le marine de la barre du haut, les
    /// icônes en blanc et l'onglet ouvert en blanc avec un petit trait
    /// dessous (choix de Ben du 2026-12-24, maquette « Barre du bas marine NexisHub »).
    var navy = false
    /// Le trait fin en haut de la barre. Faux quand la barre est posée dans un
    /// bloc qui a déjà son trait (le bloc « Demander un service » et onglets).
    var topLine = true
    /// Deux touchers rapides sur un onglet (le Profil ouvre « Changer de profil »).
    var onDoubleTap: ((AppTab) -> Void)? = nil
    @State private var lastTap: (tab: AppTab, at: Date)? = nil

    var body: some View {
        HStack(spacing: 10) {
            ForEach(items) { item in
                button(item)
            }
        }
        .frame(height: 66)
        .padding(.horizontal, 16)
        .padding(.top, 6)
        .padding(.bottom, 2)
        .background {
            if navy {
                Nexis.orgGradient.ignoresSafeArea(edges: .bottom)
            } else {
                Nexis.surface.ignoresSafeArea(edges: .bottom)
            }
        }
        .overlay(alignment: .top) { Rectangle().fill(navy || !topLine ? Color.clear : Nexis.line).frame(height: 0.5) }
        // Un petit tic quand on change d'onglet (pas quand on retouche
        // l'onglet déjà ouvert).
        .sensoryFeedback(.selection, trigger: tab)
    }

    /// L'onglet ouvert en marine plein (blanc la nuit et sur la barre marine).
    private var onColor: Color { navy ? Color.white : Nexis.ink }
    /// Les onglets fermés en gris.
    private var offColor: Color { navy ? Color.white.opacity(0.62) : Nexis.muted }

    private func button(_ item: NexisTabItem) -> some View {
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
            VStack(spacing: 7) {
                OngletIcone(onglet: item.onglet, on: on, couleur: on ? onColor : offColor)
                Text(item.title)
                    .font(.body(11.5, on ? .semibold : .medium, relativeTo: .caption2))
                    .foregroundStyle(on ? onColor : offColor)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                if navy {
                    // Le petit trait blanc sous l'onglet ouvert.
                    Capsule().fill(Color.white).frame(width: 18, height: 3).opacity(on ? 1 : 0)
                }
            }
            .frame(maxWidth: .infinity, minHeight: 66)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        // Deux touchers sur le Profil : « Changer de profil » sort de l'onglet.
        .profileSwitchSource("tab-\(item.tab)")
        .accessibilityLabel(item.title)
        .accessibilityAddTraits(on ? [.isSelected, .isButton] : .isButton)
    }
}
