# Pictogrammes de spécialité NexisHub

Chaque spécialité a **une seule icône**, un objet 3D que l'on reconnaît tout de
suite, jamais deux fois le même dans un service (décision de Ben du 2 janvier
2027). Plus de médaillon ni d'icône qui change. Les applications natives
embarquent les mêmes 118 PNG (`specialite_3d_<service>_<code>`), rendus par
`outils/icones_3d/rendre.py` ; `outils/icones_3d/verifier.py` contrôle en CI que
les deux apps ont les mêmes images.

Les applications ne dérivent jamais un code à partir d'un libellé traduit. Le
serveur reste propriétaire du catalogue et de la publication. Une spécialité
que l'app ne connaît pas encore reprend l'icône de son service, ou celle
d'« Autre service » si le service est inconnu.

| Service (suffixe de la clé) | Code | Libellé de référence | Objet montré (`specialites.py`) |
| --- | --- | --- | --- |
| `plomberie` | `fuites` | Recherche et réparation de fuites | `plomberie_tuyau` |
| `plomberie` | `debouchage` | Débouchage de canalisations | `ventouse` |
| `plomberie` | `robinets_sanitaires` | Installation et réparation de robinets et sanitaires | `plomberie_toilettes` |
| `plomberie` | `pompes_eau` | Installation et réparation de pompes à eau | `pompe` |
| `plomberie` | `chauffe_eau` | Installation et réparation de chauffe-eau | `chauffe_eau` |
| `electricite` | `depannage` | Dépannage électrique | `multimetre` |
| `electricite` | `prises_interrupteurs` | Installation de prises et d’interrupteurs | `electricite_prise` |
| `electricite` | `luminaires` | Installation de luminaires | `electricite_ampoule` |
| `electricite` | `tableaux_disjoncteurs` | Tableaux électriques et disjoncteurs | `tableau_disjoncteurs` |
| `electricite` | `onduleurs_secours` | Onduleurs et alimentation de secours | `onduleur` |
| `climatisation` | `installation` | Installation et mise en service | `unite_exterieure` |
| `climatisation` | `entretien` | Entretien et nettoyage | `clim_propre` |
| `climatisation` | `diagnostic_reparation` | Diagnostic et réparation | `manometre` |
| `climatisation` | `deplacement_reinstallation` | Déplacement et réinstallation | `clim_fleches` |
| `coiffure` | `coupe` | Coupe et entretien des cheveux | `tondeuse_cheveux` |
| `coiffure` | `tresses_nattes` | Tresses et nattes | `tresse` |
| `coiffure` | `perruques` | Pose et coiffage de perruques | `perruque` |
| `coiffure` | `ceremonie` | Coiffure de cérémonie | `diademe` |
| `coiffure` | `soins_capillaires` | Soins capillaires | `flacon_soin` |
| `nettoyage` | `entretien_courant` | Entretien courant | `nettoyage_balai` |
| `nettoyage` | `nettoyage_profond` | Nettoyage en profondeur | `aspirateur` |
| `nettoyage` | `apres_travaux` | Nettoyage après travaux | `chantier_propre` |
| `nettoyage` | `vitres` | Nettoyage de vitres | `raclette` |
| `nettoyage` | `canapes_tapis_matelas` | Nettoyage de canapés, tapis et matelas | `canape` |
| `jardinage` | `tonte` | Tonte et entretien des pelouses | `tondeuse` |
| `jardinage` | `taille_haies` | Taille de haies et arbustes | `jardinage_secateur` |
| `jardinage` | `plantation` | Plantation et entretien des massifs | `jardinage_pot_fleurs` |
| `jardinage` | `desherbage` | Désherbage et remise en état | `jardinage_pelle` |
| `jardinage` | `arrosage` | Entretien de l’arrosage | `arroseur` |
| `peinture` | `interieure` | Peinture intérieure | `peinture_pinceau_large` |
| `peinture` | `exterieure` | Peinture extérieure | `maison_peinte` |
| `peinture` | `preparation_murs_plafonds` | Préparation des murs et plafonds | `spatule` |
| `peinture` | `retouches_finitions` | Retouches et finitions | `graphisme_pinceau` |
| `demenagement` | `residentiel` | Déménagement résidentiel | `maison` |
| `demenagement` | `bureaux` | Déménagement de bureaux | `immeuble` |
| `demenagement` | `emballage` | Emballage et déballage | `demenagement_carton` |
| `demenagement` | `montage_mobilier` | Démontage et remontage de mobilier | `meuble` |
| `informatique` | `reseaux_wifi_cables` | Réseaux Wi-Fi et câblés | `informatique_wifi` |
| `informatique` | `installation_peripheriques` | Installation physique d’imprimantes et de périphériques | `informatique_imprimante` |
| `informatique` | `recuperation_support` | Récupération de données sur support défectueux | `disque_dur` |
| `informatique` | `depannage_logiciel` | Dépannage logiciel d’ordinateurs | `ecran_engrenage` |
| `informatique` | `configuration_logiciels` | Installation et configuration de logiciels | `fenetre_reglages` |
| `informatique` | `configuration_peripheriques` | Configuration d’imprimantes et de périphériques | `souris_ordi` |
| `informatique` | `sauvegarde_restaurations` | Sauvegarde et restauration de données accessibles | `nuage_donnees` |
| `informatique` | `depannage_materiel` | Dépannage matériel d’ordinateurs | `puce` |
| `graphisme` | `logo_identite` | Logo et identité visuelle | `formes` |
| `graphisme` | `affiches_flyers` | Affiches et flyers | `affiche` |
| `graphisme` | `visuels_sociaux` | Visuels pour réseaux sociaux | `telephone_image` |
| `graphisme` | `brochures` | Mise en page graphique et brochures | `brochure` |
| `graphisme` | `emballages_etiquettes` | Maquettes d’emballages et d’étiquettes | `etiquette` |
| `bureautique` | `cv` | Création et mise en forme de CV | `cv` |
| `bureautique` | `tableurs` | Création de tableaux Excel ou Google Sheets | `bureautique_tableur` |
| `bureautique` | `saisie_mise_en_forme` | Saisie et mise en forme de documents | `assistance_virtuelle_clavier` |
| `bureautique` | `presentations` | Création de présentations | `bureautique_presentation` |
| `bureautique` | `conversion_organisation` | Conversion et organisation de documents | `documents_fleches` |
| `redaction_et_correction` | `correction` | Correction de textes | `page_coche` |
| `redaction_et_correction` | `lettres_courriers` | Rédaction de lettres et courriers | `redaction_et_correction_enveloppe` |
| `redaction_et_correction` | `transcription_audio` | Transcription audio | `redaction_et_correction_micro` |
| `creation_web` | `pages_vitrines` | Création de pages vitrines | `creation_web_navigateur` |
| `creation_web` | `mise_a_jour` | Mise à jour de sites | `fenetre_actualiser` |
| `creation_web` | `formulaires` | Création de formulaires en ligne | `creation_web_formulaire` |
| `montage_et_sous_titrage` | `montage_court` | Montage vidéo court | `montage_et_sous_titrage_camera` |
| `montage_et_sous_titrage` | `sous_titrage` | Sous-titrage vidéo | `montage_et_sous_titrage_sous_titres` |
| `montage_et_petites_reparations` | `montage_meubles` | Montage de meubles | `chaise` |
| `montage_et_petites_reparations` | `rideaux_etageres` | Pose de rideaux et d’étagères | `rideau_etagere` |
| `montage_et_petites_reparations` | `portes_poignees` | Réglage de portes et poignées | `porte` |
| `electromenager` | `machines_laver` | Diagnostic et réparation de machines à laver | `nettoyage_machine_laver` |
| `electromenager` | `refrigerateurs` | Diagnostic et réparation de réfrigérateurs | `electromenager_refrigerateur` |
| `reseaux_sociaux` | `animation_pages` | Animation de pages et de comptes | `reseaux_sociaux_coeur` |
| `reseaux_sociaux` | `creation_publications` | Création de publications | `appareil_photo` |
| `reseaux_sociaux` | `publicite_en_ligne` | Campagnes de publicité en ligne | `reseaux_sociaux_porte_voix` |
| `reseaux_sociaux` | `strategie_communication` | Stratégie de communication | `reseaux_sociaux_cible` |
| `assistance_virtuelle` | `saisie_donnees` | Saisie de données | `base_donnees` |
| `assistance_virtuelle` | `emails_agenda` | Gestion des e-mails et de l’agenda | `assistance_virtuelle_agenda` |
| `assistance_virtuelle` | `transcription` | Transcription audio et vidéo | `onde_sonore` |
| `assistance_virtuelle` | `recherches_en_ligne` | Recherches en ligne | `loupe` |
| `traduction` | `documents` | Traduction de documents | `page_traduction` |
| `traduction` | `sites_applications` | Traduction de sites et d’applications | `traduction_globe` |
| `traduction` | `interpretariat_video` | Interprétariat par appel vidéo | `traduction_appel_video` |
| `comptabilite` | `tenue_comptes` | Tenue des comptes d’un commerce | `livre_comptes` |
| `comptabilite` | `paie` | Préparation de la paie | `billets` |
| `comptabilite` | `declarations_fiscales` | Préparation des déclarations fiscales | `page_pourcent` |
| `comptabilite` | `etats_financiers` | États financiers | `comptabilite_graphique` |
| `cours_en_ligne` | `soutien_scolaire` | Soutien scolaire | `cours_en_ligne_livre` |
| `cours_en_ligne` | `preparation_exetat` | Préparation à l’Exetat | `diplome` |
| `cours_en_ligne` | `langues` | Cours de langues | `bulle_abc` |
| `cours_en_ligne` | `informatique_base` | Initiation à l’informatique | `informatique_ecran` |
| `plans_et_dessin_technique` | `plans_maison` | Plans de maison | `plans_et_dessin_technique_plan` |
| `plans_et_dessin_technique` | `dessin_assiste` | Dessin assisté par ordinateur | `plans_et_dessin_technique_compas` |
| `plans_et_dessin_technique` | `vues_3d` | Vues 3D d’aménagement | `plans_et_dessin_technique_maison_3d` |
| `solaire_et_groupes` | `panneaux_solaires` | Pose de panneaux solaires | `solaire_et_groupes_panneau` |
| `solaire_et_groupes` | `batteries_regulateurs` | Batteries et régulateurs solaires | `batterie_solaire` |
| `solaire_et_groupes` | `groupes_electrogenes` | Entretien et réparation de groupes électrogènes | `solaire_et_groupes_groupe` |
| `soudure_et_ferronnerie` | `portails_grilles` | Portails et grilles | `soudure_et_ferronnerie_portail` |
| `soudure_et_ferronnerie` | `portes_fenetres_metal` | Portes et fenêtres métalliques | `soudure_et_ferronnerie_grille` |
| `soudure_et_ferronnerie` | `reparations_soudure` | Réparations par soudure | `soudure_et_ferronnerie_chalumeau` |
| `desinsectisation` | `cafards_insectes` | Cafards et insectes | `desinsectisation_cafard` |
| `desinsectisation` | `rats_souris` | Rats et souris | `desinsectisation_souris` |
| `desinsectisation` | `moustiques` | Traitement contre les moustiques | `moustique` |
| `desinsectisation` | `termites` | Termites | `termite` |
| `tv_antennes_cameras` | `pose_tv` | Pose de TV et support mural | `tv_murale` |
| `tv_antennes_cameras` | `antenne_decodeur` | Antenne et décodeur | `tv_antennes_cameras_parabole` |
| `tv_antennes_cameras` | `cameras_surveillance` | Caméras de surveillance | `tv_antennes_cameras_camera` |
| `tv_antennes_cameras` | `interphone` | Interphone et sonnette | `tv_antennes_cameras_interphone` |
| `vitrerie_et_aluminium` | `remplacement_vitres` | Remplacement de vitres | `vitrerie_et_aluminium_vitre` |
| `vitrerie_et_aluminium` | `menuiserie_aluminium` | Fenêtres et portes en aluminium | `vitrerie_et_aluminium_porte_coulissante` |
| `vitrerie_et_aluminium` | `miroirs` | Pose de miroirs | `vitrerie_et_aluminium_miroir` |
| `reparation_telephones` | `ecran` | Remplacement d’écran | `reparation_telephones_ecran_fissure` |
| `reparation_telephones` | `batterie_charge` | Batterie et prise de charge | `reparation_telephones_batterie` |
| `reparation_telephones` | `logiciel` | Problèmes de logiciel | `telephone_engrenage` |
| `mecanique_auto_moto` | `vidange_entretien` | Vidange et entretien courant | `mecanique_auto_moto_bidon` |
| `mecanique_auto_moto` | `diagnostic_panne` | Diagnostic de panne | `mecanique_auto_moto_cle` |
| `mecanique_auto_moto` | `batterie_demarrage` | Batterie et démarrage | `batterie_voiture` |
| `esthetique_et_ongles` | `manucure_pedicure` | Manucure et pédicure | `main_ongles` |
| `esthetique_et_ongles` | `pose_ongles` | Pose d’ongles | `faux_ongles` |
| `esthetique_et_ongles` | `maquillage` | Maquillage | `esthetique_et_ongles_rouge_a_levres` |
| `cuisine_a_domicile` | `cuisinier_evenement` | Cuisinier pour un événement | `toque_chef` |
| `cuisine_a_domicile` | `repas_semaine` | Repas de la semaine | `assiette_couverts` |
