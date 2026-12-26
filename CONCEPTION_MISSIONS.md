# Missions et devis : le backend est la seule mémoire

Plan complet : `/mnt/project-files/socle/plan-socle-missions-devis-2026-11-06.md`
(5 étapes). Ce document décrit les règles en place, étape par étape.

## Étape 1 : le backend crée et lit les missions

- `POST /api/bot/missions` (acteur obligatoire). Le client est l'acteur ; le
  backend attribue le numéro (séquence). Aucun canal ne choisit le numéro ni
  le client d'une mission.
- `creation_key` : choisie par le canal pour une demande, réutilisée à chaque
  nouvel essai. Même clé et même demande : la mission déjà créée est renvoyée
  (`created: false`). Même clé, demande différente : refus `creation_key_reused`.
  Unique par compte client (contrainte en base, qui tranche aussi deux
  demandes simultanées).
- Photos et notes vocales (`mission_media`) : rangées avec leur canal, parce
  qu'un identifiant de fichier n'a de sens que pour le canal qui l'a reçu.
- Prestataires prévenus (`mission_alerts`), écrits dans la même transaction
  que la mission. Le canal Telegram les choisit (seul canal des prestataires) ;
  le backend écarte le client lui-même. Seul un prestataire prévenu peut
  envoyer un devis (`provider_not_alerted`, 403), et les relances de 10 et
  20 minutes ne vont qu'aux prévenus.
- `GET /api/bot/missions/{id}` (acteur obligatoire) : client, prestataire
  choisi ou auteur d'un devis, prestataire prévenu, admin. Pour tout autre :
  404, comme un numéro inconnu. Seuls le client et l'admin voient la liste
  des prévenus.
- `GET /api/me/missions?role=client|provider` : missions commandées, ou
  confiées (devis accepté).
- `GET /api/admin/missions?status=` et `GET /api/admin/stats` : admin seulement.

## Étape 2 : le paiement se fait sur le devis enregistré

- Devis (`POST /api/bot/quotes`, acteur = prestataire prévenu) : seulement
  tant que la mission est ouverte (`pending` ou `quoted`), sinon
  `mission_not_open`. Jamais sur sa propre mission (`provider_is_client`).
- Acceptation (`POST /api/bot/quotes/{id}/accept`, acteur = client) : un seul
  devis accepté par mission, les autres sont refusés d'office. Rejouer la même
  acceptation renvoie le même résultat ; accepter un autre devis ensuite :
  `quote_not_open`. Un devis accepté ne se refuse plus.
- `GET /api/bot/quotes/{id}` : client de la mission, auteur du devis, admin.
  Pour tout autre : `quote_not_found` (404), comme un numéro inconnu.
- `GET /api/bot/quotes/{id}/pdf` (`backend/app/devis_pdf.py`) : le même devis
  en PDF, pour les mêmes personnes, dans la langue de qui le demande. Il ne
  montre ni commission, ni net, ni identité du client. Il ne lit que des
  faits figés à l'envoi (`bot_quotes.document_facts` : nom de l'auteur,
  service, commune, date de validité promise, versions des conditions qu'il
  avait acceptées) et les lignes du devis : un nom changé ensuite ne change
  aucun PDF, deux lectures donnent le même fichier. Mise en page Typst
  (`backend/app/pdf/devis.typ`), où un texte écrit par une personne arrive
  comme une donnée, jamais comme du code. Bouton « Devis en PDF »
  (`quote_pdf_<n>`) sur Telegram (client et prestataire) et WhatsApp (client).
  Les devis d'entreprise (en-tête légal figé) attendent les comptes entreprises.
- Paiement (wallet `POST /api/bot/missions/{id}/fund`, Mobile Money
  `POST /api/bot/missions/{id}/payment-intents`) : le canal n'envoie que le
  numéro du devis. Montant, devise, prestataire et urgence sont relus dans le
  devis et la mission enregistrés (`ledger.funding_terms`). Un devis non
  accepté : `quote_not_accepted`. Payer ne crée jamais de mission.

## Étape 3 : le bot Telegram passe par le backend

- Création : le bot choisit les prestataires à prévenir, envoie la demande
  avec une `creation_key` tirée au récapitulatif, et ne prévient que la liste
  renvoyée par le backend. Backend injoignable : rien n'est créé, personne
  n'est prévenu, la demande reste à l'écran pour un nouvel essai avec la même clé.
- Boutons des devis : `quote_accept_{id}`, `quote_reject_{id}`,
  `qpay_mobile_{id}`, `qpay_op_{id}_{opérateur}`, `qpay_wallet_{id}`, avec le
  numéro du devis du backend. Les anciens boutons (numéros de `db.py`) ne sont
  jamais interprétés : ils répondent « bouton plus actif ».
- Mes missions, historique, écrans admin : lus dans le backend. Backend
  injoignable : « service indisponible », jamais une liste locale.

## Étape 4 : la Mini App

- `/api/profile/{id}` lit les missions commandées et confiées dans le backend
  (`client_missions`, `provider_missions`) ; `null` si le backend ne répond
  pas, et la page affiche « Missions indisponibles pour le moment ».

## Étape 5 : `db.py` sans missions

- `db.py` n'a plus de tables `missions`, `quotes`, `reviews` ni de compteur de
  missions par client. Au premier démarrage, les lignes des anciennes tables
  sont écrites dans `<base>_anciennes_missions.json` à côté de la base, puis
  les tables sont supprimées. L'archive est écrite entière avant toute
  suppression ; si elle ne peut pas l'être, rien n'est supprimé. Une archive
  déjà présente n'est jamais écrasée : le bot refuse alors de démarrer.
- Le compteur « Missions totales » du profil vient du backend ; « ? » s'il
  ne répond pas.
- Restaient dans `db.py` (repris au backend par le chantier profils, puis `db.py` supprimé le 2026-11-14) : profils clients et prestataires, services, demandes
  de service (chantier profils, à faire ensuite).

## Lieu exact de la mission

Plan : `/mnt/project-files/localisation/plan-localisation-temps-reel-2026-11-07.md`
(étape 1, prérequis du suivi du prestataire en route).

- Création (`POST /api/bot/missions`) : `destination` obligatoire, avec
  `latitude`, `longitude` et `landmark` (repère écrit). Le backend vérifie :
  point réel dans un rectangle large autour de Kinshasa, seule zone servie
  (`crud.SERVICE_AREA`, sinon `destination_outside_service_area`), repère de
  3 à 300 caractères (`invalid_destination`). Coordonnées arrondies à
  6 décimales, espaces du repère normalisés. Le lieu fait partie de la demande
  idempotente : même `creation_key` avec un autre lieu, `creation_key_reused`.
- En base : `bot_missions.destination_latitude`, `destination_longitude`,
  `destination_landmark`, tous remplis ou tous vides (contrainte
  `ck_bot_missions_destination_complete` ; vides = mission créée avant cette
  étape).
- Le lieu n'est **jamais** dans la vue de la mission, ni dans les alertes ou
  les notifications. Il a sa propre route,
  `GET /api/bot/missions/{id}/destination` (`crud.destination_access`) :
  - client et admin : toujours ;
  - prestataire choisi : seulement si la mission est payée (`paid_escrow`) et
    `confirmed` ou `in_progress` (il doit s'y rendre ou y travailler) ;
  - prestataire prévenu, auteur d'un devis, prestataire choisi avant paiement
    ou après l'intervention, mission en litige : `destination_not_available`
    (403), il garde la commune ;
  - toute autre personne : `mission_not_found` (404), comme un numéro inconnu ;
  - mission sans lieu enregistré : `destination_unknown` (404).
- Bot Telegram : après la commune, le client envoie le point (bouton
  « 📍 Envoyer ma position » de Telegram, ou 📎 → Position pour un autre
  point ; une position en direct n'est lue qu'une fois, jamais suivie), puis
  écrit le repère. Le repère apparaît dans le récapitulatif. Si le backend
  refuse le lieu à la confirmation, rien n'est créé, personne n'est prévenu,
  et le client renvoie seulement le lieu avant de revenir au récapitulatif.
- Prestataire : bouton « 📍 Voir le lieu » sur les messages de paiement reçu,
  de démarrage et de fin ; le bot lit le lieu dans le backend à l'appui et
  l'envoie comme position Telegram avec le repère.

## Arrivée confirmée

Conception : `/mnt/project-files/localisation/confirmation-arrivee-et-devis-sur-place-2026-11-08.md`
(étapes 1 et 2, décisions de Ben du 8 novembre 2026). Code : `backend/app/presence.py`.

- Plus de « Démarrer la mission » : une mission payée (`confirmed` +
  `paid_escrow`) démarre quand l'arrivée du prestataire est **confirmée**, et
  seulement ainsi. Aucune route ne laisse le prestataire démarrer seul
  (`ledger.start_mission` reste interne ; `ledger.begin_work` démarre sans
  valider, dans la transaction de la présence).
- Confirmée par **un geste avec preuve** :
  - le client appuie « ✅ Oui, il est là » (`POST …/presence/confirm`) ;
  - ou le prestataire tape le **code de présence** à 4 chiffres que le client
    lui donne (`POST …/presence/code`).
  Le « 📍 Je suis arrivé » du prestataire (`POST …/presence/arrived`) ne
  confirme rien : il pose la question au client. La première réponse valide
  fait foi (verrou de la mission) : une seule présence enregistrée.
- Code de présence : HMAC de la clé `PRESENCE_CODE_KEY` (≥ 32 caractères, sinon
  `presence_not_configured`, 503) et du numéro de mission, jamais enregistré.
  Donné au client seulement (dans la question et `GET …/presence`), tant que
  la mission payée attend l'arrivée ; jamais au prestataire, jamais dans un
  journal. Code mal formé : `invalid_presence_code`, non compté. Mauvais code :
  `wrong_presence_code` avec `attempts_left`, compté et enregistré avant le
  refus. 5 mauvais codes : `presence_code_locked`, admin et client prévenus ;
  seul l'appui du client confirme ensuite.
- Question au client : photo (selfie d'inscription) et prénom du prestataire,
  code, rappel « n'acceptez et ne payez un devis que dans Nexis », boutons
  « Oui, il est là », « Pas encore », « Ce n'est pas lui ». Reposée par un
  nouvel appui du prestataire au plus toutes les 2 minutes, ou aussitôt après
  un « pas encore ».
- « Pas encore » (`…/presence/not-yet`) : rien ne bouge ; le prestataire est
  prévenu une fois par question.
- « Ce n'est pas lui » (`…/presence/wrong-person`), après confirmation dans le
  bot : litige ouvert dans la même transaction (fonds gelés, lieu caché au
  prestataire), admin et prestataire prévenus.
- Table `mission_presence` (une ligne par mission, créée au premier
  événement), contraintes : `confirmed_at`/`confirmed_by` ensemble,
  `confirmed_by` ∈ {client, presence_code}, 0 à 5 essais, code bloqué si et
  seulement si 5 essais.
- Messages envoyés par le backend après validation : l'autre partie est
  prévenue, celui qui vient d'agir voit la réponse dans son canal.
- Pas encore fait (étapes suivantes du document) : rappels automatiques au
  client (5 et 10 min) et alerte admin après 20 min de blocage, attendus avec
  le nouveau planificateur (PR #13) ; argent du module B (visite de 5 $, devis
  sur place, rappels au prestataire) ; zone d'arrivée automatique (suivi en
  route, backend hébergé) ; WhatsApp. En attendant le module B, l'arrivée
  confirmée démarre aussi les missions des services du module B.

## Diagnostic avant devis (diagnostic offert, PR 1)

Décisions de Ben du 11 et du 23 décembre 2026. Règles : `backend/app/diagnostic.py`.

- **Qui en demande un.** L'indication de diagnostic de la spécialité, publiée
  par l'équipe (`specialties.diagnostic_policy`) : « requis » = obligatoire,
  aucun devis avant le diagnostic (`diagnostic_required`) ; « selon le
  besoin » et « si panne » = au choix du prestataire (offre de diagnostic ou
  devis direct) ; « sans » et « devis direct » = aucun. « Requis » et « selon
  le besoin » valent aussi à distance (informatique, logiciels, graphisme).
- **Réglage du prestataire** (`GET`/`PUT /api/me/provider-profile/diagnostic`) :
  offert, ou payant à un prix en dollars d'au moins 5 $, pour toutes ses
  spécialités, journalisé (`provider_diagnostic_changes`). Sans choix, pas
  d'offre (`diagnostic_choice_required`).
- **Offres** (`POST /api/bot/missions/{id}/diagnostic-offers`) : un
  prestataire prévenu répond « je fais le diagnostic » ; le prix est copié de
  son réglage, jamais reçu du canal. Une réponse par prestataire, devis ou
  offre (`already_responded`). Valable 72 heures.
- **Choix du client** (`POST /api/bot/diagnostic-offers/{id}/accept`, ou
  `/reject`) : la mission passe à `diagnostic_booked`, le prestataire est
  choisi, l'échéance de 24 heures commence (`mission_diagnostics`) ; les
  autres offres et devis ouverts sont refusés. Sur place, le prestataire
  choisi lit le lieu exact.
- **Diagnostic fait.** Sur place : présence confirmée (code ou appui du
  client), la mission passe à `diagnosing`. À distance : le diagnostic écrit,
  c'est-à-dire le premier devis avec son constat (`findings`). Ensuite seul ce
  prestataire chiffre ; son premier devis porte le constat. Un devis expiré
  ramène la mission à `diagnosing`, pas aux réponses.
- **Paiement du devis.** Inchangé (`ledger.fund_mission`). Sur place après
  un diagnostic, la présence est déjà prouvée : le paiement démarre le
  travail. Les frais de diagnostic s'ajoutent au devis (Ben, 11/12) : avec un
  diagnostic offert, rien n'est ajouté.
- **Fin sans diagnostic.** Pas fait 24 heures après le choix : la demande est
  close (`cancelled`, tâche `diagnostics-echeances`, toutes les 10 minutes).
  Sur place, le client annule tant que le prestataire n'a pas dit « je suis
  arrivé » (`POST /api/bot/missions/{id}/diagnostic/cancel`). La même route
  sert au client qui ne poursuit pas une fois le diagnostic fait (sur place
  ou à distance), tant qu'aucun devis n'est payé : devis ouverts refusés,
  demande close, prestataire prévenu (`client_stopped`). Le canal envoie ce
  que le client a confirmé (`outcome` : `cancel` ou `stop`) ; si le
  diagnostic a été fait entre-temps, rien n'est écrit
  (`diagnostic_state_changed`) et la question est reposée. Une mission
  réservée ne reprend plus d'offre d'un autre prestataire, et seuls le
  client, l'équipe et le prestataire du diagnostic lisent le constat. « Ce n'est pas
  lui » pendant un diagnostic offert : demande close, équipe prévenue, pas de
  litige (aucun argent n'a bougé).

## Diagnostic payant (PR 2)

Décisions de Ben du 11/12, du 23/12 et du 24/12/2026. Règles :
`backend/app/diagnostic.py` ; argent : `backend/app/ledger.py` (section
« Diagnostic payant ») ; taux : `backend/app/taux.py`.

- **Prix.** Le prix en dollars du prestataire est copié dans l'offre. Pour
  une demande en francs : prix en dollars x taux réglé par l'équipe, arrondi
  à la centaine de francs au-dessus, figé dans l'offre (`fee`, `fee_usd`,
  `rate`) ; un nouveau taux ne change pas une offre déjà faite. Sans taux
  réglé, aucune offre payante sur une demande en francs
  (`diagnostic_rate_unavailable`) : le serveur ne devine jamais un taux.
- **Taux.** Réglé dans la console (« Taux du dollar »), confirmé sur le
  téléphone de l'admin (`rate_set`), journalisé (`exchange_rates`, une ligne
  par réglage, avec l'admin et la raison). Bornes de bon sens 500 à 20 000 FC.
- **Payer pour choisir.** Une offre payante ne se choisit qu'en la payant,
  avant le diagnostic (`/accept` répond `diagnostic_payment_required`) :
  portefeuille (`POST /api/bot/diagnostic-offers/{id}/pay`, réservation et
  paiement dans la même transaction) ou Mobile Money
  (`POST /api/bot/diagnostic-offers/{id}/payment-intents`, intention
  `purpose = diagnostic` ; l'offre est choisie à l'arrivée de l'argent ; si
  elle ne peut plus l'être, l'argent va au portefeuille du client, comme tout
  paiement reçu en trop). L'échéance de 24 heures part du paiement.
- **Séquestre à part.** L'argent attend sur un compte `diag_escrow` de la
  mission, phases `diag_funding` et `diag_settlement`, sans commission
  NexisHub. Le devis payé ensuite garde son propre séquestre : les frais du
  diagnostic s'ajoutent au prix, ils n'en sont pas déduits.
- **Versé au prestataire** au diagnostic fait : présence confirmée sur place
  (code ou appui du client), ou diagnostic écrit envoyé à distance. Il reste
  payé si le client ne poursuit pas.
- **Remboursé au client** (sur son portefeuille) s'il annule sur place avant
  « je suis arrivé », ou si rien n'est fait dans les 24 heures (tâche
  `diagnostics-echeances`, suspendue en maintenance).
- **« Ce n'est pas lui »** pendant un diagnostic payant : la demande est
  close, l'argent reste bloqué et l'équipe tranche dans la console
  (« Diagnostics bloqués ») : rembourser le client ou payer le prestataire,
  confirmé sur le téléphone (`diagnostic_held_decide`). Un admin client ou
  prestataire de la mission ne tranche pas (`admin_is_party`).
- **Rapprochement.** Le séquestre du diagnostic doit égaler son paiement
  tant qu'il n'est pas réglé, et zéro ensuite (`diagnostic_escrow_mismatch`).
- **Téléphone des admins.** Les apps natives affichent « indisponible » pour
  une décision qu'elles ne connaissent pas : la confirmation de ces deux
  décisions arrive avec la PR des apps.

### Diagnostic dans le bot Telegram et la Mini App (PR 3)

- Prestataire : « 🔎 Mon diagnostic » dans son menu (et « Mon diagnostic » dans le profil de la Mini App) règle offert ou payant, prix tapé en dollars, vérifié par le serveur. À « J'accepte » sur une alerte, le bot lit la politique de la mission : obligatoire = seulement « Proposer le diagnostic » ; au choix = diagnostic ou « Envoyer un devis directement » ; sans = devis habituel. Sans réglage, il le choisit puis propose.
- Après le diagnostic (`diagnostic_report_<mission>`), le constat d'abord, puis le devis habituel ; le constat part avec le premier devis et s'affiche sur l'écran « Vérifiez ». Constat déjà envoyé : directement le devis.
- Client : « Choisir ce prestataire » choisit une offre offerte ; payante, écran de paiement (portefeuille, ou Mobile Money : l'offre n'est choisie qu'à l'arrivée de l'argent). « Mes demandes » montre un bouton par diagnostic à suivre : constat, annulation sur place avant l'arrivée (remboursée si payée), « Ne pas poursuivre » une fois le diagnostic fait. Le bot n'envoie jamais de prix.
- WhatsApp (clients) : ci-dessous. Apps natives : PR 4.

### Diagnostic côté client WhatsApp (PR 3b)

`whatsapp_bot/diagnostic.py`. Mêmes règles et mêmes routes que Telegram ; aucun prix n'est envoyé, chaque écriture porte le wamid du message.

- « Mes demandes » montre une carte par proposition ouverte (prestataire, avis, prix ou « offert »), ou le diagnostic réservé : état, constat entier, code de présence. La notification d'une proposition porte les mêmes boutons (`diagnostic_accept_<n>`, `diagnostic_reject_<n>`).
- « Choisir » réserve une proposition offerte ; payante, la carte de paiement propose Mobile Money, et le portefeuille s'il suffit. Le prestataire n'est choisi qu'à l'arrivée de l'argent.
- Avant l'arrivée du prestataire sur place : « Annuler » (remboursé si payé). Diagnostic fait : « Ne pas poursuivre ». Une confirmation est demandée dans les deux cas.
- « Ce n'est pas lui » pendant un diagnostic annonce que la demande sera close ; l'argent d'un diagnostic payé reste bloqué jusqu'à la décision de l'équipe.
- Ancien bouton (« Choisir », portefeuille, « Vérifier ») après la fin du diagnostic : la demande est montrée avec le sort réel de l'argent, jamais « payé, argent bloqué ».
- Devis payé alors que le travail démarre aussitôt (à distance, ou après un diagnostic sur place) : le message ne dit plus que le prestataire « peut venir ».
