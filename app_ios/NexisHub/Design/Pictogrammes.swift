import Foundation

/// Pictogrammes 3D des services (service_3d_*, modelés dans Blender et rendus par
/// outils/icones_3d/rendre.py) dans Resources/Pictogrammes.xcassets, détourés.
/// L'ordre correspond à l'app Android : l'icône principale ouvre et clôt le tour.
enum Pictogrammes {
    static let byService: [String: [String]] = [
        "plomberie": [
            "service_3d_plomberie_tuyau",
            "service_3d_plomberie_cle_plate",
            "service_3d_plomberie_douche",
            "service_3d_plomberie_toilettes",
        ],
        "electricite": [
            "service_3d_electricite_eclair",
            "service_3d_electricite_prise",
            "service_3d_electricite_ampoule",
            "service_3d_electricite_marche_arret",
        ],
        "climatisation": [
            "service_3d_climatisation_flocon",
            "service_3d_climatisation_ventilateur",
            "service_3d_climatisation_souffle_air",
            "service_3d_climatisation_thermometre",
        ],
        "informatique": [
            "service_3d_informatique_ordinateur_portable",
            "service_3d_informatique_ecran",
            "service_3d_informatique_imprimante",
            "service_3d_informatique_wifi",
        ],
        "graphisme": [
            "service_3d_graphisme_plume",
            "service_3d_graphisme_palette",
            "service_3d_graphisme_pinceau",
            "service_3d_graphisme_image",
        ],
        "coiffure": [
            "service_3d_coiffure_ciseaux",
            "service_3d_coiffure_rasoir_electrique",
            "service_3d_coiffure_seche_cheveux",
            "service_3d_coiffure_fauteuil",
        ],
        "nettoyage": [
            "service_3d_nettoyage_vaporisateur",
            "service_3d_nettoyage_balai",
            "service_3d_nettoyage_machine_laver",
            "service_3d_nettoyage_distributeur_savon",
        ],
        "jardinage": [
            "service_3d_jardinage_arrosoir",
            "service_3d_jardinage_pelle",
            "service_3d_jardinage_secateur",
            "service_3d_jardinage_pot_fleurs",
        ],
        "autre": ["service_3d_autre_grille"],
        "peinture": [
            "service_3d_peinture_rouleau",
            "service_3d_peinture_seau",
            "service_3d_peinture_palette",
            "service_3d_peinture_pinceau_large",
        ],
        "demenagement": [
            "service_3d_demenagement_camion",
            "service_3d_demenagement_carton",
            "service_3d_demenagement_cle",
            "service_3d_demenagement_camion_remorque",
        ],
        "bureautique": [
            "service_3d_bureautique_document",
            "service_3d_bureautique_tableur",
            "service_3d_bureautique_dossier",
            "service_3d_bureautique_presentation",
        ],
        "creation_web": [
            "service_3d_creation_web_navigateur",
            "service_3d_creation_web_code",
            "service_3d_creation_web_curseur",
            "service_3d_creation_web_formulaire",
        ],
        "electromenager": [
            "service_3d_electromenager_refrigerateur",
            "service_3d_electromenager_cuisiniere",
            "service_3d_electromenager_micro_ondes",
            "service_3d_electromenager_fer_a_repasser",
        ],
        "montage_et_petites_reparations": [
            "service_3d_montage_et_petites_reparations_marteau",
            "service_3d_montage_et_petites_reparations_perceuse",
            "service_3d_montage_et_petites_reparations_tournevis",
            "service_3d_montage_et_petites_reparations_metre",
        ],
        "montage_et_sous_titrage": [
            "service_3d_montage_et_sous_titrage_clap",
            "service_3d_montage_et_sous_titrage_camera",
            "service_3d_montage_et_sous_titrage_pellicule",
            "service_3d_montage_et_sous_titrage_sous_titres",
        ],
        "redaction_et_correction": [
            "service_3d_redaction_et_correction_stylo_plume",
            "service_3d_redaction_et_correction_carnet",
            "service_3d_redaction_et_correction_enveloppe",
            "service_3d_redaction_et_correction_micro",
        ],
        "reseaux_sociaux": [
            "service_3d_reseaux_sociaux_porte_voix",
            "service_3d_reseaux_sociaux_pouce",
            "service_3d_reseaux_sociaux_coeur",
            "service_3d_reseaux_sociaux_cible",
        ],
        "assistance_virtuelle": [
            "service_3d_assistance_virtuelle_casque",
            "service_3d_assistance_virtuelle_clavier",
            "service_3d_assistance_virtuelle_agenda",
            "service_3d_assistance_virtuelle_arobase",
        ],
        "traduction": [
            "service_3d_traduction_bulles",
            "service_3d_traduction_globe",
            "service_3d_traduction_dictionnaire",
            "service_3d_traduction_appel_video",
        ],
        "comptabilite": [
            "service_3d_comptabilite_calculatrice",
            "service_3d_comptabilite_graphique",
            "service_3d_comptabilite_pieces",
            "service_3d_comptabilite_recu",
        ],
        "cours_en_ligne": [
            "service_3d_cours_en_ligne_toque",
            "service_3d_cours_en_ligne_tableau",
            "service_3d_cours_en_ligne_ordinateur",
            "service_3d_cours_en_ligne_livre",
        ],
        "plans_et_dessin_technique": [
            "service_3d_plans_et_dessin_technique_plan",
            "service_3d_plans_et_dessin_technique_equerre",
            "service_3d_plans_et_dessin_technique_compas",
            "service_3d_plans_et_dessin_technique_maison_3d",
        ],
        "solaire_et_groupes": [
            "service_3d_solaire_et_groupes_panneau",
            "service_3d_solaire_et_groupes_soleil",
            "service_3d_solaire_et_groupes_batterie",
            "service_3d_solaire_et_groupes_groupe",
        ],
        "soudure_et_ferronnerie": [
            "service_3d_soudure_et_ferronnerie_portail",
            "service_3d_soudure_et_ferronnerie_grille",
            "service_3d_soudure_et_ferronnerie_chalumeau",
            "service_3d_soudure_et_ferronnerie_masque",
        ],
        "desinsectisation": [
            "service_3d_desinsectisation_cafard",
            "service_3d_desinsectisation_souris",
            "service_3d_desinsectisation_pulverisateur",
            "service_3d_desinsectisation_bouclier",
        ],
        "tv_antennes_cameras": [
            "service_3d_tv_antennes_cameras_tv",
            "service_3d_tv_antennes_cameras_parabole",
            "service_3d_tv_antennes_cameras_camera",
            "service_3d_tv_antennes_cameras_interphone",
        ],
        "vitrerie_et_aluminium": [
            "service_3d_vitrerie_et_aluminium_fenetre",
            "service_3d_vitrerie_et_aluminium_vitre",
            "service_3d_vitrerie_et_aluminium_miroir",
            "service_3d_vitrerie_et_aluminium_porte_coulissante",
        ],
        "reparation_telephones": [
            "service_3d_reparation_telephones_telephone",
            "service_3d_reparation_telephones_ecran_fissure",
            "service_3d_reparation_telephones_batterie",
            "service_3d_reparation_telephones_engrenage",
        ],
        "mecanique_auto_moto": [
            "service_3d_mecanique_auto_moto_voiture",
            "service_3d_mecanique_auto_moto_moto",
            "service_3d_mecanique_auto_moto_cle",
            "service_3d_mecanique_auto_moto_bidon",
        ],
        "esthetique_et_ongles": [
            "service_3d_esthetique_et_ongles_vernis",
            "service_3d_esthetique_et_ongles_etincelles",
            "service_3d_esthetique_et_ongles_pinceau",
            "service_3d_esthetique_et_ongles_rouge_a_levres",
        ],
        "cuisine_a_domicile": [
            "service_3d_cuisine_a_domicile_marmite",
            "service_3d_cuisine_a_domicile_toque",
            "service_3d_cuisine_a_domicile_couverts",
            "service_3d_cuisine_a_domicile_assiette",
        ],
    ]

    /// Icône d'un service que l'app ne connaît pas encore (publié par le serveur).
    static let fallback = ["service_3d_autre_grille"]

    static func icons(for service: Service) -> [String] {
        byService[service.rawValue] ?? fallback
    }

    static func icons(forCatalogId id: String, service: Service?) -> [String] {
        byService[id] ?? service.map(icons(for:)) ?? fallback
    }
}
