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
        "bureautique": [
            "service_2d_bureautique_document",
            "service_2d_bureautique_tableur",
            "service_2d_bureautique_dossier",
            "service_2d_bureautique_presentation",
        ],
        "creation_web": [
            "service_2d_creation_web_navigateur",
            "service_2d_creation_web_code",
            "service_2d_creation_web_curseur",
            "service_2d_creation_web_formulaire",
        ],
        "electromenager": [
            "service_2d_electromenager_refrigerateur",
            "service_2d_electromenager_cuisiniere",
            "service_2d_electromenager_micro_ondes",
            "service_2d_electromenager_fer_a_repasser",
        ],
        "montage_et_petites_reparations": [
            "service_2d_montage_et_petites_reparations_marteau",
            "service_2d_montage_et_petites_reparations_perceuse",
            "service_2d_montage_et_petites_reparations_tournevis",
            "service_2d_montage_et_petites_reparations_metre",
        ],
        "montage_et_sous_titrage": [
            "service_2d_montage_et_sous_titrage_clap",
            "service_2d_montage_et_sous_titrage_camera",
            "service_2d_montage_et_sous_titrage_pellicule",
            "service_2d_montage_et_sous_titrage_sous_titres",
        ],
        "redaction_et_correction": [
            "service_2d_redaction_et_correction_stylo_plume",
            "service_2d_redaction_et_correction_carnet",
            "service_2d_redaction_et_correction_enveloppe",
            "service_2d_redaction_et_correction_micro",
        ],
        "reseaux_sociaux": [
            "service_2d_reseaux_sociaux_porte_voix",
            "service_2d_reseaux_sociaux_pouce",
            "service_2d_reseaux_sociaux_coeur",
            "service_2d_reseaux_sociaux_cible",
        ],
        "assistance_virtuelle": [
            "service_2d_assistance_virtuelle_casque",
            "service_2d_assistance_virtuelle_clavier",
            "service_2d_assistance_virtuelle_agenda",
            "service_2d_assistance_virtuelle_arobase",
        ],
        "traduction": [
            "service_2d_traduction_bulles",
            "service_2d_traduction_globe",
            "service_2d_traduction_dictionnaire",
            "service_2d_traduction_appel_video",
        ],
        "comptabilite": [
            "service_2d_comptabilite_calculatrice",
            "service_2d_comptabilite_graphique",
            "service_2d_comptabilite_pieces",
            "service_2d_comptabilite_recu",
        ],
        "cours_en_ligne": [
            "service_2d_cours_en_ligne_toque",
            "service_2d_cours_en_ligne_tableau",
            "service_2d_cours_en_ligne_ordinateur",
            "service_2d_cours_en_ligne_livre",
        ],
        "plans_et_dessin_technique": [
            "service_2d_plans_et_dessin_technique_plan",
            "service_2d_plans_et_dessin_technique_equerre",
            "service_2d_plans_et_dessin_technique_compas",
            "service_2d_plans_et_dessin_technique_maison_3d",
        ],
        "solaire_et_groupes": [
            "service_2d_solaire_et_groupes_panneau",
            "service_2d_solaire_et_groupes_soleil",
            "service_2d_solaire_et_groupes_batterie",
            "service_2d_solaire_et_groupes_groupe",
        ],
        "soudure_et_ferronnerie": [
            "service_2d_soudure_et_ferronnerie_portail",
            "service_2d_soudure_et_ferronnerie_grille",
            "service_2d_soudure_et_ferronnerie_chalumeau",
            "service_2d_soudure_et_ferronnerie_masque",
        ],
        "desinsectisation": [
            "service_2d_desinsectisation_cafard",
            "service_2d_desinsectisation_souris",
            "service_2d_desinsectisation_pulverisateur",
            "service_2d_desinsectisation_bouclier",
        ],
        "tv_antennes_cameras": [
            "service_2d_tv_antennes_cameras_tv",
            "service_2d_tv_antennes_cameras_parabole",
            "service_2d_tv_antennes_cameras_camera",
            "service_2d_tv_antennes_cameras_interphone",
        ],
        "vitrerie_et_aluminium": [
            "service_2d_vitrerie_et_aluminium_fenetre",
            "service_2d_vitrerie_et_aluminium_vitre",
            "service_2d_vitrerie_et_aluminium_miroir",
            "service_2d_vitrerie_et_aluminium_porte_coulissante",
        ],
        "reparation_telephones": [
            "service_2d_reparation_telephones_telephone",
            "service_2d_reparation_telephones_ecran_fissure",
            "service_2d_reparation_telephones_batterie",
            "service_2d_reparation_telephones_engrenage",
        ],
        "mecanique_auto_moto": [
            "service_2d_mecanique_auto_moto_voiture",
            "service_2d_mecanique_auto_moto_moto",
            "service_2d_mecanique_auto_moto_cle",
            "service_2d_mecanique_auto_moto_bidon",
        ],
        "esthetique_et_ongles": [
            "service_2d_esthetique_et_ongles_vernis",
            "service_2d_esthetique_et_ongles_etincelles",
            "service_2d_esthetique_et_ongles_pinceau",
            "service_2d_esthetique_et_ongles_rouge_a_levres",
        ],
        "cuisine_a_domicile": [
            "service_2d_cuisine_a_domicile_marmite",
            "service_2d_cuisine_a_domicile_toque",
            "service_2d_cuisine_a_domicile_couverts",
            "service_2d_cuisine_a_domicile_assiette",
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
