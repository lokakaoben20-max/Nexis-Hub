import SwiftUI

// MARK: - Mouvement NexisHub (planche validée par Ben le 2026-12-24)
//
// Jetons : rapide 160 ms, standard 280 ms, accent 420 ms.
// Courbes : entrée cubic-bezier(0.05, 0.7, 0.1, 1) ; ressort léger
// spring(response: 0.4, dampingFraction: 0.7).
// Règle : aucune animation de réussite avant la réponse du serveur ;
// l'état affiché est toujours celui que l'écran a reçu.

enum NexisMotion {
    static let enter = Animation.timingCurve(0.05, 0.7, 0.1, 1, duration: 0.42)
    static let spring = Animation.spring(response: 0.4, dampingFraction: 0.7)
    static let quick = Animation.timingCurve(0.2, 0, 0, 1, duration: 0.16)
}

/// Sceau du paiement : l'anneau ambre tourne tant que l'opérateur n'a pas
/// répondu, se referme en bouclier bleu quand le serveur a confirmé, et
/// s'arrête en rouge avec une courte secousse en cas d'échec.
struct PaymentSeal: View {
    enum Phase: Equatable { case waiting, secured, failed }

    let phase: Phase
    var size: CGFloat = 120

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var angle: Double = 0
    @State private var startedAt = Date.now
    @State private var arc: CGFloat = 0.18
    @State private var shield: CGFloat = 0
    @State private var check: CGFloat = 0
    @State private var shake: CGFloat = 0

    private var ringColor: Color {
        switch phase {
        case .waiting: Nexis.wait
        case .secured: Nexis.brand
        case .failed: Nexis.danger
        }
    }

    var body: some View {
        let line = size * 0.045
        TimelineView(.animation(paused: phase != .waiting || reduceMotion)) { context in
            let turning = phase == .waiting && !reduceMotion
            let rotation = turning ? context.date.timeIntervalSince(startedAt).truncatingRemainder(dividingBy: 1) * 360 : angle
            ZStack {
                Circle().stroke(Nexis.line, lineWidth: line)
                Circle()
                    .trim(from: 0, to: arc)
                    .stroke(ringColor, style: StrokeStyle(lineWidth: line, lineCap: .round))
                    .rotationEffect(.degrees(rotation - 90))
                    .animation(NexisMotion.enter, value: phase)
                center
            }
        }
        .frame(width: size, height: size)
        .modifier(Shake(animatableData: shake))
        .onAppear { settle(animated: false) }
        .onChange(of: phase) { old, new in
            // L'anneau s'arrête là où il était : pas de saut.
            if old == .waiting {
                angle = Date.now.timeIntervalSince(startedAt).truncatingRemainder(dividingBy: 1) * 360
            }
            if new == .waiting { startedAt = .now }
            settle(animated: !reduceMotion)
        }
        .accessibilityHidden(true)
    }

    @ViewBuilder private var center: some View {
        switch phase {
        case .waiting:
            Image(systemName: "clock")
                .font(.system(size: size * 0.28, weight: .medium))
                .foregroundStyle(Nexis.wait)
        case .secured:
            ZStack {
                ShieldShape().fill(Nexis.brand)
                CheckShape()
                    .trim(from: 0, to: check)
                    .stroke(.white, style: StrokeStyle(lineWidth: size * 0.05, lineCap: .round, lineJoin: .round))
            }
            .frame(width: size * 0.54, height: size * 0.54)
            .scaleEffect(0.4 + 0.6 * shield)
            .opacity(Double(shield))
        case .failed:
            Image(systemName: "xmark")
                .font(.system(size: size * 0.24, weight: .bold))
                .foregroundStyle(Nexis.danger)
                .frame(width: size * 0.45, height: size * 0.45)
                .background(Circle().fill(Nexis.danger.opacity(0.12)))
        }
    }

    private func settle(animated: Bool) {
        switch phase {
        case .waiting:
            arc = 0.18; shield = 0; check = 0; shake = 0
        case .secured:
            guard animated else { arc = 1; shield = 1; check = 1; return }
            withAnimation(NexisMotion.enter) { arc = 1 }
            withAnimation(NexisMotion.spring.delay(0.2)) { shield = 1 }
            withAnimation(NexisMotion.spring.delay(0.33)) { check = 1 }
        case .failed:
            guard animated else { return }
            shake = 0
            withAnimation(.timingCurve(0.2, 0, 0, 1, duration: 0.32)) { shake = 1 }
        }
    }
}

/// Bouclier du logo de l'état « Sécurisé par NexisHub », dessiné pour que
/// la coche s'y place exactement.
struct ShieldShape: Shape {
    func path(in rect: CGRect) -> Path {
        let w = rect.width, h = rect.height
        func pt(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: rect.minX + x * w, y: rect.minY + y * h) }
        var p = Path()
        p.move(to: pt(0.5, 0))
        p.addLine(to: pt(1, 0.15))
        p.addLine(to: pt(1, 0.47))
        p.addCurve(to: pt(0.5, 1), control1: pt(1, 0.74), control2: pt(0.79, 0.9))
        p.addCurve(to: pt(0, 0.47), control1: pt(0.21, 0.9), control2: pt(0, 0.74))
        p.addLine(to: pt(0, 0.15))
        p.closeSubpath()
        return p
    }
}

struct CheckShape: Shape {
    func path(in rect: CGRect) -> Path {
        let w = rect.width, h = rect.height
        var p = Path()
        p.move(to: CGPoint(x: rect.minX + 0.27 * w, y: rect.minY + 0.5 * h))
        p.addLine(to: CGPoint(x: rect.minX + 0.44 * w, y: rect.minY + 0.65 * h))
        p.addLine(to: CGPoint(x: rect.minX + 0.75 * w, y: rect.minY + 0.36 * h))
        return p
    }
}

// MARK: - Travail terminé

/// Bouton à maintenir : l'action ne part qu'après 800 ms d'appui continu,
/// un geste voulu qu'une poche ou un effleurement ne déclenche pas. Le doigt
/// levé trop tôt fait reculer le remplissage et n'envoie rien.
/// Lecteur d'écran, contrôle de sélection et clavier : l'action
/// d'accessibilité ouvre à la place une confirmation en deux temps.
struct HoldToConfirmButton: View {
    let title: String
    let hint: String
    let confirmTitle: String
    let confirmYes: String
    let cancel: String
    var busy = false
    let action: () -> Void

    static let holdDuration: TimeInterval = 0.8

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var progress: CGFloat = 0
    @State private var pressing = false
    @State private var pressedAt = Date.distantPast
    @State private var completed = false
    @State private var pressCount = 0
    @State private var asking = false

    var body: some View {
        VStack(spacing: 6) {
            face
            Text(hint)
                .font(.body(13, relativeTo: .footnote))
                .foregroundStyle(Nexis.muted)
                .multilineTextAlignment(.center)
                .accessibilityHidden(true)
        }
        .confirmationDialog(confirmTitle, isPresented: $asking, titleVisibility: .visible) {
            Button(confirmYes) { action() }
            Button(cancel, role: .cancel) {}
        }
        .onChange(of: busy) { _, isBusy in
            // Réponse du serveur reçue sans changer d'écran (refus, réseau) :
            // le bouton revient au repos.
            if !isBusy { reset() }
        }
    }

    private var face: some View {
        // Le libellé donne la taille ; le fond et son remplissage la suivent.
        BusyLabel(text: title, systemImage: "checkmark", busy: busy)
            .foregroundStyle(.white)
            .padding(.horizontal, 18)
            .frame(maxWidth: .infinity, minHeight: 54)
            .background {
                ZStack(alignment: .leading) {
                    Capsule().fill(Color(hex: 0x0A3D9E))
                    GeometryReader { geo in
                        Rectangle()
                            .fill(Nexis.brand)
                            .frame(width: geo.size.width * progress)
                    }
                }
                .clipShape(Capsule())
            }
        .contentShape(Capsule())
        .scaleEffect(pressing && !reduceMotion ? 0.97 : 1)
        .animation(.timingCurve(0.2, 0, 0, 1, duration: 0.1), value: pressing)
        .onLongPressGesture(minimumDuration: Self.holdDuration, maximumDistance: 24) {
            complete()
        } onPressingChanged: { isPressing in
            guard !busy else { return }
            if isPressing {
                completed = false
                pressing = true
                pressedAt = .now
                pressCount += 1
                withAnimation(.linear(duration: Self.holdDuration)) { progress = 1 }
            } else {
                pressing = false
                // L'ordre entre la fin de l'appui et la réussite du geste
                // n'est pas garanti : un appui allé au bout reste rempli.
                let held = Date.now.timeIntervalSince(pressedAt) >= Self.holdDuration - 0.02
                if !completed && !held { withAnimation(NexisMotion.quick) { progress = 0 } }
            }
        }
        .sensoryFeedback(.impact(flexibility: .soft), trigger: pressCount)
        .allowsHitTesting(!busy)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(title)
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { if !busy { asking = true } }
    }

    private func complete() {
        guard !busy, !completed else { return }
        completed = true
        progress = 1
        action()
    }

    private func reset() {
        completed = false
        pressing = false
        withAnimation(NexisMotion.quick) { progress = 0 }
    }
}

/// Barre verte qui remplace le bouton une fois le travail déclaré terminé :
/// la coche se dessine, puis l'état reste affiché.
struct DoneBar: View {
    let text: String

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var check: CGFloat = 0

    var body: some View {
        let tone = PillTone.ok.colors
        HStack(spacing: 8) {
            CheckShape()
                .trim(from: 0, to: check)
                .stroke(tone.text, style: StrokeStyle(lineWidth: 2.6, lineCap: .round, lineJoin: .round))
                .frame(width: 30, height: 30)
                .accessibilityHidden(true)
            Text(text).font(.body(17, .semibold, relativeTo: .headline)).foregroundStyle(tone.text)
        }
        .frame(maxWidth: .infinity, minHeight: 54)
        .background(tone.background, in: Capsule())
        .accessibilityElement(children: .combine)
        .onAppear {
            guard !reduceMotion else { check = 1; return }
            withAnimation(NexisMotion.spring.delay(0.1)) { check = 1 }
        }
    }
}

/// Pastille ronde de « Mission confirmée » : le cercle vert s'ouvre, la
/// coche se dessine.
struct ConfirmedBadge: View {
    var size: CGFloat = 88

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var pop: CGFloat = 0
    @State private var check: CGFloat = 0

    var body: some View {
        let tone = PillTone.ok.colors
        ZStack {
            Circle().fill(tone.background)
            CheckShape()
                .trim(from: 0, to: check)
                .stroke(tone.text, style: StrokeStyle(lineWidth: size * 0.065, lineCap: .round, lineJoin: .round))
                .padding(size * 0.08)
        }
        .frame(width: size, height: size)
        .scaleEffect(0.4 + 0.6 * pop)
        .opacity(Double(pop))
        .accessibilityHidden(true)
        .onAppear {
            guard !reduceMotion else { pop = 1; check = 1; return }
            withAnimation(NexisMotion.spring) { pop = 1 }
            withAnimation(NexisMotion.spring.delay(0.12)) { check = 1 }
        }
    }
}

// MARK: - Code de présence

/// Les quatre cases du code de présence. Chaque chiffre répond au doigt
/// (léger grossissement, vibration de sélection). Le quatrième envoie le
/// code ; les cases pulsent jusqu'à la réponse du serveur, passent au vert
/// une à une si le code est bon, rougissent et secouent la rangée s'il est
/// faux. Le champ de saisie, invisible, porte le clavier, le collage et le
/// lecteur d'écran.
struct PresenceCodeBoxes: View {
    enum Phase: Equatable { case idle, checking, confirmed, wrong }

    static let length = 4

    @Binding var code: String
    let phase: Phase
    let label: String
    let onComplete: (String) -> Void

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @FocusState private var focused: Bool
    @State private var shake: CGFloat = 0
    @State private var dim = false

    var body: some View {
        ZStack {
            TextField("", text: $code)
                .keyboardType(.numberPad)
                .textContentType(.oneTimeCode)
                .focused($focused)
                .foregroundStyle(.clear)
                .tint(.clear)
                .frame(maxWidth: .infinity, minHeight: 64)
                .opacity(0.02)
                .disabled(phase != .idle)
                .accessibilityLabel(label)
                .accessibilityValue(code.isEmpty ? "" : "\(code.count)/\(Self.length)")
                .onChange(of: code) { _, value in
                    let digits = String(value.filter(\.isNumber).prefix(Self.length))
                    if digits != value { code = digits; return }
                    if digits.count == Self.length, phase == .idle { onComplete(digits) }
                }
            HStack(spacing: 10) {
                ForEach(0..<Self.length, id: \.self) { box($0) }
            }
            .modifier(Shake(animatableData: shake))
            .allowsHitTesting(false)
            .accessibilityHidden(true)
        }
        .contentShape(Rectangle())
        .onTapGesture { if phase == .idle { focused = true } }
        .sensoryFeedback(trigger: code.count) { old, new in new > old ? .selection : nil }
        .sensoryFeedback(trigger: phase) { _, new in
            switch new {
            case .confirmed: .success
            case .wrong: .error
            default: nil
            }
        }
        .onChange(of: phase) { _, new in settle(new) }
    }

    private func box(_ index: Int) -> some View {
        let chars = Array(code)
        let digit = index < chars.count ? String(chars[index]) : ""
        let filled = !digit.isEmpty
        let caret = phase == .idle && focused && index == chars.count
        let ok = PillTone.ok.colors
        let bad = PillTone.bad.colors
        let border: Color = switch phase {
        case .confirmed: Nexis.ok
        case .wrong: Nexis.danger
        default: caret ? Nexis.brand : (filled ? Nexis.ink : Nexis.edge)
        }
        let fill: Color = switch phase {
        case .confirmed: ok.background
        case .wrong: bad.background
        default: Nexis.surface
        }
        let ink: Color = switch phase {
        case .confirmed: ok.text
        case .wrong: bad.text
        default: Nexis.ink
        }
        return ZStack {
            if filled {
                Text(digit)
                    .font(.title(24, .semibold))
                    .foregroundStyle(ink)
                    .transition(reduceMotion ? .identity : .scale(scale: 0.8).combined(with: .opacity))
            }
        }
        .frame(width: 56, height: 64)
        // Contour visible et rebord de 2 points dessous, comme les cartes et
        // les boutons Nexis (maquette « Nouvel aspect NexisHub »).
        .background {
            let shape = RoundedRectangle(cornerRadius: 14, style: .continuous)
            ZStack {
                shape.fill(phase == .confirmed || phase == .wrong ? border : Nexis.edgeRim).offset(y: 2)
                shape.fill(fill)
            }
        }
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .strokeBorder(border, lineWidth: caret ? 2 : 1.5)
        )
        .opacity(dim ? 0.55 : 1)
        .animation(reduceMotion ? nil : NexisMotion.spring, value: digit)
        // Le vert arrive case après case : 40 ms de décalage.
        .animation(reduceMotion ? nil : NexisMotion.quick.delay(phase == .confirmed ? Double(index) * 0.04 : 0),
                   value: phase)
    }

    private func settle(_ phase: Phase) {
        switch phase {
        case .checking:
            focused = false
            guard !reduceMotion else { return }
            withAnimation(.timingCurve(0.2, 0, 0, 1, duration: 0.45).repeatForever(autoreverses: true)) { dim = true }
        case .wrong:
            withAnimation(NexisMotion.quick) { dim = false }
            guard !reduceMotion else { return }
            shake = 0
            withAnimation(.timingCurve(0.2, 0, 0, 1, duration: 0.32)) { shake = 1 }
        case .confirmed, .idle:
            withAnimation(NexisMotion.quick) { dim = false }
            if phase == .idle { focused = true }
        }
    }
}
