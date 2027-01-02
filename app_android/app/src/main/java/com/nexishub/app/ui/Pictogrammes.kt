package com.nexishub.app.ui

import androidx.annotation.DrawableRes
import com.nexishub.app.R
import com.nexishub.app.data.CatalogService
import com.nexishub.app.data.Service

/** Pictogramme 3D de chaque service dans res/drawable-nodpi (service_3d_<service>,
 * modelé dans Blender et rendu par outils/icones_3d/rendre.py), détouré : la
 * pastille ronde de ServiceTile le porte. Une seule icône par service, qui ne
 * change jamais (décision de Ben du 2027-01-02). Même liste dans l'app iOS. */
object Pictogrammes {
    val byService: Map<String, Int> = mapOf(
        "plomberie" to R.drawable.service_3d_plomberie,
        "electricite" to R.drawable.service_3d_electricite,
        "climatisation" to R.drawable.service_3d_climatisation,
        "informatique" to R.drawable.service_3d_informatique,
        "graphisme" to R.drawable.service_3d_graphisme,
        "coiffure" to R.drawable.service_3d_coiffure,
        "nettoyage" to R.drawable.service_3d_nettoyage,
        "jardinage" to R.drawable.service_3d_jardinage,
        "autre" to R.drawable.service_3d_autre,
        "peinture" to R.drawable.service_3d_peinture,
        "demenagement" to R.drawable.service_3d_demenagement,
        "bureautique" to R.drawable.service_3d_bureautique,
        "creation_web" to R.drawable.service_3d_creation_web,
        "electromenager" to R.drawable.service_3d_electromenager,
        "montage_et_petites_reparations" to R.drawable.service_3d_montage_et_petites_reparations,
        "montage_et_sous_titrage" to R.drawable.service_3d_montage_et_sous_titrage,
        "redaction_et_correction" to R.drawable.service_3d_redaction_et_correction,
        "reseaux_sociaux" to R.drawable.service_3d_reseaux_sociaux,
        "assistance_virtuelle" to R.drawable.service_3d_assistance_virtuelle,
        "traduction" to R.drawable.service_3d_traduction,
        "comptabilite" to R.drawable.service_3d_comptabilite,
        "cours_en_ligne" to R.drawable.service_3d_cours_en_ligne,
        "plans_et_dessin_technique" to R.drawable.service_3d_plans_et_dessin_technique,
        "solaire_et_groupes" to R.drawable.service_3d_solaire_et_groupes,
        "soudure_et_ferronnerie" to R.drawable.service_3d_soudure_et_ferronnerie,
        "desinsectisation" to R.drawable.service_3d_desinsectisation,
        "tv_antennes_cameras" to R.drawable.service_3d_tv_antennes_cameras,
        "vitrerie_et_aluminium" to R.drawable.service_3d_vitrerie_et_aluminium,
        "reparation_telephones" to R.drawable.service_3d_reparation_telephones,
        "mecanique_auto_moto" to R.drawable.service_3d_mecanique_auto_moto,
        "esthetique_et_ongles" to R.drawable.service_3d_esthetique_et_ongles,
        "cuisine_a_domicile" to R.drawable.service_3d_cuisine_a_domicile,
    )

    /** Icône d'un service que l'app ne connaît pas encore (publié par le serveur). */
    @DrawableRes
    val fallback: Int = R.drawable.service_3d_autre

    @DrawableRes
    fun icon(service: Service): Int = byService[service.name.lowercase()] ?: fallback

    @DrawableRes
    fun icon(item: CatalogService): Int = byService[item.id] ?: item.service?.let(::icon) ?: fallback
}
