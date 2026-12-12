import Foundation

/// Pictogrammes bicolores de la variante 03 dans Resources/Pictogrammes.xcassets.
/// L'ordre correspond à l'app Android : l'icône principale ouvre et clôt le tour.
enum Pictogrammes {
    static let byService: [String: [String]] = [
        "plomberie": [
            "service_2d_plomberie_tuyau",
            "service_2d_plomberie_cle_plate",
            "service_2d_plomberie_douche",
            "service_2d_plomberie_toilettes",
        ],
        "electricite": [
            "service_2d_electricite_eclair",
            "service_2d_electricite_prise",
            "service_2d_electricite_ampoule",
            "service_2d_electricite_marche_arret",
        ],
        "climatisation": [
            "service_2d_climatisation_flocon",
            "service_2d_climatisation_ventilateur",
            "service_2d_climatisation_souffle_air",
            "service_2d_climatisation_thermometre",
        ],
        "informatique": [
            "service_2d_informatique_ordinateur_portable",
            "service_2d_informatique_ecran",
            "service_2d_informatique_imprimante",
            "service_2d_informatique_wifi",
        ],
        "graphisme": [
            "service_2d_graphisme_plume",
            "service_2d_graphisme_palette",
            "service_2d_graphisme_pinceau",
            "service_2d_graphisme_image",
        ],
        "coiffure": [
            "service_2d_coiffure_ciseaux",
            "service_2d_coiffure_rasoir_electrique",
            "service_2d_coiffure_seche_cheveux",
            "service_2d_coiffure_fauteuil",
        ],
        "nettoyage": [
            "service_2d_nettoyage_vaporisateur",
            "service_2d_nettoyage_balai",
            "service_2d_nettoyage_machine_laver",
            "service_2d_nettoyage_distributeur_savon",
        ],
        "jardinage": [
            "service_2d_jardinage_arrosoir",
            "service_2d_jardinage_pelle",
            "service_2d_jardinage_secateur",
            "service_2d_jardinage_pot_fleurs",
        ],
        "autre": ["service_2d_autre_grille"],
        "peinture": [
            "service_2d_peinture_rouleau",
            "service_2d_peinture_seau",
            "service_2d_peinture_palette",
            "service_2d_peinture_pinceau_large",
        ],
        "demenagement": [
            "service_2d_demenagement_camion",
            "service_2d_demenagement_carton",
            "service_2d_demenagement_cle",
            "service_2d_demenagement_camion_remorque",
        ],
    ]

    /// Icône d'un service que l'app ne connaît pas encore (publié par le serveur).
    static let fallback = ["service_2d_autre_grille"]

    static func icons(for service: Service) -> [String] {
        byService[service.rawValue] ?? fallback
    }

    static func icons(forCatalogId id: String, service: Service?) -> [String] {
        byService[id] ?? service.map(icons(for:)) ?? fallback
    }
}
