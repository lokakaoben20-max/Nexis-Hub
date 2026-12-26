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
    )

    /** Icône d'un service que l'app ne connaît pas encore (publié par le serveur). */
    val fallback: List<Int> = listOf(R.drawable.rond_service_2d_autre_grille)

    fun icons(service: Service): List<Int> = byService[service.name.lowercase()] ?: fallback

    fun icons(item: CatalogService): List<Int> = byService[item.id] ?: item.service?.let(::icons) ?: fallback
}
