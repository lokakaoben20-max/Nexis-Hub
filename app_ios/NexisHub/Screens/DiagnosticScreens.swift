import SwiftUI

// Diagnostic offert ou payant (voir Data/Diagnostic.swift). Le serveur fixe
// le prix, garde l'argent et décide de ce qui est encore possible.

/// Capture de la CI : le constat déjà tapé.
enum DiagnosticDemo {
    static let findings = "diagnostic-findings"
}

extension ProviderRequest {
    /// L'écran qui suit une demande : proposer son diagnostic, ou le devis.
    var nextRoute: MissionRoute { quoteOpen ? .sendQuote(missionId) : .diagnosticPropose(missionId) }
}

extension AppModel {
    /// « Offert », « 5,00 USD », ou l'invitation à choisir.
    func diagnosticChoiceText(_ choice: DiagnosticChoice?) -> String {
        guard let choice else { return t("diagSettingNone") }
        switch choice {
        case .offered: return t("diagSettingFree")
        case .paid(let fee): return money(fee)
        }
    }
}

// MARK: - Client : comparer les propositions

struct DiagnosticOffersView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let missionId: Int
    @State private var mission: Mission?
    @State private var offers: [DiagnosticOffer]?
    /// L'offre gratuite à confirmer.
    @State private var confirming: DiagnosticOffer?
    @State private var busy = false

    var body: some View {
        Group {
            if let mission, let offers { content(mission, offers) } else { FlowLoading(label: app.t("diagOffersTitle")) }
        }
        .flowTitle(app.t("diagOffersTitle"), subtitle: mission.map(app.place))
        .liveRefresh {
            let readMission = try? await app.repository.mission(missionId)
            let readOffers = try? await app.repository.diagnosticOffers(missionId: missionId)
            withAnimation(.snappy) {
                if let readMission { mission = readMission }
                if let readOffers { offers = readOffers }
            }
        }
        .alert(app.t("diagChooseTitle", ["name": confirming?.firstName ?? ""]),
               isPresented: Binding(get: { confirming != nil }, set: { if !$0 { confirming = nil } }),
               presenting: confirming) { offer in
            Button(app.t("diagConfirm")) { Task { await choose(offer) } }
            Button(app.t("diagKeep"), role: .cancel) {}
        } message: { _ in
            Text(app.t("diagChooseText"))
        }
        .moneyScreen()
    }

    private func content(_ mission: Mission, _ offers: [DiagnosticOffer]) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                WrapLayout {
                    if let wanted = mission.wanted {
                        Pill(tone: .wait, systemImage: "calendar", text: wanted)
                    }
                    Pill(tone: .wait, systemImage: "mappin",
                         text: ([mission.commune] + [mission.detail].compactMap { $0 }).joined(separator: ", "))
                }
                Text(app.t("diagOffersIntro")).font(.body(14)).foregroundStyle(Nexis.muted).lineSpacing(3)
                ForEach(offers) { offer in
                    DiagnosticOfferCard(offer: offer) {
                        if offer.fee == nil {
                            confirming = offer
                        } else {
                            flow.push(.diagnosticPay(mission: missionId, offer: offer.id))
                        }
                    }
                    .disabled(busy)
                }
                if offers.isEmpty {
                    VStack(spacing: 8) {
                        Illustration.demandeEnvoyee.image(height: 200)
                        Text(app.t("diagOffersNone")).font(.title(20)).foregroundStyle(Nexis.ink)
                        Text(app.t("diagOffersNoneText")).font(.body(15)).foregroundStyle(Nexis.muted).lineSpacing(3)
                    }
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 8)
                }
                InfoNote(text: app.t("diagOffersNote"), systemImage: "lock.shield.fill")
            }
            .flowScreen()
        }
    }

    /// Une offre gratuite se choisit sans paiement, après confirmation.
    private func choose(_ offer: DiagnosticOffer) async {
        busy = true
        defer { busy = false }
        do {
            _ = try await app.repository.chooseDiagnostic(missionId: missionId, offerId: offer.id, mobileOperator: nil)
            app.dataChanged()
            flow.restart(at: .diagnosticFollow(missionId))
        } catch let refusal as NexisRefusal where refusal.code == "diagnostic_offer_closed" {
            app.dataChanged()
            flow.say(app.t("diagClosed"))
        } catch {
            flow.say(app.t("actionFailed"))
        }
    }
}

/// Une proposition : la personne, puis « Offert » ou son prix.
private struct DiagnosticOfferCard: View {
    @Environment(AppModel.self) private var app
    let offer: DiagnosticOffer
    let onChoose: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            PersonHeader(initials: offer.initials, color: offer.avatarColor, name: offer.providerName,
                         rating: offer.rating, reviews: offer.reviews) { EmptyView() }
            HStack {
                Text(app.t("diagTitle")).font(.body(14)).foregroundStyle(Nexis.muted)
                Spacer()
                Text(offer.fee.map(app.money) ?? app.t("diagFree"))
                    .font(.title(20, .semibold, relativeTo: .headline))
                    .foregroundStyle(offer.fee == nil ? Nexis.ok : Nexis.ink)
                    .monospacedDigit()
            }
            .accessibilityElement(children: .combine)
            Text(app.t("diagValidUntil", ["when": app.slot(offer.validUntil)]))
                .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
            Button(action: onChoose) { WideLabel(text: app.t("chooseProvider", ["name": offer.firstName])) }
                .nxProminentButton()
        }
        .nxCard()
    }
}

// MARK: - Client : payer

struct DiagnosticPayView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let missionId: Int
    let offerId: Int
    @State private var mission: Mission?
    @State private var offer: DiagnosticOffer?

    var body: some View {
        Group {
            if let mission, let offer, let fee = offer.fee {
                PayForm(mission: mission, line: "\(offer.providerName) · \(app.t("diagTitle"))", price: fee,
                        firstName: offer.firstName, note: app.t("diagPayNote", ["name": offer.firstName])) { chosen in
                    flow.push(.diagnosticPending(mission: missionId, offer: offerId, via: chosen))
                }
            } else {
                FlowLoading(label: app.t("payTitle"))
            }
        }
        .flowTitle(app.t("payTitle"))
        .task(id: app.revision) {
            guard let readMission = try? await app.repository.mission(missionId),
                  let offers = try? await app.repository.diagnosticOffers(missionId: missionId) else { return }
            guard let found = offers.first(where: { $0.id == offerId }) else {
                // Retirée, expirée ou déjà choisie : jamais de paiement pour
                // elle. Sous l'attente de l'opérateur, cet écran ne bouge pas.
                if flow.path.last == .diagnosticPay(mission: missionId, offer: offerId) {
                    flow.path.removeLast()
                    flow.say(app.t("diagClosed"))
                }
                return
            }
            mission = readMission
            offer = found
        }
        .moneyScreen()
    }
}

struct DiagnosticPendingView: View {
    @Environment(AppModel.self) private var app
    let missionId: Int
    let offerId: Int
    let mobileOperator: MobileOperator
    @State private var offer: DiagnosticOffer?

    var body: some View {
        let amount = offer?.fee.map(app.money) ?? ""
        PaymentWaiting(mobileOperator: mobileOperator, amount: amount, firstName: offer?.firstName ?? "",
                       securedText: app.t("diagPaidText", ["amount": amount])) {
            _ = try await app.repository.chooseDiagnostic(missionId: missionId, offerId: offerId,
                                                          mobileOperator: mobileOperator)
            return .diagnosticFollow(missionId)
        }
        .task {
            offer = (try? await app.repository.diagnosticOffers(missionId: missionId))?.first { $0.id == offerId }
        }
        .moneyScreen()
    }
}

// MARK: - Client : suivre le diagnostic

struct DiagnosticFollowView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let missionId: Int
    @State private var mission: Mission?
    @State private var booking: DiagnosticBooking?
    /// Ce que le client a demandé, figé à l'ouverture de la confirmation.
    @State private var ending: DiagnosticEnd?
    @State private var busy = false

    var body: some View {
        Group {
            if let mission, let booking { content(mission, booking) } else { FlowLoading(label: app.t("diagTitle")) }
        }
        .flowTitle(app.t("diagTitle"), subtitle: mission.map(app.place))
        .liveRefresh(every: 15) {
            let readMission = try? await app.repository.mission(missionId)
            let readBooking = (try? await app.repository.diagnosticBooking(missionId: missionId)) ?? nil
            withAnimation(.snappy) {
                if let readMission { mission = readMission }
                if let readBooking { booking = readBooking }
            }
        }
        .alert(app.t(ending == .stop ? "diagStopTitle" : "diagCancelTitle"),
               isPresented: Binding(get: { ending != nil }, set: { if !$0 { ending = nil } }),
               presenting: ending) { asked in
            Button(app.t("diagConfirm"), role: .destructive) { Task { await end(asked) } }
            Button(app.t("diagKeep"), role: .cancel) {}
        } message: { asked in
            Text(consequence(of: asked))
        }
        .moneyScreen()
    }

    private func consequence(of asked: DiagnosticEnd) -> String {
        let fee = booking?.offer.fee
        switch asked {
        case .cancel:
            guard let fee else { return app.t("diagCancelText") }
            return app.t("diagCancelPaidText", ["amount": app.money(fee)])
        case .stop:
            return app.t(fee == nil ? "diagStopText" : "diagStopPaidText")
        }
    }

    private func content(_ mission: Mission, _ booking: DiagnosticBooking) -> some View {
        let offer = booking.offer
        let closed = mission.status == .cancelled
        return ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                VStack(alignment: .leading, spacing: 12) {
                    PersonHeader(initials: offer.initials, color: offer.avatarColor, name: offer.providerName,
                                 rating: offer.rating, reviews: offer.reviews) {
                        RoundIconButton(systemImage: "phone.fill", label: app.t("callLabel")) {
                            flow.comingSoon = SheetTitle(app.t("callLabel"))
                        }
                        RoundIconButton(systemImage: "ellipsis.message.fill", label: app.t("messageLabel")) {
                            flow.comingSoon = SheetTitle(app.t("messageLabel"))
                        }
                    }
                    pricePill(booking, refunded: mission.payment == .refunded)
                }
                .nxCard(padding: 14)
                StepList(items: steps(booking)).nxCard()
                if let findings = booking.findings { FindingsCard(title: app.t("diagFindings"), text: findings) }
                if booking.money == .heldUntilDone, !closed {
                    InfoNote(text: app.t("diagPayNote", ["name": offer.firstName]), systemImage: "lock.shield.fill")
                }
            }
            .flowScreen()
        }
        .bottomActions {
            if mission.status == .quoted {
                Button { flow.push(.quotes(missionId)) } label: { WideLabel(text: app.t("diagSeeQuote")) }
                    .nxProminentButton()
                    .disabled(busy)
            }
            if !closed {
                let end = booking.possibleEnd
                Button { ending = end } label: {
                    Text(app.t(end == .cancel ? "diagCancel" : "diagStop")).font(.body(16, .semibold))
                }
                .buttonStyle(OutlineButtonStyle())
                .disabled(busy)
            }
        }
    }

    private func steps(_ booking: DiagnosticBooking) -> [StepItem] {
        let done = booking.doneAt != nil
        let reported = booking.reportedAt != nil
        return [
            StepItem(title: app.t("diagStepChosen"), sub: done ? nil : app.t("diagStepChosenSub"),
                     time: app.clock(booking.chosenAt), state: done ? .done : .now),
            StepItem(title: app.t("stepOnSite"), sub: done ? app.t("arrivalConfirmed") : nil,
                     time: booking.doneAt.map(app.clock), state: done ? (reported ? .done : .now) : .todo),
            StepItem(title: app.t("diagStepReport"), time: booking.reportedAt.map(app.clock),
                     state: reported ? .done : .todo),
        ]
    }

    /// Où est l'argent du diagnostic, côté client.
    @ViewBuilder
    private func pricePill(_ booking: DiagnosticBooking, refunded: Bool) -> some View {
        if let fee = booking.offer.fee {
            if refunded {
                PaymentPill(state: .refunded, text: "\(app.t("payRefunded")) · \(app.money(fee))")
            } else if booking.money == .paidOut {
                PaymentPill(state: .released, text: "\(app.t("diagPaidOut")) · \(app.money(fee))")
            } else {
                PaymentPill(state: .secured, text: app.t("securedAmount", ["amount": app.money(fee)]))
            }
        } else {
            Pill(tone: .ok, systemImage: "checkmark", text: app.t("diagFree"))
        }
    }

    /// Le serveur refuse si le diagnostic a avancé depuis : on relit, sans
    /// jamais faire l'autre action à la place.
    private func end(_ asked: DiagnosticEnd) async {
        busy = true
        defer { busy = false }
        do {
            _ = try await app.repository.endDiagnostic(missionId: missionId, end: asked)
            app.dataChanged()
            flow.restart(at: nil)
            flow.say(app.t(asked == .cancel ? "diagCancelled" : "diagStopped"))
        } catch let refusal as NexisRefusal where refusal.code == "diagnostic_state_changed" {
            app.dataChanged()
            flow.say(app.t("diagChanged"))
        } catch {
            app.dataChanged()
            flow.say(app.t("actionFailed"))
        }
    }
}

/// Le constat écrit par le prestataire.
struct FindingsCard: View {
    let title: String
    let text: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.body(15, .bold)).foregroundStyle(Nexis.ink)
            Text(text).font(.body(15)).foregroundStyle(Nexis.ink).lineSpacing(3)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .nxCard()
        .accessibilityElement(children: .combine)
    }
}

/// Au-dessus du devis qui suit un diagnostic : son constat, et le chemin
/// pour ne pas poursuivre.
struct DiagnosticReminder: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let missionId: Int
    let findings: String

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            FindingsCard(title: app.t("diagFindings"), text: findings)
            Button { flow.push(.diagnosticFollow(missionId)) } label: {
                Text(app.t("diagStop")).font(.body(15, .semibold)).foregroundStyle(Nexis.accent)
            }
            .buttonStyle(.plain)
        }
    }
}

// MARK: - Prestataire : réglage

struct DiagnosticSettingView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    @State private var loaded = false
    /// `nil` : rien de choisi encore.
    @State private var paid: Bool?
    @State private var fee = ""
    @State private var busy = false
    @FocusState private var writing: Bool

    var body: some View {
        Group {
            if loaded { form } else { FlowLoading(label: app.t("diagSetting")) }
        }
        .flowTitle(app.t("diagSetting"))
        .task(id: app.revision) {
            guard !loaded else { return }
            do {
                let choice = try await app.repository.diagnosticChoice()
                switch choice {
                case .offered?: paid = false
                case .paid(let price)?:
                    paid = true
                    fee = Self.dollars(price)
                case nil: paid = nil
                }
                loaded = true
            } catch is CancellationError {
                return
            } catch {
                // Pas lu : l'écran attend, il n'affiche jamais un réglage inventé.
                flow.say(app.t("actionFailed"))
            }
        }
    }

    /// « 5.50 » : le prix tel que le champ le relit.
    private static func dollars(_ money: Money) -> String {
        let cents = money.minorUnits % 100
        return "\(money.minorUnits / 100).\(cents < 10 ? "0" : "")\(cents)"
    }

    private var price: Money? {
        guard let typed = PriceInput.parse(fee, .usd), DiagnosticRules.allows(typed) else { return nil }
        return typed
    }

    private var choice: DiagnosticChoice? {
        guard let paid else { return nil }
        return paid ? price.map { DiagnosticChoice.paid($0) } : .offered
    }

    private var form: some View {
        let min = app.money(DiagnosticRules.minFee)
        return ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(app.t("diagSettingIntro")).font(.body(15)).foregroundStyle(Nexis.muted).lineSpacing(3)
                ChoiceRow(title: app.t("diagSettingFree"), subtitle: app.t("diagSettingFreeSub"),
                          selected: paid == false) { EmptyView() } action: { paid = false }
                    .disabled(busy)
                ChoiceRow(title: app.t("diagSettingPaid"), subtitle: app.t("diagSettingPaidSub", ["min": min]),
                          selected: paid == true) { EmptyView() } action: { paid = true }
                    .disabled(busy)
                if paid == true {
                    feeField(min)
                    InfoNote(text: app.t("diagSettingNote"), systemImage: "lock.shield.fill")
                }
                InfoNote(text: app.t("diagSettingKept"), systemImage: "clock.fill")
            }
            .flowScreen()
        }
        .scrollDismissesKeyboard(.interactively)
        .bottomActions {
            Button { Task { await save() } } label: { BusyLabel(text: app.t("diagSettingSave"), busy: busy) }
                .nxProminentButton()
                .disabled(choice == nil || busy)
        }
    }

    private func feeField(_ min: String) -> some View {
        let wrong = !fee.isEmpty && price == nil
        return VStack(alignment: .leading, spacing: 6) {
            Text(app.t("diagSettingFee")).font(.body(13, .semibold, relativeTo: .caption1)).foregroundStyle(Nexis.muted)
            HStack(spacing: 6) {
                TextField("0", text: $fee)
                    .font(.body(17, .semibold)).foregroundStyle(Nexis.ink)
                    .keyboardType(.decimalPad)
                    .focused($writing)
                    .disabled(busy)
                    .onChange(of: fee) { _, value in
                        let kept = PriceInput.typed(value, .usd)
                        if kept != value { fee = kept }
                    }
                    .accessibilityLabel(app.t("diagSettingFee"))
                Text("USD").font(.body(14, .semibold)).foregroundStyle(Nexis.muted)
            }
            .padding(14)
            .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous)
                .strokeBorder(wrong ? Nexis.danger : (writing ? Nexis.brand : Nexis.line), lineWidth: writing || wrong ? 2 : 1))
            Text(app.t(wrong ? "diagSettingFeeError" : "diagSettingRate", ["min": min]))
                .font(.body(13, relativeTo: .footnote)).foregroundStyle(wrong ? Nexis.danger : Nexis.muted)
        }
    }

    private func save() async {
        guard let choice else { return }
        busy = true
        writing = false
        do {
            try await app.repository.setDiagnosticChoice(choice)
            app.dataChanged()
            if !flow.path.isEmpty { flow.path.removeLast() }
            flow.say(app.t("diagSettingSaved"))
        } catch {
            busy = false
            flow.say(app.t("actionFailed"))
        }
    }
}

// MARK: - Prestataire : proposer

/// Les boutons d'une demande qui touche au diagnostic.
struct DiagnosticRequestButtons: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let request: ProviderRequest

    var body: some View {
        if let asked = request.diagnostic {
            if asked.needsFindings {
                quoteButton("diagJobWrite")
            } else {
                switch asked.policy {
                case .required:
                    Button(action: propose) { WideLabel(text: app.t("diagPropose")) }.nxProminentButton()
                case .optional:
                    quoteButton("sendAQuote")
                    Button(action: propose) { WideLabel(text: app.t("diagPropose")) }.nxSecondaryButton()
                case .none:
                    quoteButton("sendAQuote")
                }
            }
        }
    }

    private func propose() { flow.push(.diagnosticPropose(request.missionId)) }

    private func quoteButton(_ key: String) -> some View {
        Button { flow.push(.sendQuote(request.missionId)) } label: { WideLabel(text: app.t(key)) }
            .nxProminentButton()
    }
}

struct DiagnosticProposeView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let missionId: Int
    @State private var request: ProviderRequest?
    @State private var choice: DiagnosticChoice?
    /// Ce que le client paierait, calculé par le serveur.
    @State private var fee: Money?
    @State private var busy = false

    var body: some View {
        Group {
            if let request { content(request) } else { FlowLoading(label: app.t("diagPropose")) }
        }
        .flowTitle(app.t("diagPropose"),
                   subtitle: request.map { "\($0.service.name(app.language)) · \($0.commune)" })
        .task(id: app.revision) {
            guard !busy else { return }
            do {
                let read = try await app.repository.providerRequest(missionId: missionId)
                let setting = try await app.repository.diagnosticChoice()
                var amount: Money?
                if case .paid? = setting {
                    // Un prix payant sans son montant ne s'affiche jamais « offert ».
                    amount = try await app.repository.diagnosticFee(missionId: missionId)
                    guard amount != nil else { throw NexisRefusal(code: "unreadable_response") }
                }
                fee = amount
                choice = setting
                request = read
            } catch is CancellationError {
                return
            } catch {
                flow.say(app.t("actionFailed"))
            }
        }
    }

    private func content(_ request: ProviderRequest) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                VStack(alignment: .leading, spacing: 12) {
                    Text(request.description).font(.body(14.5)).foregroundStyle(Nexis.ink).lineSpacing(3)
                    WrapLayout {
                        Pill(tone: .wait, systemImage: "calendar", text: request.wanted)
                        Pill(tone: .wait, systemImage: "mappin", text: request.commune)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .nxCard()
                InfoNote(text: app.t(request.diagnostic?.policy == .required ? "diagProposeRequired" : "diagProposeOptional"),
                         systemImage: "magnifyingglass")
                Text(app.t("diagYours"))
                    .font(.body(16, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink).padding(.top, 4)
                HStack(spacing: 12) {
                    setting
                    Spacer(minLength: 8)
                    Button { flow.push(.diagnosticSetting) } label: {
                        Text(app.t("diagChangeSetting")).font(.body(15, .semibold)).foregroundStyle(Nexis.accent)
                    }
                    .buttonStyle(.plain)
                    .disabled(busy)
                }
                .nxCard()
                InfoNote(text: app.t("diagProposeNote"), kind: .violet, systemImage: "clock.fill")
            }
            .flowScreen()
        }
        .bottomActions {
            Button { Task { await propose() } } label: { BusyLabel(text: app.t("diagPropose"), busy: busy) }
                .nxProminentButton()
                .disabled(choice == nil || request.waitsForClient || busy)
        }
    }

    @ViewBuilder
    private var setting: some View {
        if choice == nil {
            Text(app.t("diagProposeNeedsSetting")).font(.body(15)).foregroundStyle(Nexis.ink)
        } else if let fee {
            VStack(alignment: .leading, spacing: 3) {
                Text(app.money(fee)).font(.title(20, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink)
                    .monospacedDigit()
                Text(app.diagnosticChoiceText(choice))
                    .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
            }
        } else {
            Text(app.t("diagFree")).font(.title(20, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ok)
        }
    }

    private func propose() async {
        busy = true
        do {
            try await app.repository.offerDiagnostic(missionId: missionId)
            app.dataChanged()
            if !flow.path.isEmpty { flow.path.removeLast() }
            flow.say(app.t("diagProposeSent"))
        } catch {
            busy = false
            flow.say(app.t("actionFailed"))
        }
    }
}

// MARK: - Prestataire : le diagnostic à faire

/// Le prix d'un diagnostic et où il est, sur la mission du prestataire.
struct DiagnosticPricePill: View {
    @Environment(AppModel.self) private var app
    let diagnostic: JobDiagnostic
    var detailed = false

    var body: some View {
        if let fee = diagnostic.fee {
            if diagnostic.paidOut, detailed {
                InfoNote(text: app.t("diagJobPaidOut", ["amount": app.money(fee)]), systemImage: "checkmark.circle.fill")
            } else if diagnostic.paidOut {
                PaymentPill(state: .released, text: app.money(fee))
            } else {
                PaymentPill(state: .secured,
                            text: detailed ? app.t("securedAmount", ["amount": app.money(fee)]) : app.money(fee))
            }
        } else {
            Pill(tone: .ok, systemImage: "checkmark", text: app.t("diagFree"))
        }
    }
}

/// Le champ du constat, au-dessus des lignes du premier devis.
struct FindingsField: View {
    @Environment(AppModel.self) private var app
    @Binding var text: String
    @FocusState private var writing: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(app.t("diagWrite")).font(.body(16, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink)
            TextField(app.t("diagWriteHint"), text: $text, axis: .vertical)
                .font(.body(15)).foregroundStyle(Nexis.ink)
                .lineLimit(4...10)
                .focused($writing)
                .padding(14)
                .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous)
                    .strokeBorder(writing ? Nexis.brand : Nexis.line, lineWidth: writing ? 2 : 1))
                .onChange(of: text) { _, value in
                    let limit = DiagnosticRules.findingsLength.upperBound
                    if value.count > limit { text = String(value.prefix(limit)) }
                }
                .accessibilityLabel(app.t("diagWrite"))
            Text(app.t("diagWriteNote")).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
        }
    }
}
