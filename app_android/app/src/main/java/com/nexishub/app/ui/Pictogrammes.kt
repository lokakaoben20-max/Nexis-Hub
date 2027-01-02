package com.nexishub.app.ui

import com.nexishub.app.R
import com.nexishub.app.data.CatalogService
import com.nexishub.app.data.Service

/** Pictogrammes 3D des services dans res/drawable-nodpi (service_3d_*,
 * modelés dans Blender et rendus par outils/icones_3d/rendre.py), détourés :
 * la pastille ronde de ServiceTile les porte.
 * L'ordre correspond à l'app iOS : l'icône principale ouvre et clôt le tour. */
object Pictogrammes {
    val byService: Map<String, List<Int>> = mapOf(
        "plomberie" to listOf(
            R.drawable.service_3d_plomberie_tuyau,
            R.drawable.service_3d_plomberie_cle_plate,
            R.drawable.service_3d_plomberie_douche,
            R.drawable.service_3d_plomberie_toilettes,
        ),
        "electricite" to listOf(
            R.drawable.service_3d_electricite_eclair,
            R.drawable.service_3d_electricite_prise,
            R.drawable.service_3d_electricite_ampoule,
            R.drawable.service_3d_electricite_marche_arret,
        ),
        "climatisation" to listOf(
            R.drawable.service_3d_climatisation_flocon,
            R.drawable.service_3d_climatisation_ventilateur,
            R.drawable.service_3d_climatisation_souffle_air,
            R.drawable.service_3d_climatisation_thermometre,
        ),
        "informatique" to listOf(
            R.drawable.service_3d_informatique_ordinateur_portable,
            R.drawable.service_3d_informatique_ecran,
            R.drawable.service_3d_informatique_imprimante,
            R.drawable.service_3d_informatique_wifi,
        ),
        "graphisme" to listOf(
            R.drawable.service_3d_graphisme_plume,
            R.drawable.service_3d_graphisme_palette,
            R.drawable.service_3d_graphisme_pinceau,
            R.drawable.service_3d_graphisme_image,
        ),
        "coiffure" to listOf(
            R.drawable.service_3d_coiffure_ciseaux,
            R.drawable.service_3d_coiffure_rasoir_electrique,
            R.drawable.service_3d_coiffure_seche_cheveux,
            R.drawable.service_3d_coiffure_fauteuil,
        ),
        "nettoyage" to listOf(
            R.drawable.service_3d_nettoyage_vaporisateur,
            R.drawable.service_3d_nettoyage_balai,
            R.drawable.service_3d_nettoyage_machine_laver,
            R.drawable.service_3d_nettoyage_distributeur_savon,
        ),
        "jardinage" to listOf(
            R.drawable.service_3d_jardinage_arrosoir,
            R.drawable.service_3d_jardinage_pelle,
            R.drawable.service_3d_jardinage_secateur,
            R.drawable.service_3d_jardinage_pot_fleurs,
        ),
        "autre" to listOf(R.drawable.service_3d_autre_grille),
        "peinture" to listOf(
            R.drawable.service_3d_peinture_rouleau,
            R.drawable.service_3d_peinture_seau,
            R.drawable.service_3d_peinture_palette,
            R.drawable.service_3d_peinture_pinceau_large,
        ),
        "demenagement" to listOf(
            R.drawable.service_3d_demenagement_camion,
            R.drawable.service_3d_demenagement_carton,
            R.drawable.service_3d_demenagement_cle,
            R.drawable.service_3d_demenagement_camion_remorque,
        ),
        "bureautique" to listOf(
            R.drawable.service_3d_bureautique_document,
            R.drawable.service_3d_bureautique_tableur,
            R.drawable.service_3d_bureautique_dossier,
            R.drawable.service_3d_bureautique_presentation,
        ),
        "creation_web" to listOf(
            R.drawable.service_3d_creation_web_navigateur,
            R.drawable.service_3d_creation_web_code,
            R.drawable.service_3d_creation_web_curseur,
            R.drawable.service_3d_creation_web_formulaire,
        ),
        "electromenager" to listOf(
            R.drawable.service_3d_electromenager_refrigerateur,
            R.drawable.service_3d_electromenager_cuisiniere,
            R.drawable.service_3d_electromenager_micro_ondes,
            R.drawable.service_3d_electromenager_fer_a_repasser,
        ),
        "montage_et_petites_reparations" to listOf(
            R.drawable.service_3d_montage_et_petites_reparations_marteau,
            R.drawable.service_3d_montage_et_petites_reparations_perceuse,
            R.drawable.service_3d_montage_et_petites_reparations_tournevis,
            R.drawable.service_3d_montage_et_petites_reparations_metre,
        ),
        "montage_et_sous_titrage" to listOf(
            R.drawable.service_3d_montage_et_sous_titrage_clap,
            R.drawable.service_3d_montage_et_sous_titrage_camera,
            R.drawable.service_3d_montage_et_sous_titrage_pellicule,
            R.drawable.service_3d_montage_et_sous_titrage_sous_titres,
        ),
        "redaction_et_correction" to listOf(
            R.drawable.service_3d_redaction_et_correction_stylo_plume,
            R.drawable.service_3d_redaction_et_correction_carnet,
            R.drawable.service_3d_redaction_et_correction_enveloppe,
            R.drawable.service_3d_redaction_et_correction_micro,
        ),
        "reseaux_sociaux" to listOf(
            R.drawable.service_3d_reseaux_sociaux_porte_voix,
            R.drawable.service_3d_reseaux_sociaux_pouce,
            R.drawable.service_3d_reseaux_sociaux_coeur,
            R.drawable.service_3d_reseaux_sociaux_cible,
        ),
        "assistance_virtuelle" to listOf(
            R.drawable.service_3d_assistance_virtuelle_casque,
            R.drawable.service_3d_assistance_virtuelle_clavier,
            R.drawable.service_3d_assistance_virtuelle_agenda,
            R.drawable.service_3d_assistance_virtuelle_arobase,
        ),
        "traduction" to listOf(
            R.drawable.service_3d_traduction_bulles,
            R.drawable.service_3d_traduction_globe,
            R.drawable.service_3d_traduction_dictionnaire,
            R.drawable.service_3d_traduction_appel_video,
        ),
        "comptabilite" to listOf(
            R.drawable.service_3d_comptabilite_calculatrice,
            R.drawable.service_3d_comptabilite_graphique,
            R.drawable.service_3d_comptabilite_pieces,
            R.drawable.service_3d_comptabilite_recu,
        ),
        "cours_en_ligne" to listOf(
            R.drawable.service_3d_cours_en_ligne_toque,
            R.drawable.service_3d_cours_en_ligne_tableau,
            R.drawable.service_3d_cours_en_ligne_ordinateur,
            R.drawable.service_3d_cours_en_ligne_livre,
        ),
        "plans_et_dessin_technique" to listOf(
            R.drawable.service_3d_plans_et_dessin_technique_plan,
            R.drawable.service_3d_plans_et_dessin_technique_equerre,
            R.drawable.service_3d_plans_et_dessin_technique_compas,
            R.drawable.service_3d_plans_et_dessin_technique_maison_3d,
        ),
        "solaire_et_groupes" to listOf(
            R.drawable.service_3d_solaire_et_groupes_panneau,
            R.drawable.service_3d_solaire_et_groupes_soleil,
            R.drawable.service_3d_solaire_et_groupes_batterie,
            R.drawable.service_3d_solaire_et_groupes_groupe,
        ),
        "soudure_et_ferronnerie" to listOf(
            R.drawable.service_3d_soudure_et_ferronnerie_portail,
            R.drawable.service_3d_soudure_et_ferronnerie_grille,
            R.drawable.service_3d_soudure_et_ferronnerie_chalumeau,
            R.drawable.service_3d_soudure_et_ferronnerie_masque,
        ),
        "desinsectisation" to listOf(
            R.drawable.service_3d_desinsectisation_cafard,
            R.drawable.service_3d_desinsectisation_souris,
            R.drawable.service_3d_desinsectisation_pulverisateur,
            R.drawable.service_3d_desinsectisation_bouclier,
        ),
        "tv_antennes_cameras" to listOf(
            R.drawable.service_3d_tv_antennes_cameras_tv,
            R.drawable.service_3d_tv_antennes_cameras_parabole,
            R.drawable.service_3d_tv_antennes_cameras_camera,
            R.drawable.service_3d_tv_antennes_cameras_interphone,
        ),
        "vitrerie_et_aluminium" to listOf(
            R.drawable.service_3d_vitrerie_et_aluminium_fenetre,
            R.drawable.service_3d_vitrerie_et_aluminium_vitre,
            R.drawable.service_3d_vitrerie_et_aluminium_miroir,
            R.drawable.service_3d_vitrerie_et_aluminium_porte_coulissante,
        ),
        "reparation_telephones" to listOf(
            R.drawable.service_3d_reparation_telephones_telephone,
            R.drawable.service_3d_reparation_telephones_ecran_fissure,
            R.drawable.service_3d_reparation_telephones_batterie,
            R.drawable.service_3d_reparation_telephones_engrenage,
        ),
        "mecanique_auto_moto" to listOf(
            R.drawable.service_3d_mecanique_auto_moto_voiture,
            R.drawable.service_3d_mecanique_auto_moto_moto,
            R.drawable.service_3d_mecanique_auto_moto_cle,
            R.drawable.service_3d_mecanique_auto_moto_bidon,
        ),
        "esthetique_et_ongles" to listOf(
            R.drawable.service_3d_esthetique_et_ongles_vernis,
            R.drawable.service_3d_esthetique_et_ongles_etincelles,
            R.drawable.service_3d_esthetique_et_ongles_pinceau,
            R.drawable.service_3d_esthetique_et_ongles_rouge_a_levres,
        ),
        "cuisine_a_domicile" to listOf(
            R.drawable.service_3d_cuisine_a_domicile_marmite,
            R.drawable.service_3d_cuisine_a_domicile_toque,
            R.drawable.service_3d_cuisine_a_domicile_couverts,
            R.drawable.service_3d_cuisine_a_domicile_assiette,
        ),
    )

    /** Icône d'un service que l'app ne connaît pas encore (publié par le serveur). */
    val fallback: List<Int> = listOf(R.drawable.service_3d_autre_grille)

    fun icons(service: Service): List<Int> = byService[service.name.lowercase()] ?: fallback

    fun icons(item: CatalogService): List<Int> = byService[item.id] ?: item.service?.let(::icons) ?: fallback
}
