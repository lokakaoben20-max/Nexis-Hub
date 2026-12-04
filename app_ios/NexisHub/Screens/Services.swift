import SwiftUI

private enum PickerStep: Hashable {
    case request(String)
    case describe
}

/// « Quel service ? » : le catalogue publié par le serveur, en grille,
/// avec recherche. Ouvert en feuille (verre sur iOS 26 et 27).
struct ServicePickerView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let onRequested: () -> Void

    @State private var catalog: [CatalogService] = []
    @State private var query = ""
    @State private var path: [PickerStep] = []

    /// Le premier tour des pictogrammes ne se joue qu'une fois par appareil.
    @AppStorage("nexis.tourPictogrammesVu") private var tourSeen = false
    /// Compteur de tours par service (un changement lance un tour) et
    /// décalage de départ de chaque carré.
    @State private var tours: [String: Int] = [:]
    @State private var delays: [String: Double] = [:]

    private let columns = [GridItem(.adaptive(minimum: 96), spacing: 12)]

    var body: some View {
        NavigationStack(path: $path) {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    // Demandes pas encore branchées : le catalogue se regarde
                    // seulement, sans rien qui fasse semblant d'envoyer.
                    Text(app.t(canRequest ? "pickServiceHint" : "servicesComingSoon"))
                        .font(.body(15)).foregroundStyle(Nexis.muted)
                    if filtered.isEmpty {
                        Text(app.t("noServiceMatches"))
                            .font(.body(15)).foregroundStyle(Nexis.muted)
                    }
                    LazyVGrid(columns: columns, spacing: 12) {
                        ForEach(filtered) { item in
                            if canRequest {
                                NavigationLink(value: PickerStep.request(item.id)) {
                                    ServiceCell(item: item, tour: tours[item.id] ?? 0,
                                                delay: delays[item.id] ?? 0)
                                }
                                .buttonStyle(.plain)
                            } else {
                                ServiceCell(item: item, tour: tours[item.id] ?? 0, delay: delays[item.id] ?? 0)
                            }
                        }
                    }
                    if canRequest { notInList }
                }
                .padding(.horizontal, 18)
                .padding(.bottom, 24)
            }
            .background(Nexis.bg)
            .navigationTitle(app.t("whichService"))
            .navigationBarTitleDisplayMode(.inline)
            .searchable(text: $query, prompt: app.t("searchService"))
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .cancel) { dismiss() } label: {
                        Image(systemName: "xmark")
                    }
                    .accessibilityLabel(app.t("close"))
                }
            }
            .navigationDestination(for: PickerStep.self) { step in
                switch step {
                case .request(let id):
                    if let item = catalog.first(where: { $0.id == id }) {
                        RequestFlowView(item: item, onDone: onRequested)
                    }
                case .describe:
                    DescribeNeedView(onDone: { dismiss() })
                }
            }
            .task {
                catalog = (try? await app.repository.serviceCatalog()) ?? []
                await playTours()
            }
        }
        .presentationDetents([.large])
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

    /// La recherche accepte le nom affiché et le nom d'origine du catalogue.
    private var filtered: [CatalogService] {
        let needle = query.trimmingCharacters(in: .whitespaces)
        guard !needle.isEmpty else { return catalog }
        return catalog.filter {
            $0.name(app.language).localizedStandardContains(needle)
                || $0.baseName.localizedStandardContains(needle)
        }
    }

    private var notInList: some View {
        NavigationLink(value: PickerStep.describe) {
            HStack(spacing: 14) {
                PictoParcours.decrire.image(size: 44)
                VStack(alignment: .leading, spacing: 2) {
                    Text(app.t("cantFindService"))
                        .font(.body(15, .semibold)).foregroundStyle(Nexis.ink)
                    Text(app.t("cantFindHint"))
                        .font(.body(13, relativeTo: .footnote)).foregroundStyle(Nexis.muted)
                        .multilineTextAlignment(.leading)
                }
                Spacer(minLength: 0)
                Image(systemName: "chevron.right").foregroundStyle(Nexis.muted)
            }
            .nxCard(padding: 14)
        }
        .buttonStyle(.plain)
    }
}

private struct ServiceCell: View {
    @Environment(AppModel.self) private var app
    let item: CatalogService
    var tour: Int = 0
    var delay: Double = 0

    var body: some View {
        VStack(spacing: 10) {
            ServiceTile(item, size: 52, tour: tour, delay: delay)
                .overlay(alignment: .topTrailing) {
                    if item.isNew { NewBadge().offset(x: 14, y: -8) }
                }
            Text(item.name(app.language))
                .font(.body(13, .semibold, relativeTo: .footnote))
                .foregroundStyle(Nexis.ink)
                .multilineTextAlignment(.center)
                .lineLimit(2)
                .minimumScaleFactor(0.85)
        }
        .frame(maxWidth: .infinity, minHeight: 112)
        .padding(.vertical, 12)
        .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous)
            .strokeBorder(Nexis.line, lineWidth: 0.5))
        .contentShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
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
