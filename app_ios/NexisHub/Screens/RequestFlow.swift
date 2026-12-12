import SwiftUI

/// Demande d'un service du catalogue, pas à pas : prestation (avec sa fiche
/// « i »), façon d'intervenir, bâtiment et commune, besoin, adresse, puis
/// récapitulatif où chaque ligne se modifie. Chaque étape n'apparaît que si
/// elle compte pour ce service (une spécialité qui ne se fait que sur place
/// ne demande pas le mode ; à distance, ni bâtiment ni adresse). Rien n'est
/// payé ici.
struct RequestFlowView: View {
    @Environment(AppModel.self) private var app
    let item: CatalogService
    let onDone: () -> Void

    enum Step: Hashable { case specialty, missingSpecialty, mode, place, describe, address, review }

    /// Refus du serveur qui veulent dire « le catalogue a changé » : la même
    /// liste que les bots (telegram_bot/mission.py, whatsapp_bot/demande.py).
    static let specialtyRefusals: Set<String> = [
        "specialty_required", "invalid_specialty", "mode_not_offered", "sheet_version_outdated",
    ]

    @State private var draft: ServiceRequestDraft
    @State private var step: Step
    @State private var history: [Step] = []
    /// Profondeur de l'historique au premier récapitulatif : un « Modifier »
    /// y revient directement, sans repasser par les étapes déjà remplies.
    @State private var reviewDepth: Int?
    /// Relecture du catalogue après un refus : le récapitulatif attend.
    @State private var sending = false
    @State private var failure: String?
    @State private var notice: String?
    /// Envoyée (ou transmise comme spécialité manquante) : rien à garder.
    @State private var finished = false
    /// Refus à expliquer en rouvrant une demande qui n'est pas partie.
    private let refusal: String?

    init(item: CatalogService, onDone: @escaping () -> Void) {
        self.item = item
        self.onDone = onDone
        refusal = nil
        _draft = State(initialValue: ServiceRequestDraft(service: item, commune: ""))
        _step = State(initialValue: item.specialties.isEmpty ? .place : .specialty)
    }

    /// Reprend une demande laissée en route ou qui n'est pas partie : elle
    /// s'ouvre à la première étape encore à remplir (ou au récapitulatif),
    /// avec les étapes d'avant derrière le bouton retour.
    init(resuming draft: ServiceRequestDraft, communes: [String], refusal: String? = nil,
         onDone: @escaping () -> Void) {
        item = draft.service
        self.onDone = onDone
        self.refusal = refusal
        _draft = State(initialValue: draft)
        let route = Self.route(draft, communes: communes)
        let start = Self.firstMissing(draft, communes: communes) ?? .review
        let before = Array(route.prefix(while: { $0 != start }))
        _step = State(initialValue: start)
        _history = State(initialValue: before)
        _reviewDepth = State(initialValue: start == .review ? before.count : nil)
    }

    var body: some View {
        Group {
            switch step {
            case .specialty:
                SpecialtyStep(item: draft.service, selected: draft.specialty, notice: notice,
                              choose: chooseSpecialty, other: { go(.missingSpecialty) })
            case .missingSpecialty: MissingSpecialtyStep(item: draft.service, onDone: {
                finished = true
                app.keep(nil)
                onDone()
            })
            case .mode: ModeStep(selected: draft.mode, choose: chooseMode)
            case .place: PlaceStep(draft: draft, done: choosePlace)
            case .describe: DescribeStep(text: $draft.description, next: {
                advance(draft.effectiveMode == .onSite ? .address : .review)
            })
            case .address: AddressStep(draft: $draft, next: { advance(.review) })
            case .review: review
            }
        }
        .animation(.snappy, value: step)
        .background(Nexis.bg)
        .navigationTitle(app.t("requestService"))
        .navigationBarTitleDisplayMode(.inline)
        .navigationBarBackButtonHidden(!history.isEmpty)
        .toolbar {
            if !history.isEmpty {
                ToolbarItem(placement: .topBarLeading) {
                    Button { back() } label: { Image(systemName: "chevron.backward") }
                        .accessibilityLabel(app.t("back"))
                }
            }
        }
        .task {
            // La commune du profil, modifiable avec le bâtiment ou au récapitulatif.
            if draft.commune.isEmpty, let profile = try? await app.repository.profile() {
                draft.commune = profile.commune
            }
            await explainRefusal()
        }
        // Une feuille baissée en cours de route garde la demande : l'accessoire
        // propose ensuite de la reprendre.
        .onChange(of: draft) { _, changed in if !finished { app.keep(changed) } }
        .onDisappear { if !finished { app.keep(draft) } }
    }

    private var isDemo: Bool { app.repository is DemoRepository }

    // MARK: Enchaînement

    /// Première étape encore à remplir, dans l'ordre du parcours ; `nil`
    /// quand la demande peut être relue.
    private var firstMissing: Step? { Self.firstMissing(draft, communes: app.repository.communes) }

    private static func firstMissing(_ draft: ServiceRequestDraft, communes: [String]) -> Step? {
        if !draft.service.specialties.isEmpty, draft.specialty == nil { return .specialty }
        if let specialty = draft.specialty {
            guard let mode = draft.mode, specialty.modes.contains(mode) else { return .mode }
        }
        let onSite = draft.effectiveMode == .onSite
        // À distance, aucune commune n'est demandée : celle du profil part avec la demande.
        if onSite, !communes.contains(draft.commune) || draft.place == nil { return .place }
        if !(10...500).contains(draft.description.trimmingCharacters(in: .whitespacesAndNewlines).count) {
            return .describe
        }
        if onSite, draft.location == nil { return .address }
        return nil
    }

    /// Les étapes que cette demande traverse, dans l'ordre du parcours.
    private static func route(_ draft: ServiceRequestDraft, communes: [String]) -> [Step] {
        var steps: [Step] = []
        if !draft.service.specialties.isEmpty {
            steps.append(.specialty)
            if (draft.specialty?.modes.count ?? 2) > 1 { steps.append(.mode) }
        }
        let onSite = draft.effectiveMode == .onSite
        // À distance, aucune commune n'est demandée : celle du profil part avec la demande.
        if onSite { steps.append(.place) }
        steps.append(.describe)
        if onSite { steps.append(.address) }
        steps.append(.review)
        return steps
    }

    private func go(_ next: Step) {
        failure = nil
        history.append(step)
        step = next
        if next == .review, reviewDepth == nil { reviewDepth = history.count }
    }

    /// Étape suivante du parcours ; après un « Modifier », retour au
    /// récapitulatif dès que la demande est complète.
    private func advance(_ next: Step) {
        guard let depth = reviewDepth else { return go(next) }
        if let missing = firstMissing { return go(missing) }
        failure = nil
        history.removeLast(max(0, history.count - depth))
        step = .review
    }

    private func back() {
        guard let previous = history.popLast() else { return }
        failure = nil
        notice = nil
        step = previous
    }

    private func chooseSpecialty(_ specialty: CatalogSpecialty) {
        notice = nil
        let keep = draft.mode.flatMap { specialty.modes.contains($0) ? $0 : nil }
        draft.specialty = specialty
        draft.mode = keep
        if specialty.modes.count == 1 {
            chooseMode(specialty.modes[0])
        } else if let keep, reviewDepth != nil {
            chooseMode(keep)
        } else {
            advance(.mode)
        }
    }

    private func chooseMode(_ mode: InterventionMode) {
        draft.mode = mode
        if mode == .remote {
            // À distance : ni bâtiment ni adresse ne partent avec la demande.
            draft.place = nil
            draft.location = nil
        }
        advance(mode == .onSite ? .place : .describe)
    }

    private func choosePlace(_ place: PlaceKind, _ commune: String) {
        draft.place = place
        draft.commune = commune
        advance(.describe)
    }

    // MARK: Récapitulatif

    private var review: some View {
        let specialty = draft.specialty
        let onSite = draft.effectiveMode == .onSite
        return Form {
            Section {
                ReviewRow(label: app.t("reqSpecialty"), value: specialty?.name(app.language) ?? item.name(app.language),
                          detail: specialty == nil ? nil : draft.service.name(app.language),
                          edit: specialty == nil || sending ? nil : { go(.specialty) }) {
                    if let specialty {
                        SpecialiteTile(service: draft.service.serverKey ?? draft.service.id,
                                       specialite: specialty.code, size: 36)
                    } else {
                        ServiceTile(draft.service, size: 36)
                    }
                }
                ReviewRow(label: app.t("reqMode"), value: app.t(onSite ? "reqModeOnSite" : "reqModeRemote"),
                          edit: sending || (specialty?.modes.count ?? 0) < 2 ? nil : { go(.mode) }) {
                    PictoParcours(mode: draft.effectiveMode).image()
                }
                if let place = draft.place {
                    ReviewRow(label: app.t("reqPlace"), value: app.t(place.textKey),
                              edit: sending ? nil : { go(.place) }) {
                        PictoParcours(place: place).image()
                    }
                }
                if onSite {
                    ReviewRow(label: app.t("commune"), value: draft.commune, edit: sending ? nil : { go(.place) }) {
                        PictoParcours.adresse.image()
                    }
                }
                if let location = draft.location {
                    ReviewRow(label: app.t("reqLandmark"), value: location.landmark,
                              edit: sending ? nil : { go(.address) }) {
                        PictoParcours.adresse.image()
                    }
                }
                ReviewRow(label: app.t("describeTextLabel"),
                          value: draft.description.trimmingCharacters(in: .whitespacesAndNewlines),
                          edit: sending ? nil : { go(.describe) }) {
                    PictoParcours.decrire.image()
                }
            } header: {
                Label { Text(app.t("serviceRequestReview")) } icon: { PictoParcours.recapitulatif.image() }
            }
            Section {
                if isDemo { Label(app.t("serviceRequestDemo"), systemImage: "info.circle") }
                Label(app.t("serviceRequestNoPay"), systemImage: "lock.shield")
                if onSite {
                    Label(app.t("reqLocationWhy"), systemImage: "mappin.and.ellipse")
                }
            }
            .font(.body(14))
            .foregroundStyle(Nexis.muted)
            if let failure {
                Text(app.t(failure)).font(.body(14)).foregroundStyle(Nexis.danger)
            }
        }
        .scrollContentBackground(.hidden)
        .safeAreaInset(edge: .bottom) {
            Button(action: send) {
                if sending {
                    PictoLoader(size: 24, label: app.t("sendRequest"))
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 1)
                } else {
                    WideLabel(text: app.t("sendRequest"))
                }
            }
            .nxProminentButton()
            .disabled(!draft.isComplete || sending)
            .padding(.horizontal, 20)
            .padding(.bottom, 8)
        }
    }

    /// La feuille se ferme tout de suite : la demande attend quelques
    /// secondes sur le téléphone (« Annuler »), puis part au serveur.
    private func send() {
        guard draft.isComplete, !sending else { return }
        finished = true
        app.submit(draft)
        onDone()
    }

    /// Demande rouverte après un refus : on dit pourquoi elle n'est pas
    /// partie, ou on fait choisir de nouveau la spécialité si le catalogue a
    /// changé. Même clé de création au prochain envoi : jamais deux demandes.
    private func explainRefusal() async {
        guard let refusal, failure == nil, notice == nil else { return }
        if Self.specialtyRefusals.contains(refusal) {
            sending = true
            await specialtyChanged()
            sending = false
        } else if refusal == "destination_outside_service_area" {
            failure = "reqOutsideArea"
        } else {
            failure = "requestNotSent"
        }
    }

    /// Le catalogue a changé depuis sa lecture (fiche republiée, spécialité
    /// retirée) : rien n'est créé. On relit le catalogue et la personne
    /// choisit de nouveau ; le reste de sa demande est gardé.
    private func specialtyChanged() async {
        let key = draft.service.serverKey
        guard (try? await app.repository.prepare()) != nil,
              let fresh = try? await app.repository.serviceCatalog().first(where: { $0.serverKey == key }),
              !fresh.specialties.isEmpty else {
            failure = "requestNotSent"
            return
        }
        app.dataChanged()
        draft.service = fresh
        draft.specialty = nil
        draft.mode = nil
        notice = "reqSpecialtyChanged"
        go(.specialty)
    }
}

/// Ligne du récapitulatif, avec son « Modifier ».
private struct ReviewRow<Icon: View>: View {
    @Environment(AppModel.self) private var app
    let label: String
    let value: String
    var detail: String? = nil
    let edit: (() -> Void)?
    @ViewBuilder let icon: () -> Icon

    var body: some View {
        HStack(alignment: .center, spacing: 12) {
            icon()
            VStack(alignment: .leading, spacing: 2) {
                Text(label).font(.body(13)).foregroundStyle(Nexis.muted)
                Text(value).font(.body(16)).foregroundStyle(Nexis.ink)
                if let detail { Text(detail).font(.body(13)).foregroundStyle(Nexis.muted) }
            }
            Spacer(minLength: 0)
            if let edit {
                Button(app.t("reqEdit"), action: edit)
                    .font(.body(14, .semibold))
                    .buttonStyle(.borderless)
                    .accessibilityLabel("\(app.t("reqEdit")) : \(label)")
            }
        }
    }
}

// MARK: - Étapes

/// Un exemple dans l'explication d'une question (bâtiment, façon d'intervenir).
private struct WhyExample: Hashable {
    let picto: PictoParcours
    let label: String
    let detail: String
}

/// Ce que montre le « i » d'une question : pourquoi on la pose, avec des exemples.
private struct Why {
    let picto: PictoParcours
    let text: String
    let examples: [WhyExample]
}

/// Titre d'étape, avec un « i » quand la question mérite une explication.
private struct StepHeader: View {
    @Environment(AppModel.self) private var app
    let title: String
    var hint: String? = nil
    var why: Why? = nil
    @State private var explaining = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(title).font(.title(22)).foregroundStyle(Nexis.ink)
                Spacer(minLength: 0)
                if why != nil {
                    Button { explaining = true } label: {
                        Image(systemName: "info.circle").font(.system(size: 20)).foregroundStyle(Nexis.accent)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(app.t("reqWhyTitle"))
                }
            }
            if let hint { Text(hint).font(.body(15)).foregroundStyle(Nexis.muted) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .sheet(isPresented: $explaining) {
            if let why {
                WhySheet(why: why) { explaining = false }
                    .presentationDetents([.medium, .large])
            }
        }
    }
}

/// Feuille « Pourquoi cette question ? » : pictogramme animé au centre,
/// explication, exemples, « J'ai compris ».
private struct WhySheet: View {
    @Environment(AppModel.self) private var app
    let why: Why
    let done: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                SheetHero { why.picto.image(size: 84) }
                Text(app.t("reqWhyTitle")).font(.title(20)).foregroundStyle(Nexis.ink)
                    .frame(maxWidth: .infinity).multilineTextAlignment(.center)
                Text(why.text).font(.body(15)).foregroundStyle(Nexis.ink)
                ForEach(why.examples, id: \.self) { example in
                    HStack(spacing: 12) {
                        example.picto.image(size: 40)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(example.label).font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                            Text(example.detail).font(.body(13)).foregroundStyle(Nexis.muted)
                        }
                    }
                }
            }
            .padding(20)
        }
        .safeAreaInset(edge: .bottom) {
            Button(action: done) { WideLabel(text: app.t("understood")) }
                .nxProminentButton()
                .padding(.horizontal, 20)
                .padding(.bottom, 8)
        }
        .background(Nexis.bg)
    }
}

/// Grand pictogramme centré en haut d'une feuille : il apparaît en
/// rebondissant puis flotte doucement (immobile si « Réduire les animations »).
private struct SheetHero<Content: View>: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @ViewBuilder let content: () -> Content
    @State private var shown = false
    @State private var floating = false

    var body: some View {
        content()
            .scaleEffect(shown ? 1 : 0.6)
            .opacity(shown ? 1 : 0)
            .offset(y: floating ? -3 : 3)
            .frame(maxWidth: .infinity)
            .padding(.top, 4)
            .onAppear {
                guard !reduceMotion else {
                    shown = true
                    return
                }
                withAnimation(.spring(response: 0.5, dampingFraction: 0.55)) { shown = true }
                withAnimation(.easeInOut(duration: 1.6).repeatForever(autoreverses: true).delay(0.5)) { floating = true }
            }
    }
}

/// Une ligne à choisir : pictogramme, libellé, explication.
private struct RequestChoiceRow<Icon: View>: View {
    let title: String
    var subtitle: String? = nil
    var selected = false
    /// Choix unique sur la même page : un rond qui se coche, pas de flèche
    /// (la flèche annonce une autre page).
    var radio = false
    @ViewBuilder let icon: () -> Icon

    private var mark: String {
        if selected { return "checkmark.circle.fill" }
        return radio ? "circle" : "chevron.right"
    }

    var body: some View {
        HStack(spacing: 14) {
            RequestChoiceLabel(title: title, subtitle: subtitle, icon: icon)
            Image(systemName: mark)
                .font(.system(size: radio ? 22 : 17))
                .foregroundStyle(selected ? Nexis.accent : Nexis.muted)
        }
        .nxCard(padding: 14)
        .contentShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(selected ? [.isButton, .isSelected] : .isButton)
    }
}

private struct RequestChoiceLabel<Icon: View>: View {
    let title: String
    var subtitle: String? = nil
    @ViewBuilder let icon: () -> Icon

    var body: some View {
        HStack(spacing: 14) {
            icon()
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.body(16, .semibold)).foregroundStyle(Nexis.ink)
                    .multilineTextAlignment(.leading)
                if let subtitle {
                    Text(subtitle).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                        .multilineTextAlignment(.leading)
                }
            }
            Spacer(minLength: 0)
        }
    }
}

private struct SpecialtyStep: View {
    @Environment(AppModel.self) private var app
    let item: CatalogService
    let selected: CatalogSpecialty?
    let notice: String?
    let choose: (CatalogSpecialty) -> Void
    let other: () -> Void
    @State private var reading: CatalogSpecialty?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var showInfo = true

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                StepHeader(title: app.t("reqSpecialtyTitle"), hint: app.t("reqSpecialtyHint"))
                    .padding(.bottom, 6)
                if let notice {
                    Label(app.t(notice), systemImage: "info.circle")
                        .font(.body(14)).foregroundStyle(Nexis.ink)
                }
                ForEach(item.specialties) { specialty in
                    if specialty.sheet == nil {
                        Button { choose(specialty) } label: {
                            RequestChoiceRow(title: specialty.name(app.language), selected: specialty.code == selected?.code) {
                                tile(specialty)
                            }
                        }
                        .buttonStyle(.plain)
                    } else {
                        // Deux boutons côte à côte : la ligne choisit, le « i » lit la fiche.
                        HStack(spacing: 6) {
                            Button { choose(specialty) } label: {
                                RequestChoiceLabel(title: specialty.name(app.language)) { tile(specialty) }
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityAddTraits(specialty.code == selected?.code ? .isSelected : [])
                            Button { reading = specialty } label: {
                                let expanded = showInfo && !reduceMotion
                                HStack(spacing: 0) {
                                    Text("i").frame(width: 24)
                                    Text("nfo").fixedSize().opacity(expanded ? 1 : 0)
                                }
                                .font(.system(size: 14, weight: .bold))
                                .frame(width: expanded ? 52 : 24, height: 24, alignment: .leading)
                                .foregroundStyle(Nexis.accent)
                                .background(Nexis.accent.opacity(0.12), in: Capsule())
                                .clipShape(Capsule())
                                .frame(width: 52, height: 44, alignment: .leading)
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel(app.t("sheetOpen", ["name": specialty.name(app.language)]))
                        }
                        .nxCard(padding: 14)
                    }
                }
                Button(action: other) {
                    RequestChoiceRow(title: app.t("reqOtherSpecialty"), subtitle: app.t("reqOtherSpecialtyHint")) {
                        PictoParcours.autreSpecialite.image(size: 44)
                    }
                }
                .buttonStyle(.plain)
            }
            .padding(18)
        }
        .task {
            guard showInfo, !reduceMotion else { showInfo = false; return }
            do { try await Task.sleep(for: .milliseconds(850)) } catch { return }
            withAnimation(.easeInOut(duration: 0.45)) { showInfo = false }
        }
        .sheet(item: $reading) { specialty in
            SpecialtySheetView(item: item, specialty: specialty) {
                reading = nil
                choose(specialty)
            }

        }
    }

    private func tile(_ specialty: CatalogSpecialty) -> some View {
        SpecialiteTile(service: item.serverKey ?? item.id, specialite: specialty.code, size: 44)
    }
}

/// Fiche « i » d'une spécialité : ce qu'elle couvre, ce qu'elle ne couvre pas.
private struct SpecialtySheetView: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.dismiss) private var dismiss
    @State private var contentHeight: CGFloat = 400
    @Environment(AppModel.self) private var app
    let item: CatalogService
    let specialty: CatalogSpecialty
    let choose: () -> Void

    var body: some View {
        if let text = specialty.sheet?.text(app.language) {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    VStack(spacing: 12) {
                        // Le pictogramme seul, sans le carré du catalogue (choix de Ben, 04/12),
                        // qui apparaît en rebondissant puis flotte (PR 82).
                        SheetHero {
                            Image(PictogrammesSpecialites.ressourceFiche(service: item.serverKey ?? item.id, specialite: specialty.code)
                                  ?? PictogrammesSpecialites.ressource(service: item.serverKey ?? item.id, specialite: specialty.code))
                                .resizable().scaledToFit().frame(width: 84, height: 84)
                                .accessibilityHidden(true)
                                .accessibilityIdentifier("specialty-sheet-picto")
                        }
                        Text(specialty.name(app.language)).font(.headline).foregroundStyle(Nexis.ink)
                            .multilineTextAlignment(.center)
                    }
                    .frame(maxWidth: .infinity)
                    .overlay(alignment: .topTrailing) {
                        Button { dismiss() } label: {
                            Image(systemName: "xmark").frame(width: 44, height: 44)
                        }
                        .foregroundStyle(Nexis.muted)
                        .accessibilityLabel(app.t("close"))
                        .accessibilityIdentifier("specialty-sheet-close")
                    }
                    Text(text.description).font(.body).foregroundStyle(Nexis.ink)
                    Divider()
                    SheetList(title: app.t("sheetIncluded"), lines: text.included)
                    if !text.excluded.isEmpty {
                        Divider()
                        SheetList(title: app.t("sheetExcluded"), lines: text.excluded)
                    }
                    Button(action: choose) { WideLabel(text: app.t("sheetChoose")) }
                        .nxProminentButton()
                }
                .padding(20)
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { contentHeight = $0 }
            }
            .scrollBounceBehavior(.basedOnSize)
            .presentationDetents([.height(contentHeight)])
            .presentationDragIndicator(.visible)
            .background(Nexis.bg)
        }
    }
}

private struct SheetList: View {
    let title: String
    let lines: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.body(14, .semibold)).foregroundStyle(Nexis.muted)
            ForEach(lines, id: \.self) { line in
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text("•").foregroundStyle(Nexis.muted).accessibilityHidden(true)
                    Text(line).font(.body).foregroundStyle(Nexis.ink)
                }
            }
        }
    }
}

private struct ModeStep: View {
    @Environment(AppModel.self) private var app
    let selected: InterventionMode?
    let choose: (InterventionMode) -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                StepHeader(title: app.t("reqModeTitle"), why: Why(
                    picto: PictoParcours(mode: .onSite), text: app.t("reqModeWhy"),
                    examples: InterventionMode.allCases.map { mode in
                        WhyExample(picto: PictoParcours(mode: mode),
                                   label: app.t(mode == .onSite ? "reqModeOnSite" : "reqModeRemote"),
                                   detail: app.t(mode == .onSite ? "reqModeOnSiteSub" : "reqModeRemoteSub"))
                    }
                )).padding(.bottom, 6)
                ForEach(InterventionMode.allCases, id: \.self) { mode in
                    Button { choose(mode) } label: {
                        RequestChoiceRow(title: app.t(mode == .onSite ? "reqModeOnSite" : "reqModeRemote"),
                                  subtitle: app.t(mode == .onSite ? "reqModeOnSiteSub" : "reqModeRemoteSub"),
                                  selected: mode == selected) {
                            PictoParcours(mode: mode).image(size: 44)
                        }
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(18)
        }
    }
}

/// Bâtiment et commune sur le même écran (sur place seulement).
private struct PlaceStep: View {
    @Environment(AppModel.self) private var app
    let draft: ServiceRequestDraft
    let done: (PlaceKind, String) -> Void
    @State private var place: PlaceKind?
    @State private var commune: String?

    init(draft: ServiceRequestDraft, done: @escaping (PlaceKind, String) -> Void) {
        self.draft = draft
        self.done = done
        _place = State(initialValue: draft.place)
        _commune = State(initialValue: draft.commune.isEmpty ? nil : draft.commune)
    }

    private var chosenCommune: String? { commune.flatMap { app.repository.communes.contains($0) ? $0 : nil } }

    private var why: Why {
        Why(picto: .adresse, text: app.t("reqPlaceWhy"), examples: PlaceKind.requestable.map {
            WhyExample(picto: PictoParcours(place: $0), label: app.t($0.textKey), detail: app.t($0.textKey + "Sub"))
        })
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                StepHeader(title: app.t("reqPlaceTitle"), why: why).padding(.bottom, 6)
                ForEach(PlaceKind.requestable, id: \.self) { kind in
                    Button { place = kind } label: {
                        RequestChoiceRow(title: app.t(kind.textKey), subtitle: app.t(kind.textKey + "Sub"),
                                         selected: kind == place, radio: true) {
                            PictoParcours(place: kind).image(size: 44)
                        }
                    }
                    .buttonStyle(.plain)
                }
                Text(app.t("reqCommuneQuestion")).font(.title(18)).foregroundStyle(Nexis.ink)
                    .padding(.top, 8)
                HStack {
                    Text(app.t("commune")).font(.body(16)).foregroundStyle(Nexis.muted)
                    Spacer(minLength: 8)
                    Picker(app.t("commune"), selection: $commune) {
                        Text(app.t("reqChooseCommune")).tag(String?.none)
                        ForEach(app.repository.communes, id: \.self) { item in
                            Text(item).tag(String?.some(item))
                        }
                    }
                    .pickerStyle(.menu)
                }
                .nxCard(padding: 14)
            }
            .padding(18)
        }
        .safeAreaInset(edge: .bottom) {
            Button {
                guard let chosenCommune, let place else { return }
                done(place, chosenCommune)
            } label: { WideLabel(text: app.t("nextStep")) }
                .nxProminentButton()
                .disabled(chosenCommune == nil || place == nil)
                .padding(.horizontal, 20)
                .padding(.bottom, 8)
        }
    }
}

private struct DescribeStep: View {
    @Environment(AppModel.self) private var app
    @Binding var text: String
    let next: () -> Void

    private var trimmed: String { text.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var valid: Bool { (10...500).contains(trimmed.count) }

    var body: some View {
        Form {
            Section {
                Label { Text(app.t("describeTextLabel")).font(.title(20)) } icon: {
                    PictoParcours.decrire.image(size: 40)
                }
                .listRowBackground(Color.clear)
            }
            Section {
                TextField(app.t("describeTextHint"), text: $text, axis: .vertical)
                    .lineLimit(4...8)
                    .font(.body(16))
            } footer: {
                Text("\(trimmed.count)/500").font(.body(12)).foregroundStyle(Nexis.muted)
            }
        }
        .scrollContentBackground(.hidden)
        .safeAreaInset(edge: .bottom) {
            Button(action: next) { WideLabel(text: app.t("nextStep")) }
                .nxProminentButton()
                .disabled(!valid)
                .padding(.horizontal, 20)
                .padding(.bottom, 8)
        }
    }
}

/// Position exacte et repère écrit ; la commune est choisie avec le bâtiment.
private struct AddressStep: View {
    @Environment(AppModel.self) private var app
    @Binding var draft: ServiceRequestDraft
    let next: () -> Void

    @State private var finder: OneShotLocation?
    @State private var point: (latitude: Double, longitude: Double)?
    @State private var landmark = ""
    @State private var locating = false
    @State private var notFound = false

    private var cleanLandmark: String { landmark.split(whereSeparator: \.isWhitespace).joined(separator: " ") }
    private var valid: Bool { point != nil && (3...300).contains(cleanLandmark.count) }

    var body: some View {
        Form {
            Section {
                Label { Text(app.t("reqAddressTitle")).font(.title(20)) } icon: {
                    PictoParcours.adresse.image(size: 40)
                }
                .listRowBackground(Color.clear)
            }
            Section {
                Button(action: locate) {
                    HStack {
                        Label(app.t(point == nil ? "reqUseLocation" : "reqLocationFound"),
                              systemImage: point == nil ? "location" : "checkmark.circle.fill")
                        Spacer()
                        if locating { ProgressView() }
                    }
                }
                .disabled(locating)
                if notFound {
                    Text(app.t("reqLocationFailed")).font(.body(14)).foregroundStyle(Nexis.danger)
                }
            } footer: {
                Text(app.t("reqLocationWhy")).font(.body(12))
            }
            Section {
                TextField(app.t("reqLandmarkHint"), text: $landmark, axis: .vertical)
                    .lineLimit(1...3)
                    .font(.body(16))
            } header: {
                Text(app.t("reqLandmark")).font(.body(13, .semibold))
            }
        }
        .scrollContentBackground(.hidden)
        .safeAreaInset(edge: .bottom) {
            Button {
                guard let point else { return }
                draft.location = RequestLocation(latitude: point.latitude, longitude: point.longitude,
                                                 landmark: cleanLandmark)
                next()
            } label: { WideLabel(text: app.t("nextStep")) }
                .nxProminentButton()
                .disabled(!valid)
                .padding(.horizontal, 20)
                .padding(.bottom, 8)
        }
        .onAppear {
            if let location = draft.location {
                point = (location.latitude, location.longitude)
                landmark = location.landmark
            }
        }
    }

    private func locate() {
        locating = true
        notFound = false
        Task {
            let finder = self.finder ?? OneShotLocation()
            self.finder = finder
            do {
                let found = try await finder.current()
                point = (found.coordinate.latitude, found.coordinate.longitude)
            } catch {
                notFound = true
            }
            locating = false
        }
    }
}

/// « Votre besoin n'est pas dans la liste ? » : le texte part à l'équipe,
/// sans mission, sans prestataire prévenu, sans paiement.
private struct MissingSpecialtyStep: View {
    @Environment(AppModel.self) private var app
    let item: CatalogService
    let onDone: () -> Void

    @State private var name = ""
    @State private var text = ""
    @State private var key = UUID().uuidString.lowercased()
    @State private var sending = false
    @State private var sent = false
    @State private var failed = false

    private var cleanName: String { name.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var cleanText: String { text.trimmingCharacters(in: .whitespacesAndNewlines) }
    private var valid: Bool { (2...100).contains(cleanName.count) && (10...500).contains(cleanText.count) }

    var body: some View {
        Form {
            Section {
                Label { Text(app.t("reqOtherTitle")).font(.title(20)) } icon: {
                    PictoParcours.autreSpecialite.image(size: 40)
                }
                Text(app.t("reqOtherIntro")).font(.body(15)).foregroundStyle(Nexis.muted)
            }
            .listRowBackground(Color.clear)
            Section {
                TextField(app.t("reqMissingNameHint"), text: $name).font(.body(16))
            } header: {
                Text(app.t("reqMissingName")).font(.body(13, .semibold))
            }
            Section {
                TextField(app.t("describeTextHint"), text: $text, axis: .vertical)
                    .lineLimit(4...8).font(.body(16))
            } header: {
                Text(app.t("describeTextLabel")).font(.body(13, .semibold))
            } footer: {
                Text("\(cleanText.count)/500").font(.body(12)).foregroundStyle(Nexis.muted)
            }
            Section {
                Label(app.t("describeNoPay"), systemImage: "lock.shield")
                    .font(.body(14)).foregroundStyle(Nexis.muted)
            }
            if failed {
                Text(app.t("requestNotSent")).font(.body(14)).foregroundStyle(Nexis.danger)
            }
        }
        .scrollContentBackground(.hidden)
        .safeAreaInset(edge: .bottom) {
            Button(action: send) {
                if sending {
                    PictoLoader(size: 24, label: app.t("reqMissingSend"))
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 1)
                } else {
                    WideLabel(text: app.t("reqMissingSend"))
                }
            }
            .nxProminentButton()
            .disabled(!valid || sending)
            .padding(.horizontal, 20)
            .padding(.bottom, 8)
        }
        .onChange(of: name) { key = UUID().uuidString.lowercased() }
        .onChange(of: text) { key = UUID().uuidString.lowercased() }
        .alert(app.t("reqMissingSent"), isPresented: $sent) {
            Button(app.t("backHome")) { onDone() }
        } message: {
            Text(app.t("reqMissingSentText"))
        }
    }

    private func send() {
        guard valid, !sending else { return }
        sending = true
        failed = false
        Task {
            do {
                try await app.repository.reportMissingSpecialty(service: item, specialty: cleanName,
                                                                text: cleanText, key: key)
                sent = true
            } catch {
                failed = true
            }
            sending = false
        }
    }
}

// MARK: - Pictogrammes et textes du parcours

extension PlaceKind {
    /// Bâtiments proposés aux clients : tous. Le site industriel n'est pris
    /// que par une entreprise vérifiée ; le serveur ne prévient qu'elles.
    static let requestable: [PlaceKind] = PlaceKind.allCases

    var textKey: String {
        switch self {
        case .house: "placeHouse"
        case .apartment: "placeApartment"
        case .office: "placeOffice"
        case .shop: "placeShop"
        case .industrialSite: "placeIndustrial"
        }
    }
}

extension PictoParcours {
    init(mode: InterventionMode) {
        self = mode == .onSite ? .surPlace : .aDistance
    }

    init(place: PlaceKind) {
        switch place {
        case .house: self = .maison
        case .apartment: self = .appartement
        case .office: self = .bureau
        case .shop: self = .commerce
        case .industrialSite: self = .siteIndustriel
        }
    }
}
