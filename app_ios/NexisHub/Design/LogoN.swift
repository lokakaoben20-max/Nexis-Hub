import SwiftUI

/// Le N validé du logo (kit du 28 décembre, docs/marque/NexisHub-logo) : la
/// barre et la coche, dans les unités du kit (le N fait 1331 × 1125). Mêmes
/// tracés que l'app Android (LogoN.kt).
enum LogoN {
    static let width: CGFloat = 1331
    static let height: CGFloat = 1125
    static let shift: CGFloat = 937.5

    static let stem = parse("M0.00 -909.37C0.00 -924.91 12.59 -937.50 28.12 -937.50H315.70C325.72 -937.51 334.98 -932.19 340.02 -923.54L551.45 -560.54C559.27 -547.12 554.73 -529.90 541.31 -522.08L331.78 -400.03C323.13 -394.99 317.81 -385.74 317.81 -375.73V159.37C317.81 174.91 305.22 187.50 289.69 187.50H28.12C12.59 187.50 0.00 174.91 0.00 159.37V-909.37Z")
    static let check = parse("M580.95 -454.03C594.37 -461.84 611.58 -457.30 619.40 -443.89L759.56 -203.27C765.22 -193.53 776.16 -188.11 787.34 -189.50C798.52 -190.89 807.79 -198.82 810.90 -209.65L1014.30 -917.15C1017.77 -929.20 1028.79 -937.50 1041.33 -937.50H1301.40C1310.23 -937.50 1318.56 -933.35 1323.87 -926.29C1329.18 -919.23 1330.87 -910.09 1328.43 -901.60L1021.16 167.15C1017.70 179.20 1006.67 187.50 994.13 187.50H671.48C661.47 187.51 652.21 182.19 647.17 173.54L371.60 -299.55C363.79 -312.98 368.34 -330.19 381.75 -338.00L580.95 -454.03Z")

    /// Le trait que suit la coche quand elle s'écrit : descente, puis remontée.
    static let tick: Path = {
        var p = Path()
        p.move(to: CGPoint(x: 360, y: -520 + shift))
        p.addLine(to: CGPoint(x: 834, y: 160 + shift))
        p.addLine(to: CGPoint(x: 1210, y: -1080 + shift))
        return p
    }()

    /// Lit les tracés du kit (commandes absolues M, L, H, V, C et Z) et les
    /// décale pour que le N commence en haut, à zéro.
    static func parse(_ d: String) -> Path {
        var tokens: [String] = []
        var number = ""
        for ch in d {
            if ch.isLetter {
                if !number.isEmpty { tokens.append(number); number = "" }
                tokens.append(String(ch))
            } else if ch == " " || ch == "," {
                if !number.isEmpty { tokens.append(number); number = "" }
            } else if ch == "-" && !number.isEmpty {
                tokens.append(number); number = "-"
            } else {
                number.append(ch)
            }
        }
        if !number.isEmpty { tokens.append(number) }

        var path = Path()
        var current = CGPoint.zero
        var command = "M"
        var i = 0
        func next() -> CGFloat { defer { i += 1 }; return CGFloat(Double(tokens[i]) ?? 0) }
        func point() -> CGPoint { let x = next(); let y = next(); return CGPoint(x: x, y: y + shift) }
        while i < tokens.count {
            if let c = tokens[i].first, c.isLetter { command = String(c); i += 1; if command == "Z" { path.closeSubpath(); continue } }
            switch command {
            case "M": current = point(); path.move(to: current); command = "L"
            case "L": current = point(); path.addLine(to: current)
            case "H": current = CGPoint(x: next(), y: current.y); path.addLine(to: current)
            case "V": current = CGPoint(x: current.x, y: next() + shift); path.addLine(to: current)
            case "C":
                let a = point(), b = point(), e = point()
                path.addCurve(to: e, control1: a, control2: b)
                current = e
            default: i += 1
            }
        }
        return path
    }
}

private func seg(_ t: Double, _ a: Double, _ b: Double) -> Double { min(max((t - a) / (b - a), 0), 1) }
private func easeIn(_ x: Double) -> Double { x * x * x }
private func easeOut(_ x: Double) -> Double { 1 - pow(1 - x, 3) }
private func easeInOut(_ x: Double) -> Double { x < 0.5 ? 4 * x * x * x : 1 - pow(-2 * x + 2, 3) / 2 }
private func lerp(_ a: Double, _ b: Double, _ k: Double) -> Double { a + (b - a) * k }

/// Ouverture de l'app (maquette « NexisHub, parcours d'entrée », choix de Ben
/// du 2026-12-28) : le N se dessine d'un trait bleu, se remplit, puis on entre
/// dans le vide au-dessus de sa barre et la bienvenue apparaît. 1,9 s. Avec
/// « Réduire les animations », rien ne s'affiche.
struct OpeningN: View {
    var onDone: @MainActor () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    @State private var start = Date()

    var body: some View {
        TimelineView(.animation) { timeline in
            let t = timeline.date.timeIntervalSince(start)
            Canvas { context, size in
                let draw = easeInOut(seg(t, 0.05, 0.85))
                let fill = easeOut(seg(t, 0.75, 1.05))
                let zoom = easeIn(seg(t, 1.2, 1.75))
                let fade = seg(t, 1.6, 1.9)
                let pan = easeInOut(seg(t, 1.05, 1.35))
                let h = 130 * lerp(1, 45, zoom)
                let s = h / LogoN.height
                let px = lerp(0.5, 0.353, pan), py = lerp(0.5, 0.051, pan)
                let x = size.width / 2 - LogoN.width * px * s
                let y = size.height * 0.445 - LogoN.height * py * s
                let accent = scheme == .dark ? Nexis.halo : Nexis.brand
                context.opacity = 1 - fade
                context.fill(Path(CGRect(origin: .zero, size: size)), with: .color(Nexis.bg))
                context.translateBy(x: x, y: y)
                context.scaleBy(x: s, y: s)
                let line = StrokeStyle(lineWidth: 2.2 / s, lineJoin: .round)
                context.stroke(LogoN.stem.trimmedPath(from: 0, to: draw), with: .color(accent), style: line)
                context.stroke(LogoN.check.trimmedPath(from: 0, to: draw), with: .color(accent), style: line)
                var filled = context
                filled.opacity = (1 - fade) * fill
                filled.fill(LogoN.stem, with: .color(Nexis.ink))
                filled.fill(LogoN.check, with: .color(accent))
            }
        }
        .ignoresSafeArea()
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .opacity(reduceMotion ? 0 : 1)
        .task {
            if !reduceMotion { try? await Task.sleep(for: .seconds(1.9)) }
            onDone()
        }
    }
}

/// Le grand N en filigrane de la bienvenue : seulement son contour fin, haut
/// de `height`, qui dépasse du bord droit de `overflow` (« le logo va en
/// arrière-plan », choix de Ben du 2026-12-28). Le cadre prend tout l'écran.
struct GhostN: View {
    var color: Color
    var height: CGFloat = 720
    var top: CGFloat = 110
    var overflow: CGFloat = 210

    var body: some View {
        Canvas { context, size in
            let s = height / LogoN.height
            let w = height * LogoN.width / LogoN.height
            context.translateBy(x: size.width + overflow - w, y: top)
            context.scaleBy(x: s, y: s)
            let line = StrokeStyle(lineWidth: 1.4 / s, lineJoin: .round)
            context.stroke(LogoN.stem, with: .color(color), style: line)
            context.stroke(LogoN.check, with: .color(color), style: line)
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// Le N et son signe de validation, après le code (choix de Ben du
/// 2026-12-28) : la barre apparaît, puis la coche s'écrit d'un seul trait,
/// comme au stylo, avec le son de validation calé dessus. Ni nom ni numéro.
/// `onDone` part 1,8 s plus tard.
struct ValidationN: View {
    var label: String
    var height: CGFloat = 132
    var onDone: @MainActor () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.colorScheme) private var scheme
    @State private var start = Date()

    var body: some View {
        TimelineView(.animation) { timeline in
            let t = reduceMotion ? 0.75 : min(timeline.date.timeIntervalSince(start), 0.75)
            Canvas { context, size in
                let s = size.height / LogoN.height
                context.scaleBy(x: s, y: s)
                let accent = scheme == .dark ? Nexis.halo : Nexis.brand
                var stem = context
                stem.opacity = easeOut(seg(t, 0, 0.22))
                stem.fill(LogoN.stem, with: .color(Nexis.ink))
                // Part écrite de la coche : descente de 0,25 à 0,43 s, petit
                // arrêt, remontée jusqu'à 0,75 s.
                let written: Double
                switch t {
                case ..<0.25: written = 0
                case ..<0.43: written = 0.39 * seg(t, 0.25, 0.43)
                case ..<0.49: written = 0.39
                default: written = 0.39 + 0.61 * easeInOut(seg(t, 0.49, 0.75))
                }
                guard written > 0 else { return }
                // La coche est découpée par le trait déjà écrit : seule la
                // forme du logo est peinte, jamais le trait lui-même (un masque
                // blanc dépassait de la coche en mode sombre, 29/12/2026).
                // La dernière image est la forme du logo, sans aucune découpe.
                if written >= 0.999 {
                    context.fill(LogoN.check, with: .color(accent))
                } else {
                    let pen = LogoN.tick.trimmedPath(from: 0, to: written)
                        .strokedPath(StrokeStyle(lineWidth: 600, lineCap: .butt, lineJoin: .round))
                    context.fill(LogoN.check.intersection(pen), with: .color(accent))
                }
            }
        }
        .frame(width: height * LogoN.width / LogoN.height, height: height)
        .accessibilityElement()
        .accessibilityLabel(label)
        .task {
            if reduceMotion {
                NexisSound.shared.validated()
                try? await Task.sleep(for: .seconds(1.2))
            } else {
                try? await Task.sleep(for: .seconds(0.43))
                NexisSound.shared.validated()
                try? await Task.sleep(for: .seconds(1.37))
            }
            onDone()
        }
    }
}
