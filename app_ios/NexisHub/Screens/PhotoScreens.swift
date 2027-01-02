import PhotosUI
import SwiftUI
import UIKit

// Photo de profil (personne ou entreprise) et « À propos ». La photo de la
// personne est gardée par le serveur ; celle d'un prestataire est comparée à
// sa pièce d'identité par l'équipe avant d'être montrée à ses clients. Celle
// d'une entreprise reste sur ce téléphone tant que les entreprises ne sont
// pas branchées au serveur.

// MARK: - Appareil photo

/// L'appareil photo du système, pour une photo de profil. L'identité garde
/// sa propre caméra guidée : ceci ne sert qu'à la photo de profil.
struct CameraPicker: UIViewControllerRepresentable {
    @Environment(\.dismiss) private var dismiss
    let onPicked: (UIImage) -> Void

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.cameraDevice = .front
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ controller: UIImagePickerController, context: Context) {}

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    @MainActor
    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let parent: CameraPicker

        init(_ parent: CameraPicker) { self.parent = parent }

        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            if let image = info[.originalImage] as? UIImage { parent.onPicked(image) }
            parent.dismiss()
        }

        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) {
            parent.dismiss()
        }
    }
}

extension UIImage {
    /// Plus petit côté accepté par le serveur, en pixels.
    static let profileMinSide: CGFloat = 200

    /// La photo recadrée en carré au centre (elle s'affiche dans un rond),
    /// réduite à 800 px au plus et compressée en JPEG. `nil` si elle est trop
    /// petite pour le serveur.
    func profileJPEG() -> Data? {
        let side = min(size.width, size.height)
        guard side >= Self.profileMinSide else { return nil }
        let target = min(800, side)
        let scale = target / side
        let drawn = CGSize(width: size.width * scale, height: size.height * scale)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        let square = UIGraphicsImageRenderer(size: CGSize(width: target, height: target), format: format).image { _ in
            draw(in: CGRect(x: (target - drawn.width) / 2, y: (target - drawn.height) / 2,
                            width: drawn.width, height: drawn.height))
        }
        return square.jpegData(compressionQuality: 0.85)
    }
}

// MARK: - Photo de profil

/// Ajouter, remplacer ou supprimer la photo. `key` : « me » pour la
/// personne, « org-<numéro> » pour une entreprise.
struct PhotoEditView: View {
    @Environment(AppModel.self) private var app
    let key: String
    @State private var profile: Profile?
    @State private var org: Organization?
    @State private var item: PhotosPickerItem?
    @State private var camera = false
    @State private var problem: String?
    @State private var sending = false

    private var isOrg: Bool { key.hasPrefix("org-") }
    private var hasPhoto: Bool { app.photos[key] != nil }
    private var cameraAvailable: Bool { UIImagePickerController.isSourceTypeAvailable(.camera) }
    /// Un prestataire remplace sa photo, il ne la supprime pas.
    private var canDelete: Bool { hasPhoto && (isOrg || app.myPhotoState.canDelete) }

    var body: some View {
        ScrollView {
            VStack(spacing: 18) {
                preview
                    .padding(.top, 10)
                Text(isOrg ? (org?.name ?? "") : "\(profile?.firstName ?? "") \(profile?.lastName ?? "")")
                    .font(.title(18)).foregroundStyle(Nexis.ink)
                Text(app.t(isOrg || app.myPhotoState.canDelete || !hasPhoto ? "photoHint" : "photoProviderKeep"))
                    .font(.body(14.5)).foregroundStyle(Nexis.muted)
                    .multilineTextAlignment(.center).lineSpacing(3)
                if sending {
                    HStack(spacing: 8) {
                        ProgressView()
                        Text(app.t("photoSending")).font(.body(14)).foregroundStyle(Nexis.muted)
                    }
                }
                if let problem {
                    Text(app.t(problem)).font(.body(14)).foregroundStyle(Nexis.danger)
                        .multilineTextAlignment(.center)
                }
                if isOrg {
                    InfoNote(text: app.t("photoDemo"), kind: .violet)
                } else if let note = statusNote {
                    note
                }
            }
            .flowScreen()
        }
        .flowTitle(isOrg ? app.t("orgPhotoRow") : app.t("photoProfileTitle"))
        .bottomActions {
            if cameraAvailable {
                Button { camera = true } label: { WideLabel(text: app.t("photoTake"), systemImage: "camera.fill") }
                    .nxProminentButton()
                    .disabled(sending)
            }
            PhotosPicker(selection: $item, matching: .images) {
                WideLabel(text: app.t("photoChoose"), systemImage: "photo.on.rectangle")
            }
            .nxSecondaryButton()
            .disabled(sending)
            if canDelete {
                Button(role: .destructive) {
                    remove()
                } label: {
                    WideLabel(text: app.t("photoDelete"), systemImage: "trash")
                }
                .nxSecondaryButton()
                .disabled(sending)
            }
        }
        .fullScreenCover(isPresented: $camera) {
            CameraPicker { image in store(image) }.ignoresSafeArea()
        }
        .onChange(of: item) { _, picked in
            guard let picked else { return }
            Task {
                if let data = try? await picked.loadTransferable(type: Data.self), let image = UIImage(data: data) {
                    store(image)
                } else {
                    problem = "photoSendFailed"
                }
                item = nil
            }
        }
        .task {
            if isOrg, let id = Int(key.dropFirst(4)) {
                org = try? await app.repository.organization(id: id)
            } else {
                profile = try? await app.repository.profile()
                await app.loadMyPhoto()
            }
        }
    }

    /// Où en est la photo de la personne : en vérification, acceptée, ou
    /// refusée (avec la raison donnée par l'équipe).
    private var statusNote: InfoNote? {
        let state = app.myPhotoState
        if let refusal = state.refusal {
            let text = switch refusal {
            case .faceMismatch: "photoRejectedFace"
            case .notAFace: "photoRejectedNoFace"
            case .unclear: "photoRejectedUnclear"
            case .other: "photoRejectedOther"
            }
            return InfoNote(text: app.t(text), kind: .danger, systemImage: "exclamationmark.circle.fill")
        }
        switch state.status {
        case .pending: return InfoNote(text: app.t("photoPending"), kind: .violet, systemImage: "clock.fill")
        case .approved: return InfoNote(text: app.t("photoApproved"), systemImage: "checkmark.seal.fill")
        case .unchecked, nil: return nil
        }
    }

    @ViewBuilder
    private var preview: some View {
        if isOrg {
            OrgMark(name: org?.name ?? "", size: 132, photoKey: key)
        } else {
            InitialsAvatar(initials: profile?.initials ?? "", size: 132, photoKey: key)
        }
    }

    private func store(_ image: UIImage) {
        guard let data = image.profileJPEG() else {
            problem = "photoTooSmall"
            return
        }
        problem = nil
        if isOrg {
            app.photos[key] = data
            return
        }
        sending = true
        Task {
            defer { sending = false }
            do {
                let state = try await app.repository.setProfilePhoto(data)
                app.showMyPhoto(data, state: state)
            } catch {
                problem = refusalText(error)
            }
        }
    }

    private func remove() {
        problem = nil
        if isOrg {
            app.photos[key] = nil
            return
        }
        sending = true
        Task {
            defer { sending = false }
            do {
                let state = try await app.repository.removeProfilePhoto()
                app.showMyPhoto(nil, state: state)
            } catch {
                problem = refusalText(error)
            }
        }
    }

    private func refusalText(_ error: Error) -> String {
        switch (error as? NexisRefusal)?.code {
        case "provider_photo_required": "photoProviderKeep"
        case "image_size_invalid": "photoTooSmall"
        default: "photoSendFailed"
        }
    }
}

// MARK: - À propos

struct AboutView: View {
    @Environment(AppModel.self) private var app
    @Environment(MissionFlow.self) private var flow
    @Environment(\.colorScheme) private var scheme

    private var version: String {
        let info = Bundle.main.infoDictionary
        let short = info?["CFBundleShortVersionString"] as? String ?? "1.0"
        let build = info?["CFBundleVersion"] as? String ?? "1"
        return "\(short) (\(build))"
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 18) {
                VStack(spacing: 10) {
                    // Le nouveau logo, le N validé (28 décembre 2026).
                    Image(scheme == .dark ? "LogoCouleurSombre" : "LogoCouleurClair")
                        .resizable()
                        .scaledToFit()
                        .frame(height: 34)
                        .accessibilityLabel("NexisHub")
                        .padding(.bottom, 4)
                    Text(app.t("slogan"))
                        .font(.body(15, .medium)).foregroundStyle(Nexis.softInk)
                        .multilineTextAlignment(.center)
                    Pill(tone: .info, text: app.t("aboutVersion", ["version": version]))
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 22)
                .nxCard(padding: 12)
                Text(app.t("aboutText"))
                    .font(.body(15)).foregroundStyle(Nexis.muted).lineSpacing(3)
                VStack(spacing: 0) {
                    Button { flow.push(.legal) } label: {
                        linkRow("doc.text", app.t("legalTerms"))
                    }
                    Divider().padding(.leading, 52)
                    Button { flow.comingSoon = SheetTitle(app.t("legalPrivacy")) } label: {
                        linkRow("hand.raised", app.t("legalPrivacy"))
                    }
                }
                .background(Nexis.surface, in: RoundedRectangle(cornerRadius: 20, style: .continuous))
                // Licence ODbL de la carte des communes (« Utiliser ma position »).
                Text(app.t("osmCredit")).font(.body(13)).foregroundStyle(Nexis.muted)
            }
            .flowScreen()
        }
        .flowTitle(app.t("aboutRow"))
    }

    private func linkRow(_ symbol: String, _ title: String) -> some View {
        HStack(spacing: 12) {
            Image(systemName: symbol).font(.system(size: 17, weight: .medium)).foregroundStyle(Nexis.accent)
                .frame(width: 28)
            Text(title).font(.body(16)).foregroundStyle(Nexis.ink)
            Spacer()
            Image(systemName: "chevron.right")
                .font(.system(size: 13, weight: .semibold))
                .foregroundStyle(Color(light: 0xC4CAD4, dark: 0x4A5A75))
        }
        .padding(.horizontal, 14).padding(.vertical, 14)
        .contentShape(Rectangle())
    }
}
