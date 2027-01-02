package com.nexishub.app.ui

import com.nexishub.app.R
import com.nexishub.app.data.CatalogService
import com.nexishub.app.data.Service

/** Pictogrammes bicolores de la variante 03 dans res/drawable-nodpi, dans leur
 * version sans carré (rond_*, écrite par outils/pictogrammes_ronds.py) : la
 * pastille ronde de ServiceTile remplace le carré.
 * L'ordre correspond à l'app iOS : l'icône principale ouvre et clôt le tour. */
object Pictogrammes {
    val byService: Map<String, List<Int>> = mapOf(
        "plomberie" to listOf(
            R.drawable.rond_service_2d_plomberie_tuyau,
            R.drawable.rond_service_2d_plomberie_cle_plate,
            R.drawable.rond_service_2d_plomberie_douche,
            R.drawable.rond_service_2d_plomberie_toilettes,
        ),
        "electricite" to listOf(
            R.drawable.rond_service_2d_electricite_eclair,
            R.drawable.rond_service_2d_electricite_prise,
            R.drawable.rond_service_2d_electricite_ampoule,
            R.drawable.rond_service_2d_electricite_marche_arret,
        ),
        "climatisation" to listOf(
            R.drawable.rond_service_2d_climatisation_flocon,
            R.drawable.rond_service_2d_climatisation_ventilateur,
            R.drawable.rond_service_2d_climatisation_souffle_air,
            R.drawable.rond_service_2d_climatisation_thermometre,
        ),
        "informatique" to listOf(
            R.drawable.rond_service_2d_informatique_ordinateur_portable,
            R.drawable.rond_service_2d_informatique_ecran,
            R.drawable.rond_service_2d_informatique_imprimante,
            R.drawable.rond_service_2d_informatique_wifi,
        ),
        "graphisme" to listOf(
            R.drawable.rond_service_2d_graphisme_plume,
            R.drawable.rond_service_2d_graphisme_palette,
            R.drawable.rond_service_2d_graphisme_pinceau,
            R.drawable.rond_service_2d_graphisme_image,
        ),
        "coiffure" to listOf(
            R.drawable.rond_service_2d_coiffure_ciseaux,
            R.drawable.rond_service_2d_coiffure_rasoir_electrique,
            R.drawable.rond_service_2d_coiffure_seche_cheveux,
            R.drawable.rond_service_2d_coiffure_fauteuil,
        ),
        "nettoyage" to listOf(
            R.drawable.rond_service_2d_nettoyage_vaporisateur,
            R.drawable.rond_service_2d_nettoyage_balai,
            R.drawable.rond_service_2d_nettoyage_machine_laver,
            R.drawable.rond_service_2d_nettoyage_distributeur_savon,
        ),
        "jardinage" to listOf(
            R.drawable.rond_service_2d_jardinage_arrosoir,
            R.drawable.rond_service_2d_jardinage_pelle,
            R.drawable.rond_service_2d_jardinage_secateur,
            R.drawable.rond_service_2d_jardinage_pot_fleurs,
        ),
        "autre" to listOf(R.drawable.rond_service_2d_autre_grille),
        "peinture" to listOf(
            R.drawable.rond_service_2d_peinture_rouleau,
            R.drawable.rond_service_2d_peinture_seau,
            R.drawable.rond_service_2d_peinture_palette,
            R.drawable.rond_service_2d_peinture_pinceau_large,
        ),
        "demenagement" to listOf(
            R.drawable.rond_service_2d_demenagement_camion,
            R.drawable.rond_service_2d_demenagement_carton,
            R.drawable.rond_service_2d_demenagement_cle,
            R.drawable.rond_service_2d_demenagement_camion_remorque,
        ),
        "bureautique" to listOf(
            R.drawable.rond_service_2d_bureautique_document,
            R.drawable.rond_service_2d_bureautique_tableur,
            R.drawable.rond_service_2d_bureautique_dossier,
            R.drawable.rond_service_2d_bureautique_presentation,
        ),
        "creation_web" to listOf(
            R.drawable.rond_service_2d_creation_web_navigateur,
            R.drawable.rond_service_2d_creation_web_code,
            R.drawable.rond_service_2d_creation_web_curseur,
            R.drawable.rond_service_2d_creation_web_formulaire,
        ),
        "electromenager" to listOf(
            R.drawable.rond_service_2d_electromenager_refrigerateur,
            R.drawable.rond_service_2d_electromenager_cuisiniere,
            R.drawable.rond_service_2d_electromenager_micro_ondes,
            R.drawable.rond_service_2d_electromenager_fer_a_repasser,
        ),
        "montage_et_petites_reparations" to listOf(
            R.drawable.rond_service_2d_montage_et_petites_reparations_marteau,
            R.drawable.rond_service_2d_montage_et_petites_reparations_perceuse,
            R.drawable.rond_service_2d_montage_et_petites_reparations_tournevis,
            R.drawable.rond_service_2d_montage_et_petites_reparations_metre,
        ),
        "montage_et_sous_titrage" to listOf(
            R.drawable.rond_service_2d_montage_et_sous_titrage_clap,
            R.drawable.rond_service_2d_montage_et_sous_titrage_camera,
            R.drawable.rond_service_2d_montage_et_sous_titrage_pellicule,
            R.drawable.rond_service_2d_montage_et_sous_titrage_sous_titres,
        ),
        "redaction_et_correction" to listOf(
            R.drawable.rond_service_2d_redaction_et_correction_stylo_plume,
            R.drawable.rond_service_2d_redaction_et_correction_carnet,
            R.drawable.rond_service_2d_redaction_et_correction_enveloppe,
            R.drawable.rond_service_2d_redaction_et_correction_micro,
        ),
        "reseaux_sociaux" to listOf(
            R.drawable.rond_service_2d_reseaux_sociaux_porte_voix,
            R.drawable.rond_service_2d_reseaux_sociaux_pouce,
            R.drawable.rond_service_2d_reseaux_sociaux_coeur,
            R.drawable.rond_service_2d_reseaux_sociaux_cible,
        ),
        "assistance_virtuelle" to listOf(
            R.drawable.rond_service_2d_assistance_virtuelle_casque,
            R.drawable.rond_service_2d_assistance_virtuelle_clavier,
            R.drawable.rond_service_2d_assistance_virtuelle_agenda,
            R.drawable.rond_service_2d_assistance_virtuelle_arobase,
        ),
        "traduction" to listOf(
            R.drawable.rond_service_2d_traduction_bulles,
            R.drawable.rond_service_2d_traduction_globe,
            R.drawable.rond_service_2d_traduction_dictionnaire,
            R.drawable.rond_service_2d_traduction_appel_video,
        ),
        "comptabilite" to listOf(
            R.drawable.rond_service_2d_comptabilite_calculatrice,
            R.drawable.rond_service_2d_comptabilite_graphique,
            R.drawable.rond_service_2d_comptabilite_pieces,
            R.drawable.rond_service_2d_comptabilite_recu,
        ),
        "cours_en_ligne" to listOf(
            R.drawable.rond_service_2d_cours_en_ligne_toque,
            R.drawable.rond_service_2d_cours_en_ligne_tableau,
            R.drawable.rond_service_2d_cours_en_ligne_ordinateur,
            R.drawable.rond_service_2d_cours_en_ligne_livre,
        ),
        "plans_et_dessin_technique" to listOf(
            R.drawable.rond_service_2d_plans_et_dessin_technique_plan,
            R.drawable.rond_service_2d_plans_et_dessin_technique_equerre,
            R.drawable.rond_service_2d_plans_et_dessin_technique_compas,
            R.drawable.rond_service_2d_plans_et_dessin_technique_maison_3d,
        ),
        "solaire_et_groupes" to listOf(
            R.drawable.rond_service_2d_solaire_et_groupes_panneau,
            R.drawable.rond_service_2d_solaire_et_groupes_soleil,
            R.drawable.rond_service_2d_solaire_et_groupes_batterie,
            R.drawable.rond_service_2d_solaire_et_groupes_groupe,
        ),
        "soudure_et_ferronnerie" to listOf(
            R.drawable.rond_service_2d_soudure_et_ferronnerie_portail,
            R.drawable.rond_service_2d_soudure_et_ferronnerie_grille,
            R.drawable.rond_service_2d_soudure_et_ferronnerie_chalumeau,
            R.drawable.rond_service_2d_soudure_et_ferronnerie_masque,
        ),
        "desinsectisation" to listOf(
            R.drawable.rond_service_2d_desinsectisation_cafard,
            R.drawable.rond_service_2d_desinsectisation_souris,
            R.drawable.rond_service_2d_desinsectisation_pulverisateur,
            R.drawable.rond_service_2d_desinsectisation_bouclier,
        ),
        "tv_antennes_cameras" to listOf(
            R.drawable.rond_service_2d_tv_antennes_cameras_tv,
            R.drawable.rond_service_2d_tv_antennes_cameras_parabole,
            R.drawable.rond_service_2d_tv_antennes_cameras_camera,
            R.drawable.rond_service_2d_tv_antennes_cameras_interphone,
        ),
        "vitrerie_et_aluminium" to listOf(
            R.drawable.rond_service_2d_vitrerie_et_aluminium_fenetre,
            R.drawable.rond_service_2d_vitrerie_et_aluminium_vitre,
            R.drawable.rond_service_2d_vitrerie_et_aluminium_miroir,
            R.drawable.rond_service_2d_vitrerie_et_aluminium_porte_coulissante,
        ),
        "reparation_telephones" to listOf(
            R.drawable.rond_service_2d_reparation_telephones_telephone,
            R.drawable.rond_service_2d_reparation_telephones_ecran_fissure,
            R.drawable.rond_service_2d_reparation_telephones_batterie,
            R.drawable.rond_service_2d_reparation_telephones_engrenage,
        ),
        "mecanique_auto_moto" to listOf(
            R.drawable.rond_service_2d_mecanique_auto_moto_voiture,
            R.drawable.rond_service_2d_mecanique_auto_moto_moto,
            R.drawable.rond_service_2d_mecanique_auto_moto_cle,
            R.drawable.rond_service_2d_mecanique_auto_moto_bidon,
        ),
        "esthetique_et_ongles" to listOf(
            R.drawable.rond_service_2d_esthetique_et_ongles_vernis,
            R.drawable.rond_service_2d_esthetique_et_ongles_etincelles,
            R.drawable.rond_service_2d_esthetique_et_ongles_pinceau,
            R.drawable.rond_service_2d_esthetique_et_ongles_rouge_a_levres,
        ),
        "cuisine_a_domicile" to listOf(
            R.drawable.rond_service_2d_cuisine_a_domicile_marmite,
            R.drawable.rond_service_2d_cuisine_a_domicile_toque,
            R.drawable.rond_service_2d_cuisine_a_domicile_couverts,
            R.drawable.rond_service_2d_cuisine_a_domicile_assiette,
        ),
    )

    /** Icône d'un service que l'app ne connaît pas encore (publié par le serveur). */
    val fallback: List<Int> = listOf(R.drawable.rond_service_2d_autre_grille)

    fun icons(service: Service): List<Int> = byService[service.name.lowercase()] ?: fallback

    fun icons(item: CatalogService): List<Int> = byService[item.id] ?: item.service?.let(::icons) ?: fallback
}
