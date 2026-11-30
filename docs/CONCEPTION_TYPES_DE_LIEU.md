# Types de lieu et périmètre des demandes NexisHub

## Règles serveur

- Une nouvelle demande indique séparément le service et exactement un lieu parmi maison, appartement, bureau, commerce et site industriel. Le serveur valide le code du lieu sur chaque entrée de création. Les demandes historiques sans lieu connu gardent leur historique. La migration interdit aux nouvelles écritures de créer une demande sans lieu.
- Le prestataire enregistre les types qu’il accepte. Un choix vide ne donne aucune candidature. Le même contrôle d’éligibilité sert à la recherche, aux notifications, à l’accès aux demandes ouvertes et à la création d’un devis. Il s’ajoute aux règles de service, de commune et de disponibilité. Les demandes déjà prises en charge restent consultables par leurs participants.
- Un site industriel exige un espace entreprise vérifié, utilisé par un membre autorisé. Le statut doit venir de la vérification serveur de l’entreprise. Lorsque cette preuve manque, le serveur refuse l’accès et le devis pour ce lieu. La règle précise des bureaux est à confirmer.
- Les contrôles au moment d’écrire le devis et la création du devis sont dans la même transaction. Une course avec un changement d’éligibilité se règle par un verrou côté serveur. Le rejeu garde un seul résultat. Un devis déjà accepté et les opérations financières engagées suivent leurs règles actuelles.

## Périmètre du service

Le catalogue serveur publie une version de la fiche « Inclus / Non inclus » par service. À la création, le serveur copie son identifiant de version et les deux listes dans la demande. Le client voit les listes avant l’envoi. Si la version affichée a changé, il relit la fiche actuelle avant de confirmer. Modifier le catalogue après l’envoi laisse la copie de la demande et les éléments consultés en litige intacts. Une demande historique sans fiche reste signalée comme telle.

## Parcours et cas limites

Sur iOS puis Android, le choix du lieu précède le service. Le récapitulatif montre le lieu et la fiche du service tels que le serveur les connaît. Un retour arrière permet de corriger le choix avant l’envoi. Tous les autres points de création doivent aussi fournir un lieu explicite pour conserver leurs parcours.

## Vérification

Tester le lieu absent ou invalide, le prestataire sans choix et le refus d’un devis direct malgré un accès hors du parcours. Tester une entreprise vérifiée, la perte de vérification, les écritures concurrentes et le rejeu. Vérifier la migration depuis une base avec des demandes en cours et la conservation de la fiche après modification du catalogue. Compiler iOS puis Android et capturer sur simulateur ou émulateur le choix du lieu, la fiche et le récapitulatif.

## État du brouillon

Le serveur peut publier et relire les fiches de service, valider la version présentée au client et enregistrer sa copie dans la demande. Il enregistre aussi les lieux déclarés par un profil prestataire et refuse les sites industriels aux profils individuels. Le typage obligatoire des demandes et le filtrage des demandes et des devis restent à raccorder.

La publication d’une fiche se fait avec `python -m backend.app.service_scopes <service> <version> <fichier.json>`. Le fichier associe chaque langue fournie à deux listes `included` et `excluded`. Le français est requis. Une version déjà publiée ne change pas. Avant de publier en production, chaque parcours doit montrer la fiche et transmettre la version confirmée.
