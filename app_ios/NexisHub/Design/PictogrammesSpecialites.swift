import SwiftUI

/// Associe des codes du catalogue à une ressource locale sans dépendre du libellé.
enum PictogrammesSpecialites {
    static let ressources: [String: String] = [
        "plomberie/fuites": "specialite_2d_plomberie_fuites",
        "plomberie/debouchage": "specialite_2d_plomberie_debouchage",
        "plomberie/robinets_sanitaires": "specialite_2d_plomberie_robinets_sanitaires",
        "plomberie/pompes_eau": "specialite_2d_plomberie_pompes_eau",
        "plomberie/chauffe_eau": "specialite_2d_plomberie_chauffe_eau",
        "electricite/depannage": "specialite_2d_electricite_depannage",
        "electricite/prises_interrupteurs": "specialite_2d_electricite_prises_interrupteurs",
        "electricite/luminaires": "specialite_2d_electricite_luminaires",
        "electricite/tableaux_disjoncteurs": "specialite_2d_electricite_tableaux_disjoncteurs",
        "electricite/onduleurs_secours": "specialite_2d_electricite_onduleurs_secours",
        "climatisation/installation": "specialite_2d_climatisation_installation",
        "climatisation/entretien": "specialite_2d_climatisation_entretien",
        "climatisation/diagnostic_reparation": "specialite_2d_climatisation_diagnostic_reparation",
        "climatisation/deplacement_reinstallation": "specialite_2d_climatisation_deplacement_reinstallation",
        "coiffure/coupe": "specialite_2d_coiffure_coupe",
        "coiffure/tresses_nattes": "specialite_2d_coiffure_tresses_nattes",
        "coiffure/perruques": "specialite_2d_coiffure_perruques",
        "coiffure/ceremonie": "specialite_2d_coiffure_ceremonie",
        "coiffure/soins_capillaires": "specialite_2d_coiffure_soins_capillaires",
        "nettoyage/entretien_courant": "specialite_2d_nettoyage_entretien_courant",
        "nettoyage/nettoyage_profond": "specialite_2d_nettoyage_nettoyage_profond",
        "nettoyage/apres_travaux": "specialite_2d_nettoyage_apres_travaux",
        "nettoyage/vitres": "specialite_2d_nettoyage_vitres",
        "nettoyage/canapes_tapis_matelas": "specialite_2d_nettoyage_canapes_tapis_matelas",
        "jardinage/tonte": "specialite_2d_jardinage_tonte",
        "jardinage/taille_haies": "specialite_2d_jardinage_taille_haies",
        "jardinage/plantation": "specialite_2d_jardinage_plantation",
        "jardinage/desherbage": "specialite_2d_jardinage_desherbage",
        "jardinage/arrosage": "specialite_2d_jardinage_arrosage",
        "peinture/interieure": "specialite_2d_peinture_interieure",
        "peinture/exterieure": "specialite_2d_peinture_exterieure",
        "peinture/preparation_murs_plafonds": "specialite_2d_peinture_preparation_murs_plafonds",
        "peinture/retouches_finitions": "specialite_2d_peinture_retouches_finitions",
        "demenagement/residentiel": "specialite_2d_demenagement_residentiel",
        "demenagement/bureaux": "specialite_2d_demenagement_bureaux",
        "demenagement/emballage": "specialite_2d_demenagement_emballage",
        "demenagement/montage_mobilier": "specialite_2d_demenagement_montage_mobilier",
        "informatique/reseaux_wifi_cables": "specialite_2d_informatique_reseaux_wifi_cables",
        "informatique/installation_peripheriques": "specialite_2d_informatique_installation_peripheriques",
        "informatique/recuperation_support": "specialite_2d_informatique_recuperation_support",
        "informatique/depannage_logiciel": "specialite_2d_informatique_depannage_logiciel",
        "informatique/configuration_logiciels": "specialite_2d_informatique_configuration_logiciels",
        "informatique/configuration_peripheriques": "specialite_2d_informatique_configuration_peripheriques",
        "informatique/sauvegarde_restaurations": "specialite_2d_informatique_sauvegarde_restaurations",
        "informatique/depannage_materiel": "specialite_2d_informatique_depannage_materiel",
        "graphisme/logo_identite": "specialite_2d_graphisme_logo_identite",
        "graphisme/affiches_flyers": "specialite_2d_graphisme_affiches_flyers",
        "graphisme/visuels_sociaux": "specialite_2d_graphisme_visuels_sociaux",
        "graphisme/brochures": "specialite_2d_graphisme_brochures",
        "graphisme/emballages_etiquettes": "specialite_2d_graphisme_emballages_etiquettes",
        "bureautique/cv": "specialite_2d_bureautique_cv",
        "bureautique/tableurs": "specialite_2d_bureautique_tableurs",
        "bureautique/saisie_mise_en_forme": "specialite_2d_bureautique_saisie_mise_en_forme",
        "bureautique/presentations": "specialite_2d_bureautique_presentations",
        "bureautique/conversion_organisation": "specialite_2d_bureautique_conversion_organisation",
        "redaction_et_correction/correction": "specialite_2d_redaction_et_correction_correction",
        "redaction_et_correction/lettres_courriers": "specialite_2d_redaction_et_correction_lettres_courriers",
        "redaction_et_correction/transcription_audio": "specialite_2d_redaction_et_correction_transcription_audio",
        "creation_web/pages_vitrines": "specialite_2d_creation_web_pages_vitrines",
        "creation_web/mise_a_jour": "specialite_2d_creation_web_mise_a_jour",
        "creation_web/formulaires": "specialite_2d_creation_web_formulaires",
        "montage_et_sous_titrage/montage_court": "specialite_2d_montage_et_sous_titrage_montage_court",
        "montage_et_sous_titrage/sous_titrage": "specialite_2d_montage_et_sous_titrage_sous_titrage",
        "montage_et_petites_reparations/montage_meubles": "specialite_2d_montage_et_petites_reparations_montage_meubles",
        "montage_et_petites_reparations/rideaux_etageres": "specialite_2d_montage_et_petites_reparations_rideaux_etageres",
        "montage_et_petites_reparations/portes_poignees": "specialite_2d_montage_et_petites_reparations_portes_poignees",
        "electromenager/machines_laver": "specialite_2d_electromenager_machines_laver",
        "electromenager/refrigerateurs": "specialite_2d_electromenager_refrigerateurs",
    ]

    /// Variante transparente réservée aux fiches « i » : le pictogramme seul, sans
    /// le carré bleu clair du catalogue (PictogrammesFiches.xcassets, produit par
    /// outils/pictogrammes_fiches.py). nil si la spécialité n'en a pas.
    static func ressourceFiche(service: String, specialite: String) -> String? {
        let id = service.hasPrefix("service_") ? String(service.dropFirst(8)) : service
        guard let ressource = ressources["\(id)/\(specialite)"],
              ressource.hasPrefix("specialite_2d_") else { return nil }
        return "fiche_2d_" + ressource.dropFirst("specialite_2d_".count)
    }

    static func ressource(service: String, specialite: String?) -> String {
        let id = service.hasPrefix("service_") ? String(service.dropFirst(8)) : service
        if let specialite, let ressource = ressources["\(id)/\(specialite)"] {
            return ressource
        }
        return Pictogrammes.icons(forCatalogId: id, service: nil)[0]
    }
}

/// Tenir le libellé visible à côté de l'icône ; le lecteur d'écran lit le libellé.
///
/// En mode sombre, l'image du catalogue (carré bleu clair sur blanc) ferait une
/// tache claire : le carré est alors dessiné ici, teinté du bleu du thème, avec
/// la variante transparente du pictogramme (éclaircie pour le sombre). Les
/// icônes du catalogue ne changent pas (choix de Ben, 05/12).
struct SpecialiteTile: View {
    let service: String
    let specialite: String?
    var size: CGFloat = 46

    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        if colorScheme == .dark, let specialite,
           let fiche = PictogrammesSpecialites.ressourceFiche(service: service, specialite: specialite) {
            RoundedRectangle(cornerRadius: size * 0.24, style: .continuous)
                .fill(Nexis.accent.opacity(0.16))
                .frame(width: size, height: size)
                .overlay {
                    Image(fiche).resizable().renderingMode(.original).scaledToFit()
                        .frame(width: size * 0.72, height: size * 0.72)
                }
                .accessibilityHidden(true)
        } else {
            ServiceTile(icons: [PictogrammesSpecialites.ressource(service: service, specialite: specialite)], size: size)
        }
    }
}
