import SwiftUI

private enum PickerStep: Hashable {
    case request(String)
    case describe
    /// Demande laissée en route ou qui n'est pas partie.
    case resume
}

private struct Resumed {
    let draft: ServiceRequestDraft
    let refusal: String?
}

/// « Tous les services » (choix de Ben du 2026-12-26, maquette « Carte des
/// services au-dessus de la recherche NexisHub ») : le catalogue publié par le
/// serveur, rangé par famille dans des ronds. La recherche est en haut ; quand
/// on descend, elle se range et une loupe apparaît à côté du titre, qui
/// rétrécit un peu ; elle revient en haut de page ou au toucher de la loupe.
/// « Décrire mon besoin » reste fixé en bas pendant tout le défilement.
/// Ouvert en feuille par « Tout voir » de la carte des services.
struct ServicePickerView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    let onRequested: () -> Void

    @State private var catalog: [CatalogService] = []
    @State private var query = ""
    @State private var path: [PickerStep] = []
    @State private var resumed: Resumed?
    /// La recherche rangée en loupe à côté du titre.
    @State private var compact = false
    @FocusState private var searching: Bool

    /// Le premier tour des pictogrammes ne se joue qu'une fois par appareil.
    @AppStorage("nexis.tourPictogrammesVu") private var tourSeen = false
    /// Compteur de tours par service (un changement lance un tour) et
    /// décalage de départ de chaque carré.
    @State private var tours: [String: Int] = [:]
    @State private var delays: [String: Double] = [:]

    /// Ce qu'il faut descendre pour ranger la recherche.
    private static let tuckAfter: CGFloat = 24

    var body: some View {
        NavigationStack(path: $path) {
            VStack(spacing: 0) {
                header
                if !compact { searchBox.transition(.move(edge: .top).combined(with: .opacity)) }
                ScrollView {
                    VStack(alignment: .leading, spacing: 14) {
                        // Demandes pas encore branchées : le catalogue se regarde
                        // seulement, sans rien qui fasse semblant d'envoyer.
                        if !canRequest {
                            Text(app.t("servicesComingSoon"))
                                .font(.body(14)).foregroundStyle(Nexis.muted)
                        }
                        if canRequest, query.isEmpty, let kept = app.keptRequest { keptCard(kept) }
                        if filtered.isEmpty {
                            VStack(spacing: 8) {
                                Illustration.aucunResultat.image(height: 170)
                                Text(app.t("noServiceMatches"))
                                    .font(.body(15)).foregroundStyle(Nexis.muted)
                                    .multilineTextAlignment(.center)
                            }
                            .frame(maxWidth: .infinity)
                        }
                        ForEach(families, id: \.key) { family in
                            familyCard(family.key, family.items)
                        }
                    }
                    .padding(.horizontal, 16)
                    .padding(.top, 12)
                    .padding(.bottom, 24)
                }
                .onScrollGeometryChange(for: CGFloat.self) { geo in
                    geo.contentOffset.y + geo.contentInsets.top
                } action: { _, offset in
                    if offset <= 4 { compact = false }
                    else if offset > Self.tuckAfter, !searching, query.isEmpty { compact = true }
                }
                .scrollDismissesKeyboard(.immediately)
            }
            .background(Nexis.bg)
            .toolbar(.hidden, for: .navigationBar)
            .safeAreaInset(edge: .bottom, spacing: 0) {
                if canRequest { describeBar }
            }
            .animation(reduceMotion ? .easeInOut(duration: 0.2) : .smooth(duration: 0.38), value: compact)
            .navigationDestination(for: PickerStep.self) { step in
                switch step {
                case .request(let id):
                    if let item = catalog.first(where: { $0.id == id }) {
                        RequestFlowView(item: item, onDone: onRequested)
                    }
                case .describe:
                    DescribeNeedView(onDone: { dismiss() })
                case .resume:
                    if let resumed {
                        RequestFlowView(resuming: resumed.draft, communes: app.repository.communes,
                                        refusal: resumed.refusal, onDone: onRequested)
                    }
                }
            }
            .task {
                catalog = (try? await app.repository.serviceCatalog()) ?? []
                if app.capture == "services-search" { query = "fuite" }
                if app.capture == "services-nomatch" { query = "zzzz" }
                openResumption()
                await playTours()
            }
        }
        .presentationDetents([.large])
        .nexisSheet()
    }

    /// Le titre, avec la loupe quand la recherche est rangée.
    private var header: some View {
        HStack(spacing: 12) {
            Button(role: .cancel) { dismiss() } label: {
                Image(systemName: "xmark")
                    .font(.system(size: 15, weight: .bold))
                    .foregroundStyle(Nexis.ink)
                    .frame(width: 40, height: 40)
                    .background(Nexis.surface, in: Circle())
                    .overlay(Circle().strokeBorder(Nexis.edge, lineWidth: 1))
            }
            .buttonStyle(.plain)
            .accessibilityLabel(app.t("close"))
            Text(app.t("allServices"))
                .font(.title(compact ? 13.5 : 16, relativeTo: .headline))
                .foregroundStyle(Nexis.ink)
                .lineLimit(1)
                .frame(maxWidth: .infinity, alignment: .leading)
            if compact {
                Button {
                    compact = false
                    Task { try? await Task.sleep(for: .milliseconds(250)); searching = true }
                } label: {
                    Image(systemName: "magnifyingglass")
                        .font(.system(size: 16, weight: .semibold))
                        .foregroundStyle(Nexis.ink)
                        .frame(width: 40, height: 40)
                        .background(Nexis.surface, in: Circle())
                        .overlay(Circle().strokeBorder(Nexis.edge, lineWidth: 1))
                }
                .buttonStyle(.plain)
                .accessibilityLabel(app.t("searchService"))
                .transition(.scale(scale: 0.6).combined(with: .opacity))
            }
        }
        .padding(.horizontal, 16)
        .padding(.top, 14)
        .padding(.bottom, 10)
        .overlay(alignment: .bottom) {
            if compact { Rectangle().fill(Nexis.line).frame(height: 0.5) }
        }
    }

    private var searchBox: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass")
                .font(.system(size: 16, weight: .semibold))
                .foregroundStyle(Nexis.muted)
            TextField(app.t("searchService"), text: $query)
                .font(.body(15))
                .foregroundStyle(Nexis.ink)
                .focused($searching)
                .submitLabel(.search)
            if !query.isEmpty {
                Button { query = "" } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(Nexis.muted)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(app.t("close"))
            }
        }
        .padding(.horizontal, 14)
        .frame(height: 48)
        .nxCard(padding: 0)
        .padding(.horizontal, 16)
        .padding(.bottom, 2)
    }

    /// Les services d'une famille, trois par ligne.
    private func familyCard(_ key: String, _ items: [CatalogService]) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(ServiceFamily.title(key, app))
                .font(.title(11.5, relativeTo: .caption1))
                .foregroundStyle(Nexis.muted)
                .padding(.horizontal, 4)
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 6), count: 3), spacing: 6) {
                ForEach(items) { item in
                    let match = specialtyMatch(item)
                    if canRequest {
                        NavigationLink(value: PickerStep.request(item.id)) {
                            ServiceCell(item: item, match: match, tour: tours[item.id] ?? 0,
                                        delay: delays[item.id] ?? 0)
                        }
                        .buttonStyle(.plain)
                    } else {
                        ServiceCell(item: item, match: match, tour: tours[item.id] ?? 0,
                                    delay: delays[item.id] ?? 0)
                    }
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 10)
        .padding(.top, 12)
        .padding(.bottom, 8)
        .nxCard(padding: 0)
    }

    /// Les familles dans l'ordre du catalogue du serveur.
    private var families: [(key: String, items: [CatalogService])] {
        var order: [String] = []
        var groups: [String: [CatalogService]] = [:]
        for item in filtered {
            let key = ServiceFamily.key(item.category)
            if groups[key] == nil { order.append(key) }
            groups[key, default: []].append(item)
        }
        return order.map { ($0, groups[$0] ?? []) }
    }

    /// « Décrire mon besoin », fixé en bas pendant tout le défilement.
    private var describeBar: some View {
        NavigationLink(value: PickerStep.describe) {
            HStack(spacing: 10) {
                Image(systemName: "square.and.pencil")
                    .font(.system(size: 17, weight: .semibold))
                    .foregroundStyle(Nexis.accent)
                Text(app.t("describeNeed"))
                    .font(.body(14, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Nexis.ink)
                Spacer(minLength: 4)
                Image(systemName: "chevron.right")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundStyle(Nexis.muted)
            }
            .padding(.horizontal, 14)
            .frame(minHeight: 48)
            .background(Nexis.brand.opacity(0.1), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityHint(app.t("cantFindHint"))
        .padding(.horizontal, 16)
        .padding(.top, 10)
        .padding(.bottom, 8)
        .background(Nexis.surface.ignoresSafeArea(edges: .bottom))
        .overlay(alignment: .top) { Rectangle().fill(Nexis.line).frame(height: 0.5) }
    }

    /// La première fois, chaque carré fait un tour de ses objets, l'un après
    /// l'autre, puis se fixe sur son icône principale. Ensuite, tant que la
    /// feuille reste ouverte sans recherche, un seul carré refait de temps en
    /// temps un tour discret. « Réduire les animations » coupe tout (ServiceTile).
    private func playTours() async {
        let animated = catalog.filter {
            Pictogrammes.icons(forCatalogId: $0.id, service: $0.service).count > 1
        }
        guard !animated.isEmpty else { return }
        if !tourSeen {
            tourSeen = true
            for (position, item) in animated.enumerated() {
                delays[item.id] = 1.0 + Double(position) * 0.4
                tours[item.id, default: 0] += 1
            }
        }
        while !Task.isCancelled {
            do { try await Task.sleep(for: .seconds(25)) } catch { return }
            guard query.isEmpty, path.isEmpty, let item = animated.randomElement() else { continue }
            delays[item.id] = 0
            tours[item.id, default: 0] += 1
        }
    }

    private var canRequest: Bool { app.has(.requests) }

    /// La recherche accepte le nom affiché, le nom d'origine du catalogue et
    /// le nom des spécialités : « fuite » trouve la plomberie.
    private var filtered: [CatalogService] {
        let needle = query.trimmingCharacters(in: .whitespaces)
        guard !needle.isEmpty else { return catalog }
        return catalog.filter {
            $0.name(app.language).localizedStandardContains(needle)
                || $0.baseName.localizedStandardContains(needle)
                || specialtyMatch($0) != nil
        }
    }

    /// La spécialité qui a fait trouver ce service, quand ce n'est pas son nom.
    private func specialtyMatch(_ item: CatalogService) -> String? {
        let needle = query.trimmingCharacters(in: .whitespaces)
        guard !needle.isEmpty, !item.name(app.language).localizedStandardContains(needle),
              !item.baseName.localizedStandardContains(needle) else { return nil }
        return item.specialties.lazy.map { $0.name(app.language) }
            .first { $0.localizedStandardContains(needle) }
    }

    /// Ouvre ce que l'accessoire ou la liste des missions demande de reprendre.
    private func openResumption() {
        guard let resumption = app.resumption else { return }
        app.resumption = nil
        switch resumption {
        case .kept(let kept): resume(kept)
        case .failed(let draft, let refusal):
            resumed = Resumed(draft: draft, refusal: refusal)
            path = [.resume]
        case .service(let id):
            if catalog.contains(where: { $0.id == id }) { path = [.request(id)] }
        case .describe:
            path = [.describe]
        }
    }

    private func resume(_ kept: KeptRequest) {
        // Catalogue illisible (coupure) : la demande reste gardée.
        guard !catalog.isEmpty else { return }
        guard let draft = kept.draft(in: catalog) else {
            app.keep(nil)
            return
        }
        resumed = Resumed(draft: draft, refusal: nil)
        path = [.resume]
    }

    /// La demande laissée en route, à reprendre ou à effacer.
    private func keptCard(_ kept: KeptRequest) -> some View {
        HStack(spacing: 12) {
            Image(systemName: "square.and.pencil")
                .font(.system(size: 17, weight: .semibold))
                .foregroundStyle(Nexis.accent)
                .frame(width: 40, height: 40)
                .background(Nexis.accent.opacity(0.12), in: Circle())
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(app.t("reqKeptTitle", ["service": kept.serviceName(app.language)]))
                    .font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                Text(app.t("reqKeptHint")).font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
            }
            Spacer(minLength: 4)
            Button { withAnimation(.snappy) { app.keep(nil) } } label: {
                Image(systemName: "trash").foregroundStyle(Nexis.muted).frame(width: 36, height: 36)
            }
            .buttonStyle(.plain)
            .accessibilityLabel(app.t("reqKeptDelete"))
            Button(app.t("reqKeptResume")) { resume(kept) }
                .font(.body(14, .semibold))
                .buttonStyle(.borderedProminent)
                .buttonBorderShape(.capsule)
                .tint(Nexis.accent)
        }
        .nxCard(padding: 14)
        .transition(.opacity.combined(with: .move(edge: .top)))
    }
}

private struct ServiceCell: View {
    @Environment(AppModel.self) private var app
    let item: CatalogService
    /// Spécialité qui correspond à la recherche, montrée sous le nom.
    var match: String? = nil
    var tour: Int = 0
    var delay: Double = 0

    var body: some View {
        VStack(spacing: 5) {
            // Ronds de 40 points et noms en 9,5 (choix de Ben du 2026-12-26).
            ServiceTile(item, size: 40, tour: tour, delay: delay)
                .overlay(alignment: .topTrailing) {
                    if item.isNew {
                        Circle().fill(Nexis.danger).frame(width: 9, height: 9)
                            .overlay(Circle().stroke(Nexis.surface, lineWidth: 2))
                            .accessibilityHidden(true)
                    }
                }
            Text(item.name(app.language))
                .font(.body(9.5, .medium, relativeTo: .caption2))
                .foregroundStyle(Nexis.ink)
                .multilineTextAlignment(.center)
                .lineLimit(2)
            if let match {
                Text(app.t("searchMatchSpecialty", ["name": match]))
                    .font(.body(9, relativeTo: .caption2))
                    .foregroundStyle(Nexis.accent)
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
            }
        }
        .frame(maxWidth: .infinity, minHeight: 70, alignment: .top)
        .padding(.vertical, 6)
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
        .accessibilityLabel(item.isNew ? app.t("fanNewService", ["service": item.name(app.language)]) : item.name(app.language))
        .accessibilityAddTraits(.isButton)
    }
}

/// La famille d'un service, telle que le serveur la publie, avec son titre
/// dans la langue de l'app ; une famille que l'app ne connaît pas garde le nom
/// du serveur.
enum ServiceFamily {
    static func key(_ category: String?) -> String {
        let trimmed = category?.trimmingCharacters(in: .whitespaces) ?? ""
        return trimmed.isEmpty ? "Autre" : trimmed
    }

    @MainActor
    static func title(_ key: String, _ app: AppModel) -> String {
        switch key {
        case "Maison": app.t("familyHome")
        case "Digital": app.t("familyDigital")
        case "Beauté": app.t("familyBeauty")
        case "Autre": app.t("familyOther")
        default: key
        }
    }
}

/// « Décrire mon besoin » : une demande libre transmise à l'équipe.
struct DescribeNeedView: View {
    @Environment(AppModel.self) private var app
    let onDone: () -> Void

    @State private var title = ""
    @State private var text = ""
    /// Même clé à chaque nouvel essai du même texte : jamais deux envois.
    @State private var key = UUID().uuidString.lowercased()
    @State private var sending = false
    @State private var sent = false
    @State private var failed = false

    private var valid: Bool {
        !title.trimmingCharacters(in: .whitespaces).isEmpty
            && text.trimmingCharacters(in: .whitespacesAndNewlines).count >= 10
    }

    var body: some View {
        Form {
            Section {
                Text(app.t("describeLead")).font(.body(15)).foregroundStyle(Nexis.muted)
                    .listRowBackground(Color.clear)
                    .listRowInsets(EdgeInsets(top: 0, leading: 4, bottom: 8, trailing: 4))
            }
            Section {
                TextField(app.t("describeTypeHint"), text: $title).font(.body(16))
            } header: {
                Text(app.t("describeTypeLabel")).font(.body(13, .semibold))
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
        .background(Nexis.bg)
        .navigationTitle(app.t("describeNeed"))
        .navigationBarTitleDisplayMode(.inline)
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
        .onChange(of: title) { key = UUID().uuidString.lowercased() }
        .onChange(of: text) { key = UUID().uuidString.lowercased() }
        .alert(app.t("requestSent"), isPresented: $sent) {
            Button(app.t("backHome")) { onDone() }
        } message: {
            Text(app.t("requestSentText"))
        }
    }

    private func send() {
        guard valid else { return }
        sending = true
        Task {
            do {
                try await app.repository.sendFreeRequest(title: title, text: text, key: key)
                sent = true
            } catch {
                failed = true
            }
            sending = false
        }
    }
}
