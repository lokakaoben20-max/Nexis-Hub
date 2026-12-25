import AVFoundation
import SwiftUI

// Espace équipe (admins NexisHub), ouvert depuis le Profil. La console
// d'équipe travaille sur l'ordinateur ; cet iPhone l'ouvre (code scanné) et
// confirme chacune de ses décisions d'argent, en choisissant le nombre
// affiché sur l'ordinateur, après le code NexisHub ou Face ID.

extension AppModel {
    /// Texte d'un refus du serveur sur les écrans de l'équipe.
    func teamRefusal(_ error: Error) -> String {
        switch (error as? NexisRefusal)?.code {
        case "wrong_number": return t("teamWrongNumber")
        case "confirmation_closed", "confirmation_not_found": return t("teamExpired")
        case "console_login_expired", "console_login_not_found": return t("teamLinkExpired")
        case "device_not_attested": return t("teamNotVerified")
        case "new_device_locked": return t("teamNewDevice")
        default: return t("actionFailed")
        }
    }

    /// Titre d'une décision, tel que le téléphone la présente.
    func decisionTitle(_ decision: TeamDecision) -> String {
        switch decision {
        case .payout(let approve, let name, _, _, _, _):
            return t(approve ? "teamPayoutApprove" : "teamPayoutReject", ["name": name])
        case .dispute(let missionId, let choice, let client, let provider, _, _, _):
            switch choice {
            case "refund": return t("teamDisputeRefund", ["name": client])
            case "release": return t("teamDisputeRelease", ["name": provider])
            default: return t("teamDisputeSplit", ["mission": Self.missionLabel(missionId)])
            }
        case .mismatch(let toWallet, let client, let missionId, _, _, _):
            if toWallet || missionId == nil { return t("teamMismatchWallet", ["name": client]) }
            return t("teamMismatchPay", ["mission": Self.missionLabel(missionId ?? 0)])
        case .switchOpen(let name, _):
            switch name {
            case .collections: return t("teamSwitchOpenCollections")
            case .payouts: return t("teamSwitchOpenPayouts")
            case .service: return t("teamSwitchOpenService")
            }
        case .rate(let new, _, _):
            return t("teamRateTitle", ["rate": new.formatted(language)])
        case .heldDiagnostic(let refund, _, let client, let provider, _):
            return refund ? t("teamDisputeRefund", ["name": client]) : t("teamDisputeRelease", ["name": provider])
        case .unavailable:
            return t("teamUnavailable")
        }
    }

    /// Lignes « libellé · valeur » de la décision.
    func decisionRows(_ decision: TeamDecision) -> [(String, String)] {
        var rows: [(String, String)] = []
        switch decision {
        case .payout(_, _, let net, let mobile, let phone, let reason):
            if let net { rows.append((t("teamRowSend"), money(net))) }
            rows.append((t("teamRowTo"), "\(mobile) \(phone)".trimmingCharacters(in: .whitespaces)))
            if let reason, !reason.isEmpty { rows.append((t("teamRowReason"), reason)) }
        case .dispute(let missionId, let choice, let client, let provider, let paid, let share, let percentage):
            rows.append((t("teamRowMission"), Self.missionLabel(missionId)))
            rows.append((t("teamRowClient"), client))
            rows.append((t("teamRowProvider"), provider))
            if let paid { rows.append((t("teamRowPaid"), money(paid))) }
            if choice == "release", let share { rows.append((t("teamRowShare"), money(share))) }
            if choice == "split", let percentage { rows.append((t("teamRowShare"), "\(percentage) %")) }
        case .mismatch(_, let client, _, let asked, let received, let from):
            rows.append((t("teamRowClient"), client))
            if let asked { rows.append((t("teamRowAsked"), money(asked))) }
            if let received { rows.append((t("teamRowReceived"), money(received))) }
            if !from.isEmpty { rows.append((t("teamRowFrom"), from)) }
        case .switchOpen(_, let reason):
            rows.append((t("teamRowReason"), reason))
        case .rate(let new, let current, let reason):
            rows.append((t("teamRowRateNew"), new.formatted(language)))
            rows.append((t("teamRowRateCurrent"), current?.formatted(language) ?? t("teamRateNone")))
            rows.append((t("teamRowReason"), reason))
        case .heldDiagnostic(_, let missionId, let client, let provider, let amount):
            rows.append((t("teamRowMission"), Self.missionLabel(missionId)))
            rows.append((t("teamRowClient"), client))
            rows.append((t("teamRowProvider"), provider))
            rows.append((t("teamRowHeld"), money(amount)))
        case .unavailable:
            break
        }
        return rows
    }

    static func missionLabel(_ id: Int) -> String { String(format: "NXH-%04d", id) }
}

// MARK: - Espace équipe

struct TeamView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    @State private var confirmations: [TeamConfirmation]?
    @State private var computers: [ConsoleComputer] = []
    @State private var scanning = false
    @State private var linking: ConsoleLoginRequest?
    @State private var opened: TeamConfirmation?
    @State private var busy = false

    var body: some View {
        Group {
            if let confirmations { content(confirmations) } else { FlowLoading(label: app.t("teamSpace")) }
        }
        .flowTitle(app.t("teamSpace"))
        // Relu toutes les 3 secondes tant que l'écran est ouvert : une
        // décision préparée sur l'ordinateur apparaît ici sans rien toucher.
        .task(id: app.revision) {
            while !Task.isCancelled {
                if let list = try? await app.repository.teamConfirmations() { confirmations = list }
                else if confirmations == nil { confirmations = [] }
                if let list = try? await app.repository.consoleComputers() { computers = list }
                try? await Task.sleep(for: .seconds(3))
            }
        }
        .sheet(isPresented: $scanning) {
            ConsoleScanner { text in
                scanning = false
                Task { await look(text) }
            }
            .ignoresSafeArea()
        }
        .fullScreenCover(item: $linking) { request in
            LinkComputerView(request: request) { message in
                linking = nil
                if let message { flow.say(message) }
                app.dataChanged()
            }
        }
        .fullScreenCover(item: $opened) { confirmation in
            ConfirmDecisionView(confirmation: confirmation) { message in
                opened = nil
                if let message { flow.say(message) }
                app.dataChanged()
            }
        }
    }

    private func content(_ waiting: [TeamConfirmation]) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                TeamHeader(text: app.t("teamWaiting"))
                if waiting.isEmpty {
                    Text(app.t("teamNothingWaiting")).font(.body(15)).foregroundStyle(Nexis.muted)
                } else {
                    VStack(spacing: 0) {
                        ForEach(waiting) { confirmation in
                            Button { opened = confirmation } label: {
                                HStack(spacing: 12) {
                                    Image(systemName: "checkmark.shield.fill").foregroundStyle(Nexis.accent)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(app.decisionTitle(confirmation.decision))
                                            .font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                                        if let browser = confirmation.browser {
                                            Text(browser).font(.body(13)).foregroundStyle(Nexis.muted)
                                        }
                                    }
                                    Spacer()
                                    Image(systemName: "chevron.right").foregroundStyle(Nexis.muted)
                                }
                                .padding(.horizontal, 16).padding(.vertical, 12)
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            if confirmation.id != waiting.last?.id { Divider().padding(.leading, 16) }
                        }
                    }
                    .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Nexis.line, lineWidth: 0.5))
                }

                TeamHeader(text: app.t("teamConnect")).padding(.top, 6)
                Text(app.t("teamConnectHint")).font(.body(15)).foregroundStyle(Nexis.muted)
                Button { scanning = true } label: {
                    BusyLabel(text: app.t("teamConnect"), systemImage: "qrcode.viewfinder", busy: busy, loaderColor: Nexis.accent)
                }
                .buttonStyle(OutlineButtonStyle())
                .disabled(busy)

                TeamHeader(text: app.t("teamComputers")).padding(.top, 6)
                if computers.isEmpty {
                    Text(app.t("teamNoComputer")).font(.body(15)).foregroundStyle(Nexis.muted)
                }
                ForEach(computers) { computer in
                    VStack(alignment: .leading, spacing: 10) {
                        HStack(spacing: 12) {
                            Image(systemName: "desktopcomputer")
                                .font(.system(size: 20)).foregroundStyle(Nexis.softInk)
                                .frame(width: 44, height: 44)
                                .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 13, style: .continuous))
                            VStack(alignment: .leading, spacing: 3) {
                                Text(computer.browser).font(.body(15, .bold)).foregroundStyle(Nexis.ink)
                                Text(app.t("teamComputerUntil", ["time": app.clock(computer.closesAt)]))
                                    .font(.body(13)).foregroundStyle(Nexis.muted)
                                Text(app.t(computer.confirmsHere ? "teamConfirmsHere" : "teamConfirmsElsewhere"))
                                    .font(.body(13)).foregroundStyle(Nexis.muted)
                            }
                        }
                        Button(role: .destructive) { Task { await close(computer) } } label: {
                            WideLabel(text: app.t("teamDisconnect"))
                        }
                        .buttonStyle(OutlineButtonStyle(tint: Nexis.danger))
                        .disabled(busy)
                    }
                    .padding(14)
                    .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Nexis.line, lineWidth: 0.5))
                }
            }
            .flowScreen()
        }
    }

    private func look(_ text: String) async {
        guard let code = ConsoleCode.parse(text) else {
            flow.say(app.t("teamScanWrong"))
            return
        }
        busy = true
        defer { busy = false }
        do {
            linking = try await app.repository.lookConsoleLogin(code)
        } catch {
            flow.say(app.teamRefusal(error))
        }
    }

    private func close(_ computer: ConsoleComputer) async {
        busy = true
        defer { busy = false }
        do {
            try await app.repository.closeConsole(id: computer.id)
            computers.removeAll { $0.id == computer.id }
            flow.say(app.t("teamDisconnected"))
        } catch {
            flow.say(app.t("actionFailed"))
        }
    }
}

private struct TeamHeader: View {
    let text: String

    var body: some View {
        Text(text).font(.body(16, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink)
            .accessibilityAddTraits(.isHeader)
    }
}

private struct DecisionRows: View {
    let rows: [(String, String)]

    var body: some View {
        VStack(spacing: 0) {
            ForEach(Array(rows.enumerated()), id: \.offset) { index, row in
                HStack(alignment: .top) {
                    Text(row.0).font(.body(14)).foregroundStyle(Nexis.muted)
                    Spacer(minLength: 12)
                    Text(row.1).font(.body(14, .semibold)).foregroundStyle(Nexis.ink).multilineTextAlignment(.trailing)
                }
                .padding(.vertical, 11)
                .accessibilityElement(children: .combine)
                if index < rows.count - 1 { Divider() }
            }
        }
        .padding(.horizontal, 16).padding(.vertical, 4)
        .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Nexis.line, lineWidth: 0.5))
    }
}

// MARK: - Connecter un ordinateur

extension ConsoleLoginRequest: Identifiable {
    var id: String { code.loginId }
}

private struct LinkComputerView: View {
    @Environment(AppModel.self) private var app
    let request: ConsoleLoginRequest
    /// Fermeture, avec le message à montrer s'il y en a un.
    let onDone: (String?) -> Void
    @State private var busy = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 16) {
                    Image(systemName: "desktopcomputer")
                        .font(.system(size: 34)).foregroundStyle(Nexis.accent)
                        .frame(width: 72, height: 72)
                        .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                        .padding(.top, 12)
                    Text(app.t("teamLinkTitle"))
                        .font(.title(22)).foregroundStyle(Nexis.ink).multilineTextAlignment(.center)
                        .accessibilityAddTraits(.isHeader)
                    DecisionRows(rows: [
                        (app.t("teamLinkBrowser"), request.browser),
                        (app.t("teamLinkDuration"), app.t("teamLinkHours", ["hours": String(request.sessionHours)])),
                    ])
                    Text(app.t("teamLinkText"))
                        .font(.body(14)).foregroundStyle(Nexis.muted).multilineTextAlignment(.center)
                }
                .flowScreen()
            }
            .background(Nexis.bg)
            .navigationTitle(app.t("teamSpace"))
            .navigationBarTitleDisplayMode(.inline)
            .bottomActions {
                Button { Task { await approve() } } label: {
                    BusyLabel(text: app.t("teamLinkConfirm"), busy: busy)
                }
                .nxProminentButton()
                .disabled(busy)
                Button(app.t("cancel")) { cancel() }
                    .font(.body(16, .semibold)).foregroundStyle(Nexis.accent)
                    .frame(minHeight: 44)
                    .disabled(busy)
            }
        }
    }

    private func cancel() {
        // L'ordinateur voit tout de suite « refusé ». Sans réseau, le code
        // expire seul en deux minutes.
        let repository = app.repository
        let code = request.code
        Task { try? await repository.refuseConsoleLogin(code) }
        onDone(nil)
    }

    private func approve() async {
        busy = true
        defer { busy = false }
        guard await app.confirmMoneyOut(app.t("teamLinkGate")) else { return }
        do {
            try await app.repository.approveConsoleLogin(request.code)
            onDone(app.t("teamLinked"))
        } catch {
            onDone(app.teamRefusal(error))
        }
    }
}

// MARK: - Confirmer une décision de la console

private struct ConfirmDecisionView: View {
    @Environment(AppModel.self) private var app
    let confirmation: TeamConfirmation
    let onDone: (String?) -> Void
    @State private var picked: Int?
    @State private var busy = false

    private var available: Bool { confirmation.decision != .unavailable }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    VStack(alignment: .leading, spacing: 10) {
                        Label(app.t("teamFromConsole"), systemImage: "checkmark.shield.fill")
                            .font(.body(13)).foregroundStyle(Color(hex: 0xB7C6DE))
                        Text(app.decisionTitle(confirmation.decision))
                            .font(.title(22, .bold)).foregroundStyle(.white)
                            .accessibilityAddTraits(.isHeader)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(20)
                    .background(
                        LinearGradient(colors: [Color(hex: 0x0E3A78), Color(hex: 0x021937)],
                                       startPoint: .topLeading, endPoint: .bottomTrailing),
                        in: RoundedRectangle(cornerRadius: 20, style: .continuous))
                    let rows = app.decisionRows(confirmation.decision)
                        + (confirmation.browser.map { [(app.t("teamRowFrom"), $0)] } ?? [])
                    if !rows.isEmpty { DecisionRows(rows: rows) }
                    if available {
                        Text(app.t("teamWhichNumber")).font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                        HStack(spacing: 10) {
                            ForEach(confirmation.choices, id: \.self) { number in
                                let chosen = picked == number
                                Button { picked = number } label: {
                                    Text(String(number))
                                        .font(.title(26, .bold)).foregroundStyle(Nexis.ink)
                                        .frame(maxWidth: .infinity, minHeight: 72)
                                        .background(chosen ? Nexis.soft : Nexis.surface,
                                                    in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                                        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous)
                                            .strokeBorder(chosen ? Nexis.brand : Nexis.line, lineWidth: chosen ? 2 : 1))
                                }
                                .buttonStyle(.plain)
                                .disabled(busy)
                                .accessibilityAddTraits(chosen ? .isSelected : [])
                            }
                        }
                        InfoNote(text: app.t("teamNotThere"), kind: .danger, systemImage: "exclamationmark.shield.fill")
                    }
                }
                .flowScreen()
            }
            .background(Nexis.bg)
            .navigationTitle(app.t("teamSpace"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(app.t("close")) { onDone(nil) }.disabled(busy)
                }
            }
            .bottomActions {
                if available {
                    Button { Task { await confirm() } } label: {
                        BusyLabel(text: app.t("teamConfirm"), busy: busy)
                    }
                    .nxProminentButton()
                    .disabled(busy || picked == nil)
                }
                Button(role: .destructive) { Task { await refuse() } } label: {
                    Text(app.t("teamRefuse")).font(.body(16, .semibold)).foregroundStyle(Nexis.danger)
                        .frame(maxWidth: .infinity, minHeight: 44)
                }
                .disabled(busy)
            }
            // Deux minutes au plus : passé ce délai, l'ordinateur doit recommencer.
            .task(id: confirmation.id) {
                while Date.now < confirmation.expiresAt {
                    try? await Task.sleep(for: .seconds(1))
                    if Task.isCancelled { return }
                }
                if !busy { onDone(app.t("teamExpired")) }
            }
        }
    }

    private func confirm() async {
        guard let picked else { return }
        busy = true
        defer { busy = false }
        guard await app.confirmMoneyOut(app.t("teamConfirmGate")) else { return }
        do {
            switch try await app.repository.confirmTeamDecision(id: confirmation.id, number: picked) {
            case .done: onDone(app.t("teamDone"))
            case .failed: onDone(app.t("teamFailed"))
            }
        } catch {
            onDone(app.teamRefusal(error))
        }
    }

    private func refuse() async {
        busy = true
        defer { busy = false }
        do {
            try await app.repository.refuseTeamDecision(id: confirmation.id)
            onDone(app.t("teamRefused"))
        } catch {
            onDone(app.teamRefusal(error))
        }
    }
}

// MARK: - Lecture du code de la console

/// Caméra arrière qui lit un code QR, rien d'autre. L'image ne quitte pas
/// l'iPhone.
private struct ConsoleScanner: UIViewControllerRepresentable {
    let onCode: (String) -> Void

    func makeUIViewController(context: Context) -> ScannerController {
        let controller = ScannerController()
        controller.onCode = onCode
        return controller
    }

    func updateUIViewController(_ controller: ScannerController, context: Context) {}

    final class ScannerController: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
        var onCode: ((String) -> Void)?
        private let session = AVCaptureSession()
        private var delivered = false

        override func viewDidLoad() {
            super.viewDidLoad()
            view.backgroundColor = .black
            guard let camera = AVCaptureDevice.default(for: .video),
                  let input = try? AVCaptureDeviceInput(device: camera), session.canAddInput(input) else { return }
            session.addInput(input)
            let output = AVCaptureMetadataOutput()
            guard session.canAddOutput(output) else { return }
            session.addOutput(output)
            output.setMetadataObjectsDelegate(self, queue: .main)
            output.metadataObjectTypes = [.qr]
            let preview = AVCaptureVideoPreviewLayer(session: session)
            preview.videoGravity = .resizeAspectFill
            preview.frame = view.bounds
            view.layer.addSublayer(preview)
        }

        override func viewDidLayoutSubviews() {
            super.viewDidLayoutSubviews()
            view.layer.sublayers?.first?.frame = view.bounds
        }

        override func viewWillAppear(_ animated: Bool) {
            super.viewWillAppear(animated)
            let session = session
            DispatchQueue.global(qos: .userInitiated).async { session.startRunning() }
        }

        override func viewWillDisappear(_ animated: Bool) {
            super.viewWillDisappear(animated)
            let session = session
            DispatchQueue.global(qos: .userInitiated).async { session.stopRunning() }
        }

        func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject],
                            from connection: AVCaptureConnection) {
            guard !delivered,
                  let text = (objects.first as? AVMetadataMachineReadableCodeObject)?.stringValue else { return }
            delivered = true
            onCode?(text)
        }
    }
}
