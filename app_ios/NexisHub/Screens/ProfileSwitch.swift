import SwiftUI

// MARK: - Changer de profil (choix de Ben du 2026-12-23)
//
// Façon Facebook : la carte du Profil, l'avatar de l'accueil et un double
// toucher sur l'onglet Profil ouvrent la même fenêtre « Changer de profil ».
// On choisit un profil, un écran de passage montre son avatar, puis l'app
// arrive dans ce profil avec la barre d'onglets à sa couleur : bleu pour le
// client et le prestataire, marine pour l'entreprise. Maquette
// « Changer de profil NexisHub ».

/// Un profil de la personne.
enum ProfileSpace: Hashable {
    case client, provider, org(Int)
}

/// Une ligne de la fenêtre des profils.
struct ProfileSpaceItem: Identifiable, Hashable {
    let space: ProfileSpace
    let title: String
    let kind: String
    let detail: String
    let initials: String
    let photoKey: String?
    /// Nouveautés de ce profil (demandes de mission pour le prestataire).
    var newCount: Int = 0

    var id: ProfileSpace { space }
}

extension ProfileSpace {
    /// La couleur du profil : la bulle de la barre d'onglets, l'avatar, l'anneau.
    var tint: Color {
        switch self {
        case .client: return Nexis.accent
        case .provider: return Nexis.providerTint
        case .org: return Nexis.orgTint
        }
    }

    /// Le fond de l'avatar, toujours assez sombre pour des initiales blanches.
    var fill: AnyShapeStyle {
        switch self {
        case .client: return AnyShapeStyle(Nexis.brandGradient)
        case .provider: return AnyShapeStyle(Nexis.providerGradient)
        case .org: return AnyShapeStyle(Nexis.orgGradient)
        }
    }

    var kindKey: String {
        switch self {
        case .client: return "profileKindClient"
        case .provider: return "profileKindProvider"
        case .org: return "profileKindOrg"
        }
    }
}

extension AppModel {
    /// Le profil ouvert.
    var currentSpace: ProfileSpace {
        if let orgSpaceId { return .org(orgSpaceId) }
        return providerSpace ? .provider : .client
    }

    /// Le profil ouvert, tel que la fenêtre le montre.
    var currentSpaceItem: ProfileSpaceItem? {
        profileSpaces.first { $0.space == currentSpace }
    }

    /// Nouveautés des profils qui ne sont pas ouverts : le point rouge.
    var otherSpacesNews: Int {
        profileSpaces.filter { $0.space != currentSpace }.map(\.newCount).reduce(0, +)
    }

    /// Relit les profils de la personne : son compte, son espace
    /// prestataire, ses entreprises ouvertes.
    func loadProfileSpaces() async {
        guard let profile = try? await repository.profile() else { return }
        let name = "\(profile.firstName) \(profile.lastName)"
        canBecomeProvider = has(.provider) && profile.providerStatus == nil
        var items = [ProfileSpaceItem(space: .client, title: name, kind: t("spaceClient"), detail: profile.commune,
                                      initials: profile.initials, photoKey: "me")]
        if profile.isProvider {
            let requests = (try? await repository.providerHome().requests.count) ?? 0
            items.append(ProfileSpaceItem(space: .provider, title: name, kind: t("spaceProvider"),
                                          detail: profile.commune, initials: profile.initials, photoKey: "me",
                                          newCount: requests))
        }
        let orgs = (try? await repository.organizations()) ?? []
        for org in orgs where org.isOpen {
            items.append(ProfileSpaceItem(space: .org(org.id), title: org.name, kind: t("spaceOrg"),
                                          detail: roleName(org.myRole), initials: OrgMark.initials(of: org.name),
                                          photoKey: "org-\(org.id)"))
        }
        profileSpaces = items
    }

    /// Passe à un profil : la fenêtre se ferme, l'écran de passage montre
    /// l'avatar, l'app change de profil, puis un mot confirme où l'on est.
    func switchProfile(to item: ProfileSpaceItem) {
        switchingProfile = false
        guard item.space != currentSpace else { return }
        Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(320))
            profilePassing = item
            try? await Task.sleep(for: .milliseconds(850))
            switch item.space {
            case .client: openClientSpace()
            case .provider: openProviderSpace()
            case .org(let id): openOrgSpace(id)
            }
            try? await Task.sleep(for: .milliseconds(450))
            profilePassing = nil
            let toast = t("profileNow", ["kind": t(item.space.kindKey)])
            profileToast = toast
            try? await Task.sleep(for: .seconds(2.4))
            if profileToast == toast { profileToast = nil }
        }
    }
}

/// L'avatar d'un profil : la photo, ou les initiales sur la couleur du profil.
struct ProfileSpaceAvatar: View {
    @Environment(AppModel.self) private var app
    let item: ProfileSpaceItem
    var size: CGFloat = 44

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: size * 0.32, style: .continuous)
        Group {
            if let image = app.photo(item.photoKey) {
                Image(uiImage: image).resizable().scaledToFill()
            } else {
                Text(item.initials)
                    .font(.title(size * 0.34, .semibold))
                    .foregroundStyle(.white)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(item.space.fill)
            }
        }
        .frame(width: size, height: size)
        .clipShape(shape)
        .accessibilityHidden(true)
    }
}

/// Le point rouge des nouveautés, avec son nombre.
struct NewsDot: View {
    let count: Int

    var body: some View {
        Text(count > 9 ? "9+" : "\(count)")
            .font(.body(11, .bold, relativeTo: .caption2))
            .foregroundStyle(.white)
            .padding(.horizontal, 5)
            .frame(minWidth: 19, minHeight: 19)
            .background(Nexis.newBadge, in: Capsule())
            .overlay(Capsule().strokeBorder(Nexis.surface, lineWidth: 2))
            .accessibilityHidden(true)
    }
}

/// Le bouton à flèches de la carte du Profil.
private struct SwitchGlyph: View {
    let news: Int

    var body: some View {
        Image(systemName: "arrow.left.arrow.right")
            .font(.system(size: 15, weight: .bold))
            .foregroundStyle(Nexis.ink)
            .frame(width: 40, height: 40)
            .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay(alignment: .topTrailing) {
                if news > 0 { NewsDot(count: news).offset(x: 7, y: -7) }
            }
    }
}

// MARK: - La fenêtre des profils

struct ProfileSwitchSheet: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(app.t("profileSwitchTitle"))
                .font(.title(19, .semibold, relativeTo: .title3))
                .foregroundStyle(Nexis.ink)
                .accessibilityAddTraits(.isHeader)
                .padding(.top, 22)
            VStack(spacing: 0) {
                ForEach(Array(app.profileSpaces.enumerated()), id: \.element.id) { index, item in
                    if index > 0 { Divider().overlay(Nexis.line).padding(.leading, 74) }
                    row(item)
                }
            }
            .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous).strokeBorder(Nexis.line, lineWidth: 1))
            // Pour un compte seul, la fenêtre propose les profils à créer.
            if app.canBecomeProvider {
                createRow("briefcase", app.t("becomeProvider")) {
                    app.switchingProfile = false
                    app.providerCreateRequested = true
                }
            }
            createRow("plus", app.t("orgCreateRow")) {
                app.switchingProfile = false
                app.orgCreateRequested = true
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 18)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Nexis.bg)
        .presentationDetents([.height(sheetHeight), .large])
        .presentationDragIndicator(.visible)
        .presentationCornerRadius(28)
        .presentationBackground(Nexis.bg)
        .task { await app.loadProfileSpaces() }
    }

    private var sheetHeight: CGFloat {
        CGFloat(150 + max(app.profileSpaces.count, 2) * 76 + (app.canBecomeProvider ? 62 : 0))
    }

    private func createRow(_ icon: String, _ label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 14) {
                Image(systemName: icon)
                    .font(.system(size: 17, weight: .bold))
                    .foregroundStyle(Nexis.ink)
                    .frame(width: 48, height: 48)
                    .background(Nexis.soft, in: RoundedRectangle(cornerRadius: 15, style: .continuous))
                Text(label)
                    .font(.body(16, .semibold))
                    .foregroundStyle(Nexis.ink)
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 14)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private func row(_ item: ProfileSpaceItem) -> some View {
        let current = item.space == app.currentSpace
        return Button { app.switchProfile(to: item) } label: {
            HStack(spacing: 14) {
                ProfileSpaceAvatar(item: item, size: 46)
                VStack(alignment: .leading, spacing: 3) {
                    Text(item.title)
                        .font(.body(16, .semibold))
                        .foregroundStyle(Nexis.ink)
                        .lineLimit(1)
                    Text(subtitle(item))
                        .font(.body(13, relativeTo: .footnote))
                        .foregroundStyle(item.newCount > 0 && !current ? Nexis.accent : Nexis.muted)
                        .lineLimit(1)
                }
                Spacer(minLength: 8)
                if current {
                    Image(systemName: "checkmark")
                        .font(.system(size: 13, weight: .heavy))
                        .foregroundStyle(.white)
                        .frame(width: 26, height: 26)
                        .background(item.space.fill, in: Circle())
                } else if item.newCount > 0 {
                    NewsDot(count: item.newCount)
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 14)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(current ? .isSelected : [])
    }

    private func subtitle(_ item: ProfileSpaceItem) -> String {
        if item.newCount > 0 && item.space != app.currentSpace {
            let news = item.newCount == 1 ? app.t("profileNewMission")
                : app.t("profileNewMissions", ["count": String(item.newCount)])
            return "\(item.kind) · \(news)"
        }
        return item.detail.isEmpty ? item.kind : "\(item.kind) · \(item.detail)"
    }
}

// MARK: - La carte du Profil

/// En haut du Profil : la personne, son profil ouvert, et le bouton de
/// changement quand elle a plus d'un profil.
struct ProfileSwitchCard: View {
    @Environment(AppModel.self) private var app
    let profile: Profile
    let onInfo: () -> Void

    private var canSwitch: Bool { app.profileSpaces.count > 1 }

    var body: some View {
        HStack(spacing: 14) {
            Button(action: onInfo) {
                InitialsAvatar(initials: profile.initials, photoKey: "me")
                    .overlay(alignment: .bottomTrailing) {
                        Circle().fill(app.currentSpace.tint)
                            .frame(width: 16, height: 16)
                            .overlay(Circle().strokeBorder(Nexis.surface, lineWidth: 3))
                    }
            }
            .buttonStyle(.plain)
            .accessibilityLabel(app.t("myInfo"))
            Button {
                if canSwitch { app.switchingProfile = true } else { onInfo() }
            } label: {
                HStack(spacing: 10) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("\(profile.firstName) \(profile.lastName)")
                            .font(.title(19)).foregroundStyle(Nexis.ink)
                        Text("+243 \(DrcPhone.parse(profile.phone).formatted) · \(profile.commune)")
                            .font(.body(14)).foregroundStyle(Nexis.muted)
                        Text(badge)
                            .font(.body(12, .semibold, relativeTo: .caption1))
                            .foregroundStyle(app.currentSpace.tint)
                            .padding(.horizontal, 10).padding(.vertical, 4)
                            .background(app.currentSpace.tint.opacity(0.12),
                                        in: RoundedRectangle(cornerRadius: 9, style: .continuous))
                    }
                    Spacer(minLength: 4)
                    if canSwitch { SwitchGlyph(news: app.otherSpacesNews) }
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint(canSwitch ? app.t("profileSwitchHint") : "")
        }
        .padding(.vertical, 6)
        .task { await app.loadProfileSpaces() }
        .animation(.snappy, value: app.currentSpace)
    }

    private var badge: String {
        if profile.providerStatus == .pending { return app.t("providerPending") }
        return app.t(app.providerSpace ? "spaceProvider" : "clientBadge")
    }
}

// MARK: - L'avatar des accueils

/// Dans la barre du haut des accueils : l'avatar du profil ouvert. Il
/// ouvre la fenêtre des profils quand la personne en a plusieurs.
struct ProfileSwitchAvatar: View {
    @Environment(AppModel.self) private var app
    @Environment(\.nexisOrgSpace) private var org
    /// Le point En service du prestataire, en petit sur la photo (choix de
    /// Ben du 2026-12-25).
    var serviceDot: Color? = nil

    var body: some View {
        Group {
            if app.profileSpaces.count > 1, let item = app.currentSpaceItem {
                Button { app.openProfileSwitch(from: "space-avatar") } label: {
                    ProfileSpaceAvatar(item: item, size: 34)
                        .profileSwitchSource("space-avatar")
                        // Sur la barre marine de l'entreprise, un bord blanc le détache.
                        .overlay(RoundedRectangle(cornerRadius: 34 * 0.32, style: .continuous)
                            .strokeBorder(Color.white.opacity(org ? 0.85 : 0), lineWidth: 2))
                        .overlay(alignment: .topTrailing) {
                            if app.otherSpacesNews > 0 {
                                Circle().fill(Nexis.newBadge)
                                    .frame(width: 12, height: 12)
                                    .overlay(Circle().strokeBorder(Nexis.surface, lineWidth: 2))
                                    .offset(x: 4, y: -4)
                            }
                        }
                        .overlay(alignment: .bottomTrailing) {
                            if let serviceDot {
                                Circle().fill(serviceDot)
                                    .frame(width: 12, height: 12)
                                    .overlay(Circle().strokeBorder(Nexis.surface, lineWidth: 2))
                                    .offset(x: 3, y: 3)
                            }
                        }
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(app.t("profileSwitchTitle"))
            }
        }
        .task { await app.loadProfileSpaces() }
    }
}

// MARK: - L'écran de passage et le mot d'arrivée

struct ProfilePassView: View {
    @Environment(AppModel.self) private var app
    let item: ProfileSpaceItem
    @State private var shown = false

    var body: some View {
        VStack(spacing: 20) {
            ZStack {
                RoundedRectangle(cornerRadius: 40, style: .continuous)
                    .strokeBorder(item.space.tint, lineWidth: 4)
                    .frame(width: 132, height: 132)
                    .scaleEffect(shown ? 1.25 : 0.8)
                    .opacity(shown ? 0 : 0.9)
                ProfileSpaceAvatar(item: item, size: 96)
                    .scaleEffect(shown ? 1 : 0.6)
            }
            .frame(width: 170, height: 170)
            VStack(spacing: 6) {
                Text(app.t("profilePassing", ["kind": app.t(item.space.kindKey)]))
                    .font(.body(17, .semibold))
                    .foregroundStyle(Nexis.ink)
                    .multilineTextAlignment(.center)
                Text(app.t("oneMoment"))
                    .font(.body(14))
                    .foregroundStyle(Nexis.muted)
            }
            .padding(.horizontal, 32)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Nexis.surface.ignoresSafeArea())
        .onAppear {
            withAnimation(.spring(response: 0.5, dampingFraction: 0.55)) { shown = true }
        }
        .sensoryFeedback(.impact(weight: .medium), trigger: shown)
        .accessibilityElement(children: .combine)
    }
}

struct ProfileToastView: View {
    let text: String
    let tint: Color

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "checkmark")
                .font(.system(size: 12, weight: .heavy))
                .foregroundStyle(.white)
                .frame(width: 24, height: 24)
                .background(tint, in: Circle())
            Text(text)
                .font(.body(14, .semibold))
                .foregroundStyle(.white)
                .lineLimit(2)
        }
        .padding(.leading, 10).padding(.trailing, 16).padding(.vertical, 10)
        .background(Nexis.navy, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .shadow(color: .black.opacity(0.18), radius: 14, y: 6)
        .padding(.horizontal, 20)
        .sensoryFeedback(.success, trigger: text)
    }
}

// MARK: - La fenêtre qui sort de ce qu'on a touché

private struct ProfileZoomKey: EnvironmentKey {
    static let defaultValue: Namespace.ID? = nil
}

extension EnvironmentValues {
    /// L'espace de noms du zoom « Changer de profil » (posé par ShellView).
    var profileZoom: Namespace.ID? {
        get { self[ProfileZoomKey.self] }
        set { self[ProfileZoomKey.self] = newValue }
    }
}

private struct ProfileSwitchSourceModifier: ViewModifier {
    let id: String
    @Environment(\.profileZoom) private var namespace

    func body(content: Content) -> some View {
        if let namespace {
            content.matchedTransitionSource(id: id, in: namespace)
        } else {
            content
        }
    }
}

extension View {
    /// Marque ce qu'on touche pour ouvrir « Changer de profil » : la fenêtre
    /// en sort en grandissant et y retourne en se fermant.
    func profileSwitchSource(_ id: String) -> some View {
        modifier(ProfileSwitchSourceModifier(id: id))
    }
}

extension AppModel {
    func openProfileSwitch(from source: String) {
        profileSwitchSource = source
        switchingProfile = true
    }
}
