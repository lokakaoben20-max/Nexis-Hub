import SwiftUI

/// Demande d'un service du catalogue, pas à pas : spécialité, façon
/// d'intervenir, type de lieu, besoin, adresse, puis récapitulatif. Chaque
/// étape n'apparaît que si elle compte pour ce service (une spécialité qui
/// ne se fait que sur place ne demande pas le mode ; à distance, aucune
/// adresse). Rien n'est payé ici.
struct RequestFlowView: View {
    @Environment(AppModel.self) private var app
    let item: CatalogService
    let onDone: () -> Void

    enum Step: Hashable { case specialty, missingSpecialty, mode, place, describe, address, review }

    @State private var draft: ServiceRequestDraft
    @State private var step: Step
    @State private var history: [Step] = []
    @State private var sending = false
    @State private var failure: String?
    @State private var saved = false

    init(item: CatalogService, onDone: @escaping () -> Void) {
        self.item = item
        self.onDone = onDone
        _draft = State(initialValue: ServiceRequestDraft(service: item, commune: ""))
        _step = State(initialValue: item.specialties.isEmpty ? .place : .specialty)
    }

    var body: some View {
        Group {
            switch step {
            case .specialty: SpecialtyStep(item: item, choose: chooseSpecialty, other: { go(.missingSpecialty) })
            case .missingSpecialty: MissingSpecialtyStep(item: item, onDone: onDone)
            case .mode: ModeStep(choose: chooseMode)
            case .place: PlaceStep(selected: draft.place, choose: choosePlace)
            case .describe: DescribeStep(text: $draft.description, next: { go(next(after: .describe)) })
            case .address: AddressStep(draft: $draft, next: { go(.review) })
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
                        .disabled(sending)
                }
            }
        }
        .task {
            // La commune du profil, modifiable à l'étape de l'adresse.
            if draft.commune.isEmpty, let profile = try? await app.repository.profile() {
                draft.commune = profile.commune
            }
        }
        .alert(app.t(isDemo ? "serviceRequestSaved" : "requestSent"), isPresented: $saved) {
            Button(app.t("ok")) { onDone() }
        } message: {
            Text(app.t(isDemo ? "serviceRequestSavedText" : "reqSentText"))
        }
        .sensoryFeedback(.success, trigger: saved)
    }

    private var isDemo: Bool { app.repository is DemoRepository }

    // MARK: Enchaînement

    private func go(_ next: Step) {
        failure = nil
        history.append(step)
        step = next
    }

    private func back() {
        guard let previous = history.popLast() else { return }
        failure = nil
        step = previous
    }

    private func next(after current: Step) -> Step {
        switch current {
        case .describe: return draft.effectiveMode == .onSite ? .address : .review
        default: return .review
        }
    }

    private func chooseSpecialty(_ specialty: CatalogSpecialty) {
        draft.specialty = specialty
        if specialty.modes.count == 1 {
            chooseMode(specialty.modes[0])
        } else {
            draft.mode = nil
            go(.mode)
        }
    }

    private func chooseMode(_ mode: InterventionMode) {
        draft.mode = mode
        if mode == .remote {
            // À distance : ni type de lieu ni adresse ne partent avec la demande.
            draft.place = nil
            draft.location = nil
            go(.describe)
        } else {
            go(.place)
        }
    }

    private func choosePlace(_ place: PlaceKind) {
        draft.place = place
        go(.describe)
    }

    // MARK: Récapitulatif

    private var review: some View {
        Form {
            Section {
                HStack(spacing: 14) {
                    if let specialty = draft.specialty {
                        SpecialiteTile(service: item.serverKey ?? item.id, specialite: specialty.code, size: 48)
                    } else {
                        ServiceTile(item, size: 48)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.name(app.language)).font(.title(18)).foregroundStyle(Nexis.ink)
                        if let specialty = draft.specialty {
                            Text(specialty.name(app.language)).font(.body(14)).foregroundStyle(Nexis.muted)
                        }
                    }
                }
                .listRowBackground(Color.clear)
            }
            Section {
                LabeledContent {
                    Text(app.t(draft.effectiveMode == .onSite ? "reqModeOnSite" : "reqModeRemote"))
                } label: {
                    Label { Text(app.t("reqMode")) } icon: {
                        PictoParcours(mode: draft.effectiveMode).image()
                    }
                }
                if let place = draft.place {
                    LabeledContent {
                        Text(app.t(place.textKey))
                    } label: {
                        Label { Text(app.t("reqPlace")) } icon: { PictoParcours(place: place).image() }
                    }
                }
                if let location = draft.location {
                    LabeledContent {
                        Text("\(draft.commune) · \(location.landmark)").multilineTextAlignment(.trailing)
                    } label: {
                        Label { Text(app.t("commune")) } icon: { PictoParcours.adresse.image() }
                    }
                }
                Label {
                    Text(draft.description.trimmingCharacters(in: .whitespacesAndNewlines))
                } icon: {
                    PictoParcours.decrire.image()
                }
            } header: {
                Label { Text(app.t("serviceRequestReview")) } icon: { PictoParcours.recapitulatif.image() }
            }
            Section {
                if isDemo { Label(app.t("serviceRequestDemo"), systemImage: "info.circle") }
                Label(app.t("serviceRequestNoPay"), systemImage: "lock.shield")
                if draft.effectiveMode == .onSite {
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

    private func send() {
        guard draft.isComplete, !sending else { return }
        sending = true
        failure = nil
        Task {
            do {
                // Même clé de création à chaque essai : jamais deux demandes.
                try await app.repository.requestService(draft)
                app.dataChanged()
                saved = true
            } catch let refusal as NexisRefusal where refusal.code == "destination_outside_service_area" {
                failure = "reqOutsideArea"
            } catch {
                failure = "requestNotSent"
            }
            sending = false
        }
    }
}

// MARK: - Étapes

private struct StepHeader: View {
    let title: String
    var hint: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.title(22)).foregroundStyle(Nexis.ink)
            if let hint { Text(hint).font(.body(15)).foregroundStyle(Nexis.muted) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Une ligne à choisir : pictogramme, libellé, explication.
private struct ChoiceRow<Icon: View>: View {
    let title: String
    var subtitle: String? = nil
    var selected = false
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
            Image(systemName: selected ? "checkmark.circle.fill" : "chevron.right")
                .foregroundStyle(selected ? Nexis.accent : Nexis.muted)
        }
        .nxCard(padding: 14)
        .contentShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(selected ? [.isButton, .isSelected] : .isButton)
    }
}

private struct SpecialtyStep: View {
    @Environment(AppModel.self) private var app
    let item: CatalogService
    let choose: (CatalogSpecialty) -> Void
    let other: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                StepHeader(title: app.t("reqSpecialtyTitle"), hint: app.t("reqSpecialtyHint"))
                    .padding(.bottom, 6)
                ForEach(item.specialties) { specialty in
                    Button { choose(specialty) } label: {
                        ChoiceRow(title: specialty.name(app.language)) {
                            SpecialiteTile(service: item.serverKey ?? item.id, specialite: specialty.code, size: 44)
                        }
                    }
                    .buttonStyle(.plain)
                }
                Button(action: other) {
                    ChoiceRow(title: app.t("reqOtherSpecialty"), subtitle: app.t("reqOtherSpecialtyHint")) {
                        PictoParcours.autreSpecialite.image(size: 44)
                    }
                }
                .buttonStyle(.plain)
            }
            .padding(18)
        }
    }
}

private struct ModeStep: View {
    @Environment(AppModel.self) private var app
    let choose: (InterventionMode) -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                StepHeader(title: app.t("reqModeTitle")).padding(.bottom, 6)
                ForEach(InterventionMode.allCases, id: \.self) { mode in
                    Button { choose(mode) } label: {
                        ChoiceRow(title: app.t(mode == .onSite ? "reqModeOnSite" : "reqModeRemote"),
                                  subtitle: app.t(mode == .onSite ? "reqModeOnSiteSub" : "reqModeRemoteSub")) {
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

private struct PlaceStep: View {
    @Environment(AppModel.self) private var app
    let selected: PlaceKind?
    let choose: (PlaceKind) -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                StepHeader(title: app.t("reqPlaceTitle")).padding(.bottom, 6)
                ForEach(PlaceKind.requestable, id: \.self) { place in
                    Button { choose(place) } label: {
                        ChoiceRow(title: app.t(place.textKey), selected: place == selected) {
                            PictoParcours(place: place).image(size: 44)
                        }
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(18)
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
    private var valid: Bool {
        point != nil && (3...300).contains(cleanLandmark.count) && app.repository.communes.contains(draft.commune)
    }

    var body: some View {
        Form {
            Section {
                Label { Text(app.t("reqAddressTitle")).font(.title(20)) } icon: {
                    PictoParcours.adresse.image(size: 40)
                }
                .listRowBackground(Color.clear)
            }
            Section {
                Picker(app.t("commune"), selection: $draft.commune) {
                    ForEach(app.repository.communes, id: \.self) { Text($0).tag($0) }
                }
                .pickerStyle(.navigationLink)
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

/// « Ma spécialité n'est pas dans la liste » : le texte part à l'équipe,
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
                Label { Text(app.t("reqOtherSpecialty")).font(.title(20)) } icon: {
                    PictoParcours.autreSpecialite.image(size: 40)
                }
                .listRowBackground(Color.clear)
            }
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
                    PictoLoader(size: 24, label: app.t("sendRequest"))
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 1)
                } else {
                    WideLabel(text: app.t("sendRequest"))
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
    /// Types de lieu proposés aux clients. Le site industriel attend les
    /// espaces entreprise vérifiés : aucun prestataire individuel ne le prend.
    static let requestable: [PlaceKind] = [.house, .apartment, .office, .shop]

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
