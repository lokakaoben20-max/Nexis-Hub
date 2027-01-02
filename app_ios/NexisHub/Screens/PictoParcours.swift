import SwiftUI

/// Icônes décoratives : le libellé du contrôle porte le sens pour VoiceOver.
enum PictoParcours: String, CaseIterable {
    case surPlace = "sur_place"
    case aDistance = "a_distance"
    case maison, appartement, bureau, commerce
    case siteIndustriel = "site_industriel"
    case adresse, decrire, photos, recapitulatif
    case autreSpecialite = "autre_specialite"

    func image(size: CGFloat = 32) -> some View {
        Image(decorative: "parcours_3d_" + rawValue)
            .resizable()
            .scaledToFit()
            .frame(width: size, height: size)
            .accessibilityHidden(true)
    }
}
