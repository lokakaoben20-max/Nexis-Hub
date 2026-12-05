package com.nexishub.app.ui

import androidx.annotation.DrawableRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.nexishub.app.R

/** Associe des codes du catalogue à une ressource locale, sans utiliser le libellé. */
object PictogrammesSpecialites {
    val ressources: Map<String, Int> = mapOf(
        "plomberie/fuites" to R.drawable.specialite_2d_plomberie_fuites,
        "plomberie/debouchage" to R.drawable.specialite_2d_plomberie_debouchage,
        "plomberie/robinets_sanitaires" to R.drawable.specialite_2d_plomberie_robinets_sanitaires,
        "plomberie/pompes_eau" to R.drawable.specialite_2d_plomberie_pompes_eau,
        "plomberie/chauffe_eau" to R.drawable.specialite_2d_plomberie_chauffe_eau,
        "electricite/depannage" to R.drawable.specialite_2d_electricite_depannage,
        "electricite/prises_interrupteurs" to R.drawable.specialite_2d_electricite_prises_interrupteurs,
        "electricite/luminaires" to R.drawable.specialite_2d_electricite_luminaires,
        "electricite/tableaux_disjoncteurs" to R.drawable.specialite_2d_electricite_tableaux_disjoncteurs,
        "electricite/onduleurs_secours" to R.drawable.specialite_2d_electricite_onduleurs_secours,
        "climatisation/installation" to R.drawable.specialite_2d_climatisation_installation,
        "climatisation/entretien" to R.drawable.specialite_2d_climatisation_entretien,
        "climatisation/diagnostic_reparation" to R.drawable.specialite_2d_climatisation_diagnostic_reparation,
        "climatisation/deplacement_reinstallation" to R.drawable.specialite_2d_climatisation_deplacement_reinstallation,
        "coiffure/coupe" to R.drawable.specialite_2d_coiffure_coupe,
        "coiffure/tresses_nattes" to R.drawable.specialite_2d_coiffure_tresses_nattes,
        "coiffure/perruques" to R.drawable.specialite_2d_coiffure_perruques,
        "coiffure/ceremonie" to R.drawable.specialite_2d_coiffure_ceremonie,
        "coiffure/soins_capillaires" to R.drawable.specialite_2d_coiffure_soins_capillaires,
        "nettoyage/entretien_courant" to R.drawable.specialite_2d_nettoyage_entretien_courant,
        "nettoyage/nettoyage_profond" to R.drawable.specialite_2d_nettoyage_nettoyage_profond,
        "nettoyage/apres_travaux" to R.drawable.specialite_2d_nettoyage_apres_travaux,
        "nettoyage/vitres" to R.drawable.specialite_2d_nettoyage_vitres,
        "nettoyage/canapes_tapis_matelas" to R.drawable.specialite_2d_nettoyage_canapes_tapis_matelas,
        "jardinage/tonte" to R.drawable.specialite_2d_jardinage_tonte,
        "jardinage/taille_haies" to R.drawable.specialite_2d_jardinage_taille_haies,
        "jardinage/plantation" to R.drawable.specialite_2d_jardinage_plantation,
        "jardinage/desherbage" to R.drawable.specialite_2d_jardinage_desherbage,
        "jardinage/arrosage" to R.drawable.specialite_2d_jardinage_arrosage,
        "peinture/interieure" to R.drawable.specialite_2d_peinture_interieure,
        "peinture/exterieure" to R.drawable.specialite_2d_peinture_exterieure,
        "peinture/preparation_murs_plafonds" to R.drawable.specialite_2d_peinture_preparation_murs_plafonds,
        "peinture/retouches_finitions" to R.drawable.specialite_2d_peinture_retouches_finitions,
        "demenagement/residentiel" to R.drawable.specialite_2d_demenagement_residentiel,
        "demenagement/bureaux" to R.drawable.specialite_2d_demenagement_bureaux,
        "demenagement/emballage" to R.drawable.specialite_2d_demenagement_emballage,
        "demenagement/montage_mobilier" to R.drawable.specialite_2d_demenagement_montage_mobilier,
        "informatique/reseaux_wifi_cables" to R.drawable.specialite_2d_informatique_reseaux_wifi_cables,
        "informatique/installation_peripheriques" to R.drawable.specialite_2d_informatique_installation_peripheriques,
        "informatique/recuperation_support" to R.drawable.specialite_2d_informatique_recuperation_support,
        "informatique/depannage_logiciel" to R.drawable.specialite_2d_informatique_depannage_logiciel,
        "informatique/configuration_logiciels" to R.drawable.specialite_2d_informatique_configuration_logiciels,
        "informatique/configuration_peripheriques" to R.drawable.specialite_2d_informatique_configuration_peripheriques,
        "informatique/sauvegarde_restaurations" to R.drawable.specialite_2d_informatique_sauvegarde_restaurations,
        "informatique/depannage_materiel" to R.drawable.specialite_2d_informatique_depannage_materiel,
        "graphisme/logo_identite" to R.drawable.specialite_2d_graphisme_logo_identite,
        "graphisme/affiches_flyers" to R.drawable.specialite_2d_graphisme_affiches_flyers,
        "graphisme/visuels_sociaux" to R.drawable.specialite_2d_graphisme_visuels_sociaux,
        "graphisme/brochures" to R.drawable.specialite_2d_graphisme_brochures,
        "graphisme/emballages_etiquettes" to R.drawable.specialite_2d_graphisme_emballages_etiquettes,
        "bureautique/cv" to R.drawable.specialite_2d_bureautique_cv,
        "bureautique/tableurs" to R.drawable.specialite_2d_bureautique_tableurs,
        "bureautique/saisie_mise_en_forme" to R.drawable.specialite_2d_bureautique_saisie_mise_en_forme,
        "bureautique/presentations" to R.drawable.specialite_2d_bureautique_presentations,
        "bureautique/conversion_organisation" to R.drawable.specialite_2d_bureautique_conversion_organisation,
        "redaction_et_correction/correction" to R.drawable.specialite_2d_redaction_et_correction_correction,
        "redaction_et_correction/lettres_courriers" to R.drawable.specialite_2d_redaction_et_correction_lettres_courriers,
        "redaction_et_correction/transcription_audio" to R.drawable.specialite_2d_redaction_et_correction_transcription_audio,
        "creation_web/pages_vitrines" to R.drawable.specialite_2d_creation_web_pages_vitrines,
        "creation_web/mise_a_jour" to R.drawable.specialite_2d_creation_web_mise_a_jour,
        "creation_web/formulaires" to R.drawable.specialite_2d_creation_web_formulaires,
        "montage_et_sous_titrage/montage_court" to R.drawable.specialite_2d_montage_et_sous_titrage_montage_court,
        "montage_et_sous_titrage/sous_titrage" to R.drawable.specialite_2d_montage_et_sous_titrage_sous_titrage,
        "montage_et_petites_reparations/montage_meubles" to R.drawable.specialite_2d_montage_et_petites_reparations_montage_meubles,
        "montage_et_petites_reparations/rideaux_etageres" to R.drawable.specialite_2d_montage_et_petites_reparations_rideaux_etageres,
        "montage_et_petites_reparations/portes_poignees" to R.drawable.specialite_2d_montage_et_petites_reparations_portes_poignees,
        "electromenager/machines_laver" to R.drawable.specialite_2d_electromenager_machines_laver,
        "electromenager/refrigerateurs" to R.drawable.specialite_2d_electromenager_refrigerateurs,
    )

    /**
     * Variantes transparentes réservées aux fiches « i » : le pictogramme seul,
     * sans le carré bleu clair du catalogue. Produites par
     * outils/pictogrammes_fiches.py à partir des images du catalogue.
     */
    val fiches: Map<String, Int> = mapOf(
        "plomberie/fuites" to R.drawable.fiche_2d_plomberie_fuites,
        "plomberie/debouchage" to R.drawable.fiche_2d_plomberie_debouchage,
        "plomberie/robinets_sanitaires" to R.drawable.fiche_2d_plomberie_robinets_sanitaires,
        "plomberie/pompes_eau" to R.drawable.fiche_2d_plomberie_pompes_eau,
        "plomberie/chauffe_eau" to R.drawable.fiche_2d_plomberie_chauffe_eau,
        "electricite/depannage" to R.drawable.fiche_2d_electricite_depannage,
        "electricite/prises_interrupteurs" to R.drawable.fiche_2d_electricite_prises_interrupteurs,
        "electricite/luminaires" to R.drawable.fiche_2d_electricite_luminaires,
        "electricite/tableaux_disjoncteurs" to R.drawable.fiche_2d_electricite_tableaux_disjoncteurs,
        "electricite/onduleurs_secours" to R.drawable.fiche_2d_electricite_onduleurs_secours,
        "climatisation/installation" to R.drawable.fiche_2d_climatisation_installation,
        "climatisation/entretien" to R.drawable.fiche_2d_climatisation_entretien,
        "climatisation/diagnostic_reparation" to R.drawable.fiche_2d_climatisation_diagnostic_reparation,
        "climatisation/deplacement_reinstallation" to R.drawable.fiche_2d_climatisation_deplacement_reinstallation,
        "coiffure/coupe" to R.drawable.fiche_2d_coiffure_coupe,
        "coiffure/tresses_nattes" to R.drawable.fiche_2d_coiffure_tresses_nattes,
        "coiffure/perruques" to R.drawable.fiche_2d_coiffure_perruques,
        "coiffure/ceremonie" to R.drawable.fiche_2d_coiffure_ceremonie,
        "coiffure/soins_capillaires" to R.drawable.fiche_2d_coiffure_soins_capillaires,
        "nettoyage/entretien_courant" to R.drawable.fiche_2d_nettoyage_entretien_courant,
        "nettoyage/nettoyage_profond" to R.drawable.fiche_2d_nettoyage_nettoyage_profond,
        "nettoyage/apres_travaux" to R.drawable.fiche_2d_nettoyage_apres_travaux,
        "nettoyage/vitres" to R.drawable.fiche_2d_nettoyage_vitres,
        "nettoyage/canapes_tapis_matelas" to R.drawable.fiche_2d_nettoyage_canapes_tapis_matelas,
        "jardinage/tonte" to R.drawable.fiche_2d_jardinage_tonte,
        "jardinage/taille_haies" to R.drawable.fiche_2d_jardinage_taille_haies,
        "jardinage/plantation" to R.drawable.fiche_2d_jardinage_plantation,
        "jardinage/desherbage" to R.drawable.fiche_2d_jardinage_desherbage,
        "jardinage/arrosage" to R.drawable.fiche_2d_jardinage_arrosage,
        "peinture/interieure" to R.drawable.fiche_2d_peinture_interieure,
        "peinture/exterieure" to R.drawable.fiche_2d_peinture_exterieure,
        "peinture/preparation_murs_plafonds" to R.drawable.fiche_2d_peinture_preparation_murs_plafonds,
        "peinture/retouches_finitions" to R.drawable.fiche_2d_peinture_retouches_finitions,
        "demenagement/residentiel" to R.drawable.fiche_2d_demenagement_residentiel,
        "demenagement/bureaux" to R.drawable.fiche_2d_demenagement_bureaux,
        "demenagement/emballage" to R.drawable.fiche_2d_demenagement_emballage,
        "demenagement/montage_mobilier" to R.drawable.fiche_2d_demenagement_montage_mobilier,
        "informatique/reseaux_wifi_cables" to R.drawable.fiche_2d_informatique_reseaux_wifi_cables,
        "informatique/installation_peripheriques" to R.drawable.fiche_2d_informatique_installation_peripheriques,
        "informatique/recuperation_support" to R.drawable.fiche_2d_informatique_recuperation_support,
        "informatique/depannage_logiciel" to R.drawable.fiche_2d_informatique_depannage_logiciel,
        "informatique/configuration_logiciels" to R.drawable.fiche_2d_informatique_configuration_logiciels,
        "informatique/configuration_peripheriques" to R.drawable.fiche_2d_informatique_configuration_peripheriques,
        "informatique/sauvegarde_restaurations" to R.drawable.fiche_2d_informatique_sauvegarde_restaurations,
        "informatique/depannage_materiel" to R.drawable.fiche_2d_informatique_depannage_materiel,
        "graphisme/logo_identite" to R.drawable.fiche_2d_graphisme_logo_identite,
        "graphisme/affiches_flyers" to R.drawable.fiche_2d_graphisme_affiches_flyers,
        "graphisme/visuels_sociaux" to R.drawable.fiche_2d_graphisme_visuels_sociaux,
        "graphisme/brochures" to R.drawable.fiche_2d_graphisme_brochures,
        "graphisme/emballages_etiquettes" to R.drawable.fiche_2d_graphisme_emballages_etiquettes,
        "bureautique/cv" to R.drawable.fiche_2d_bureautique_cv,
        "bureautique/tableurs" to R.drawable.fiche_2d_bureautique_tableurs,
        "bureautique/saisie_mise_en_forme" to R.drawable.fiche_2d_bureautique_saisie_mise_en_forme,
        "bureautique/presentations" to R.drawable.fiche_2d_bureautique_presentations,
        "bureautique/conversion_organisation" to R.drawable.fiche_2d_bureautique_conversion_organisation,
        "redaction_et_correction/correction" to R.drawable.fiche_2d_redaction_et_correction_correction,
        "redaction_et_correction/lettres_courriers" to R.drawable.fiche_2d_redaction_et_correction_lettres_courriers,
        "redaction_et_correction/transcription_audio" to R.drawable.fiche_2d_redaction_et_correction_transcription_audio,
        "creation_web/pages_vitrines" to R.drawable.fiche_2d_creation_web_pages_vitrines,
        "creation_web/mise_a_jour" to R.drawable.fiche_2d_creation_web_mise_a_jour,
        "creation_web/formulaires" to R.drawable.fiche_2d_creation_web_formulaires,
        "montage_et_sous_titrage/montage_court" to R.drawable.fiche_2d_montage_et_sous_titrage_montage_court,
        "montage_et_sous_titrage/sous_titrage" to R.drawable.fiche_2d_montage_et_sous_titrage_sous_titrage,
        "montage_et_petites_reparations/montage_meubles" to R.drawable.fiche_2d_montage_et_petites_reparations_montage_meubles,
        "montage_et_petites_reparations/rideaux_etageres" to R.drawable.fiche_2d_montage_et_petites_reparations_rideaux_etageres,
        "montage_et_petites_reparations/portes_poignees" to R.drawable.fiche_2d_montage_et_petites_reparations_portes_poignees,
        "electromenager/machines_laver" to R.drawable.fiche_2d_electromenager_machines_laver,
        "electromenager/refrigerateurs" to R.drawable.fiche_2d_electromenager_refrigerateurs,
    )

    /** Pictogramme seul pour la fiche, ou null si la spécialité n'en a pas. */
    @DrawableRes
    fun ressourceFiche(service: String, specialite: String): Int? =
        fiches["${service.removePrefix("service_")}/$specialite"]

    @DrawableRes
    fun ressource(service: String, specialite: String?): Int {
        val id = service.removePrefix("service_")
        return specialite?.let { ressources["$id/$it"] }
            ?: Pictogrammes.byService[id]?.firstOrNull()
            ?: Pictogrammes.fallback.first()
    }
}

/**
 * Tenir le libellé visible à côté de l'icône ; TalkBack lit le libellé.
 *
 * En mode sombre, l'image du catalogue (carré bleu clair sur blanc) ferait une
 * tache claire : le carré est alors dessiné ici, teinté du bleu du thème, avec
 * la variante transparente du pictogramme (éclaircie pour le sombre). Les
 * icônes du catalogue ne changent pas (choix de Ben, 05/12).
 */
@Composable
fun SpecialiteTile(service: String, specialite: String?, size: Dp = 46.dp) {
    val fiche = specialite?.let { PictogrammesSpecialites.ressourceFiche(service, it) }
    if (fiche == null || !isSystemInDarkTheme()) {
        ServiceTile(listOf(PictogrammesSpecialites.ressource(service, specialite)), size)
        return
    }
    val p = LocalPalette.current
    Box(
        Modifier.size(size).clip(RoundedCornerShape(size * 0.24f))
            .background(p.accent.copy(alpha = 0.16f))
            .clearAndSetSemantics { },
        contentAlignment = Alignment.Center,
    ) {
        Image(painterResource(fiche), contentDescription = null, modifier = Modifier.size(size * 0.72f))
    }
}
