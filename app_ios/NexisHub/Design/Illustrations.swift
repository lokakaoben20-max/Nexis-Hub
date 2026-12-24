import SwiftUI

/// Illustrations plates de NexisHub (personnages de Kinshasa, fond transparent)
/// dans Resources/Illustrations.xcassets. Elles accompagnent un écran vide ou
/// un état d'attente ; jamais un écran d'argent. Décoratives : le texte de
/// l'écran porte le sens pour VoiceOver.
enum Illustration: String {
    case aucuneMission = "illus_aucune_mission"
    case aucuneNotification = "illus_aucune_notification"
    case demandeEnvoyee = "illus_demande_envoyee"
    case verificationCompte = "illus_verification_compte"
    case equipe = "illus_equipe"
    case aucunResultat = "illus_aucun_resultat"
    case rienIci = "illus_rien_ici"
    case assistanceClient = "illus_assistance_client"
    case missionTerminee = "illus_mission_terminee"
    case avisLaisse = "illus_avis_laisse"
    case pasDeConnexion = "illus_pas_de_connexion"
    case maintenance = "illus_maintenance"

    func image(height: CGFloat = 200) -> some View {
        Image(decorative: rawValue)
            .resizable()
            .scaledToFit()
            .frame(height: height)
            .accessibilityHidden(true)
    }
}
