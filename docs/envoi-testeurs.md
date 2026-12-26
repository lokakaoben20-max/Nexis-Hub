# Envoyer l'app aux testeurs

La compilation « Apps natives » sait envoyer une version aux testeurs :
TestFlight pour l'iPhone, Firebase App Distribution pour Android. L'envoi ne
part que si on lance le workflow à la main (onglet Actions › Apps natives ›
Run workflow) avec la case « Envoyer cette version aux testeurs » cochée, et
seulement quand les secrets ci-dessous sont posés dans le dépôt
(Settings › Secrets and variables › Actions). Sans eux, l'étape s'arrête
proprement avec une note.

## iPhone (TestFlight)

1. Un compte Apple Developer Program, au nom de la société ou de la personne
   (abonnement annuel payant chez Apple).
2. Dans App Store Connect, une app avec l'identifiant `com.nexishub.app`
   (Apps › + › Nouvelle app).
3. Dans App Store Connect › Utilisateurs et accès › Intégrations › Clés API
   d'App Store Connect, une clé avec le rôle « App Manager ». On note l'Issuer
   ID et le Key ID, et on télécharge le fichier `.p8` (une seule fois possible).
4. Dans TestFlight, un groupe de testeurs internes (jusqu'à 100 personnes de
   l'équipe App Store Connect) ou externes (jusqu'à 10 000, après une
   vérification rapide d'Apple pour la première version).

Secrets à poser :

| Secret | Contenu |
| --- | --- |
| `APPLE_TEAM_ID` | Team ID à 10 caractères (developer.apple.com › Membership) |
| `APP_STORE_CONNECT_ISSUER_ID` | Issuer ID de la clé API |
| `APP_STORE_CONNECT_KEY_ID` | Key ID de la clé API |
| `APP_STORE_CONNECT_KEY` | Tout le texte du fichier `.p8` |

La signature est automatique (Xcode crée le certificat et le profil avec la
clé API). Le numéro de version suit le numéro de l'exécution GitHub.

## Android (Firebase App Distribution)

1. Un projet Firebase (console.firebase.google.com), gratuit.
2. Dans ce projet, une app Android avec le nom de paquet `com.nexishub.app`.
   On note l'« ID d'application » (de la forme `1:123…:android:abc…`).
3. App Distribution › Testeurs et groupes : un groupe dont l'alias est
   `testeurs` (ou un autre, à mettre dans la variable
   `FIREBASE_TESTERS_GROUP`), avec les adresses mail des testeurs.
4. Google Cloud › IAM › Comptes de service : un compte avec le rôle
   « Administrateur Firebase App Distribution », et une clé JSON.

Secrets à poser :

| Secret | Contenu |
| --- | --- |
| `FIREBASE_ANDROID_APP_ID` | ID d'application Firebase de l'app Android |
| `FIREBASE_SERVICE_ACCOUNT` | Tout le texte de la clé JSON du compte de service |

Les testeurs reçoivent un mail de Firebase et installent l'app avec
l'application App Tester. Si la variable `NEXIS_API_BASE_URL` est posée, les
deux versions parlent au serveur ; sinon elles tournent avec les données de
démonstration.
