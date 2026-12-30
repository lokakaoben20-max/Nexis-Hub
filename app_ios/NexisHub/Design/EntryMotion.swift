import SwiftUI

// Mouvement du parcours d'entrée (maquette « NexisHub, parcours d'entrée »,
// choix de Ben du 2026-12-29) :
// - les pages glissent de côté : la suivante entre par la droite et passe
//   par-dessus, l'ancienne recule un peu et s'efface, comme sur l'iPhone ;
//   « Retour » (ou le glissement depuis le bord gauche) fait l'inverse ;
// - le grand N est posé derrière toutes les pages, comme une seule grande
//   image qui glisse exactement avec la page qui arrive : la partie coupée à
//   droite de la bienvenue arrive collée à la page suivante ;
// - un courant continu coule dans ses lignes : une seule lumière avec sa
//   traîne, lente à l'écran, rapide hors de l'écran, qui suit le N.
// Avec « Réduire les animations », les pages changent par un fondu et le
// courant ne coule pas ; en mode économie d'énergie, il s'arrête aussi.

enum EntryMotion {
    /// Courbe et durée du glissement des pages (celles de l'iPhone).
    static let duration: Double = 0.4
    static let curve = (0.32, 0.72, 0.0, 1.0)
    static var page: Animation { .timingCurve(curve.0, curve.1, curve.2, curve.3, duration: duration) }
    static let fade = Animation.easeInOut(duration: 0.16)

    /// Valeur de la courbe de Bézier (0,0) (x1,y1) (x2,y2) (1,1) au temps `t`.
    static func eased(_ t: Double) -> Double {
        let (x1, y1, x2, y2) = curve
        let t = min(1, max(0, t))
        func bez(_ u: Double, _ a: Double, _ b: Double) -> Double {
            let v = 1 - u
            return 3 * v * v * u * a + 3 * v * u * u * b + u * u * u
        }
        var lo = 0.0, hi = 1.0, u = t
        for _ in 0..<30 {
            u = (lo + hi) / 2
            if bez(u, x1, x2) < t { lo = u } else { hi = u }
        }
        return bez(u, y1, y2)
    }
}

// MARK: - Glissement des pages

/// La page qui recule (ou qui revient) : 30 % de la largeur vers la gauche, effacée.
private struct Recede: ViewModifier {
    var amount: CGFloat
    func body(content: Content) -> some View {
        content
            .visualEffect { view, proxy in
                view.offset(x: -0.3 * amount * proxy.size.width)
            }
            .opacity(1 - Double(amount))
    }
}

extension AnyTransition {
    /// En avant : la nouvelle page entre par la droite, l'ancienne recule.
    static var entryForward: AnyTransition {
        .asymmetric(insertion: .move(edge: .trailing), removal: .modifier(active: Recede(amount: 1), identity: Recede(amount: 0)))
    }

    /// En arrière : la page du dessous revient, celle du dessus repart à droite.
    static var entryBack: AnyTransition {
        .asymmetric(insertion: .modifier(active: Recede(amount: 1), identity: Recede(amount: 0)), removal: .move(edge: .trailing))
    }
}

/// Le retour du parcours, donné par le cadre aux pages (barre du haut).
private struct EntryBackKey: EnvironmentKey {
    static let defaultValue: (() -> Void)? = nil
}

extension EnvironmentValues {
    var entryBack: (() -> Void)? {
        get { self[EntryBackKey.self] }
        set { self[EntryBackKey.self] = newValue }
    }
}

/// Barre des écrans d'entrée : retour à gauche (chevron et « Retour », comme
/// l'iPhone), langue à droite. Pas de fond : le grand N passe derrière.
struct EntryTopBar: View {
    @Environment(AppModel.self) private var app
    @Environment(\.entryBack) private var back

    var body: some View {
        HStack {
            if let back {
                Button(action: back) {
                    HStack(spacing: 4) {
                        Image(systemName: "chevron.left").font(.system(size: 17, weight: .semibold))
                        Text(app.t("back")).font(.body(17))
                    }
                    .foregroundStyle(Nexis.accent)
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(app.t("back"))
            }
            Spacer()
            // La même pastille en verre que sur la bienvenue.
            LanguageMenu(glass: true)
        }
        .padding(.leading, 12)
        .padding(.trailing, 20)
        .frame(height: 44)
    }
}

// MARK: - Le grand N et son courant

/// Le décor de tout le parcours : le fond, le grand N en filigrane et son
/// courant. `depth` est le nombre de pages au-dessus de la bienvenue.
struct EntryBackdrop: View {
    var depth: Int
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    @State private var clock = BackdropClock()

    /// Place du grand N : 720 de haut, 110 sous le haut, qui dépasse de 210 à droite sur la bienvenue.
    static let height: CGFloat = 720
    static let top: CGFloat = 110
    static let overflow: CGFloat = 210
    /// Le N ne glisse plus après deux pages : il est sorti de l'écran.
    static let maxDepth = 2

    var body: some View {
        let flowing = !reduceMotion && !ProcessInfo.processInfo.isLowPowerModeEnabled
        TimelineView(.animation(paused: reduceMotion)) { timeline in
            Canvas { context, size in
                let now = timeline.date
                let shift = clock.shift(at: now)
                let s = Self.height / LogoN.height
                let x0 = size.width + Self.overflow - LogoN.width * s - shift * size.width
                var ctx = context
                ctx.translateBy(x: x0, y: Self.top)
                ctx.scaleBy(x: s, y: s)
                let thin = StrokeStyle(lineWidth: 1.4 / s, lineJoin: .round)
                ctx.stroke(LogoN.stem, with: .color(Nexis.tileLine), style: thin)
                ctx.stroke(LogoN.check, with: .color(Nexis.tileLine), style: thin)
                guard flowing else { return }
                let comet = clock.advance(to: now) { outline, fraction in
                    let p = outline.point(fraction)
                    let x = x0 + p.x * s, y = Self.top + p.y * s
                    return x > -4 && x < size.width + 4 && y > -4 && y < size.height + 4
                } scale: { s }
                let light = scheme == .dark ? Color(hex: 0x5B8CFF) : Nexis.brand
                let round = { (w: CGFloat) in StrokeStyle(lineWidth: w / s, lineCap: .round, lineJoin: .round) }
                let unit = comet.outline.length * s
                ctx.stroke(comet.outline.piece(ending: comet.at, part: 64 / unit), with: .color(Nexis.halo.opacity(0.3)), style: round(7))
                for (length, alpha) in [(140.0, 0.16), (64.0, 0.45), (22.0, 1.0)] {
                    ctx.stroke(comet.outline.piece(ending: comet.at, part: length / unit), with: .color(light.opacity(alpha)), style: round(2.2))
                }
            }
        }
        .ignoresSafeArea()
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .onAppear { clock.set(depth: min(depth, Self.maxDepth), animated: false) }
        .onChange(of: depth) { _, new in
            clock.set(depth: min(new, Self.maxDepth), animated: !reduceMotion)
        }
    }
}

/// Un contour du N mesuré : sa longueur, ses points et ses bouts.
final class NOutline {
    let path: Path
    let length: CGFloat
    private let points: [CGPoint]

    init(_ path: Path) {
        self.path = path
        var pts: [CGPoint] = []
        for i in 0...600 {
            pts.append(path.trimmedPath(from: 0, to: CGFloat(i) / 600).currentPoint ?? .zero)
        }
        points = pts
        var l: CGFloat = 0
        for i in 1..<pts.count { l += hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y) }
        length = l
    }

    private static func wrap(_ f: CGFloat) -> CGFloat { (f.truncatingRemainder(dividingBy: 1) + 1).truncatingRemainder(dividingBy: 1) }

    func point(_ fraction: CGFloat) -> CGPoint {
        let u = Self.wrap(fraction) * 600, i = min(599, Int(u)), r = u - CGFloat(i)
        let a = points[i], b = points[i + 1]
        return CGPoint(x: a.x + (b.x - a.x) * r, y: a.y + (b.y - a.y) * r)
    }

    /// Le bout de contour qui finit à `ending` et fait `part` du contour.
    func piece(ending: CGFloat, part: CGFloat) -> Path {
        let end = Self.wrap(ending), start = end - part
        if start >= 0 { return path.trimmedPath(from: start, to: end) }
        var p = path.trimmedPath(from: 1 + start, to: 1)
        p.addPath(path.trimmedPath(from: 0, to: end))
        return p
    }
}

/// L'horloge du décor : le glissement du N (même courbe que les pages) et la
/// course de la lumière.
final class BackdropClock {
    private var from: CGFloat = 0
    private var to: CGFloat = 0
    private var start = Date.distantPast
    private var last: Date?
    private var leg = 0
    private(set) var at: CGFloat = 0.10
    /// Mesurés une seule fois pour toute l'app.
    private static let measured = [NOutline(LogoN.stem), NOutline(LogoN.check)]
    private var outlines: [NOutline] { Self.measured }
    /// Trajet : la pointe de la barre, puis toute la coche.
    private let route: [(outline: Int, from: CGFloat, to: CGFloat)] = [(0, 0.10, 0.40), (1, 0.90, 1.70)]
    /// Vitesses en points par seconde : lente à l'écran, rapide dehors.
    private let slow: CGFloat = 190, fast: CGFloat = 3200

    func shift(at date: Date) -> CGFloat {
        let t = date.timeIntervalSince(start) / EntryMotion.duration
        return from + (to - from) * CGFloat(EntryMotion.eased(t))
    }

    func set(depth: Int, animated: Bool) {
        let now = Date()
        from = animated ? shift(at: now) : CGFloat(depth)
        to = CGFloat(depth)
        start = animated ? now : .distantPast
    }

    /// Avance la lumière jusqu'à `date` et dit où elle est.
    func advance(to date: Date, visible: (NOutline, CGFloat) -> Bool, scale: () -> CGFloat) -> (outline: NOutline, at: CGFloat) {
        let dt = min(0.05, last.map { date.timeIntervalSince($0) } ?? 0)
        last = date
        let l = route[leg], o = outlines[l.outline], s = scale()
        let tail = 140 / (o.length * s)
        let seen = visible(o, at) || visible(o, at - tail)
        at += (seen ? slow : fast) * CGFloat(max(0, dt)) / (o.length * s)
        if at > l.to {
            leg = (leg + 1) % route.count
            at = route[leg].from
        }
        return (outlines[route[leg].outline], at)
    }
}
