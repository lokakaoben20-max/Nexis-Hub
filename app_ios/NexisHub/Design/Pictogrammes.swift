import Foundation

/// Pictogramme 3D de chaque service (service_3d_<service>, modelé dans Blender
/// et rendu par outils/icones_3d/rendre.py) dans Resources/Pictogrammes.xcassets,
/// détouré. Une seule icône par service, qui ne change jamais (décision de Ben
/// du 2027-01-02). Même liste dans l'app Android.
enum Pictogrammes {
    static let byService: [String: String] = [
        "plomberie": "service_3d_plomberie",
        "electricite": "service_3d_electricite",
        "climatisation": "service_3d_climatisation",
        "informatique": "service_3d_informatique",
        "graphisme": "service_3d_graphisme",
        "coiffure": "service_3d_coiffure",
        "nettoyage": "service_3d_nettoyage",
        "jardinage": "service_3d_jardinage",
        "autre": "service_3d_autre",
        "peinture": "service_3d_peinture",
        "demenagement": "service_3d_demenagement",
        "bureautique": "service_3d_bureautique",
        "creation_web": "service_3d_creation_web",
        "electromenager": "service_3d_electromenager",
        "montage_et_petites_reparations": "service_3d_montage_et_petites_reparations",
        "montage_et_sous_titrage": "service_3d_montage_et_sous_titrage",
        "redaction_et_correction": "service_3d_redaction_et_correction",
        "reseaux_sociaux": "service_3d_reseaux_sociaux",
        "assistance_virtuelle": "service_3d_assistance_virtuelle",
        "traduction": "service_3d_traduction",
        "comptabilite": "service_3d_comptabilite",
        "cours_en_ligne": "service_3d_cours_en_ligne",
        "plans_et_dessin_technique": "service_3d_plans_et_dessin_technique",
        "solaire_et_groupes": "service_3d_solaire_et_groupes",
        "soudure_et_ferronnerie": "service_3d_soudure_et_ferronnerie",
        "desinsectisation": "service_3d_desinsectisation",
        "tv_antennes_cameras": "service_3d_tv_antennes_cameras",
        "vitrerie_et_aluminium": "service_3d_vitrerie_et_aluminium",
        "reparation_telephones": "service_3d_reparation_telephones",
        "mecanique_auto_moto": "service_3d_mecanique_auto_moto",
        "esthetique_et_ongles": "service_3d_esthetique_et_ongles",
        "cuisine_a_domicile": "service_3d_cuisine_a_domicile",
    ]

    /// Icône d'un service que l'app ne connaît pas encore (publié par le serveur).
    static let fallback = "service_3d_autre"

    static func icon(for service: Service) -> String {
        byService[service.rawValue] ?? fallback
    }

    static func icon(forCatalogId id: String, service: Service?) -> String {
        byService[id] ?? service.map(icon(for:)) ?? fallback
    }
}
