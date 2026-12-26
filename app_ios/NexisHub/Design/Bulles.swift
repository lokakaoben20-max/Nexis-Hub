import SwiftUI

/// Icônes « Bulle de verre » (choix de Ben du 2026-12-23, maquette
/// « Icônes animées NexisHub ») : les formes de toujours (cloche, plus,
/// services, retrait, historique, plus d'actions), pleines, en dégradé bleu
/// Nexis. Au toucher, la bulle qui les porte rebondit comme de la gelée, un
/// reflet la traverse et l'icône fait son propre geste. La cloche sonne
/// seule tant qu'une notification n'est pas lue. Avec « Réduire les
/// animations », rien ne bouge. Les onglets restent ceux du système (barre
/// Liquid Glass). Mêmes tracés et mêmes gestes que
/// app_android/.../ui/Bulles.kt (grille 24 × 24, tracés absolus :
/// 0 = départ, 1 = ligne, 2 = courbe, 3 = fermeture).
enum Bulle: CaseIterable {
    case cloche, plus, services, retrait, historique, plusActions

    /// La bulle qui remplace un symbole système, s'il y en a une.
    init?(symbol: String) {
        switch symbol {
        case "bell", "bell.fill": self = .cloche
        case "plus": self = .plus
        case "square.grid.2x2", "square.grid.2x2.fill": self = .services
        case "arrow.up.to.line": self = .retrait
        case "clock.arrow.circlepath": self = .historique
        case "ellipsis": self = .plusActions
        default: return nil
        }
    }

    /// (plein, trait)
    var traces: ([Double], [Double]) {
        switch self {
        case .cloche: return ([0, 12, 2.5, 2, 10.329, 2.5, 8.727, 3.164, 7.545, 4.345, 2, 6.364, 5.527, 5.7, 7.129, 5.7, 8.8, 1, 5.7, 12.4, 1, 4.1, 15.3, 2, 3.7, 16, 4.2, 16.8, 5, 16.8, 1, 19, 16.8, 2, 19.8, 16.8, 20.3, 16, 19.9, 15.3, 1, 18.3, 12.4, 1, 18.3, 8.8, 2, 18.3, 5.321, 15.479, 2.5, 12, 2.5, 3, 0, 9.2, 18.3, 2, 9.541, 19.566, 10.689, 20.445, 12, 20.445, 2, 13.311, 20.445, 14.459, 19.566, 14.8, 18.3, 3],
                            [])
        case .plus: return ([],
                            [0, 12, 4.5, 1, 12, 19.5, 0, 4.5, 12, 1, 19.5, 12])
        case .services: return ([0, 4, 5.5, 2, 4, 4.672, 4.672, 4, 5.5, 4, 1, 8.5, 4, 2, 9.328, 4, 10, 4.672, 10, 5.5, 1, 10, 8.5, 2, 10, 9.328, 9.328, 10, 8.5, 10, 1, 5.5, 10, 2, 4.672, 10, 4, 9.328, 4, 8.5, 3, 0, 14, 5.5, 2, 14, 4.672, 14.672, 4, 15.5, 4, 1, 18.5, 4, 2, 19.328, 4, 20, 4.672, 20, 5.5, 1, 20, 8.5, 2, 20, 9.328, 19.328, 10, 18.5, 10, 1, 15.5, 10, 2, 14.672, 10, 14, 9.328, 14, 8.5, 3, 0, 4, 15.5, 2, 4, 14.672, 4.672, 14, 5.5, 14, 1, 8.5, 14, 2, 9.328, 14, 10, 14.672, 10, 15.5, 1, 10, 18.5, 2, 10, 19.328, 9.328, 20, 8.5, 20, 1, 5.5, 20, 2, 4.672, 20, 4, 19.328, 4, 18.5, 3, 0, 14, 15.5, 2, 14, 14.672, 14.672, 14, 15.5, 14, 1, 18.5, 14, 2, 19.328, 14, 20, 14.672, 20, 15.5, 1, 20, 18.5, 2, 20, 19.328, 19.328, 20, 18.5, 20, 1, 15.5, 20, 2, 14.672, 20, 14, 19.328, 14, 18.5, 3],
                            [])
        case .retrait: return ([],
                            [0, 5, 4.5, 1, 19, 4.5, 0, 12, 20, 1, 12, 9.5, 0, 7, 14, 1, 12, 9, 1, 17, 14])
        case .historique: return ([0, 12, 2.5, 2, 6.753, 2.5, 2.5, 6.753, 2.5, 12, 2, 2.5, 17.247, 6.753, 21.5, 12, 21.5, 2, 17.247, 21.5, 21.5, 17.247, 21.5, 12, 2, 21.5, 6.753, 17.247, 2.5, 12, 2.5, 3, 0, 11, 6.5, 1, 13, 6.5, 1, 13, 11.6, 1, 16.3, 13.6, 1, 15.3, 15.3, 1, 11, 12.7, 3],
                            [])
        case .plusActions: return ([0, 3, 12, 2, 3, 13.215, 3.985, 14.2, 5.2, 14.2, 2, 6.415, 14.2, 7.4, 13.215, 7.4, 12, 2, 7.4, 10.785, 6.415, 9.8, 5.2, 9.8, 2, 3.985, 9.8, 3, 10.785, 3, 12, 3, 0, 9.8, 12, 2, 9.8, 13.215, 10.785, 14.2, 12, 14.2, 2, 13.215, 14.2, 14.2, 13.215, 14.2, 12, 2, 14.2, 10.785, 13.215, 9.8, 12, 9.8, 2, 10.785, 9.8, 9.8, 10.785, 9.8, 12, 3, 0, 16.6, 12, 2, 16.6, 12.786, 17.019, 13.512, 17.7, 13.905, 2, 18.381, 14.298, 19.219, 14.298, 19.9, 13.905, 2, 20.581, 13.512, 21, 12.786, 21, 12, 2, 21, 11.214, 20.581, 10.488, 19.9, 10.095, 2, 19.219, 9.702, 18.381, 9.702, 17.7, 10.095, 2, 17.019, 10.488, 16.6, 11.214, 16.6, 12, 3],
                            [])
        }
    }

    /// Le geste de l'icône à l'instant t (0 → 1, repos aux deux bouts).
    func geste(_ t: Double) -> BulleGeste {
        switch self {
        case .cloche:
            return BulleGeste(rotation: kf(t, [0, 0, 0.18, 20, 0.36, -15, 0.54, 9, 0.72, -4, 0.9, 0]), pivotY: 3)
        case .plus:
            return BulleGeste(rotation: kf(t, [0, 0, 0.8, 180, 1, 180]))
        case .services:
            let s = kf(t, [0, 1, 0.4, 0.8, 0.8, 1.06, 1, 1])
            return BulleGeste(rotation: kf(t, [0, 0, 0.4, 45, 0.8, 90, 1, 90]), scaleX: s, scaleY: s)
        case .retrait:
            return BulleGeste(dy: kf(t, [0, 0, 0.3, -5, 0.55, 1.5, 0.75, 0, 1, 0]))
        case .historique:
            return BulleGeste(rotation: kf(t, [0, 0, 0.85, -360, 1, -360]))
        case .plusActions:
            return BulleGeste(scaleX: kf(t, [0, 1, 0.25, 1.25, 0.5, 0.9, 0.75, 1, 1, 1]),
                              scaleY: kf(t, [0, 1, 0.25, 0.8, 0.5, 1.12, 0.75, 1, 1, 1]))
        }
    }

    /// Durée d'un geste, et pause entre deux sonneries de la cloche.
    static let duree = 1.1
    static let pauseSonnerie = 2.3
}

struct BulleGeste {
    var rotation: Double = 0
    var scaleX: Double = 1
    var scaleY: Double = 1
    var dy: Double = 0
    var pivotX: Double = 12
    var pivotY: Double = 12
}

/// Images clés : t0, v0, t1, v1… avec un adoucissement entre deux.
func kf(_ t: Double, _ points: [Double]) -> Double {
    if t <= points[0] { return points[1] }
    var i = 0
    while i + 3 < points.count {
        let t0 = points[i], v0 = points[i + 1], t1 = points[i + 2], v1 = points[i + 3]
        if t <= t1 {
            let u = min(max((t - t0) / (t1 - t0), 0), 1)
            let s = u * u * (3 - 2 * u)
            return v0 + (v1 - v0) * s
        }
        i += 2
    }
    return points[points.count - 1]
}

/// Un tracé de la grille 24 × 24, mis à la taille du cadre.
struct BulleForme: Shape {
    let data: [Double]

    func path(in rect: CGRect) -> Path {
        let k = rect.width / 24
        func pt(_ x: Double, _ y: Double) -> CGPoint { CGPoint(x: rect.minX + x * k, y: rect.minY + y * k) }
        var path = Path()
        var i = 0
        while i < data.count {
            switch Int(data[i]) {
            case 0:
                path.move(to: pt(data[i + 1], data[i + 2])); i += 3
            case 1:
                path.addLine(to: pt(data[i + 1], data[i + 2])); i += 3
            case 2:
                path.addCurve(to: pt(data[i + 5], data[i + 6]),
                              control1: pt(data[i + 1], data[i + 2]),
                              control2: pt(data[i + 3], data[i + 4]))
                i += 7
            default:
                path.closeSubpath(); i += 1
            }
        }
        return path
    }
}

extension Nexis {
    /// Le dégradé des icônes : bleu clair vers bleu Nexis (plus clair la nuit).
    static let bulleDegrade = LinearGradient(
        colors: [Color(light: 0x3B9BFF, dark: 0xB4CDFF), Color(light: 0x0350E6, dark: 0x6E9BFF)],
        startPoint: .topLeading, endPoint: .bottomTrailing)
}

/// L'icône seule, dessinée à l'instant [t] de son geste.
struct BulleIcone<S: ShapeStyle>: View {
    let bulle: Bulle
    var t: Double = 0
    var size: CGFloat = 22
    let style: S

    var body: some View {
        let g = bulle.geste(t)
        let (plein, trait) = bulle.traces
        let anchor = UnitPoint(x: g.pivotX / 24, y: g.pivotY / 24)
        ZStack {
            if !plein.isEmpty {
                BulleForme(data: plein).fill(style, style: FillStyle(eoFill: true))
            }
            if !trait.isEmpty {
                BulleForme(data: trait)
                    .stroke(style, style: StrokeStyle(lineWidth: 2.7 * size / 24, lineCap: .round, lineJoin: .round))
            }
        }
        .frame(width: size, height: size)
        .scaleEffect(x: g.scaleX, y: g.scaleY, anchor: anchor)
        .rotationEffect(.degrees(g.rotation), anchor: anchor)
        .offset(y: g.dy * size / 24)
        .accessibilityHidden(true)
    }
}

extension BulleIcone where S == LinearGradient {
    init(bulle: Bulle, t: Double = 0, size: CGFloat = 22) {
        self.init(bulle: bulle, t: t, size: size, style: Nexis.bulleDegrade)
    }
}

/// Rebond de gelée de la bulle qui porte l'icône.
struct BulleGelee: ViewModifier {
    let t: Double

    func body(content: Content) -> some View {
        content.scaleEffect(x: kf(t, [0, 1, 0.2, 1.16, 0.4, 0.9, 0.6, 1.05, 0.8, 1, 1, 1]),
                            y: kf(t, [0, 1, 0.2, 0.86, 0.4, 1.1, 0.6, 0.96, 0.8, 1, 1, 1]))
    }
}

/// Le reflet de lumière qui traverse la bulle.
struct BulleReflet<S: Shape>: ViewModifier {
    let t: Double
    let shape: S

    func body(content: Content) -> some View {
        content.overlay {
            if t > 0 && t < 1 {
                GeometryReader { geo in
                    let w = geo.size.width
                    LinearGradient(colors: [.white.opacity(0), .white.opacity(0.8), .white.opacity(0)],
                                   startPoint: .leading, endPoint: .trailing)
                        .frame(width: w * 0.34, height: geo.size.height * 1.4)
                        .rotationEffect(.degrees(20))
                        .offset(x: -0.6 * w + 2.2 * w * min(t / 0.9, 1), y: -geo.size.height * 0.2)
                }
                .clipShape(shape)
                .allowsHitTesting(false)
            }
        }
    }
}

/// Fait avancer un geste : rejoué à chaque changement de [joue] ; avec
/// [sonne], la cloche recommence seule après une courte pause.
struct BulleAnimee<Content: View>: View {
    var joue: Int
    var sonne: Bool = false
    @ViewBuilder let content: (Double) -> Content
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        geste
            // Un choc doux à chaque toucher de la bulle, même avec la
            // réduction des animations (la vibration n'est pas un mouvement).
            .sensoryFeedback(.impact(flexibility: .soft), trigger: joue)
    }

    @ViewBuilder private var geste: some View {
        if reduceMotion {
            content(0)
        } else if sonne {
            KeyframeAnimator(initialValue: 0.0, repeating: true) { t in
                content(t)
            } keyframes: { _ in
                KeyframeTrack(\Double.self) {
                    LinearKeyframe(0.0, duration: Bulle.pauseSonnerie)
                    LinearKeyframe(1.0, duration: Bulle.duree)
                }
            }
        } else {
            KeyframeAnimator(initialValue: 0.0, trigger: joue) { t in
                content(t)
            } keyframes: { _ in
                KeyframeTrack(\Double.self) {
                    LinearKeyframe(1.0, duration: Bulle.duree)
                }
            }
        }
    }
}
