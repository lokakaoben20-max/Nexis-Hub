import SwiftUI

// Espace prestataire, repris des écrans Flutter
// (app_mobile/lib/screens/provider) : accueil « En service », demandes,
// envoi d'un devis et déroulé d'une mission payée.

// MARK: - Prix tapé

enum PriceInput {
    /// Lit le prix tapé : des francs entiers, ou des dollars avec au plus
    /// deux décimales. Rien de lisible ou zéro : pas de prix. Même règle que
    /// l'app Flutter (`parsePrice`) ; le serveur revérifie.
    static func parse(_ text: String, _ currency: Currency) -> Money? {
        let clean = text.filter { !$0.isWhitespace }.replacingOccurrences(of: ",", with: ".")
        guard !clean.isEmpty else { return nil }
        switch currency {
        case .cdf:
            guard clean.count <= 9, clean.allSatisfy(\.isASCIIDigit), let value = Int(clean), value > 0 else { return nil }
            return Money(value, .cdf)
        case .usd:
            let parts = clean.split(separator: ".", omittingEmptySubsequences: false)
            guard (1...2).contains(parts.count),
                  (1...7).contains(parts[0].count), parts[0].allSatisfy(\.isASCIIDigit) else { return nil }
            var cents = Int(parts[0])! * 100
            if parts.count == 2 {
                let decimals = parts[1]
                guard (1...2).contains(decimals.count), decimals.allSatisfy(\.isASCIIDigit) else { return nil }
                cents += Int(decimals.padding(toLength: 2, withPad: "0", startingAt: 0))!
            }
            return cents > 0 ? Money(cents, .usd) : nil
        }
    }

    /// Ce que le champ garde pendant la frappe : les francs groupés par
    /// milliers (« 25 000 »), les dollars avec leur virgule.
    static func typed(_ text: String, _ currency: Currency) -> String {
        switch currency {
        case .cdf:
            let digits = String(text.filter(\.isASCIIDigit).prefix(9))
            var grouped = ""
            for (index, digit) in digits.enumerated() {
                if index > 0, (digits.count - index) % 3 == 0 { grouped.append(" ") }
                grouped.append(digit)
            }
            return grouped
        case .usd:
            return String(text.filter { $0.isASCIIDigit || $0 == "." || $0 == "," }.prefix(10))
        }
    }
}

private extension Character {
    var isASCIIDigit: Bool { isASCII && isNumber }
}

// MARK: - Client / Prestataire

/// Passe de l'espace client à l'espace prestataire (même compte).
struct SpaceSwitch: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        NexisChoix(app.t("spaceProvider"), selection: Binding(
            get: { app.providerSpace },
            set: { if $0 { app.openProviderSpace() } else { app.openClientSpace() } }), options: [(false, app.t("spaceClient")), (true, app.t("spaceProvider"))])
    }
}

extension AppModel {
    /// « Limete et Gombe », « Limete, Gombe et Ngaliema ».
    func communesList(_ communes: [String]) -> String {
        guard let last = communes.last else { return "" }
        guard communes.count > 1 else { return last }
        return t("andList", ["head": communes.dropLast().joined(separator: ", "), "last": last])
    }

    func requestAge(_ date: Date) -> String {
        let minutes = max(0, Int(Date.now.timeIntervalSince(date) / 60))
        if minutes < 60 { return t("minutesAgo", ["count": String(minutes)]) }
        return t("hoursAgo", ["count": String(minutes / 60)])
    }

    func jobStatus(_ job: ProviderJob) -> String {
        let name = job.clientFirstName
        if job.diagnostic != nil {
            if job.steps[.finished] != nil { return t("diagJobSent") }
            if job.steps[.arrived] != nil { return t("diagJobReport") }
            if job.steps[.leftHome] == nil { return t("diagJobToDo") }
        }
        if job.releasedAt != nil { return t("jobReleasedTitle") }
        if job.steps[.finished] != nil { return t("jobWaitingClient", ["name": name]) }
        if job.steps[.arrived] != nil { return t("jobOnSite") }
        if job.arrivalSignaled { return t("jobArrivalPending", ["name": name]) }
        if job.steps[.leftHome] != nil { return t("jobOnTheWay") }
        return t("jobToStart")
    }
}

// MARK: - 11. Accueil prestataire

struct ProviderHomeView: View {
    @Environment(AppModel.self) private var app
    let onTab: (AppTab) -> Void
    @State private var flow = MissionFlow()
    @State private var home: ProviderHome?
    @State private var profile: Profile?
    @State private var saving = false
    @State private var pausing = false
    @State private var notifications: NotificationPage = .empty
    @State private var showingNotifications = false

    var body: some View {
        NavigationStack(path: $flow.path) {
            Group {
                if let home { content(home) } else { FlowLoading(label: app.t("spaceProvider")) }
            }
            .background(Nexis.bg)
            // Le signe « En service » à la place de l'interrupteur (choix de
            // Ben du 2026-12-23) : il ouvre la fenêtre de pause.
            .greetingHeader(greeting) {
                // La cloche, comme sur l'accueil du client (choix de Ben du 2026-12-25).
                if app.has(.bell) {
                    HeaderIconButton(systemImage: "bell", label: app.t("notifications"),
                                     dot: notifications.unreadCount > 0) {
                        showingNotifications = true
                    }
                }
                ProfileSwitchAvatar(serviceDot: home.map { serviceDotColor($0.inService) })
            }
            .navigationDestination(isPresented: $showingNotifications) {
                NotificationsView(page: $notifications)
            }
            .onChange(of: showingNotifications) { app.notificationsOpen = showingNotifications }
            .sheet(isPresented: $pausing) {
                ServicePauseSheet(inService: home?.inService ?? true, communes: home?.communes ?? []) {
                    app.requestedTab = .profile
                    app.settingsOpen = true
                }
            }
            .missionDestinations()
        }
        .missionFlow(flow, tab: .home)
        .task(id: app.revision) {
            await app.resumeServiceIfPauseEnded()
            home = try? await app.repository.providerHome()
            profile = try? await app.repository.profile()
            if app.has(.bell), let page = try? await app.repository.notifications(before: nil) { notifications = page }
        }
        // La pause s'ouvre depuis la roue (« Faire une pause »).
        .onChange(of: app.servicePauseOpen) { if app.servicePauseOpen { app.servicePauseOpen = false; pausing = true } }
        .onAppear { if app.servicePauseOpen { app.servicePauseOpen = false; pausing = true } }
        .onAppear {
            if let routes = MissionRoute.forCapture(app.capture), flow.path.isEmpty,
               MissionRoute.providerCaptures.contains(app.capture ?? "") {
                flow.path = routes
            }
        }
    }

    private func serviceDotColor(_ inService: Bool) -> Color {
        if inService { return Nexis.ok }
        return app.servicePausedUntil != nil ? Nexis.wait : Color(hex: 0xA9B3C2)
    }

    private var greeting: String {
        guard let profile else { return "NexisHub" }
        let hour = Calendar.current.component(.hour, from: .now)
        return app.t(hour < 12 ? "helloHome" : "eveningHome", ["name": profile.firstName])
    }

    private func content(_ home: ProviderHome) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                moneyCard(home)
                HStack(alignment: .firstTextBaseline) {
                    Text(app.t("newRequests")).font(.title(18)).foregroundStyle(Nexis.ink)
                    Spacer()
                    Button(app.t("seeAll")) { onTab(.missions) }
                        .font(.body(14, .semibold))
                        .tint(Nexis.accent)
                }
                .padding(.top, 6)
                if !home.inService {
                    InfoNote(text: app.t("offServiceHint"))
                } else if home.requests.isEmpty {
                    EmptyLine(text: app.t("noRequests"))
                } else {
                    ForEach(home.requests) { request in RequestCard(request: request) }
                }
                if !home.jobs.isEmpty {
                    Text(app.t("jobsInProgress")).font(.title(18)).foregroundStyle(Nexis.ink).padding(.top, 6)
                    ForEach(home.jobs) { job in JobCard(job: job) }
                }
            }
            .padding(.horizontal, 18)
            .padding(.bottom, 24)
        }
    }

    private func moneyCard(_ home: ProviderHome) -> some View {
        // Solde sur la carte bleu Nexis, comme le client (maquette « Nexis en
        // bleu », choix de Ben du 2026-12-25).
        VStack(alignment: .leading, spacing: 6) {
            Text("\(app.t("available")) · \(home.available.currency == .cdf ? "FC" : "USD")")
                .font(.body(13, relativeTo: .footnote)).foregroundStyle(Color.white.opacity(0.85))
            Text(app.amountsHidden ? "•••" : app.money(home.available))
                .font(.title(30, relativeTo: .largeTitle))
                .foregroundStyle(.white)
                .monospacedDigit()
                .minimumScaleFactor(0.6)
                .lineLimit(1)
            Label(app.t("securedUntilConfirm", ["amount": app.amountsHidden ? "•••" : app.money(home.secured)]),
                  systemImage: "lock.fill")
                .font(.body(13, .semibold, relativeTo: .footnote))
                .foregroundStyle(.white)
                .padding(.horizontal, 12).padding(.vertical, 10)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Color.white.opacity(0.16), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                .padding(.top, 6)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(16)
        .background(Nexis.brandGradient, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .accessibilityElement(children: .combine)
    }
}

private struct EmptyLine: View {
    let text: String

    var body: some View {
        Text(text)
            .font(.body(14.5)).foregroundStyle(Nexis.muted)
            .multilineTextAlignment(.center)
            .frame(maxWidth: .infinity)
            .padding(16)
    }
}

// MARK: - Missions côté prestataire

struct ProviderMissionsView: View {
    @Environment(AppModel.self) private var app
    @State private var flow = MissionFlow()
    @State private var home: ProviderHome?

    var body: some View {
        NavigationStack(path: $flow.path) {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if let home {
                        if home.jobs.isEmpty && home.requests.isEmpty {
                            Illustration.rienIci.image(height: 170)
                                .frame(maxWidth: .infinity).padding(.top, 8)
                        }
                        Text(app.t("jobsInProgress")).font(.title(18)).foregroundStyle(Nexis.ink)
                        if home.jobs.isEmpty { EmptyLine(text: app.t("noMissions")) }
                        ForEach(home.jobs) { job in JobCard(job: job) }
                        Text(app.t("newRequests")).font(.title(18)).foregroundStyle(Nexis.ink).padding(.top, 6)
                        if home.requests.isEmpty { EmptyLine(text: app.t("noRequests")) }
                        ForEach(home.requests) { request in RequestCard(request: request) }
                    }
                }
                .padding(.horizontal, 18)
                .padding(.bottom, 24)
            }
            .background(Nexis.bg)
            .greetingHeader(app.t("myMissions"))
            .missionDestinations()
        }
        .missionFlow(flow, tab: .missions)
        .task(id: app.revision) { home = try? await app.repository.providerHome() }
    }
}

// MARK: - Cartes

/// Une demande de client : « Nouveau » et le bouton « Envoyer un devis » les
/// dix premières minutes, l'âge ensuite.
struct RequestCard: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let request: ProviderRequest

    var body: some View {
        let fresh = Date.now.timeIntervalSince(request.receivedAt) < 600 && !request.quoted
        let open = !request.quoted && !request.waitsForClient
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 12) {
                ServiceTile(request.service, size: 44)
                VStack(alignment: .leading, spacing: 3) {
                    Text("\(request.service.name(app.language)) · \(request.commune)")
                        .font(.body(15.5, .bold)).foregroundStyle(Nexis.ink).lineLimit(1)
                    Text(request.summary)
                        .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted).lineLimit(1)
                }
                Spacer(minLength: 8)
                if request.quoted {
                    Pill(tone: .ok, systemImage: "checkmark", text: app.t("quoteSentPill"))
                } else if request.waitsForClient {
                    Pill(tone: .ok, systemImage: "checkmark", text: app.t("diagProposed"))
                } else if fresh {
                    // Nouveau : un petit point rouge, sans le mot (choix de Ben du 2026-12-25).
                    Circle().fill(Nexis.danger)
                        .frame(width: 12, height: 12)
                        .accessibilityLabel(app.t("newPill"))
                } else {
                    Pill(tone: .wait, systemImage: "clock", text: app.requestAge(request.receivedAt))
                }
            }
            if request.diagnostic != nil {
                if open { DiagnosticRequestButtons(request: request) }
            } else if fresh {
                Button { flow.push(.sendQuote(request.missionId)) } label: { WideLabel(text: app.t("sendAQuote")) }
                    .nxProminentButton()
            }
            if request.quoted, request.sentQuote != nil {
                Button { flow.push(.sendQuote(request.missionId)) } label: { WideLabel(text: app.t("quoteRevise")) }
                    .nxSecondaryButton()
            }
        }
        .nxCard(padding: 14)
        .contentShape(Rectangle())
        .onTapGesture { if open { flow.push(request.nextRoute) } }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(open ? .isButton : [])
    }
}

/// Une mission payée, côté prestataire : où elle en est.
struct JobCard: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let job: ProviderJob

    /// Diagnostic à faire : son prix (ou « Offert »), pas celui d'un travail.
    private var priceText: String {
        if let diagnostic = job.diagnostic {
            guard let fee = diagnostic.fee else { return app.t("diagFree") }
            return app.amountsHidden ? "•••" : app.money(fee)
        }
        return app.amountsHidden ? "•••" : app.money(job.amount)
    }

    var body: some View {
        Button { flow.push(.job(job.missionId)) } label: {
            // Le prix dans un bloc bleu plein à gauche, comme Winix (choix de
            // Ben du 2026-12-25).
            HStack(spacing: 10) {
                Text(priceText)
                    .font(.body(14, .heavy, relativeTo: .subheadline))
                    .foregroundStyle(.white)
                    .monospacedDigit()
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                    .padding(.horizontal, 10)
                    .frame(minWidth: 92, minHeight: 46)
                    .background(Nexis.brand, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                ServiceTile(job.service, size: 38)
                VStack(alignment: .leading, spacing: 1) {
                    Text("\(job.service.name(app.language)) · \(job.commune)")
                        .font(.body(15, .bold)).foregroundStyle(Nexis.ink).lineLimit(1)
                    Text(app.jobStatus(job))
                        .font(.body(13, .medium, relativeTo: .footnote)).foregroundStyle(Nexis.muted).lineLimit(1)
                }
                Spacer(minLength: 0)
            }
            .nxCard(padding: 6)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

// MARK: - 12. Envoyer un devis

/// Capture de la CI : l'écran « Vérifiez votre devis », trois lignes déjà
/// tapées.
enum QuoteCheckDemo {
    static let capture = "quote-check"
}

/// Une ligne en cours de saisie : textes tels que tapés.
private struct LineInput: Identifiable, Hashable {
    let id = UUID()
    var description = ""
    var quantity = ""
    var price = ""
}

/// Créer ou corriger un devis en lignes, puis le vérifier avec le serveur
/// avant de l'envoyer. L'app n'additionne jamais : « Vérifier le devis »
/// demande les totaux, la commission et le net au serveur.
struct SendQuoteView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let missionId: Int
    @State private var request: ProviderRequest?
    @State private var lines: [LineInput] = [LineInput()]
    @State private var currency: Currency = .cdf
    @State private var slot: Date?
    @State private var custom: Date?
    @State private var pickingOther = false
    @State private var otherChoice = Date.now.addingTimeInterval(3600)
    @State private var busy = false
    /// Le devis calculé par le serveur : l'écran passe en « Vérifiez ».
    @State private var preview: QuotePreview?
    /// Le devis envoyé a déjà rempli les champs (correction).
    @State private var filled = false
    /// Le constat, demandé avec le premier devis après un diagnostic.
    @State private var findings = ""
    @FocusState private var focused: UUID?

    var body: some View { moneyContent.moneyScreen() }

    private var revising: Bool { request?.sentQuote != nil }

    @ViewBuilder private var moneyContent: some View {
        Group {
            if let request {
                if let preview { review(request, preview) } else { editor(request) }
            } else {
                FlowLoading(label: app.t("sendAQuote"))
            }
        }
        .flowTitle(preview != nil ? app.t("quoteCheckTitle") : app.t(revising ? "quoteRevise" : "sendAQuote"),
                   subtitle: request.map { "\($0.service.name(app.language)) · \($0.commune)" })
        .task(id: app.revision) {
            guard !busy, let read = try? await app.repository.providerRequest(missionId: missionId) else { return }
            request = read
            if !filled { fill(from: read) }
        }
        .sheet(isPresented: $pickingOther) { otherSlotSheet }
    }

    /// Une correction repart du devis envoyé ; la capture de la CI part de
    /// trois lignes déjà tapées.
    private func fill(from request: ProviderRequest) {
        filled = true
        if let sent = request.sentQuote {
            currency = sent.draft.currency
            lines = sent.draft.lines.map {
                LineInput(description: $0.description,
                          quantity: QuantityInput.field($0.quantityHundredths, app.language),
                          price: PriceInput.typed(Self.plain($0.unitPrice), $0.unitPrice.currency))
            }
            custom = request.slotChoices.contains(sent.draft.slot) ? nil : sent.draft.slot
            slot = sent.draft.slot
        } else if app.capture == QuoteCheckDemo.capture {
            lines = [
                LineInput(description: "Main d'œuvre, 3 pièces", price: "18 000"),
                LineInput(description: "Produits d'entretien", quantity: "2", price: "2 500"),
                LineInput(description: "Déplacement", price: "2 000"),
            ]
            slot = request.slotChoices.first
            Task { await check() }
        } else if app.capture == DiagnosticDemo.findings {
            findings = "Le disjoncteur du salon est grillé et deux prises ont chauffé. Il faut les remplacer et refaire le raccord."
        }
    }

    /// Le prix tel qu'on le tape : « 18000 », « 12,5 ».
    private static func plain(_ money: Money) -> String {
        switch money.currency {
        case .cdf: return String(money.minorUnits)
        case .usd:
            let cents = money.minorUnits % 100
            return cents == 0 ? String(money.minorUnits / 100)
                              : "\(money.minorUnits / 100),\(cents < 10 ? "0" : "")\(cents)"
        }
    }

    /// Les lignes lisibles, ou nil si l'une d'elles ne l'est pas encore.
    private var draftLines: [QuoteDraftLine]? {
        var out: [QuoteDraftLine] = []
        for line in lines {
            let description = line.description.trimmingCharacters(in: .whitespacesAndNewlines)
            guard QuoteRules.descriptionLength.contains(description.count),
                  let quantity = QuantityInput.parse(line.quantity),
                  let price = PriceInput.parse(line.price, currency) else { return nil }
            out.append(QuoteDraftLine(description: description, quantityHundredths: quantity, unitPrice: price))
        }
        return out.isEmpty ? nil : out
    }

    private func editor(_ request: ProviderRequest) -> some View {
        let ready = draft != nil && request.quoteOpen && (!request.quoted || revising)
        let slots = request.slotChoices + [custom].compactMap { $0 }
        return ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                VStack(alignment: .leading, spacing: 12) {
                    Text(request.description)
                        .font(.body(14.5)).foregroundStyle(Nexis.ink).lineSpacing(3)
                    if request.photos > 0 {
                        HStack(spacing: 8) {
                            ForEach(0..<min(request.photos, 3), id: \.self) { _ in
                                PhotoSlot(systemImage: "photo", label: app.plural("photosCount", count: request.photos)) {
                                    flow.comingSoon = SheetTitle(app.plural("photosCount", count: request.photos))
                                }
                            }
                        }
                    }
                    WrapLayout {
                        Pill(tone: .wait, systemImage: "calendar", text: request.wanted)
                        Pill(tone: .wait, systemImage: "mappin", text: request.commune)
                    }
                }
                .nxCard()
                if revising {
                    InfoNote(text: app.t("quoteReviseNote"), kind: .violet, systemImage: "pencil.circle.fill")
                }
                if request.diagnostic?.needsFindings == true {
                    FindingsField(text: $findings).disabled(busy)
                }
                HStack {
                    Text(app.t("yourPrice")).font(.body(16, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink)
                    Spacer()
                    Menu {
                        // Changer de devise efface les prix tapés : ils ne
                        // valent pas la même chose.
                        Picker(app.t("changeCurrency"), selection: Binding(
                            get: { currency },
                            set: { value in
                                guard value != currency else { return }
                                currency = value
                                lines = lines.map { var line = $0; line.price = ""; return line }
                            })) {
                            Text("FC").tag(Currency.cdf)
                            Text("USD").tag(Currency.usd)
                        }
                    } label: {
                        HStack(spacing: 3) {
                            Text(currency == .cdf ? "FC" : "USD").font(.body(15, .semibold))
                            Image(systemName: "chevron.down").font(.system(size: 11, weight: .semibold))
                        }
                        .foregroundStyle(Nexis.accent)
                        .padding(6)
                    }
                    .accessibilityLabel(app.t("quoteCurrency"))
                    .disabled(busy)
                }
                .padding(.top, 4)
                Text(app.t("quoteLinesIntro"))
                    .font(.body(13.5, relativeTo: .footnote)).foregroundStyle(Nexis.muted).lineSpacing(2)
                ForEach(Array(lines.enumerated()), id: \.element.id) { index, _ in
                    lineEditor(index)
                }
                if lines.count < QuoteRules.maxLines {
                    Button {
                        let added = LineInput()
                        lines.append(added)
                        focused = added.id
                    } label: {
                        Label(app.t("quoteAddLine"), systemImage: "plus.circle.fill")
                            .font(.body(15, .semibold)).foregroundStyle(Nexis.accent)
                    }
                    .buttonStyle(.plain)
                    .disabled(busy)
                } else {
                    Text(app.t("quoteLinesMax")).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                }
                Text(app.t("yourSlot")).font(.body(16, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink)
                    .padding(.top, 4)
                WrapLayout {
                    ForEach(slots, id: \.self) { choice in
                        SlotChip(label: app.slot(choice, capital: true), selected: slot == choice) { slot = choice }
                            .disabled(busy)
                    }
                    SlotChip(label: app.t("otherSlot"), selected: false) { pickingOther = true }
                        .disabled(busy)
                }
            }
            .flowScreen()
        }
        .scrollDismissesKeyboard(.interactively)
        .bottomActions {
            Button { Task { await check() } } label: {
                BusyLabel(text: app.t("quoteCheck"), busy: busy)
            }
            .nxProminentButton()
            .disabled(!ready || busy)
        }
    }

    private func lineEditor(_ index: Int) -> some View {
        let id = lines[index].id
        return VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text(app.t("quoteLineTitle", ["number": String(index + 1)]))
                    .font(.body(13, .semibold, relativeTo: .caption1)).foregroundStyle(Nexis.muted)
                Spacer()
                if lines.count > 1 {
                    Button { lines.removeAll { $0.id == id } } label: {
                        Image(systemName: "trash").font(.system(size: 14, weight: .semibold)).foregroundStyle(Nexis.muted)
                            .padding(4)
                    }
                    .buttonStyle(.plain)
                    .disabled(busy)
                    .accessibilityLabel(app.t("quoteLineRemove", ["number": String(index + 1)]))
                }
            }
            TextField(app.t("quoteLineDescriptionHint"), text: $lines[index].description, axis: .vertical)
                .font(.body(15)).foregroundStyle(Nexis.ink)
                .lineLimit(1...3)
                .focused($focused, equals: id)
                .disabled(busy)
                .onChange(of: lines[index].description) { _, value in
                    if value.count > QuoteRules.descriptionLength.upperBound {
                        lines[index].description = String(value.prefix(QuoteRules.descriptionLength.upperBound))
                    }
                }
                .accessibilityLabel(app.t("quoteLineDescription"))
            HStack(spacing: 10) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(app.t("quoteLineQuantity")).font(.body(11.5, .semibold, relativeTo: .caption2)).foregroundStyle(Nexis.muted)
                    TextField("1", text: $lines[index].quantity)
                        .font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                        .keyboardType(.decimalPad)
                        .disabled(busy)
                        .onChange(of: lines[index].quantity) { _, value in
                            let kept = QuantityInput.typed(value)
                            if kept != value { lines[index].quantity = kept }
                        }
                        .accessibilityLabel(app.t("quoteLineQuantity"))
                }
                .frame(width: 80, alignment: .leading)
                VStack(alignment: .leading, spacing: 2) {
                    Text(app.t("quoteLineUnitPrice")).font(.body(11.5, .semibold, relativeTo: .caption2)).foregroundStyle(Nexis.muted)
                    HStack(spacing: 4) {
                        TextField("0", text: $lines[index].price)
                            .font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                            .keyboardType(currency == .cdf ? .numberPad : .decimalPad)
                            .disabled(busy)
                            .onChange(of: lines[index].price) { _, value in
                                let kept = PriceInput.typed(value, currency)
                                if kept != value { lines[index].price = kept }
                            }
                            .accessibilityLabel(app.t("quoteLineUnitPrice"))
                        Text(currency == .cdf ? "FC" : "USD").font(.body(13.5, .semibold)).foregroundStyle(Nexis.muted)
                    }
                }
            }
        }
        .padding(14)
        .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous)
            .strokeBorder(focused == id ? Nexis.brand : Nexis.line, lineWidth: focused == id ? 2 : 1))
    }

    private func review(_ request: ProviderRequest, _ preview: QuotePreview) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if request.diagnostic?.needsFindings == true {
                    FindingsCard(title: app.t("diagWrite"), text: DiagnosticRules.findings(findings) ?? "")
                }
                QuoteLinesList(lines: preview.lines, total: preview.total, totalLabel: app.t("quoteTotalClient"))
                    .nxCard()
                VStack(spacing: 10) {
                    HStack {
                        Text(app.t("quoteCommission")).font(.body(14)).foregroundStyle(Nexis.muted)
                        Spacer()
                        Text(app.money(preview.commission)).font(.body(14)).foregroundStyle(Nexis.muted).monospacedDigit()
                    }
                    .accessibilityElement(children: .combine)
                    HStack {
                        Text(app.t("quoteNet")).font(.body(15, .bold)).foregroundStyle(Nexis.ink)
                        Spacer()
                        Text(app.money(preview.net))
                            .font(.title(18, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ok).monospacedDigit()
                    }
                    .accessibilityElement(children: .combine)
                    if let slot {
                        HStack {
                            Text(app.t("yourSlot")).font(.body(14)).foregroundStyle(Nexis.muted)
                            Spacer()
                            Text(app.slot(slot, capital: true)).font(.body(14, .semibold)).foregroundStyle(Nexis.ink)
                        }
                        .accessibilityElement(children: .combine)
                    }
                }
                .nxCard()
                InfoNote(text: app.t("quoteMaterialWarning", ["net": app.money(preview.net)]),
                         kind: .violet, systemImage: "shippingbox.fill")
                InfoNote(text: app.t("quoteValidity"), systemImage: "clock.fill")
            }
            .flowScreen()
        }
        .bottomActions {
            Button { Task { await send() } } label: {
                BusyLabel(text: app.t(revising ? "quoteSendRevision" : "sendTheQuote"), busy: busy)
            }
            .nxProminentButton()
            .disabled(busy)
            Button { self.preview = nil } label: { WideLabel(text: app.t("quoteEdit")) }
                .nxSecondaryButton()
                .disabled(busy)
        }
    }

    private var otherSlotSheet: some View {
        NavigationStack {
            DatePicker(app.t("otherSlot"), selection: $otherChoice,
                       in: Date.now...Date.now.addingTimeInterval(60 * 86_400),
                       displayedComponents: [.date, .hourAndMinute])
                .datePickerStyle(.graphical)
                .environment(\.locale, app.locale)
                .tint(Nexis.brand)
                .padding()
                .navigationTitle(app.t("yourSlot"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(app.t("close")) { pickingOther = false }
                    }
                    ToolbarItem(placement: .confirmationAction) {
                        Button(app.t("confirmCode")) {
                            if otherChoice > .now {
                                custom = otherChoice
                                slot = otherChoice
                            }
                            pickingOther = false
                        }
                    }
                }
        }
        .presentationDetents([.large])
        .nexisSheet()
    }

    private var draft: QuoteDraft? {
        guard let lines = draftLines, let slot else { return nil }
        guard request?.diagnostic?.needsFindings == true else {
            return QuoteDraft(currency: currency, lines: lines, slot: slot)
        }
        guard let report = DiagnosticRules.findings(findings) else { return nil }
        return QuoteDraft(currency: currency, lines: lines, slot: slot, findings: report)
    }

    /// « Vérifier le devis » : le serveur calcule, l'app montre.
    private func check() async {
        guard let draft else { return }
        busy = true
        focused = nil
        do {
            preview = try await app.repository.previewQuote(missionId: missionId, draft: draft)
        } catch {
            flow.say(app.t("quoteCheckFailed"))
        }
        busy = false
    }

    private func send() async {
        guard let draft else { return }
        busy = true
        do {
            if revising {
                try await app.repository.reviseQuote(missionId: missionId, draft: draft)
            } else {
                try await app.repository.sendQuote(missionId: missionId, draft: draft)
            }
            app.dataChanged()
            if !flow.path.isEmpty { flow.path.removeLast() }
            flow.say(app.t(revising ? "quoteRevisedToast" : "quoteSentToast"))
        } catch {
            busy = false
            flow.say(app.t("quoteFailed"))
        }
    }
}

private struct SlotChip: View {
    let label: String
    let selected: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(label)
                .font(.body(14, .semibold, relativeTo: .subheadline))
                .foregroundStyle(selected ? Nexis.accent : Nexis.ink)
                .padding(.horizontal, 13).padding(.vertical, 9)
                .background(selected ? Nexis.soft : Nexis.surface,
                            in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .strokeBorder(selected ? Nexis.brand : Nexis.line, lineWidth: selected ? 1.5 : 1))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

// MARK: - 13. Mission côté prestataire

/// L'arrivée suit la règle du serveur : « Je suis arrivé » ne confirme rien
/// seul. Le client confirme sur son téléphone, ou le prestataire tape son
/// code de présence (cinq essais au plus).
struct ProviderJobView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    let missionId: Int
    @State private var job: ProviderJob?
    @State private var busy = false
    @State private var code = ""
    @State private var codeError: String?
    @State private var codePhase = PresenceCodeBoxes.Phase.idle
    /// Vibrations de réussite : seulement quand l'écran, déjà ouvert, reçoit
    /// du serveur le nouvel état (jamais à l'ouverture d'une mission déjà
    /// terminée).
    @State private var finishedTick = 0
    @State private var releasedTick = 0

    var body: some View {
        Group {
            if let job { content(job) } else { FlowLoading(label: app.t("jobTitle")) }
        }
        .flowTitle(app.t("jobTitle"), subtitle: job.map { "\($0.service.name(app.language)) · \($0.commune)" })
        .onAppear {
            // Capture de la CI : deux chiffres déjà tapés.
            if app.capture == "job-code", code.isEmpty { code = "25" }
        }
        .task(id: app.revision) {
            guard let loaded = try? await app.repository.providerJob(missionId: missionId) else { return }
            if let old = job {
                withAnimation(NexisMotion.enter) { job = loaded }
                if old.steps[.finished] == nil, loaded.steps[.finished] != nil { finishedTick += 1 }
                if old.releasedAt == nil, loaded.releasedAt != nil {
                    releasedTick += 1
                    // L'argent est versé : le son, comme pour le client.
                    app.playMoneySound()
                }
            } else {
                job = loaded
            }
        }
        .sensoryFeedback(.success, trigger: finishedTick)
        .sensoryFeedback(.success, trigger: releasedTick)
    }

    private func content(_ job: ProviderJob) -> some View {
        let name = job.clientFirstName
        let steps = job.steps
        let arrived = steps[.arrived] != nil
        let finished = steps[.finished] != nil
        let released = job.releasedAt != nil
        let waitingArrival = job.arrivalSignaled && !arrived
        let current = ProviderStep.allCases.first { steps[$0] == nil } ?? .finished
        func item(_ title: String, sub: String? = nil, _ step: ProviderStep) -> StepItem {
            StepItem(title: title, sub: sub, time: steps[step].map(app.clock),
                     state: steps[step] != nil ? .done : (step == current ? .now : .todo))
        }
        return ScrollView {
            VStack(spacing: 14) {
                VStack(alignment: .leading, spacing: 12) {
                    PersonHeader(initials: job.clientInitials, color: job.clientColor, name: job.clientName,
                                 subtitle: job.place) {
                        RoundIconButton(systemImage: "ellipsis.message.fill", label: app.t("messageLabel")) {
                            flow.comingSoon = SheetTitle(app.t("messageLabel"))
                        }
                    }
                    Group {
                        if let diagnostic = job.diagnostic {
                            DiagnosticPricePill(diagnostic: diagnostic, detailed: true)
                        } else if released {
                            PaymentPill(state: .released)
                        } else {
                            PaymentPill(state: .secured, text: app.t("securedAmount", ["amount": app.money(job.amount)]))
                        }
                    }
                    .transition(.opacity)
                }
                .nxCard(padding: 14)
                if !finished {
                    HStack(spacing: 12) {
                        Image(systemName: "location.north.fill")
                            .font(.system(size: 15, weight: .semibold))
                            .foregroundStyle(Nexis.softInk)
                            .frame(width: 38, height: 38)
                            .background(Nexis.soft, in: Circle())
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(app.t("shareLocation")).font(.body(15, .bold)).foregroundStyle(Nexis.ink)
                            Text(app.t("shareLocationSub", ["name": name]))
                                .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                        }
                        Spacer(minLength: 8)
                        Toggle(app.t("shareLocation"), isOn: Binding(get: { job.sharing }, set: { value in
                            run { _ = try await app.repository.setSharing(missionId: job.missionId, value) }
                        }))
                        .labelsHidden()
                        .tint(Nexis.ok)
                        .disabled(busy)
                    }
                    .nxCard(padding: 14)
                }
                StepList(items: [
                    item(app.t(job.diagnostic == nil ? "pStepPaid" : "diagJobChosen"), .clientPaid),
                    item(app.t("pStepLeft"), .leftHome),
                    item(app.t(arrived ? "pStepOnSite" : "pStepArrive"),
                         sub: arrived ? app.t("arrivalConfirmed")
                             : (waitingArrival ? app.t("arrivalWaitingSub", ["name": name]) : nil),
                         .arrived),
                    item(app.t(job.diagnostic == nil ? "pStepDone" : "diagJobReport"), .finished),
                ])
                .nxCard()
                if waitingArrival {
                    InfoNote(text: app.t("arrivalWaiting", ["name": name]))
                    if job.codeAttemptsLeft > 0 {
                        codeEntry(job)
                    } else {
                        InfoNote(text: app.t("codeLocked", ["name": name]), kind: .danger, systemImage: "lock.fill")
                    }
                }
                if released {
                    releasedCard.transition(Self.cardTransition)
                } else if finished, job.diagnostic == nil {
                    waitCard(name: name).transition(Self.cardTransition)
                }
            }
            .flowScreen()
        }
        .scrollDismissesKeyboard(.interactively)
        .bottomActions {
            if finished {
                DoneBar(text: app.t(job.diagnostic == nil ? "stepWorkDone" : "diagJobSent"))
                    .transition(.opacity.combined(with: .scale(scale: 0.96)))
            } else if arrived, job.diagnostic != nil {
                Button { flow.push(.sendQuote(job.missionId)) } label: {
                    WideLabel(text: app.t("diagJobWrite"), systemImage: "pencil")
                }
                .nxProminentButton()
            } else if arrived {
                HoldToConfirmButton(title: app.t("btnFinished"), hint: app.t("holdHint"),
                                    confirmTitle: app.t("finishConfirmTitle"),
                                    confirmYes: app.t("finishConfirmYes"), cancel: app.t("cancel"),
                                    busy: busy) {
                    run { _ = try await app.repository.finishJob(missionId: job.missionId) }
                }
            } else if let primary = primaryAction(job, waitingArrival: waitingArrival) {
                Button { run(primary.action) } label: {
                    BusyLabel(text: primary.title, systemImage: primary.symbol, busy: busy)
                }
                .nxProminentButton()
                .disabled(busy)
            }
            Button { flow.comingSoon = SheetTitle(app.t("callClient", ["name": name])) } label: {
                Label(app.t("callClient", ["name": name]), systemImage: "phone")
                    .font(.body(16, .semibold))
            }
            .buttonStyle(OutlineButtonStyle())
        }
    }

    private struct Primary {
        let title: String
        let symbol: String
        let action: () async throws -> Void
    }

    /// Les étapes avant l'arrivée. « J'ai terminé » est le bouton à maintenir.
    private func primaryAction(_ job: ProviderJob, waitingArrival: Bool) -> Primary? {
        let repo = app.repository
        let id = job.missionId
        if waitingArrival { return nil }
        if job.steps[.leftHome] != nil {
            return Primary(title: app.t("btnArrived"), symbol: "mappin.and.ellipse") {
                _ = try await repo.signalArrival(missionId: id)
            }
        }
        return Primary(title: app.t("btnLeave"), symbol: "location.north.fill") {
            _ = try await repo.leaveForJob(missionId: id)
        }
    }

    private static let cardTransition = AnyTransition.opacity
        .combined(with: .offset(y: 12))
        .combined(with: .scale(scale: 0.96))

    /// Après « J'ai terminé » : l'argent reste sécurisé pendant le délai.
    private func waitCard(name: String) -> some View {
        VStack(spacing: 12) {
            ZStack {
                Circle().stroke(Nexis.brand, lineWidth: 4)
                Text(app.t("finishedWaitBadge")).font(.title(17, .semibold)).foregroundStyle(Nexis.ink)
            }
            .frame(width: 84, height: 84)
            .accessibilityHidden(true)
            Text(app.t("finishedWaitTitle", ["name": name]))
                .font(.title(17, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink)
            Text(app.t("finishedWaitText"))
                .font(.body(15)).foregroundStyle(Nexis.muted)
        }
        .multilineTextAlignment(.center)
        .frame(maxWidth: .infinity)
        .nxCard(padding: 20)
        .accessibilityElement(children: .combine)
    }

    private var releasedCard: some View {
        VStack(spacing: 12) {
            ConfirmedBadge()
            Text(app.t("jobReleasedTitle"))
                .font(.title(17, .semibold, relativeTo: .headline)).foregroundStyle(Nexis.ink)
            Text(app.t("jobReleasedText"))
                .font(.body(15)).foregroundStyle(Nexis.muted)
        }
        .multilineTextAlignment(.center)
        .frame(maxWidth: .infinity)
        .nxCard(padding: 20)
        .accessibilityElement(children: .combine)
    }

    private func codeEntry(_ job: ProviderJob) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t("presenceCode")).font(.body(14.5, .semibold)).foregroundStyle(Nexis.ink)
            PresenceCodeBoxes(code: $code, phase: codePhase, label: app.t("presenceCode")) { entered in
                sendCode(job, entered)
            }
            .frame(maxWidth: .infinity)
            Group {
                switch codePhase {
                case .checking:
                    Text(app.t("codeChecking")).foregroundStyle(Nexis.muted)
                case .confirmed:
                    Pill(tone: .ok, systemImage: "checkmark.circle.fill", text: app.t("arrivalConfirmed"))
                        .transition(.scale(scale: 0.9).combined(with: .opacity))
                default:
                    if let codeError { Text(codeError).foregroundStyle(Nexis.danger) }
                }
            }
            .font(.body(13, .semibold, relativeTo: .footnote))
            .frame(maxWidth: .infinity)
            .animation(NexisMotion.spring.delay(0.26), value: codePhase)
        }
        .nxCard()
    }

    /// Le quatrième chiffre envoie le code. Bon code : les cases restent
    /// vertes un instant, puis l'écran passe à « sur place ». Code faux : la
    /// rangée rougit, secoue, puis se vide pour un nouvel essai.
    private func sendCode(_ job: ProviderJob, _ entered: String) {
        guard codePhase == .idle, !busy else { return }
        busy = true
        codePhase = .checking
        Task {
            defer { busy = false }
            do {
                let result = try await app.repository.enterPresenceCode(missionId: job.missionId, code: entered)
                let after = try await app.repository.providerJob(missionId: job.missionId)
                switch result {
                case .confirmed:
                    codeError = nil
                    codePhase = .confirmed
                    try? await Task.sleep(for: Self.confirmedPause)
                case .wrongCode:
                    codeError = app.plural("wrongCode", count: after.codeAttemptsLeft)
                    codePhase = .wrong
                    try? await Task.sleep(for: Self.wrongPause)
                case .locked:
                    codeError = app.t("codeLocked", ["name": job.clientFirstName])
                }
                code = ""
                codePhase = .idle
                app.dataChanged()
            } catch {
                code = ""
                codePhase = .idle
                flow.say(app.t("actionFailed"))
            }
        }
    }

    /// Le vert reste visible avant le passage à « sur place ».
    static let confirmedPause: Duration = .milliseconds(1200)
    /// Secousse (320 ms) puis rangée rouge visible avant qu'elle se vide.
    static let wrongPause: Duration = .milliseconds(920)

    private func run(_ action: @escaping () async throws -> Void) {
        busy = true
        Task {
            do {
                try await action()
                app.dataChanged()
            } catch {
                flow.say(app.t("actionFailed"))
            }
            busy = false
        }
    }
}
