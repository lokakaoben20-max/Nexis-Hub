import SwiftUI

/// Associe des codes du catalogue à une ressource locale sans dépendre du libellé.
enum PictogrammesSpecialites {
    static let ressources: [String: String] = [
        "plomberie/fuites": "specialite_3d_plomberie_fuites",
        "plomberie/debouchage": "specialite_3d_plomberie_debouchage",
        "plomberie/robinets_sanitaires": "specialite_3d_plomberie_robinets_sanitaires",
        "plomberie/pompes_eau": "specialite_3d_plomberie_pompes_eau",
        "plomberie/chauffe_eau": "specialite_3d_plomberie_chauffe_eau",
        "electricite/depannage": "specialite_3d_electricite_depannage",
        "electricite/prises_interrupteurs": "specialite_3d_electricite_prises_interrupteurs",
        "electricite/luminaires": "specialite_3d_electricite_luminaires",
        "electricite/tableaux_disjoncteurs": "specialite_3d_electricite_tableaux_disjoncteurs",
        "electricite/onduleurs_secours": "specialite_3d_electricite_onduleurs_secours",
        "climatisation/installation": "specialite_3d_climatisation_installation",
        "climatisation/entretien": "specialite_3d_climatisation_entretien",
        "climatisation/diagnostic_reparation": "specialite_3d_climatisation_diagnostic_reparation",
        "climatisation/deplacement_reinstallation": "specialite_3d_climatisation_deplacement_reinstallation",
        "coiffure/coupe": "specialite_3d_coiffure_coupe",
        "coiffure/tresses_nattes": "specialite_3d_coiffure_tresses_nattes",
        "coiffure/perruques": "specialite_3d_coiffure_perruques",
        "coiffure/ceremonie": "specialite_3d_coiffure_ceremonie",
        "coiffure/soins_capillaires": "specialite_3d_coiffure_soins_capillaires",
        "nettoyage/entretien_courant": "specialite_3d_nettoyage_entretien_courant",
        "nettoyage/nettoyage_profond": "specialite_3d_nettoyage_nettoyage_profond",
        "nettoyage/apres_travaux": "specialite_3d_nettoyage_apres_travaux",
        "nettoyage/vitres": "specialite_3d_nettoyage_vitres",
        "nettoyage/canapes_tapis_matelas": "specialite_3d_nettoyage_canapes_tapis_matelas",
        "jardinage/tonte": "specialite_3d_jardinage_tonte",
        "jardinage/taille_haies": "specialite_3d_jardinage_taille_haies",
        "jardinage/plantation": "specialite_3d_jardinage_plantation",
        "jardinage/desherbage": "specialite_3d_jardinage_desherbage",
        "jardinage/arrosage": "specialite_3d_jardinage_arrosage",
        "peinture/interieure": "specialite_3d_peinture_interieure",
        "peinture/exterieure": "specialite_3d_peinture_exterieure",
        "peinture/preparation_murs_plafonds": "specialite_3d_peinture_preparation_murs_plafonds",
        "peinture/retouches_finitions": "specialite_3d_peinture_retouches_finitions",
        "demenagement/residentiel": "specialite_3d_demenagement_residentiel",
        "demenagement/bureaux": "specialite_3d_demenagement_bureaux",
        "demenagement/emballage": "specialite_3d_demenagement_emballage",
        "demenagement/montage_mobilier": "specialite_3d_demenagement_montage_mobilier",
        "informatique/reseaux_wifi_cables": "specialite_3d_informatique_reseaux_wifi_cables",
        "informatique/installation_peripheriques": "specialite_3d_informatique_installation_peripheriques",
        "informatique/recuperation_support": "specialite_3d_informatique_recuperation_support",
        "informatique/depannage_logiciel": "specialite_3d_informatique_depannage_logiciel",
        "informatique/configuration_logiciels": "specialite_3d_informatique_configuration_logiciels",
        "informatique/configuration_peripheriques": "specialite_3d_informatique_configuration_peripheriques",
        "informatique/sauvegarde_restaurations": "specialite_3d_informatique_sauvegarde_restaurations",
        "informatique/depannage_materiel": "specialite_3d_informatique_depannage_materiel",
        "graphisme/logo_identite": "specialite_3d_graphisme_logo_identite",
        "graphisme/affiches_flyers": "specialite_3d_graphisme_affiches_flyers",
        "graphisme/visuels_sociaux": "specialite_3d_graphisme_visuels_sociaux",
        "graphisme/brochures": "specialite_3d_graphisme_brochures",
        "graphisme/emballages_etiquettes": "specialite_3d_graphisme_emballages_etiquettes",
        "bureautique/cv": "specialite_3d_bureautique_cv",
        "bureautique/tableurs": "specialite_3d_bureautique_tableurs",
        "bureautique/saisie_mise_en_forme": "specialite_3d_bureautique_saisie_mise_en_forme",
        "bureautique/presentations": "specialite_3d_bureautique_presentations",
        "bureautique/conversion_organisation": "specialite_3d_bureautique_conversion_organisation",
        "redaction_et_correction/correction": "specialite_3d_redaction_et_correction_correction",
        "redaction_et_correction/lettres_courriers": "specialite_3d_redaction_et_correction_lettres_courriers",
        "redaction_et_correction/transcription_audio": "specialite_3d_redaction_et_correction_transcription_audio",
        "creation_web/pages_vitrines": "specialite_3d_creation_web_pages_vitrines",
        "creation_web/mise_a_jour": "specialite_3d_creation_web_mise_a_jour",
        "creation_web/formulaires": "specialite_3d_creation_web_formulaires",
        "montage_et_sous_titrage/montage_court": "specialite_3d_montage_et_sous_titrage_montage_court",
        "montage_et_sous_titrage/sous_titrage": "specialite_3d_montage_et_sous_titrage_sous_titrage",
        "montage_et_petites_reparations/montage_meubles": "specialite_3d_montage_et_petites_reparations_montage_meubles",
        "montage_et_petites_reparations/rideaux_etageres": "specialite_3d_montage_et_petites_reparations_rideaux_etageres",
        "montage_et_petites_reparations/portes_poignees": "specialite_3d_montage_et_petites_reparations_portes_poignees",
        "electromenager/machines_laver": "specialite_3d_electromenager_machines_laver",
        "electromenager/refrigerateurs": "specialite_3d_electromenager_refrigerateurs",
    ]

    static func ressource(service: String, specialite: String?) -> String {
        let id = service.hasPrefix("service_") ? String(service.dropFirst(8)) : service
        if let specialite, let ressource = ressources["\(id)/\(specialite)"] {
            return ressource
        }
        return Pictogrammes.icons(forCatalogId: id, service: nil)[0]
    }
}

/// Tenir le libellé visible à côté de l'icône ; le lecteur d'écran lit le libellé.
struct SpecialiteTile: View {
    let service: String
    let specialite: String?
    var size: CGFloat = 46

    var body: some View {
        ServiceTile(icons: [PictogrammesSpecialites.ressource(service: service, specialite: specialite)], size: size)
    }
}
