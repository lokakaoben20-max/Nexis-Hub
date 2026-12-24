# Types de lieu, spécialités et périmètre des demandes NexisHub

## Règles serveur

- À la bascule, une demande standard porte un service, exactement une spécialité de ce service et un mode autorisé. Sur place, elle porte aussi exactement un type de lieu parmi maison, appartement, bureau, commerce et site industriel ; à distance elle ne porte pas de type de lieu. Le serveur valide ces éléments à la création. En base, une clé étrangère composite garantit l’appartenance de la spécialité au service.
- Le prestataire choisit ses spécialités parmi celles de ses services autorisés. Pour chaque spécialité, il choisit les modes acceptés par le catalogue et, uniquement pour le sur-place, les lieux où il l’exerce parmi les lieux acceptés par son profil. Un prestataire peut déclarer le débouchage dans les commerces et la recherche de fuite en maison sans recevoir de demande de recherche de fuite en commerce. La limite existante de trois services par prestataire s’applique toujours aux services.
- Le serveur ne retient que les prestataires ayant une combinaison explicite pour le service, la spécialité et le mode demandés, ainsi que le lieu et la zone en présentiel, sans modifier les conditions de disponibilité et de vérification. Le même contrôle couvre la recherche, les notifications, l’accès aux demandes ouvertes et la création de devis. Sans correspondance, la demande peut être enregistrée sans destinataire et le client en est informé. Les demandes déjà prises en charge restent consultables par leurs participants.
- Un site industriel exige un espace entreprise vérifié, utilisé par un membre autorisé. Le statut doit venir de la vérification serveur de l’entreprise. Lorsque cette preuve manque, le serveur refuse l’accès et le devis pour ce lieu. Les bureaux restent ouverts aux prestataires individuels vérifiés qui ont coché « Bureau ». Seuls les sites industriels exigent une entreprise vérifiée (décision du 30 novembre 2026).
- Les contrôles au moment d’écrire le devis et la création du devis sont dans la même transaction. Une course avec un changement d’éligibilité se règle par un verrou côté serveur. Le rejeu garde un seul résultat. Un devis déjà accepté et les opérations financières engagées suivent leurs règles actuelles.

## Catalogue et migration

- PostgreSQL conserve les spécialités dans une table rattachée à celle des services. Chaque ligne possède un identifiant stable, un code unique dans son service, des libellés pour les langues prises en charge, un ordre et un état actif ou archivé. Seule l’équipe autorisée crée, renomme, ordonne ou archive les spécialités, avec une trace de l’auteur et de la modification. Le service parent et le code sont immuables. Un futur service alimente la même table et les clients lisent le catalogue via l’API.
- Le serveur enregistre les combinaisons spécialité et lieu sélectionnées par chaque prestataire, avec une contrainte d’unicité. Retirer un service ou un lieu supprime les combinaisons concernées dans la même transaction. Un nouveau choix de spécialité ne confère aucune autorisation sur le service parent ni sur un site industriel.
- Une spécialité archivée disparaît des choix de nouvelles demandes et de profils. Sa référence et le libellé confirmé restent dans l’historique des demandes. Les demandes déjà ouvertes et qualifiées gardent leur spécialité et peuvent suivre leur cours avec les prestataires qui l’avaient déclarée et restent éligibles. Un rejeu à l’identique renvoie la demande d’origine même après archivage ou renommage. Réutiliser sa clé avec un autre lieu ou une autre spécialité est refusé.
- La migration Alembic préserve les demandes antérieures avec une classification incomplète quand la donnée manque. Les demandes historiques ouvertes sans classification complète requièrent une confirmation explicite du client avant toute nouvelle mise en relation ou nouveau devis. Les missions engagées poursuivent leur cycle. Les profils existants renseignent leurs combinaisons avant de recevoir des demandes qualifiées.
- À la bascule, la base exige le service, la spécialité et le mode, ainsi qu’un lieu pour le présentiel seulement. Préparer cette bascule avec l’import du catalogue validé et la mise à jour de tous les points d’entrée, y compris Telegram, WhatsApp et la Mini App. Une demande dont la classification manque ou est incohérente ne crée ni devis, ni notification, ni mouvement d’argent.

## Spécialités proposées à la validation

Les huit services sélectionnables viennent du [catalogue serveur](../backend/app/catalogue_initial.py). Les libellés ci-dessous sont proposés en français. Les déclinaisons en lingala et en anglais seront relues avant publication.

| Service | Spécialités proposées |
| --- | --- |
| Plomberie | Recherche et réparation de fuites · Débouchage de canalisations · Installation et réparation de robinets et sanitaires · Installation et réparation de pompes à eau · Installation et réparation de chauffe-eau |
| Électricité | Dépannage électrique · Installation de prises et d’interrupteurs · Installation de luminaires · Tableaux électriques et disjoncteurs · Onduleurs et alimentation de secours |
| Climatisation | Installation et mise en service · Entretien et nettoyage · Diagnostic et réparation · Déplacement et réinstallation |
| Informatique | Dépannage d’ordinateurs · Installation et configuration de logiciels · Réseaux Wi-Fi et câblés · Installation d’imprimantes et périphériques · Sauvegarde et récupération de données |
| Graphisme | Logo et identité visuelle · Affiches et flyers · Visuels pour réseaux sociaux · Mise en page de documents et brochures · Maquettes d’emballages et d’étiquettes |
| Coiffure | Coupe et entretien des cheveux · Tresses et nattes · Pose et coiffage de perruques · Coiffure de cérémonie · Soins capillaires |
| Nettoyage | Entretien courant · Nettoyage en profondeur · Nettoyage après travaux · Nettoyage de vitres · Nettoyage de canapés, tapis et matelas |
| Jardinage | Tonte et entretien des pelouses · Taille de haies et arbustes · Plantation et entretien des massifs · Désherbage et remise en état · Entretien de l’arrosage |
| Autre service | Entrée historique exclue de la création de demandes et des choix prestataires. « Mon besoin n’est pas dans la liste » transmet le besoin à l’équipe, sans mise en relation automatique. |

Cet extrait est la première proposition historique. Le [catalogue de référence des 68 spécialités](catalogue_specialites_proposition.json) précise les modes, les indications de diagnostic et le statut de chaque service. Les champs `service_key` et `code` correspondent aux pictogrammes du projet. Le lot n’active aucun service ni aucune spécialité et ne modifie aucun montant. Les traductions lingala/anglais et les fiches « Inclus / Non inclus » doivent être revues avant publication.

## Périmètre du service

Le catalogue serveur publie une version de la fiche « Inclus / Non inclus » par service. À la création, le serveur copie son identifiant de version et les deux listes dans la demande. Le client voit les listes avant l’envoi. Si la version affichée a changé, il relit la fiche actuelle avant de confirmer. Modifier le catalogue après l’envoi laisse la copie de la demande et les éléments consultés en litige intacts. Une demande historique sans fiche reste signalée comme telle.

## Parcours et cas limites

Sur les apps et les bots le client choisit le service puis une spécialité principale. Si les deux modes sont autorisés, il choisit sur place ou à distance. Le lieu est demandé seulement sur place. Changer de service efface la spécialité choisie. Le récapitulatif affiche la spécialité, le mode et le lieu applicable, ainsi que la fiche du service. Le prestataire peut déclarer plusieurs spécialités par service dès son inscription et préciser ses modes et lieux pour chacune. Ces écrans et leurs validations serveur restent à raccorder.

## Vérification

- Tester un triplet valide, un lieu absent ou invalide, puis une spécialité absente, inconnue, archivée ou rattachée à un autre service. Couvrir l’ajout d’un futur service et les droits de gestion du catalogue.
- Tester l’exclusion sur chacune des trois dimensions, y compris le prestataire qui couvre la spécialité et le lieu séparément. Vérifier le refus d’un devis direct, l’éligibilité d’une entreprise vérifiée et le retrait de sa vérification.
- Sous PostgreSQL, tester les écritures concurrentes, le rejeu à l’identique après modification du catalogue et le refus d’un rejeu avec un autre triplet. Vérifier la migration depuis une base avec des demandes ouvertes et engagées, ainsi que la conservation du libellé et de la fiche après une modification du catalogue.
- Après validation, compiler iOS puis Android et capturer sur simulateur ou émulateur le choix du lieu, du service et de la spécialité, la fiche et le récapitulatif.

## État du brouillon

Le serveur peut publier et relire les fiches de service, valider la version présentée au client et enregistrer sa copie dans la demande. Il enregistre aussi les lieux déclarés par un profil prestataire et refuse les sites industriels aux profils individuels. Quand une demande précise son type de lieu, le serveur le conserve, filtre les alertes sur ce choix et le vérifie à nouveau avant un devis. Une demande industrielle ne peut recevoir de devis tant qu’aucune entreprise vérifiée n’est utilisable par le serveur. Les parcours qui n’envoient pas encore le lieu restent compatibles dans ce brouillon. La spécialité et le typage obligatoire attendent le raccordement de tous les parcours de création.

La migration du catalogue crée les tables de spécialités et de journal. Un administrateur actif peut publier, renommer, réordonner ou archiver une spécialité avec `PUT /api/admin/services/{service_key}/specialties/{code}`. Le corps contient `names` en français, lingala et anglais, `position`, `is_active`, `modes` et `diagnostic`. Une spécialité sans classification ne sort pas dans le catalogue actif. L'indication de diagnostic décide du parcours de la demande : diagnostic obligatoire avant tout devis, au choix du prestataire, ou aucun (règles dans `CONCEPTION_MISSIONS.md`, « Diagnostic avant devis », et `backend/app/diagnostic.py`). Le prix d'un diagnostic est le réglage de chaque prestataire, offert ou payant (5 $ minimum), jamais l'indication du catalogue. `GET /api/services` renvoie les spécialités actives de chaque service. La liste proposée est à valider avant son inscription dans le catalogue. Les choix prestataires et l’utilisation du triplet dans les demandes et devis restent à raccorder.

La publication d’une fiche se fait avec `python -m backend.app.service_scopes <service> <version> <fichier.json>`. Le fichier associe chaque langue fournie à deux listes `included` et `excluded`. Le français est requis. Une version déjà publiée ne change pas. Avant de publier en production, chaque parcours doit montrer la fiche et transmettre la version confirmée.

## Spécialité absente

Le client garde son service, saisit le nom de la spécialité et décrit son besoin. Le dossier va dans la file existante de qualification de l’équipe, sans mission, notification de prestataire ni paiement. Aucun texte client ne crée automatiquement une entrée du catalogue. L’API `POST /api/me/client-requests` conserve `service_key` et `requested_specialty` ensemble et exige une clé d’idempotence pour ce cas. Les écrans et le lien avec une spécialité publiée après qualification restent à développer.

## Inscription prestataire : choix multiples

L’API accepte une liste `specialties` avec `service_key`, `specialty_code`, `modes` et `place_types` à l’inscription. Elle enregistre l’ensemble dans la transaction du profil, sans contourner la vérification. `PUT /api/me/provider-profile/specialties` remplace ces choix ; un canal ancien qui n’envoie pas le champ à l’inscription ne les efface pas. Le serveur refuse les doublons, les spécialités non publiées, les modes non proposés et le site industriel sur un profil individuel. Tant que le matching complet n’est pas raccordé, ces choix ne changent pas l’affectation des missions.
