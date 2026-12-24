package com.nexishub.app.ui

import androidx.annotation.DrawableRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.nexishub.app.R

/**
 * Illustrations plates de NexisHub (personnages de Kinshasa, fond transparent).
 * Elles accompagnent un écran vide ou un état d'attente ; jamais un écran
 * d'argent. Décoratives : le texte de l'écran est lu par TalkBack.
 */
enum class Illustration(@DrawableRes val image: Int) {
    AUCUNE_MISSION(R.drawable.illus_aucune_mission),
    AUCUNE_NOTIFICATION(R.drawable.illus_aucune_notification),
    DEMANDE_ENVOYEE(R.drawable.illus_demande_envoyee),
    VERIFICATION_COMPTE(R.drawable.illus_verification_compte),
    EQUIPE(R.drawable.illus_equipe),
    AUCUN_RESULTAT(R.drawable.illus_aucun_resultat),
    RIEN_ICI(R.drawable.illus_rien_ici),
    MISSION_TERMINEE(R.drawable.illus_mission_terminee),
    AVIS_LAISSE(R.drawable.illus_avis_laisse),
    PAS_DE_CONNEXION(R.drawable.illus_pas_de_connexion),
    MAINTENANCE(R.drawable.illus_maintenance),
    ASSISTANCE_CLIENT(R.drawable.illus_assistance_client),
}

@Composable
fun IllustrationImage(illustration: Illustration, height: Dp = 200.dp) {
    Image(painterResource(illustration.image), contentDescription = null, modifier = Modifier.height(height))
}
