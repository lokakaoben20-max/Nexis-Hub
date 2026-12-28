import SwiftUI

// MARK: - Relecture tant que l'écran est ouvert

extension View {
    /// Lit l'écran, puis le relit toutes les `seconds` tant qu'il est à
    /// l'écran et que l'app est au premier plan : les devis, l'arrivée du
    /// prestataire et les changements d'état apparaissent d'eux-mêmes.
    func liveRefresh(every seconds: Double = 20, _ load: @escaping () async -> Void) -> some View {
        modifier(LiveRefresh(seconds: seconds, load: load))
    }
}

private struct LiveRefresh: ViewModifier {
    @Environment(AppModel.self) private var app
    @Environment(\.scenePhase) private var phase
    let seconds: Double
    let load: () async -> Void

    private struct Key: Equatable {
        let revision: Int
        let active: Bool
    }

    func body(content: Content) -> some View {
        content.task(id: Key(revision: app.revision, active: phase == .active)) {
            await load()
            // Les captures de la CI restent fixes.
            guard phase == .active, app.capture == nil else { return }
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(seconds))
                guard !Task.isCancelled else { return }
                await load()
            }
        }
    }
}

// MARK: - Silhouettes de chargement

extension View {
    /// Silhouette d'un contenu pas encore lu : sa forme, grisée, qui
    /// respire doucement (immobile avec « Réduire les animations »).
    func nxSkeleton() -> some View { modifier(Skeleton()) }
}

private struct Skeleton: ViewModifier {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var dim = false

    func body(content: Content) -> some View {
        content
            .redacted(reason: .placeholder)
            .opacity(dim ? 0.45 : 0.9)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
            .onAppear {
                guard !reduceMotion else { return }
                withAnimation(.easeInOut(duration: 0.9).repeatForever(autoreverses: true)) { dim = true }
            }
    }
}

/// Lignes de missions pendant la première lecture.
struct MissionRowsPlaceholder: View {
    var count = 3
    var padded = false

    var body: some View {
        ForEach(0..<count, id: \.self) { index in
            MissionRow(mission: Mission(id: 1000 + index, service: .autre, commune: "Kinshasa",
                                        status: .pending, payment: .none))
                .padding(.horizontal, padded ? 16 : 0)
                .padding(.vertical, padded ? 10 : 0)
                .nxSkeleton()
        }
    }
}

// MARK: - Appui long sur une mission

extension View {
    /// L'appui long sur une mission ouvre ses raccourcis : l'écran qui suit
    /// son état, et l'appel ou le message quand un prestataire est choisi.
    func missionMenu(_ mission: Mission, flow: MissionFlow) -> some View {
        modifier(MissionMenu(mission: mission, flow: flow))
    }
}

private struct MissionMenu: ViewModifier {
    @Environment(AppModel.self) private var app
    let mission: Mission
    let flow: MissionFlow

    func body(content: Content) -> some View {
        content.contextMenu {
            Button { flow.open(mission, app: app) } label: {
                Label(app.t(openKey), systemImage: openSymbol)
            }
            if mission.chosen != nil, mission.isActive {
                Button { flow.comingSoon = SheetTitle(app.t("callLabel")) } label: {
                    Label(app.t("callLabel"), systemImage: "phone")
                }
                Button { flow.comingSoon = SheetTitle(app.t("messageLabel")) } label: {
                    Label(app.t("messageLabel"), systemImage: "ellipsis.message")
                }
            }
        }
    }

    private var openKey: String {
        switch mission.status {
        case .quoted: return "compareQuotes"
        case .diagnosticBooked, .diagnosing: return "diagTitle"
        case .confirmed, .inProgress, .awaitingConfirmation: return "trackTitle"
        default: return "missionOpen"
        }
    }

    private var openSymbol: String {
        switch mission.status {
        case .quoted: return "list.bullet.rectangle"
        case .diagnosticBooked, .diagnosing: return "magnifyingglass"
        case .confirmed, .inProgress, .awaitingConfirmation: return "location"
        default: return "arrow.up.right"
        }
    }
}

// MARK: - Demande qui part

/// La demande qui vient d'être envoyée, en tête des missions : quelques
/// secondes pour l'annuler, puis « Envoi… », ou « Reprendre » si elle n'est
/// pas partie.
struct OutgoingRow: View {
    @Environment(AppModel.self) private var app
    let outgoing: OutgoingRequest

    var body: some View {
        HStack(alignment: .center, spacing: 14) {
            ServiceTile(outgoing.draft.service, size: 44)
            VStack(alignment: .leading, spacing: 4) {
                Text(outgoing.draft.specialty?.name(app.language) ?? outgoing.draft.service.name(app.language))
                    .font(.body(16, .semibold, relativeTo: .headline))
                    .foregroundStyle(Nexis.ink)
                    .lineLimit(1)
                state
            }
            Spacer(minLength: 8)
            action
        }
        .padding(.vertical, 4)
        .animation(.snappy, value: outgoing.stage)
    }

    @ViewBuilder
    private var state: some View {
        switch outgoing.stage {
        case .waiting(let until):
            TimelineView(.periodic(from: .now, by: 1)) { context in
                let left = min(Int(app.undoSeconds), max(1, Int(until.timeIntervalSince(context.date).rounded(.up))))
                Text(app.t("reqSendingIn", ["seconds": String(left)]))
                    .font(.body(13, .medium, relativeTo: .footnote))
                    .foregroundStyle(Nexis.muted)
                    .monospacedDigit()
                    .contentTransition(.numericText(countsDown: true))
            }
        case .sending:
            Text(app.t("reqSending"))
                .font(.body(13, .medium, relativeTo: .footnote))
                .foregroundStyle(Nexis.muted)
        case .failed(let refusal):
            Text(app.t(refusal == "destination_outside_service_area" ? "reqOutsideArea" : "requestNotSent"))
                .font(.body(13, .medium, relativeTo: .footnote))
                .foregroundStyle(Nexis.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder
    private var action: some View {
        switch outgoing.stage {
        case .waiting:
            Button(app.t("cancel")) { withAnimation(.snappy) { app.cancelOutgoing() } }
                .font(.body(14, .semibold))
                .buttonStyle(.bordered)
                .buttonBorderShape(.capsule)
                .tint(Nexis.accent)
        case .sending:
            ProgressView().accessibilityLabel(app.t("reqSending"))
        case .failed:
            Button(app.t("reqKeptResume")) { app.resumeFailed() }
                .font(.body(14, .semibold))
                .buttonStyle(.borderedProminent)
                .buttonBorderShape(.capsule)
                .tint(Nexis.accent)
        }
    }
}
