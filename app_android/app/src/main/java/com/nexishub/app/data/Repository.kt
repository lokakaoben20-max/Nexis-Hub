package com.nexishub.app.data

import java.time.DayOfWeek
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

/** Ce que les écrans lisent. Une seule source : le serveur Nexis.
 *
 * Deux implémentations : la démonstration (données fictives, aucun appel
 * réseau, aucun argent) et `ServerRepository`, branchée à /api/app/v1. */
interface NexisRepository : DiagnosticRepository {
    /** Ce que ce dépôt sait vraiment faire. Un écran dont la fonction n'y est
     * pas est masqué : jamais de données fictives à côté de vraies données. */
    val features: Set<AppFeature>

    /** Vrai quand la personne va chercher son code dans Telegram ou WhatsApp
     * (lien ouvert par l'app) plutôt que de le recevoir directement. */
    val codeComesFromChannelLink: Boolean

    /** Une session est gardée sur ce téléphone (le code NexisHub reste alors). */
    val hasStoredSession: Boolean

    /** Canaux par lesquels le serveur envoie réellement un code. Un canal
     * absent n'est pas montré : jamais d'option qui fait semblant. */
    val codeChannels: List<CodeChannel>

    /** Canaux dont le bot répond par un lien à toucher, sans numéro ni code
     * à taper. Les autres gardent le code. */
    val linkChannels: List<CodeChannel>

    /** La demande de lien en cours sur ce téléphone, même après une fermeture
     * de l'app. */
    val pendingLink: PendingLink?
    val communes: List<String>
    val signupTermsVersion: LocalDate

    /** Version en vigueur des conditions des prestataires. */
    val providerTermsVersion: LocalDate

    /** Charge ce qui sert avant la connexion (canaux, communes, version des
     * CGU). À rappeler si une liste est vide : le réseau a pu manquer. */
    suspend fun prepare()

    /** NexisHub est-il en maintenance (interrupteur « service » de l'équipe) ?
     * Lu à l'ouverture, au retour dans l'app et par « Réessayer ». */
    suspend fun serviceInMaintenance(): Boolean

    /** Reprend la session gardée sur ce téléphone. Vrai si elle est valable. */
    suspend fun restoreSession(): Boolean

    /** Fait vérifier ce téléphone par Google ou Apple, si besoin (jamais en
     * démonstration). Ne lève pas : sans réseau, on réessaiera plus tard. */
    suspend fun verifyDevice() = Unit

    /** Demande au serveur d'envoyer le code de connexion par ce canal. Le
     * lien rendu ouvre Telegram ou WhatsApp, où la personne reçoit le code ;
     * `null` quand il n'y a rien à ouvrir. */
    suspend fun sendCode(phone: String, channel: CodeChannel): String?

    /** Vérifie le code reçu et ouvre la session. Vrai si le compte a déjà un
     * profil client ; faux s'il reste à s'inscrire. */
    suspend fun verifyCode(phone: String, code: String): Boolean

    /** Prépare une entrée par lien : l'adresse rendue ouvre le bot. Une
     * nouvelle demande remplace la précédente. */
    suspend fun startLink(channel: CodeChannel, login: Boolean): LinkRequest

    /** Ouvre la session avec le lien touché dans la messagerie. */
    suspend fun verifyLink(token: String): LinkEntry

    /** Pseudo et besoins du profil, lus au serveur à la connexion ; `null`
     * tant qu'aucun profil n'a été lu. */
    val savedChoices: SavedChoices?

    /** Crée le profil seulement si les conditions en vigueur sont acceptées
     * (refus : `NexisRefusal`). */
    suspend fun registerClient(
        phone: String, firstName: String, lastName: String,
        commune: String, acceptedTermsVersion: LocalDate?,
        pseudo: String = "", services: List<String> = emptyList(),
    )

    /** Ferme la session de ce téléphone (serveur compris). */
    suspend fun signOut()

    suspend fun profile(): Profile

    /** État de la photo de profil de la personne. */
    suspend fun profilePhotoState(): ProfilePhotoState

    /** Le fichier de sa photo (JPEG), ou nul sans photo. */
    suspend fun profilePhoto(): ByteArray?

    /** Nouvelle photo (JPEG). Elle remplace la précédente ; celle d'un
     * prestataire attend l'équipe. */
    suspend fun setProfilePhoto(jpeg: ByteArray): ProfilePhotoState

    /** Retire la photo. Refusé pour un prestataire (`provider_photo_required`). */
    suspend fun removeProfilePhoto(): ProfilePhotoState
    suspend fun wallet(): Wallet
    suspend fun missions(): List<Mission>
    suspend fun movements(): List<Movement>

    /** Une page de la cloche, les plus récentes d'abord. `before` : le
     * `nextBefore` de la page précédente (null pour la première). */
    suspend fun notifications(before: Int? = null): NotificationPage

    /** Marque une notification comme lue ; sans effet si elle l'est déjà. */
    suspend fun markNotificationRead(id: Int): AppNotification

    /** Le catalogue des services, dans l'ordre voulu par le serveur. */
    suspend fun serviceCatalog(): List<CatalogService>

    /** Crée une mission en attente de devis : spécialité, mode, type de lieu et
     * lieu exact quand le service en a. Seuls les prestataires qui y
     * correspondent sont prévenus (règle du serveur). */
    suspend fun requestService(draft: ServiceRequestDraft)

    /** « Décrire mon besoin » : une demande libre transmise à l'équipe.
     * `key` : la même à chaque nouvel essai de la même demande. */
    suspend fun sendFreeRequest(title: String, text: String, key: String)

    /** Spécialité absente de la liste d'un service : le texte part à l'équipe,
     * sans mission, sans prestataire prévenu, sans paiement. */
    suspend fun reportMissingSpecialty(service: CatalogService, specialty: String, text: String, key: String)

    // --- Profil et compte ---

    /** Prénom, nom et commune. Le numéro ne change pas ici : il sert à se
     * connecter. */
    suspend fun updateProfile(firstName: String, lastName: String, commune: String): Profile

    /** Les téléphones reliés au compte, celui-ci d'abord. */
    suspend fun devices(): List<AppDevice>

    /** Coupe un autre téléphone, pour toujours : il devra se reconnecter par
     * code. Ce téléphone-ci se déconnecte par « Se déconnecter ». */
    suspend fun signOutDevice(id: Int)

    // --- Espace équipe (admins NexisHub) ---

    /** Vrai pour un admin NexisHub : le profil montre l'Espace équipe. */
    suspend fun isTeamMember(): Boolean = false

    /** Code scanné : l'ordinateur qui demande la console. Rien n'est accordé. */
    suspend fun lookConsoleLogin(code: ConsoleCode): ConsoleLoginRequest = throw NexisRefusal("not_available")

    /** Après le code NexisHub ou l'empreinte : la console s'ouvre sur l'ordinateur. */
    suspend fun approveConsoleLogin(code: ConsoleCode): Unit = throw NexisRefusal("not_available")

    suspend fun refuseConsoleLogin(code: ConsoleCode): Unit = throw NexisRefusal("not_available")

    suspend fun consoleComputers(): List<ConsoleComputer> = emptyList()

    suspend fun closeConsole(id: Int): Unit = throw NexisRefusal("not_available")

    /** Décisions préparées sur l'ordinateur qui attendent ce téléphone. */
    suspend fun teamConfirmations(): List<TeamConfirmation> = emptyList()

    /** Le nombre choisi, après le code NexisHub ou l'empreinte. Un mauvais
     * nombre refuse la décision et déconnecte l'ordinateur (`wrong_number`). */
    suspend fun confirmTeamDecision(id: String, number: Int): TeamOutcome = throw NexisRefusal("not_available")

    /** « Refuser, ce n'est pas moi » : l'ordinateur est déconnecté. */
    suspend fun refuseTeamDecision(id: String): Unit = throw NexisRefusal("not_available")

    /** Les documents en vigueur pour les rôles de la personne. */
    suspend fun legalDocuments(): List<LegalDocument>
    suspend fun legalText(key: LegalDocumentKey): LegalText

    /** Demande à devenir prestataire. Le profil reste en vérification jusqu'à
     * la décision de l'équipe NexisHub. Le recto, le verso et la vidéo ne
     * servent qu'à cette vérification. Les preuves de réalisations sont
     * facultatives (`Portfolio()` si aucune) et revues par l'équipe avant
     * d'être montrées aux clients. */
    suspend fun applyAsProvider(
        services: List<String>, communes: List<String>, identity: IdentityCapture,
        portfolio: Portfolio, acceptedTermsVersion: LocalDate?,
    )

    /** Les services de la demande prestataire (vide pour un client seulement). */
    suspend fun providerServices(): List<String>

    /** Les preuves de réalisations envoyées, avec la décision de l'équipe
     * pour chaque service. */
    suspend fun portfolio(): Portfolio

    /** Une demande de preuves faite par l'équipe, s'il y en a une en cours. */
    suspend fun portfolioRequest(): PortfolioRequest?

    /** Remplace les preuves envoyées (prestataire en vérification ou vérifié).
     * Répond aussi à la demande de l'équipe, s'il y en a une. Un service
     * modifié repasse par l'équipe avant d'être remontré. Refusé
     * (`portfolio_locked`) pendant la vérification du prestataire, sauf
     * demande de l'équipe. */
    suspend fun sendPortfolio(portfolio: Portfolio)

    // --- Client : devis, paiement, suivi, litige ---

    suspend fun mission(id: Int): Mission

    /** Les devis reçus pour une mission, le mieux noté en premier. */
    suspend fun quotes(missionId: Int): List<Quote>

    /** Les réalisations approuvées du prestataire d'un devis (`null` s'il n'en
     * a pas). Jamais ses diplômes : seulement le fait qu'ils sont vérifiés. */
    suspend fun providerShowcase(quoteId: Int): ProviderShowcase?
    suspend fun payAccounts(): List<PayAccount>

    /** Demande le paiement du devis choisi à l'opérateur. Le montant est celui
     * du devis enregistré sur le serveur, jamais un calcul de l'app. */
    suspend fun pay(missionId: Int, quoteId: Int, operator: MobileOperator): Mission

    /** Le client confirme que le travail est fait : le serveur verse l'argent
     * sécurisé au prestataire. */
    suspend fun confirmDone(missionId: Int): Mission

    /** Le client note la mission terminée, une seule fois : le serveur garde
     * l'avis (1 à 5, commentaire facultatif) et recalcule la note du
     * prestataire. Refusé si la mission n'est pas terminée ou déjà notée. */
    suspend fun reviewMission(missionId: Int, rating: Int, comment: String): Mission

    /** Le litige de la mission, s'il y en a un. */
    suspend fun dispute(missionId: Int): Dispute?

    /** Le client signale un problème : le serveur ouvre le litige et bloque
     * l'argent sécurisé jusqu'à la décision. Refusé sans argent sécurisé. */
    suspend fun reportProblem(missionId: Int, reason: DisputeReason, text: String): Dispute

    // --- Espace prestataire ---

    suspend fun providerHome(): ProviderHome

    /** « En service » : reçoit ou non les nouvelles demandes. */
    suspend fun setInService(value: Boolean)
    suspend fun providerRequest(missionId: Int): ProviderRequest

    /** Calcule le devis sans rien envoyer (« Vérifier le devis ») : totaux des
     * lignes, total, commission NexisHub et net du prestataire. L'app
     * n'additionne jamais elle-même. */
    suspend fun previewQuote(missionId: Int, draft: QuoteDraft): QuotePreview

    /** Envoie un devis en lignes. Le serveur refuse une ligne invalide, un
     * devis sans ligne ou de plus de 30 lignes, ou une mission qui n'est plus
     * ouverte. */
    suspend fun sendQuote(missionId: Int, draft: QuoteDraft)

    /** Corrige le devis envoyé : une nouvelle version remplace l'ancienne, que
     * le client ne peut plus accepter. Refusé une fois le devis accepté ou
     * refusé, ou après 5 versions. */
    suspend fun reviseQuote(missionId: Int, draft: QuoteDraft)
    suspend fun providerJob(missionId: Int): ProviderJob
    suspend fun setSharing(missionId: Int, value: Boolean): ProviderJob

    /** « Je suis parti ». */
    suspend fun leaveForJob(missionId: Int): ProviderJob

    /** « Je suis arrivé » : prévient le client, ne confirme rien seul. */
    suspend fun signalArrival(missionId: Int): ProviderJob

    /** Le code de présence du client, tapé par le prestataire. Cinq essais au
     * plus ; ensuite seul l'appui du client confirme. */
    suspend fun enterPresenceCode(missionId: Int, code: String): PresenceResult

    /** « J'ai terminé » : le client a 48 h pour confirmer ou signaler. */
    suspend fun finishJob(missionId: Int): ProviderJob

    // --- Espace entreprise ---

    /** Les entreprises de la personne, avec son rôle dans chacune. */
    suspend fun organizations(): List<Organization>
    suspend fun organization(id: Int): Organization

    /** Les missions de l'entreprise (toutes : l'app filtre selon les droits). */
    suspend fun orgMissions(orgId: Int): List<Mission>
    suspend fun orgMovements(orgId: Int): List<Movement>

    /** Invite une personne par son numéro. Réservé au représentant. */
    suspend fun inviteMember(orgId: Int, phone: String, role: OrgRole)

    /** Ajoute un numéro Mobile Money marchand ; il attend 72 h avant son
     * premier retrait. Réservé au représentant. */
    suspend fun addWithdrawNumber(orgId: Int, operator: MobileOperator, number: String)

    /** Retrait vers un numéro actif de l'entreprise. Réservé au représentant. */
    suspend fun requestOrgWithdrawal(orgId: Int, amount: Money, numberId: Int)

    /** Droits adaptés pour une personne de l'équipe (que ceux qui sont
     * adaptables). Réservé au représentant. */
    suspend fun setMemberRights(orgId: Int, memberId: Int, rights: Set<OrgRight>)

    /** Qui va sur une mission : plusieurs personnes, toutes vérifiées. */
    suspend fun assignMembers(orgId: Int, missionId: Int, memberIds: List<Int>)

    /** Version des conditions entreprises, à accepter pour envoyer la demande. */
    val orgTermsVersion: LocalDate

    /** Envoie la demande d'espace entreprise. Une personne déjà vérifiée
     * n'envoie aucune pièce d'identité ; sinon, la pièce et la vidéo. */
    suspend fun createOrganization(draft: OrgDraft, acceptedTermsVersion: LocalDate?, identity: IdentityCapture?): Organization

    /** Remplace le document que l'équipe a demandé de refaire. */
    suspend fun replaceDocument(orgId: Int, kind: OrgDocKind)
}

/** Les parties de l'app qui ont besoin du serveur au-delà du compte
 * (connexion, profil, catalogue, téléphones, textes juridiques, toujours là). */
enum class AppFeature {
    /** Demander un service, suivre ses missions, devis. */
    REQUESTS,

    /** Portefeuille, paiements, retraits. */
    MONEY,

    /** Devenir prestataire, espace prestataire. */
    PROVIDER,

    /** Espaces entreprise. */
    ORGANIZATIONS,

    /** La cloche de l'accueil : les notifications de la personne. */
    BELL,

    /** Réglages des notifications du téléphone (push). */
    NOTIFICATIONS,

    /** Aide et litiges. */
    HELP,
}

/** Données FICTIVES de l'aperçu, reprises de l'app Flutter
 * (app_mobile/lib/data/demo_repository.dart). */
class DemoRepository(
    private val now: Instant = Instant.now(),
    /** Horloge du parcours de démonstration (remplaçable dans les tests). */
    private val clock: () -> Instant = { Instant.now() },
) : NexisRepository {
    private companion object {
        const val SAMPLE_PHONE = "+243812345412"

        /** Le numéro d'un compte neuf entré par lien, en démonstration. */
        const val DEMO_NEW_PHONE = "+243990000001"
        const val DEMO_LINK = "demonstration-sans-messagerie"
    }

    private var activePhone = SAMPLE_PHONE
    private val registered = mutableMapOf<String, Profile>()
    private val requested = mutableMapOf<String, MutableList<Mission>>()
    private var nextRequestId = 1000

    /** Démonstration : tout est montré, avec des données fictives. */
    override val features: Set<AppFeature> = AppFeature.entries.toSet()
    override val codeComesFromChannelLink = false
    override val hasStoredSession = false

    override val codeChannels = listOf(CodeChannel.WHATSAPP, CodeChannel.TELEGRAM, CodeChannel.SMS)

    override val linkChannels = listOf(CodeChannel.WHATSAPP, CodeChannel.TELEGRAM)
    override var pendingLink: PendingLink? = null
        private set
    override val savedChoices: SavedChoices? get() = choices[activePhone]
    private val choices = mutableMapOf<String, SavedChoices>()

    override suspend fun prepare() = Unit

    override suspend fun serviceInMaintenance(): Boolean = demoMaintenance

    /** Démonstration : aucune session ne survit à l'app. */
    override suspend fun restoreSession(): Boolean = false

    /** Démonstration : aucun message ne part. L'envoi réel prend un moment ;
     * ce délai le reproduit pour que l'attente (pictogrammes qui se relaient)
     * se voie et se teste dans l'aperçu. */
    override suspend fun sendCode(phone: String, channel: CodeChannel): String? {
        require(DrcPhone.parse(phone).isValid && channel in codeChannels) { "Invalid code request" }
        kotlinx.coroutines.delay(1_500)
        return null
    }

    /** Démonstration : tout code à 6 chiffres est accepté. */
    override suspend fun verifyCode(phone: String, code: String): Boolean {
        if (code.length != 6 || !code.all { it.isDigit() }) throw NexisRefusal("invalid_code")
        return openAccount(phone)
    }

    /** Démonstration : aucune messagerie ne s'ouvre ; le lien « arrive » au
     * bout d'un moment, comme si la personne l'avait touché. */
    override suspend fun startLink(channel: CodeChannel, login: Boolean): LinkRequest {
        if (channel !in linkChannels) throw NexisRefusal("invalid_request")
        pendingLink = PendingLink("demo", channel, login)
        kotlinx.coroutines.delay(1_500)
        return LinkRequest(url = null, demoToken = DEMO_LINK)
    }

    /** Démonstration : « J'ai déjà un compte » ouvre le compte d'exemple,
     * « Commencer » un compte neuf. */
    override suspend fun verifyLink(token: String): LinkEntry {
        val pending = pendingLink
        if (pending == null || token != DEMO_LINK) throw NexisRefusal("login_link_invalid")
        pendingLink = null
        val phone = if (pending.login) SAMPLE_PHONE else DEMO_NEW_PHONE
        return LinkEntry(phone, openAccount(phone))
    }

    override suspend fun signOut() = Unit

    override val communes = listOf(
        "Bandalungwa", "Barumbu", "Bumbu", "Gombe", "Kalamu", "Kasa-Vubu",
        "Kimbanseke", "Kinshasa", "Kintambo", "Kisenso", "Lemba", "Limete",
        "Lingwala", "Makala", "Maluku", "Masina", "Matete", "Mont-Ngafula",
        "N'djili", "Ngaba", "Ngaliema", "Ngiri-Ngiri", "N'sele", "Selembao",
    )

    override val signupTermsVersion: LocalDate = LocalDate.of(2026, 11, 20)

    private val isSample get() = activePhone == SAMPLE_PHONE

    private fun openAccount(phone: String): Boolean {
        if (phone != SAMPLE_PHONE && phone !in registered) return false
        activePhone = phone
        return true
    }

    override suspend fun registerClient(
        phone: String, firstName: String, lastName: String,
        commune: String, acceptedTermsVersion: LocalDate?,
        pseudo: String, services: List<String>,
    ) {
        val first = firstName.trim()
        val last = lastName.trim()
        if (phone == SAMPLE_PHONE || phone in registered || first.isEmpty() || last.isEmpty() ||
            commune !in communes || acceptedTermsVersion != signupTermsVersion
        ) throw NexisRefusal("signup_refused")
        registered[phone] = Profile(first, last, phone, commune, termsVersion = acceptedTermsVersion)
        choices[phone] = SavedChoices(pseudo.trim().ifEmpty { null }, services)
        activePhone = phone
    }

    private var sampleProfile = Profile(
        "Grâce", "Nsimba", SAMPLE_PHONE, "Limete", providerStatus = ProviderStatus.VERIFIED, termsVersion = signupTermsVersion,
    )

    override suspend fun profile(): Profile = registered[activePhone] ?: sampleProfile

    // Démonstration : la photo reste dans l'app tant qu'elle tourne, comme
    // une photo de personne qui n'est pas prestataire.
    private var demoPhoto: ByteArray? = null

    override suspend fun profilePhotoState(): ProfilePhotoState =
        ProfilePhotoState(status = if (demoPhoto == null) null else ProfilePhotoState.Status.UNCHECKED)

    override suspend fun profilePhoto(): ByteArray? = demoPhoto

    override suspend fun setProfilePhoto(jpeg: ByteArray): ProfilePhotoState {
        demoPhoto = jpeg
        return profilePhotoState()
    }

    override suspend fun removeProfilePhoto(): ProfilePhotoState {
        demoPhoto = null
        return profilePhotoState()
    }

    private fun store(profile: Profile) {
        if (isSample) sampleProfile = profile else registered[activePhone] = profile
    }

    override suspend fun wallet(): Wallet = if (!isSample) Wallet.EMPTY else Wallet(
        available = mapOf(
            Currency.CDF to Money(45_000 - festivalPaid(Currency.CDF) - diagnosticPaid(Currency.CDF), Currency.CDF),
            Currency.USD to Money(1_250 - festivalPaid(Currency.USD), Currency.USD),
        ),
        secured = mapOf(
            Currency.CDF to Money(35_000 + festivalSecured(Currency.CDF) + diagnosticHeld(Currency.CDF), Currency.CDF),
            Currency.USD to Money(500 + festivalSecured(Currency.USD), Currency.USD),
        ),
    )

    private fun ago(minutes: Long = 0, hours: Long = 0, days: Long = 0): Instant =
        now.minus(Duration.ofMinutes(minutes).plusHours(hours).plusDays(days))

    private fun quote(id: Int, name: String, initials: String, color: Long,
                      rating: Double, reviews: Int, price: Money, slot: Instant,
                      lines: List<QuoteDraftLine>? = null): Quote {
        val drafted = lines ?: listOf(QuoteDraftLine("Travail complet", null, price))
        val computed = drafted.map { DemoQuoteMath.line(it) }
        return Quote(id, name, initials, color, rating, reviews,
            Money(computed.sumOf { it.total.minorUnits }, price.currency), slot,
            lines = computed, validUntil = ago(hours = 3).plus(Duration.ofHours(72)))
    }

    /** Le prochain jour de la semaine à cette heure (jamais aujourd'hui). */
    private fun next(day: DayOfWeek, hour: Int): Instant {
        val zone = ZoneId.systemDefault()
        var date = now.atZone(zone).toLocalDate().plusDays(1)
        while (date.dayOfWeek != day) date = date.plusDays(1)
        return date.atTime(hour, 0).atZone(zone).toInstant()
    }

    private val sampleMissions: MutableList<Mission> by lazy {
        mutableListOf(
            Mission(51, Service.PLOMBERIE, commune = "Gombe", status = MissionStatus.IN_PROGRESS,
                payment = PaymentState.SECURED, amount = Money(500, Currency.USD), providerName = "Jean M.", at = ago(hours = 1),
                chosen = quote(511, "Jean M.", "JM", 0xFF1E7A5C, 4.8, 92, Money(500, Currency.USD), now.plus(Duration.ofMinutes(40))),
                distanceKm = 2.4,
                steps = mapOf(TrackStep.PAID to ago(minutes = 30), TrackStep.ON_THE_WAY to ago(minutes = 19))),
            Mission(52, Service.NETTOYAGE, commune = "Limete", status = MissionStatus.QUOTED,
                payment = PaymentState.NONE, quotesCount = 3, at = ago(hours = 3), detail = "3 pièces", wanted = "Samedi matin"),
            Mission(49, Service.COIFFURE, commune = "Limete", status = MissionStatus.AWAITING_CONFIRMATION,
                payment = PaymentState.SECURED, amount = Money(15_000, Currency.CDF), providerName = "Nadia K.", at = ago(hours = 5),
                chosen = quote(491, "Nadia K.", "NK", 0xFFC2416B, 4.9, 57, Money(15_000, Currency.CDF), ago(hours = 3)),
                steps = mapOf(TrackStep.PAID to ago(hours = 5), TrackStep.ON_THE_WAY to ago(minutes = 210),
                    TrackStep.ON_SITE to ago(hours = 3), TrackStep.WORK_DONE to ago(minutes = 20))),
            Mission(47, Service.CLIMATISATION, commune = "Bandal", status = MissionStatus.DISPUTED,
                payment = PaymentState.BLOCKED, amount = Money(6_000, Currency.USD), providerName = "Rodrigue T.", at = ago(days = 1)),
            Mission(44, Service.JARDINAGE, commune = "Ngaliema", status = MissionStatus.DISPUTED,
                payment = PaymentState.BLOCKED, amount = Money(30_000, Currency.CDF), providerName = "Patrick B.", at = ago(days = 4)),
            Mission(53, Service.ELECTRICITE, commune = "Ngaliema", status = MissionStatus.PENDING,
                payment = PaymentState.NONE, at = ago(minutes = 30)),
            Mission(54, Service.CLIMATISATION, commune = "Lingwala", status = MissionStatus.PENDING,
                payment = PaymentState.NONE, at = ago(minutes = 25), detail = "Climatiseur qui coule", wanted = "Aujourd'hui",
                diagnosticOffers = 3),
            Mission(41, Service.PLOMBERIE, commune = "Gombe", status = MissionStatus.COMPLETED,
                payment = PaymentState.RELEASED, amount = Money(4_500, Currency.USD), providerName = "Jean M.", at = ago(days = 2),
                rated = true, providerRating = 4.8, providerReviews = 92),
            Mission(38, Service.NETTOYAGE, commune = "Limete", status = MissionStatus.COMPLETED,
                payment = PaymentState.RELEASED, amount = Money(25_000, Currency.CDF), providerName = "Prisca K.", at = ago(days = 6),
                rated = true, providerRating = 4.9, providerReviews = 212),
            Mission(33, Service.ELECTRICITE, commune = "Limete", status = MissionStatus.COMPLETED,
                payment = PaymentState.RELEASED, amount = Money(18_000, Currency.CDF), providerName = "Alain L.", at = ago(days = 12),
                providerRating = 4.6, providerReviews = 58),
        )
    }

    private val sampleMovements: MutableList<Movement> by lazy {
        mutableListOf(
            Movement(MovementKind.PAYMENT, "Plomberie · Gombe", Money(-500, Currency.USD), ago(hours = 1), PaymentState.SECURED),
            Movement(MovementKind.REFUND, "Visite annulée", Money(10_000, Currency.CDF), ago(days = 1), PaymentState.REFUNDED),
            Movement(MovementKind.RELEASE, "Plomberie · Gombe", Money(-4_500, Currency.USD), ago(days = 2), PaymentState.RELEASED),
            Movement(MovementKind.RELEASE, "Nettoyage · Limete", Money(-25_000, Currency.CDF), ago(days = 6), PaymentState.RELEASED),
        )
    }

    private val disputes: MutableMap<Int, Dispute> by lazy {
        mutableMapOf(
            47 to Dispute(47, DisputeReason.BAD_WORK, "Le climatiseur coule encore dans la chambre.", photos = 2,
                openedAt = ago(hours = 20), providerReply = "Je peux repasser demain matin.", providerRepliedAt = ago(hours = 17)),
            44 to Dispute(44, DisputeReason.NOT_FINISHED, "La haie du fond n'a pas été taillée.", photos = 1,
                openedAt = ago(days = 3), outcome = DisputeOutcome.REFUND, decidedAt = ago(hours = 2),
                clientAmount = Money(30_000, Currency.CDF), providerAmount = Money(0, Currency.CDF),
                contestUntil = ago(hours = 2).plus(Duration.ofDays(3))),
        )
    }

    private val quotesByMission: Map<Int, List<Quote>> by lazy {
        mapOf(
            52 to listOf(
                quote(521, "Prisca K.", "PK", 0xFF494C95, 4.9, 128, Money(25_000, Currency.CDF), next(DayOfWeek.SATURDAY, 9),
                    lines = listOf(
                        QuoteDraftLine("Main d'œuvre, 3 pièces", null, Money(18_000, Currency.CDF)),
                        QuoteDraftLine("Produits d'entretien", 200, Money(2_500, Currency.CDF)),
                        QuoteDraftLine("Déplacement", null, Money(2_000, Currency.CDF)),
                    )),
                quote(522, "Joël M.", "JM", 0xFF1E7A5C, 4.7, 64, Money(22_000, Currency.CDF), next(DayOfWeek.SATURDAY, 10),
                    lines = listOf(
                        QuoteDraftLine("Main d'œuvre", null, Money(17_000, Currency.CDF)),
                        QuoteDraftLine("Produits d'entretien", null, Money(5_000, Currency.CDF)),
                    )),
                quote(523, "Aline L.", "AL", 0xFFC98200, 4.6, 31, Money(28_000, Currency.CDF), next(DayOfWeek.SATURDAY, 8)),
            ),
        )
    }

    /** Captures de la CI : compte sans mission, ou demande sans devis encore. */
    private var demoNoMissions = false
    private var demoNoProviderWork = false
    private var demoNoQuotes = false

    /** Capture « notifications-offline » : le réseau manque. */
    private var demoOffline = false
    private var demoMaintenance = false

    override suspend fun missions(): List<Mission> =
        if (demoNoMissions) emptyList()
        else requested[activePhone].orEmpty().map(::festivalView) + if (isSample) sampleMissions.map(::diagnosticView) else emptyList()

    // --- Parcours de démonstration (festival) ---
    // Une demande faite dans l'app reçoit seule trois devis, puis, une fois payée,
    // le prestataire simulé avance au rythme de FestivalStory. Rien ne part
    // vers un serveur et aucun argent réel n'est en jeu.

    /** Moment du paiement de chaque demande de démonstration. */
    private val festivalPaidAt = mutableMapOf<Int, Instant>()
    private val festivalConfirmed = mutableSetOf<Int>()
    private val festivalChosen = mutableMapOf<Int, Quote>()

    /** Argent bloqué par les demandes de démonstration payées et pas encore libérées. */
    private fun festivalSecured(currency: Currency): Long =
        festivalChosen.filterKeys { it in festivalPaidAt && it !in festivalConfirmed }
            .values.filter { it.price.currency == currency }.sumOf { it.price.minorUnits }

    /** Argent déjà payé par les demandes de démonstration, bloqué ou libéré. */
    private fun festivalPaid(currency: Currency): Long =
        festivalChosen.filterKeys { it in festivalPaidAt }.values
            .filter { it.price.currency == currency }.sumOf { it.price.minorUnits }

    /** Les trois devis d'une demande de démonstration, dans la devise du pays. */
    private fun festivalQuotes(mission: Mission): List<Quote> {
        val base = mission.id * 10
        val slot = mission.at?.let { FestivalStory.slot(it) } ?: now.plus(Duration.ofHours(2))
        return listOf(
            quote(base + 1, "Prisca K.", "PK", 0xFF494C95, 4.9, 128, Money(25_000, Currency.CDF), slot),
            quote(base + 2, "Joël M.", "JM", 0xFF1E7A5C, 4.7, 64, Money(22_000, Currency.CDF), slot.plus(Duration.ofHours(1))),
            quote(base + 3, "Aline L.", "AL", 0xFFC98200, 4.6, 31, Money(28_000, Currency.CDF), slot.minus(Duration.ofHours(1))),
        )
    }

    /** L'état d'une demande de démonstration à l'heure qu'il est. */
    private fun festivalView(base: Mission): Mission {
        val created = base.at ?: return base
        val nowAt = clock()
        val chosen = festivalChosen[base.id]
        val paid = festivalPaidAt[base.id]
        if (chosen == null || paid == null) {
            return if (!nowAt.isBefore(created.plus(FestivalStory.QUOTES_AFTER)))
                base.copy(status = MissionStatus.QUOTED, quotesCount = 3) else base
        }
        if (base.id in festivalConfirmed) return base
        val steps = FestivalStory.steps(paid, nowAt)
        val status = when {
            TrackStep.WORK_DONE in steps -> MissionStatus.AWAITING_CONFIRMATION
            TrackStep.ON_THE_WAY in steps -> MissionStatus.IN_PROGRESS
            else -> MissionStatus.CONFIRMED
        }
        return base.copy(
            status = status, payment = PaymentState.SECURED, amount = chosen.price, providerName = chosen.providerName,
            chosen = chosen, steps = steps,
            distanceKm = if (status == MissionStatus.IN_PROGRESS && TrackStep.ON_SITE !in steps) 1.8 else null,
        )
    }

    private fun isFestival(id: Int) = requested.values.any { list -> list.any { it.id == id } }

    /** Vrai tant qu'une demande de démonstration attend encore un devis ou une étape. */
    fun storyInMotion(): Boolean = requested[activePhone].orEmpty().any {
        val view = festivalView(it)
        view.status in setOf(MissionStatus.PENDING, MissionStatus.CONFIRMED, MissionStatus.IN_PROGRESS) ||
            (view.status == MissionStatus.QUOTED && view.quotesCount == 0)
    } || (isSample && sampleMissions.map(::diagnosticView).any {
        it.status == MissionStatus.DIAGNOSTIC_BOOKED || it.status == MissionStatus.DIAGNOSING
    })

    /** Remet la démonstration à zéro : demandes, paiements et solde d'origine. */
    fun resetDemo() {
        requested.clear()
        festivalPaidAt.clear()
        festivalConfirmed.clear()
        festivalChosen.clear()
        demoBookings.keys.forEach { id ->
            sampleMissions.firstOrNull { it.id == id }?.let {
                replace(it.copy(status = MissionStatus.PENDING, payment = PaymentState.NONE, amount = null, providerName = null,
                    chosen = null, steps = emptyMap(), quotesCount = 0))
            }
        }
        demoBookings.clear()
        nextRequestId = 1000
    }

    /** Démonstration : aucune notification (la cloche vient du serveur). */
    override suspend fun notifications(before: Int?): NotificationPage {
        if (demoOffline) throw NexisRefusal("offline")
        return NotificationPage.EMPTY
    }

    override suspend fun markNotificationRead(id: Int): AppNotification = throw NexisRefusal("notification_not_found")

    override suspend fun movements(): List<Movement> = if (!isSample) emptyList() else sampleMovements.toList()

    /** Fictif : « Peinture » et « Déménagement » montrent seulement comment
     * un service tout juste approuvé apparaît. */
    override suspend fun serviceCatalog(): List<CatalogService> = listOf(
        CatalogService("plomberie", "Plomberie", 0xFF0350E6, service = Service.PLOMBERIE,
            lastRequested = if (isSample) ago(days = 2) else null, specialties = demoPlumbing, category = "Maison"),
        CatalogService("nettoyage", "Nettoyage", 0xFF1E8A4C, service = Service.NETTOYAGE,
            lastRequested = if (isSample) ago(days = 6) else null, category = "Maison"),
        CatalogService("electricite", "Électricité", 0xFFC98200, service = Service.ELECTRICITE, recommended = true, category = "Maison"),
        CatalogService("climatisation", "Climatisation", 0xFF0A84D6, service = Service.CLIMATISATION, category = "Maison"),
        CatalogService("informatique", "Informatique", 0xFF021937, service = Service.INFORMATIQUE,
            specialties = demoComputing, category = "Digital"),
        CatalogService("peinture", "Peinture", 0xFFB4531A,
            translations = mapOf("en" to "Painting", "ln" to "Kopakola langi"), isNew = true, category = "Maison"),
        CatalogService("coiffure", "Coiffure", 0xFFC2416B, service = Service.COIFFURE, category = "Beauté"),
        CatalogService("graphisme", "Graphisme", 0xFF494C95, service = Service.GRAPHISME, category = "Digital"),
        CatalogService("jardinage", "Jardinage", 0xFF4F8A10, service = Service.JARDINAGE, category = "Maison"),
        CatalogService("demenagement", "Déménagement", 0xFF2B6CB0,
            translations = mapOf("en" to "Moving", "ln" to "Kokende kofanda esika mosusu"), isNew = true, category = "Maison"),
    )

    /** Aperçu : quelques spécialités du catalogue proposé, pour montrer le
     * parcours (sur place seulement, ou sur place et à distance). */
    private val demoPlumbing = listOf(
        CatalogSpecialty("fuites", mapOf("fr" to "Recherche et réparation de fuites",
            "en" to "Leak detection and repair"), listOf(InterventionMode.ON_SITE), SpecialtySheet("2026-12-04.3", mapOf(
                "fr" to SheetText(
                    "De l’eau s’échappe d’un tuyau, d’un raccord ou d’un équipement de plomberie. Le prestataire " +
                        "cherche l’origine de la fuite et vous propose une réparation adaptée.",
                    listOf("Repérage du point de fuite sur une installation accessible",
                        "Réparation localisée du raccord ou du tuyau selon le diagnostic"),
                    listOf("Débouchage d’une évacuation",
                        "Recherche d’une fuite encastrée nécessitant une ouverture importante sans accord préalable"),
                ),
                "en" to SheetText(
                    "Water is leaking from a pipe, fitting or plumbing fixture. The provider finds the source and " +
                        "recommends a suitable repair.",
                    listOf("Find the source of the leak on accessible plumbing",
                        "Repair the affected fitting or pipe section as indicated by the assessment"),
                    listOf("Clear a blocked drain",
                        "Investigate a concealed leak that requires major opening-up work without prior agreement"),
                ),
            ))),
        CatalogSpecialty("debouchage", mapOf("fr" to "Débouchage de canalisations",
            "en" to "Drain unblocking"), listOf(InterventionMode.ON_SITE)),
    )
    private val demoComputing = listOf(
        CatalogSpecialty("depannage_logiciel", mapOf("fr" to "Dépannage logiciel d’ordinateurs",
            "en" to "Computer software troubleshooting"), listOf(InterventionMode.ON_SITE, InterventionMode.REMOTE)),
        CatalogSpecialty("depannage_materiel", mapOf("fr" to "Dépannage matériel d’ordinateurs",
            "en" to "Computer hardware repair"), listOf(InterventionMode.ON_SITE)),
    )

    override suspend fun requestService(draft: ServiceRequestDraft) {
        val detail = draft.description.trim()
        val commune = draft.commune
        val item = serviceCatalog().firstOrNull { it.id == draft.service.id }
        require(item != null && commune in communes && detail.length in 10..500 && draft.isComplete) {
            "Invalid service request"
        }
        val mission = Mission(
            id = nextRequestId++, service = item.service ?: Service.AUTRE, catalogService = item,
            commune = commune, status = MissionStatus.PENDING, payment = PaymentState.NONE,
            at = Instant.now(), detail = detail,
        )
        requested.getOrPut(activePhone) { mutableListOf() }.add(0, mission.copy(at = clock()))
    }

    /** Aperçu : la demande n'est envoyée nulle part. */
    override suspend fun sendFreeRequest(title: String, text: String, key: String) = Unit

    override suspend fun reportMissingSpecialty(service: CatalogService, specialty: String, text: String, key: String) = Unit

    // --- Profil et compte ---

    override val providerTermsVersion: LocalDate = LocalDate.of(2026, 11, 20)

    override suspend fun updateProfile(firstName: String, lastName: String, commune: String): Profile {
        val first = firstName.trim()
        val last = lastName.trim()
        if (first.isEmpty() || first.length > 60 || last.isEmpty() || last.length > 60 || commune !in communes) {
            throw NexisRefusal("profile_invalid")
        }
        val updated = profile().copy(firstName = first, lastName = last, commune = commune)
        store(updated)
        return updated
    }

    private val sampleDevices: MutableList<AppDevice> by lazy {
        mutableListOf(
            AppDevice(1, "Samsung Galaxy A14", DevicePlatform.ANDROID, ago(days = 58), now, ago(days = 58), isCurrent = true),
            AppDevice(
                2, "iPhone 11", DevicePlatform.IOS, ago(hours = 20), ago(hours = 3),
                ago(hours = 20).plus(Duration.ofHours(72)), isCurrent = false,
            ),
        )
    }

    override suspend fun devices(): List<AppDevice> =
        if (isSample) sampleDevices.toList()
        else listOf(AppDevice(1, "Android", DevicePlatform.ANDROID, now, now, now, isCurrent = true))

    override suspend fun signOutDevice(id: Int) {
        val device = devices().firstOrNull { it.id == id } ?: throw NexisRefusal("device_not_found")
        if (device.isCurrent) throw NexisRefusal("use_sign_out")
        sampleDevices.removeAll { it.id == id }
    }

    private var providerTermsAcceptedAt: LocalDate? = null

    override suspend fun legalDocuments(): List<LegalDocument> {
        val me = profile()
        return buildList {
            add(LegalDocument(LegalDocumentKey.CGU, signupTermsVersion, me.termsVersion?.let { signupTermsVersion }))
            if (me.providerStatus != null) {
                add(LegalDocument(LegalDocumentKey.PROVIDER_TERMS, providerTermsVersion, providerTermsAcceptedAt ?: providerTermsVersion))
            }
        }
    }

    /** Aperçu : aucune version n'est publiée, donc pas de texte. */
    override suspend fun legalText(key: LegalDocumentKey): LegalText =
        LegalText(
            key,
            when (key) {
                LegalDocumentKey.CGU -> signupTermsVersion
                LegalDocumentKey.PROVIDER_TERMS -> providerTermsVersion
                LegalDocumentKey.ORG_TERMS -> orgTermsVersion
            },
            null,
        )

    private var chosenServices: List<String> = emptyList()
    private var sentPortfolio = Portfolio()
    private var pendingPortfolioRequest: PortfolioRequest? = null

    override suspend fun applyAsProvider(
        services: List<String>, communes: List<String>, identity: IdentityCapture,
        portfolio: Portfolio, acceptedTermsVersion: LocalDate?,
    ) {
        val me = profile()
        val catalog = serviceCatalog().map { it.id }.toSet()
        val valid = me.providerStatus == null &&
            services.isNotEmpty() && services.size <= 50 && catalog.containsAll(services) &&
            communes.isNotEmpty() && communes.size <= 50 && this.communes.containsAll(communes) &&
            identity.isComplete && portfolio.isValid(services.toSet()) && acceptedTermsVersion == providerTermsVersion
        if (!valid) throw NexisRefusal("provider_application_invalid")
        // Aperçu : le recto, le verso et la vidéo ne sont gardés nulle part ;
        // les preuves restent en mémoire, sur ce téléphone.
        kotlinx.coroutines.delay(1_000)
        providerTermsAcceptedAt = LocalDate.now()
        chosenServices = services
        sentPortfolio = portfolio.resubmitted(Portfolio())
        store(me.copy(providerStatus = ProviderStatus.PENDING))
    }

    override suspend fun providerServices(): List<String> = chosenServices

    override suspend fun portfolio(): Portfolio = sentPortfolio

    override suspend fun portfolioRequest(): PortfolioRequest? = pendingPortfolioRequest

    override suspend fun sendPortfolio(portfolio: Portfolio) {
        if (profile().providerStatus == null || !portfolio.isValid(chosenServices.toSet())) throw NexisRefusal("portfolio_invalid")
        if (!Portfolio.isEditable(profile().providerStatus, pendingPortfolioRequest != null)) throw NexisRefusal("portfolio_locked")
        kotlinx.coroutines.delay(1_000)
        sentPortfolio = portfolio.resubmitted(sentPortfolio)
        pendingPortfolioRequest = null
    }

    /** Démonstration et tests : l'équipe a accepté le prestataire. */
    fun demoVerifyProvider() {
        store(profile = (registered[activePhone] ?: sampleProfile).copy(providerStatus = ProviderStatus.VERIFIED))
    }

    /** Démonstration et tests : la décision de l'équipe sur un service. */
    fun demoReview(serviceId: String, review: ProofReview) {
        sentPortfolio = Portfolio(
            sentPortfolio.works.map { if (it.serviceId == serviceId) it.withReview(review) else it },
            sentPortfolio.certificates, sentPortfolio.certificatesVerified,
        )
    }

    /** Démonstration et tests : l'équipe a vérifié les diplômes. */
    fun demoVerifyCertificates() {
        sentPortfolio = Portfolio(sentPortfolio.works, sentPortfolio.certificates, sentPortfolio.certificates.isNotEmpty())
    }

    /** Démonstration et tests : l'équipe demande des preuves. */
    fun demoAskPortfolio(services: List<String>) {
        pendingPortfolioRequest = PortfolioRequest(services, LocalDate.now())
    }

    // --- Client : devis, paiement, suivi, litige ---

    override suspend fun mission(id: Int): Mission =
        missions().firstOrNull { it.id == id } ?: throw NexisRefusal("mission_not_found")

    override suspend fun quotes(missionId: Int): List<Quote> {
        if (demoNoQuotes) return emptyList()
        if (isFestival(missionId)) {
            val mission = mission(missionId)
            if (mission.status != MissionStatus.PENDING) return festivalQuotes(mission).sortedByDescending { it.rating }
            return emptyList()
        }
        diagnosticQuote(missionId)?.let { return listOf(it) }
        return quotesByMission[missionId].orEmpty().sortedByDescending { it.rating }
    }

    override suspend fun providerShowcase(quoteId: Int): ProviderShowcase? = demoPortfolios[quoteId]?.showcase

    /** Ce que l'équipe a reçu de Prisca et de Joël : un service approuvé, un
     * refusé, un en attente. Seul l'approuvé arrive chez le client ; les
     * diplômes ne quittent jamais l'équipe. */
    private val demoPortfolios: Map<Int, Portfolio> by lazy {
        mapOf(
            521 to Portfolio(
                listOf(
                    WorkProof(
                        "nettoyage",
                        listOf(DemoPictures.jpeg(), DemoPictures.jpeg(0xFFB9C9DE.toInt(), round = true), DemoPictures.jpeg(0xFF8FA3BF.toInt())),
                        "Salon et cuisine après travaux, Limete, 2025", ProofReview.APPROVED,
                    ),
                    WorkProof("jardinage", listOf(DemoPictures.jpeg()), "", ProofReview.REJECTED),
                ),
                listOf(DemoPictures.jpeg(round = true)), certificatesVerified = true,
            ),
            522 to Portfolio(listOf(WorkProof("nettoyage", listOf(DemoPictures.jpeg()), "", ProofReview.PENDING))),
        )
    }

    override suspend fun payAccounts(): List<PayAccount> = listOf(
        PayAccount(MobileOperator.MPESA, "+243 81 •• •• 412"),
        PayAccount(MobileOperator.ORANGE, "+243 89 •• •• 207"),
        PayAccount(MobileOperator.AIRTEL, null),
    )

    private fun replace(mission: Mission): Mission {
        val index = sampleMissions.indexOfFirst { it.id == mission.id }
        if (index >= 0) sampleMissions[index] = mission
        return mission
    }

    override suspend fun pay(missionId: Int, quoteId: Int, operator: MobileOperator): Mission {
        val mission = mission(missionId)
        val quote = quotes(missionId).firstOrNull { it.id == quoteId }
        val account = payAccounts().firstOrNull { it.operator == operator && it.maskedNumber != null }
        if (mission.status != MissionStatus.QUOTED || quote == null || account == null) throw NexisRefusal("payment_refused")
        // Démonstration : l'opérateur accepte après quelques secondes.
        kotlinx.coroutines.delay(3_000)
        if (isFestival(missionId)) {
            if (missionId in festivalPaidAt) throw NexisRefusal("payment_refused")
            festivalChosen[missionId] = quote
            festivalPaidAt[missionId] = clock()
            sampleMovements.add(0, Movement(MovementKind.PAYMENT, "${mission.service.label("fr")} · ${mission.commune}",
                Money(-quote.price.minorUnits, quote.price.currency), clock(), PaymentState.SECURED))
            return festivalView(requested.values.flatten().first { it.id == missionId })
        }
        sampleMovements.add(0, Movement(MovementKind.PAYMENT, "${mission.service.label("fr")} · ${mission.commune}",
            Money(-quote.price.minorUnits, quote.price.currency), Instant.now(), PaymentState.SECURED))
        return replace(mission.copy(
            status = MissionStatus.CONFIRMED, payment = PaymentState.SECURED, amount = quote.price,
            providerName = quote.providerName, chosen = quote, steps = mapOf(TrackStep.PAID to Instant.now()),
        ))
    }

    override suspend fun confirmDone(missionId: Int): Mission {
        val mission = mission(missionId)
        if (mission.status != MissionStatus.AWAITING_CONFIRMATION || mission.payment != PaymentState.SECURED) {
            throw NexisRefusal("mission_not_awaiting_confirmation")
        }
        if (isFestival(missionId)) {
            val chosen = festivalChosen.getValue(missionId)
            festivalConfirmed += missionId
            sampleMovements.add(0, Movement(MovementKind.RELEASE, "${mission.service.label("fr")} · ${mission.commune}",
                Money(-chosen.price.minorUnits, chosen.price.currency), clock(), PaymentState.RELEASED))
            val list = requested.getValue(activePhone)
            val index = list.indexOfFirst { it.id == missionId }
            val done = list[index].copy(
                status = MissionStatus.COMPLETED, payment = PaymentState.RELEASED, amount = chosen.price,
                providerName = chosen.providerName, chosen = chosen,
                steps = FestivalStory.steps(festivalPaidAt.getValue(missionId), clock().plus(Duration.ofDays(1))) +
                    (TrackStep.CONFIRMED to clock()),
                distanceKm = null,
            )
            list[index] = done
            return done
        }
        return replace(mission.copy(status = MissionStatus.COMPLETED, payment = PaymentState.RELEASED,
            steps = mission.steps + (TrackStep.CONFIRMED to Instant.now())))
    }

    override suspend fun reviewMission(missionId: Int, rating: Int, comment: String): Mission {
        val mission = mission(missionId)
        if (mission.status != MissionStatus.COMPLETED || mission.rated || rating !in 1..5 || comment.length > 500) {
            throw NexisRefusal("review_not_allowed")
        }
        val rated = mission.copy(rated = true)
        val list = requested[activePhone]
        val index = list?.indexOfFirst { it.id == missionId } ?: -1
        if (list != null && index >= 0) list[index] = rated
        return replace(rated)
    }

    override suspend fun dispute(missionId: Int): Dispute? = disputes[missionId]

    override suspend fun reportProblem(missionId: Int, reason: DisputeReason, text: String): Dispute {
        val mission = mission(missionId)
        val words = text.trim()
        val open = setOf(MissionStatus.CONFIRMED, MissionStatus.IN_PROGRESS, MissionStatus.AWAITING_CONFIRMATION)
        if (mission.status !in open || mission.payment != PaymentState.SECURED || words.isEmpty() || words.length > 500) {
            throw NexisRefusal("dispute_not_allowed")
        }
        val dispute = Dispute(missionId, reason, words, photos = 0, openedAt = Instant.now())
        disputes[missionId] = dispute
        replace(mission.copy(status = MissionStatus.DISPUTED, payment = PaymentState.BLOCKED))
        return dispute
    }

    // --- Espace prestataire (fictif) ---

    private var inService = true

    /** Code de présence de la cliente dans l'aperçu. Sur le vrai serveur, il
     * n'est donné qu'au client et n'est jamais enregistré. */
    val demoPresenceCode = "2580"

    private val requests: MutableList<ProviderRequest> by lazy {
        mutableListOf(
            ProviderRequest(71, Service.NETTOYAGE, "Limete", "Samedi matin · 3 pièces",
                "Appartement de 3 pièces, cuisine et salle de bain comprises. Produits à apporter.",
                wanted = "Samedi matin", photos = 3, receivedAt = ago(minutes = 3),
                slotChoices = listOf(next(DayOfWeek.SATURDAY, 8), next(DayOfWeek.SATURDAY, 9), next(DayOfWeek.SATURDAY, 10))),
            ProviderRequest(72, Service.JARDINAGE, "Ngaliema", "Dimanche · petit jardin",
                "Petit jardin devant la maison : tondre et tailler la haie.",
                wanted = "Dimanche", photos = 1, receivedAt = ago(minutes = 12),
                slotChoices = listOf(next(DayOfWeek.SUNDAY, 9), next(DayOfWeek.SUNDAY, 14))),
            ProviderRequest(73, Service.PLOMBERIE, "Gombe", "Aujourd'hui · fuite sous l'évier",
                "L'eau coule sous l'évier de la cuisine depuis ce matin.",
                wanted = "Aujourd'hui", photos = 2, receivedAt = ago(minutes = 6),
                slotChoices = listOf(next(DayOfWeek.MONDAY, 9), next(DayOfWeek.MONDAY, 14)),
                diagnostic = RequestDiagnostic(DiagnosticPolicy.REQUIRED)),
        )
    }

    private val jobs: MutableList<ProviderJob> by lazy {
        mutableListOf(
            ProviderJob(61, Service.NETTOYAGE, "Limete", "Esther M.", "EM", 0xFFC2416B,
                "Limete, 7e rue · près de l'école", Money(25_000, Currency.CDF),
                steps = mapOf(ProviderStep.CLIENT_PAID to ago(minutes = 40), ProviderStep.LEFT_HOME to ago(minutes = 12)),
                sharing = true),
            ProviderJob(62, Service.ELECTRICITE, "Kintambo", "David L.", "DL", 0xFF494C95,
                "Kintambo, avenue Kasa-Vubu 18", Money(14_300, Currency.CDF),
                steps = mapOf(ProviderStep.CLIENT_PAID to ago(minutes = 15)),
                diagnostic = JobDiagnostic(Money(14_300, Currency.CDF))),
        )
    }

    override suspend fun providerHome(): ProviderHome {
        val securedFrancs = jobs.filter { it.releasedAt == null && it.amount.currency == Currency.CDF }
            .sumOf { it.amount.minorUnits }
        return ProviderHome(inService, listOf("Limete", "Gombe"), Money(120_000, Currency.CDF),
            Money(securedFrancs, Currency.CDF),
            if (demoNoProviderWork) emptyList() else requests.toList(),
            if (demoNoProviderWork) emptyList() else jobs.toList())
    }

    override suspend fun setInService(value: Boolean) { inService = value }

    override suspend fun providerRequest(missionId: Int): ProviderRequest =
        requests.firstOrNull { it.missionId == missionId } ?: throw NexisRefusal("mission_not_open")

    override suspend fun previewQuote(missionId: Int, draft: QuoteDraft): QuotePreview {
        checkDiagnostic(providerRequest(missionId), draft)
        return DemoQuoteMath.preview(draft)
    }

    override suspend fun sendQuote(missionId: Int, draft: QuoteDraft) {
        val index = requests.indexOfFirst { it.missionId == missionId }
        if (index < 0) throw NexisRefusal("mission_not_open")
        if (requests[index].quoted) throw NexisRefusal("quote_already_sent")
        checkDiagnostic(requests[index], draft)
        DemoQuoteMath.preview(draft)
        if (!draft.slot.isAfter(Instant.now())) throw NexisRefusal("slot_in_the_past")
        val asked = requests[index].diagnostic
        // Le constat part avec ce premier devis : une correction ne le redonne pas.
        requests[index] = requests[index].copy(
            quoted = true, sentQuote = SentQuote(1, 1, draft.copy(findings = null)),
            diagnostic = asked?.copy(needsFindings = false),
        )
        if (asked?.needsFindings == true) {
            save(providerJob(missionId).let { it.copy(steps = it.steps + (ProviderStep.FINISHED to Instant.now())) })
        }
    }

    override suspend fun reviseQuote(missionId: Int, draft: QuoteDraft) {
        val index = requests.indexOfFirst { it.missionId == missionId }
        if (index < 0) throw NexisRefusal("mission_not_open")
        val sent = requests[index].sentQuote ?: throw NexisRefusal("quote_not_revisable")
        checkDiagnostic(requests[index], draft)
        if (sent.version >= 5) throw NexisRefusal("quote_versions_exhausted")
        DemoQuoteMath.preview(draft)
        if (!draft.slot.isAfter(Instant.now())) throw NexisRefusal("slot_in_the_past")
        requests[index] = requests[index].copy(sentQuote = SentQuote(sent.number, sent.version + 1, draft))
    }

    override suspend fun providerJob(missionId: Int): ProviderJob =
        jobs.firstOrNull { it.missionId == missionId } ?: throw NexisRefusal("mission_not_found")

    private fun save(job: ProviderJob): ProviderJob {
        val index = jobs.indexOfFirst { it.missionId == job.missionId }
        if (index >= 0) jobs[index] = job
        return job
    }

    override suspend fun setSharing(missionId: Int, value: Boolean): ProviderJob =
        save(providerJob(missionId).copy(sharing = value))

    override suspend fun leaveForJob(missionId: Int): ProviderJob {
        val job = providerJob(missionId)
        if (ProviderStep.LEFT_HOME in job.steps) return job
        return save(job.copy(steps = job.steps + (ProviderStep.LEFT_HOME to Instant.now())))
    }

    override suspend fun signalArrival(missionId: Int): ProviderJob {
        val job = providerJob(missionId)
        if (ProviderStep.LEFT_HOME !in job.steps) throw NexisRefusal("not_on_the_way")
        return save(job.copy(arrivalSignaled = true))
    }

    override suspend fun enterPresenceCode(missionId: Int, code: String): PresenceResult {
        val job = providerJob(missionId)
        if (ProviderStep.ARRIVED in job.steps) return PresenceResult.CONFIRMED
        if (!job.arrivalSignaled) throw NexisRefusal("arrival_not_signaled")
        if (job.codeAttemptsLeft <= 0) return PresenceResult.LOCKED
        if (code.trim() != demoPresenceCode) {
            val left = job.codeAttemptsLeft - 1
            save(job.copy(codeAttemptsLeft = left))
            return if (left == 0) PresenceResult.LOCKED else PresenceResult.WRONG_CODE
        }
        val arrived = job.copy(steps = job.steps + (ProviderStep.ARRIVED to Instant.now()))
        save(if (job.diagnostic == null) arrived else diagnosticStarted(arrived))
        return PresenceResult.CONFIRMED
    }

    override suspend fun finishJob(missionId: Int): ProviderJob {
        val job = providerJob(missionId)
        if (job.diagnostic != null) throw NexisRefusal("diagnostic_not_a_job")
        if (ProviderStep.ARRIVED !in job.steps) throw NexisRefusal("arrival_not_confirmed")
        if (ProviderStep.FINISHED in job.steps) return job
        return save(job.copy(steps = job.steps + (ProviderStep.FINISHED to Instant.now())))
    }

    // --- Diagnostic (fictif, mêmes règles que backend/app/diagnostic.py) ---

    private var myDiagnostic: DiagnosticChoice? = DiagnosticChoice.Paid(Money(500, Currency.USD))

    /** Le diagnostic choisi par le client de l'aperçu, et quand. */
    private val demoBookings = mutableMapOf<Int, Pair<DiagnosticOffer, Instant>>()

    /** Prix des diagnostics payés par le client de l'aperçu, sans les remboursés. */
    private fun diagnosticPaid(currency: Currency): Long = demoBookings
        .filterKeys { id -> sampleMissions.first { it.id == id }.payment != PaymentState.REFUNDED }
        .values.mapNotNull { it.first.fee }.filter { it.currency == currency }.sumOf { it.minorUnits }

    /** La part encore gardée par NexisHub : payée, diagnostic pas fait. */
    private fun diagnosticHeld(currency: Currency): Long = demoBookings
        .filterKeys { id -> sampleMissions.first { it.id == id }.payment != PaymentState.REFUNDED }
        .values.filter { (_, at) -> diagnosticNow().isBefore(at.plus(DiagnosticStory.DONE_AFTER)) }
        .mapNotNull { it.first.fee }.filter { it.currency == currency }.sumOf { it.minorUnits }

    /** Captures de la CI : l'heure du diagnostic arrêtée sur l'état montré. */
    private var frozenDiagnostic: Instant? = null
    private fun diagnosticNow(): Instant = frozenDiagnostic ?: clock()

    override suspend fun diagnosticChoice(): DiagnosticChoice? = myDiagnostic

    override suspend fun setDiagnosticChoice(choice: DiagnosticChoice) {
        if (choice is DiagnosticChoice.Paid && !DiagnosticRules.allows(choice.fee)) throw NexisRefusal("diagnostic_fee_invalid")
        myDiagnostic = choice
    }

    override suspend fun diagnosticFee(missionId: Int): Money? {
        providerRequest(missionId)
        return (myDiagnostic as? DiagnosticChoice.Paid)?.let { DemoDiagnosticMath.inFrancs(it.fee) }
    }

    override suspend fun offerDiagnostic(missionId: Int) {
        val index = requests.indexOfFirst { it.missionId == missionId }
        val asked = requests.getOrNull(index)?.diagnostic ?: throw NexisRefusal("diagnostic_not_expected")
        if (myDiagnostic == null) throw NexisRefusal("diagnostic_choice_required")
        if (asked.proposed || asked.needsFindings || requests[index].quoted) throw NexisRefusal("diagnostic_already_offered")
        requests[index] = requests[index].copy(diagnostic = asked.copy(proposed = true))
    }

    /** Un devis respecte-t-il le diagnostic de la demande ? */
    private fun checkDiagnostic(request: ProviderRequest, draft: QuoteDraft) {
        if (!request.quoteOpen) throw NexisRefusal("diagnostic_required")
        if (request.diagnostic?.needsFindings == true) {
            if (draft.findings?.let(DiagnosticRules::findings) == null) throw NexisRefusal("diagnostic_findings_invalid")
        } else if (draft.findings != null) {
            throw NexisRefusal("diagnostic_findings_not_expected")
        }
    }

    /** Arrivée confirmée : le diagnostic est payé, et le devis s'ouvre. */
    private fun diagnosticStarted(job: ProviderJob): ProviderJob {
        requests.add(0, ProviderRequest(job.missionId, job.service, job.commune, "Panne dans le salon",
            "Les prises du salon ne marchent plus depuis hier soir.",
            wanted = "Cette semaine", photos = 1, receivedAt = ago(minutes = 50),
            slotChoices = listOf(next(DayOfWeek.MONDAY, 9), next(DayOfWeek.TUESDAY, 9)),
            diagnostic = RequestDiagnostic(DiagnosticPolicy.REQUIRED, needsFindings = true)))
        return job.copy(
            amount = Money(0, job.amount.currency),
            diagnostic = job.diagnostic?.copy(paidOut = job.diagnostic.fee != null),
        )
    }

    private val demoDiagnosticOffers: List<DiagnosticOffer> by lazy {
        val until = ago(minutes = 10).plus(Duration.ofHours(72))
        listOf(
            DiagnosticOffer(541, "Rodrigue T.", "RT", 0xFF1E7A5C, 4.9, 87, Money(14_300, Currency.CDF), until),
            DiagnosticOffer(542, "Blaise N.", "BN", 0xFF494C95, 4.7, 45, null, until),
            DiagnosticOffer(543, "Mireille S.", "MS", 0xFFC2416B, 4.6, 29, Money(22_800, Currency.CDF), until),
        )
    }

    override suspend fun diagnosticOffers(missionId: Int): List<DiagnosticOffer> {
        val mission = mission(missionId)
        return if (mission.diagnosticOffers == null || mission.status != MissionStatus.PENDING) emptyList() else demoDiagnosticOffers
    }

    override suspend fun chooseDiagnostic(missionId: Int, offerId: Int, operator: MobileOperator?): Mission {
        val offer = diagnosticOffers(missionId).firstOrNull { it.id == offerId } ?: throw NexisRefusal("diagnostic_offer_closed")
        if (offer.fee != null) {
            if (payAccounts().none { it.operator == operator && it.maskedNumber != null }) throw NexisRefusal("payment_refused")
            // Démonstration : l'opérateur accepte après quelques secondes.
            kotlinx.coroutines.delay(3_000)
            if (missionId in demoBookings) throw NexisRefusal("diagnostic_offer_closed")
        }
        val mission = sampleMissions.first { it.id == missionId }
        demoBookings[missionId] = offer to clock()
        if (offer.fee != null) {
            sampleMovements.add(0, Movement(MovementKind.PAYMENT, "Diagnostic · ${mission.commune}",
                Money(-offer.fee.minorUnits, offer.fee.currency), clock(), PaymentState.SECURED))
        }
        replace(mission.copy(status = MissionStatus.DIAGNOSTIC_BOOKED, providerName = offer.providerName))
        return mission(missionId)
    }

    override suspend fun diagnosticBooking(missionId: Int): DiagnosticBooking? {
        val (offer, at) = demoBookings[missionId] ?: return null
        val done = at.plus(DiagnosticStory.DONE_AFTER).takeIf { !diagnosticNow().isBefore(it) }
        val report = at.plus(DiagnosticStory.QUOTE_AFTER).takeIf { !diagnosticNow().isBefore(it) }
        return DiagnosticBooking(
            offer, chosenAt = at, doneAt = done, reportedAt = report,
            findings = if (report == null) null
            else "Le tuyau d'évacuation est bouché et le filtre est encrassé. Il faut le déboucher, nettoyer le filtre et remettre du gaz.",
            money = when {
                offer.fee == null -> null
                done == null -> DiagnosticMoney.HELD_UNTIL_DONE
                else -> DiagnosticMoney.PAID_OUT
            },
        )
    }

    override suspend fun endDiagnostic(missionId: Int, end: DiagnosticEnd): Mission {
        val mission = mission(missionId)
        val booking = diagnosticBooking(missionId)
        val open = setOf(MissionStatus.DIAGNOSTIC_BOOKED, MissionStatus.DIAGNOSING, MissionStatus.QUOTED)
        if (booking == null || mission.status !in open) throw NexisRefusal("diagnostic_not_cancellable")
        if (booking.possibleEnd != end) throw NexisRefusal("diagnostic_state_changed")
        val fee = booking.offer.fee
        if (end == DiagnosticEnd.CANCEL && fee != null) {
            sampleMovements.add(0, Movement(MovementKind.REFUND, "Diagnostic · ${mission.commune}", fee, clock(), PaymentState.REFUNDED))
        }
        val state = if (fee == null) PaymentState.NONE else if (end == DiagnosticEnd.CANCEL) PaymentState.REFUNDED else PaymentState.RELEASED
        return replace(mission.copy(status = MissionStatus.CANCELLED, payment = state, amount = fee))
    }

    /** L'état d'une mission de l'aperçu dont le diagnostic est choisi. */
    private fun diagnosticView(base: Mission): Mission {
        val (offer, at) = demoBookings[base.id] ?: return base
        if (base.status != MissionStatus.DIAGNOSTIC_BOOKED) return base
        val nowAt = diagnosticNow()
        return when {
            !nowAt.isBefore(at.plus(DiagnosticStory.QUOTE_AFTER)) -> base.copy(status = MissionStatus.QUOTED, quotesCount = 1)
            !nowAt.isBefore(at.plus(DiagnosticStory.DONE_AFTER)) -> base.copy(
                status = MissionStatus.DIAGNOSING, amount = offer.fee,
                payment = if (offer.fee == null) PaymentState.NONE else PaymentState.RELEASED)
            else -> base.copy(amount = offer.fee, payment = if (offer.fee == null) PaymentState.NONE else PaymentState.SECURED)
        }
    }

    /** Le devis qui suit le diagnostic, une fois envoyé avec le constat. */
    private suspend fun diagnosticQuote(missionId: Int): Quote? {
        val booking = diagnosticBooking(missionId) ?: return null
        if (booking.reportedAt == null) return null
        val offer = booking.offer
        return quote(missionId * 10 + 9, offer.providerName, offer.initials, offer.avatarColor, offer.rating, offer.reviews,
            Money(38_000, Currency.CDF), booking.reportedAt.plus(Duration.ofDays(1)),
            lines = listOf(
                QuoteDraftLine("Débouchage et nettoyage", null, Money(20_000, Currency.CDF)),
                QuoteDraftLine("Recharge de gaz", null, Money(18_000, Currency.CDF)),
            ))
    }

    // --- Espace entreprise (démonstration) ---

    private val orgsByPhone = mutableMapOf<String, MutableList<Organization>>()
    private val orgMovementsStore = mutableMapOf<Int, MutableList<Movement>>()
    private var nextMemberId = 100
    private var nextNumberId = 10

    // Le compte d'aperçu a déjà une entreprise ouverte (Kasa Services) : la
    // création d'une entreprise n'est pas encore dans l'app Android.
    private val orgs: MutableList<Organization>
        get() = orgsByPhone.getOrPut(activePhone) {
            if (isSample) mutableListOf(demoOrg(OrgRole.REPRESENTATIVE)) else mutableListOf()
        }

    override suspend fun organizations(): List<Organization> = orgs.toList()

    override suspend fun organization(id: Int): Organization =
        orgs.firstOrNull { it.id == id } ?: throw NexisRefusal("organization_not_found")

    private fun change(id: Int, edit: (Organization) -> Organization) {
        val index = orgs.indexOfFirst { it.id == id }
        if (index < 0) throw NexisRefusal("organization_not_found")
        orgs[index] = edit(orgs[index])
    }

    override suspend fun orgMissions(orgId: Int): List<Mission> {
        val org = organization(orgId)
        if (!org.isOpen) return emptyList()
        val zone = ZoneId.systemDefault()
        val today = now.atZone(zone).toLocalDate().atTime(15, 0).atZone(zone).toInstant()
        val tomorrow = now.atZone(zone).toLocalDate().plusDays(1).atTime(9, 0).atZone(zone).toInstant()
        return listOf(
            Mission(91, Service.ELECTRICITE, commune = "Gombe", status = MissionStatus.IN_PROGRESS,
                payment = PaymentState.SECURED, amount = Money(45_000, Currency.CDF), providerName = "Jean Kalala", at = today),
            Mission(92, Service.ELECTRICITE, commune = "Limete", status = MissionStatus.CONFIRMED,
                payment = PaymentState.SECURED, amount = Money(30_000, Currency.CDF), providerName = "Jean Kalala", at = tomorrow),
            Mission(93, Service.PLOMBERIE, commune = "Gombe", status = MissionStatus.COMPLETED,
                payment = PaymentState.RELEASED, amount = Money(180_000, Currency.CDF), providerName = "Patrick Mavungu",
                at = ago(days = 2)),
        )
    }

    override suspend fun orgMovements(orgId: Int): List<Movement> {
        val org = organization(orgId)
        if (!org.isOpen || !org.myRole.can(OrgRight.SEE_BALANCE)) return emptyList()
        orgMovementsStore[orgId]?.let { return it.toList() }
        return listOf(
            Movement(MovementKind.RELEASE, "Électricité · Gombe", Money(180_000, Currency.CDF), ago(days = 1), PaymentState.RELEASED),
            Movement(MovementKind.WITHDRAWAL, "Retrait Airtel Money", Money(-500_000, Currency.CDF), ago(days = 3), PaymentState.NONE),
            Movement(MovementKind.RELEASE, "Prises · Limete", Money(95_000, Currency.CDF), ago(days = 4), PaymentState.RELEASED),
        )
    }

    override suspend fun inviteMember(orgId: Int, phone: String, role: OrgRole) {
        val digits = DrcPhone.parse(phone)
        val label = "+243 ${digits.formatted}"
        kotlinx.coroutines.delay(800)
        val memberId = nextMemberId
        change(orgId) { org ->
            if (!org.isOpen || !org.myRole.can(OrgRight.MANAGE_MEMBERS) || !digits.isValid ||
                role !in OrgRole.invitable || org.members.any { it.name == label }
            ) throw NexisRefusal("invitation_refused")
            org.copy(members = org.members + OrgMember(memberId, label, "+", 0xFF5B667A, role, OrgMemberStatus.INVITED))
        }
        nextMemberId++
    }

    override suspend fun addWithdrawNumber(orgId: Int, operator: MobileOperator, number: String) {
        val digits = DrcPhone.parse(number)
        kotlinx.coroutines.delay(800)
        val numberId = nextNumberId
        change(orgId) { org ->
            if (!org.isOpen || !org.myRole.can(OrgRight.MANAGE_NUMBERS) || !digits.isValid ||
                org.numbers.size >= 4 || org.numbers.any { it.number == digits.digits }
            ) throw NexisRefusal("number_refused")
            org.copy(numbers = org.numbers + WithdrawNumber(numberId, operator, digits.digits, Instant.now().plus(Duration.ofHours(72))))
        }
        nextNumberId++
    }

    override suspend fun requestOrgWithdrawal(orgId: Int, amount: Money, numberId: Int) {
        val org = organization(orgId)
        val number = org.numbers.firstOrNull { it.id == numberId }
        val available = org.wallet.available[amount.currency]
        if (!org.isOpen || !org.myRole.can(OrgRight.WITHDRAW) || amount.minorUnits <= 0 ||
            number == null || !number.isActive() || available == null || available.minorUnits < amount.minorUnits
        ) throw NexisRefusal("withdrawal_refused")
        kotlinx.coroutines.delay(1_000)
        change(orgId) { current ->
            val money = current.wallet.available + (amount.currency to Money(available.minorUnits - amount.minorUnits, amount.currency))
            current.copy(wallet = Wallet(money, current.wallet.secured))
        }
        val list = orgMovements(orgId).toMutableList()
        list.add(0, Movement(MovementKind.WITHDRAWAL, "Retrait ${number.operator.displayName}",
            Money(-amount.minorUnits, amount.currency), Instant.now(), PaymentState.NONE))
        orgMovementsStore[orgId] = list
    }

    override suspend fun setMemberRights(orgId: Int, memberId: Int, rights: Set<OrgRight>) {
        kotlinx.coroutines.delay(500)
        change(orgId) { org ->
            val index = org.members.indexOfFirst { it.id == memberId }
            if (!org.isOpen || !org.myRole.can(OrgRight.MANAGE_MEMBERS) || !rights.all { it.isEditable } ||
                index < 0 || org.members[index].role == OrgRole.REPRESENTATIVE
            ) throw NexisRefusal("rights_refused")
            org.copy(members = org.members.toMutableList().also { it[index] = it[index].copy(rights = rights) })
        }
    }

    override suspend fun assignMembers(orgId: Int, missionId: Int, memberIds: List<Int>) {
        kotlinx.coroutines.delay(500)
        change(orgId) { org ->
            val verified = org.members.filter { it.status == OrgMemberStatus.VERIFIED }.map { it.id }.toSet()
            if (!org.isOpen || !org.can(OrgRight.ASSIGN_MISSIONS) || memberIds.isEmpty() || !verified.containsAll(memberIds)) {
                throw NexisRefusal("assignment_refused")
            }
            org.copy(assignments = org.assignments + (missionId to memberIds))
        }
    }

    private val orgDemoWallet: Wallet
        get() = Wallet(
            available = mapOf(Currency.CDF to Money(1_240_000, Currency.CDF), Currency.USD to Money(64_000, Currency.USD)),
            secured = mapOf(Currency.CDF to Money(320_000, Currency.CDF)),
        )

    override val orgTermsVersion: LocalDate = LocalDate.of(2026, 11, 20)
    private var nextOrgId = 10
    private var identitySent = false

    override suspend fun createOrganization(
        draft: OrgDraft, acceptedTermsVersion: LocalDate?, identity: IdentityCapture?,
    ): Organization {
        val me = profile()
        val commune = draft.commune
        val form = draft.form
        val activity = draft.activity
        if (!draft.step1Ready || !draft.step3Ready || commune == null || commune !in communes || form == null ||
            activity == null || acceptedTermsVersion != orgTermsVersion
        ) throw NexisRefusal("organization_invalid")
        // Une personne déjà vérifiée n'est jamais revérifiée ; sinon, il faut
        // la pièce et la vidéo, ou une vérification déjà envoyée.
        if (draft.representativeIsMe) {
            if (!me.isIdentityVerified && !identitySent && identity?.isComplete != true) {
                throw NexisRefusal("identity_required")
            }
        } else if (!DrcPhone.parse(draft.representativePhone).isValid) {
            throw NexisRefusal("organization_invalid")
        }
        kotlinx.coroutines.delay(1_000)
        if (draft.representativeIsMe && !me.isIdentityVerified && identity?.isComplete == true) identitySent = true
        val name = draft.name.trim()
        val formName = when (form) {
            OrgLegalForm.SARL -> "SARL"
            OrgLegalForm.SARLU -> "SARLU"
            OrgLegalForm.SA -> "SA"
            else -> ""
        }
        val fullName = if (formName.isNotEmpty() && !name.uppercase().endsWith(formName)) "$name $formName" else name
        val myName = "${me.firstName} ${me.lastName}"
        val mine = OrgMember(
            nextMemberId, myName, me.initials, 0xFF0A63F0,
            if (draft.representativeIsMe) OrgRole.REPRESENTATIVE else OrgRole.MANAGER,
            if (me.isIdentityVerified) OrgMemberStatus.VERIFIED else OrgMemberStatus.TO_VERIFY, isMe = true,
        )
        nextMemberId++
        val org = Organization(
            id = nextOrgId, name = fullName, shortName = Organization.shortName(fullName), rccm = draft.rccm,
            activity = activity, status = OrgStatus.REVIEWING, myRole = mine.role, sentAt = Instant.now(),
            documents = OrgDocKind.entries.map { OrgDocument(it, OrgDocState.RECEIVED) },
            members = listOf(mine),
            representative = if (draft.representativeIsMe) myName else draft.representativePhone,
            email = draft.email.trim(),
        )
        nextOrgId++
        orgs.add(org)
        return org
    }

    override suspend fun replaceDocument(orgId: Int, kind: OrgDocKind) {
        kotlinx.coroutines.delay(1_000)
        change(orgId) { org ->
            val index = org.documents.indexOfFirst { it.kind == kind && it.state == OrgDocState.TO_REDO }
            if (org.status != OrgStatus.CORRECTION || index < 0) throw NexisRefusal("document_not_requested")
            org.copy(
                documents = org.documents.mapIndexed { i, d -> if (i == index) d.copy(state = OrgDocState.RECEIVED) else d },
                status = OrgStatus.REVIEWING, correctionNote = null,
            )
        }
    }

    /** Captures de la CI : l'état de départ d'un écran entreprise. */
    fun demoPreset(capture: String) {
        when (capture) {
            "missions-empty" -> demoNoMissions = true
            "provider-empty" -> demoNoProviderWork = true
            "quotes-empty" -> demoNoQuotes = true
            "notifications-offline" -> demoOffline = true
            "job-code" -> jobs[0] = jobs[0].copy(arrivalSignaled = true)
            "job-onsite", "job-finished", "job-released" -> {
                val job = jobs[0]
                var steps = job.steps + (ProviderStep.ARRIVED to ago(minutes = 7))
                if (capture != "job-onsite") steps = steps + (ProviderStep.FINISHED to ago(minutes = 3))
                jobs[0] = job.copy(steps = steps, releasedAt = if (capture == "job-released") ago(minutes = 1) else null)
            }
            "diagnostic-booked", "diagnostic-ongoing", "diagnostic-report" -> {
                val since = when (capture) {
                    "diagnostic-booked" -> 0L
                    "diagnostic-ongoing" -> 25L
                    else -> 45L
                }
                val offer = demoDiagnosticOffers.first()
                val shownAt = clock()
                frozenDiagnostic = shownAt
                demoBookings[54] = offer to shownAt.minusSeconds(since)
                replace(sampleMissions.first { it.id == 54 }
                    .copy(status = MissionStatus.DIAGNOSTIC_BOOKED, providerName = offer.providerName))
            }
            "diagnostic-job-done", "diagnostic-findings" -> {
                val index = jobs.indexOfFirst { it.missionId == 62 }
                jobs[index] = diagnosticStarted(jobs[index].copy(arrivalSignaled = true, steps = jobs[index].steps +
                    mapOf(ProviderStep.LEFT_HOME to ago(minutes = 12), ProviderStep.ARRIVED to ago(minutes = 2))))
            }
            "maintenance", "wallet-maintenance" -> demoMaintenance = true
            "org-accountant" -> setOrgs(demoOrg(OrgRole.ACCOUNTANT))
            "org-worker" -> setOrgs(demoOrg(OrgRole.WORKER))
            "org-pending" -> setOrgs(demoRequest(OrgStatus.REVIEWING))
            "org-correction" -> setOrgs(demoRequest(OrgStatus.CORRECTION))
            "org-approved" -> setOrgs(demoRequest(OrgStatus.OPEN))
            "org-rep-unverified" -> {
                sampleProfile = sampleProfile.copy(providerStatus = null, identityVerified = false)
                setOrgs()
            }
            "org-intro", "org-step1", "org-rep-verified", "org-docs", "org-terms" -> setOrgs()
            else -> if (capture in OrgDemo.representativeCaptures) setOrgs(demoOrg(OrgRole.REPRESENTATIVE))
        }
    }

    /** Une demande d'espace entreprise à l'état voulu, pour les captures. */
    private fun demoRequest(status: OrgStatus): Organization {
        val base = demoOrg(OrgRole.REPRESENTATIVE, numbers = false)
        return base.copy(
            status = status, wallet = Wallet.EMPTY, sentAt = ago(hours = 2),
            members = base.members.filter { it.isMe },
            documents = base.documents.map {
                if (status == OrgStatus.CORRECTION && it.kind == OrgDocKind.NIF) it.copy(state = OrgDocState.TO_REDO) else it
            },
            correctionNote = if (status == OrgStatus.CORRECTION) {
                "Le NIF est illisible : merci de renvoyer une photo plus nette de l'attestation."
            } else null,
        )
    }

    private fun setOrgs(vararg list: Organization) {
        orgs.clear()
        orgs.addAll(list)
    }

    private fun demoOrg(role: OrgRole, numbers: Boolean = true): Organization {
        val me = sampleProfile
        val myName = "${me.firstName} ${me.lastName}"
        fun member(id: Int, name: String, initials: String, color: Long, memberRole: OrgRole,
                   state: OrgMemberStatus, service: Service? = null): OrgMember {
            val isMe = memberRole == role
            return OrgMember(id, if (isMe) myName else name, if (isMe) me.initials else initials,
                if (isMe) 0xFF0A63F0 else color, memberRole, if (isMe) OrgMemberStatus.VERIFIED else state, service, isMe)
        }
        val open = role.can(OrgRight.SEE_BALANCE)
        return Organization(
            id = 1, name = "Kasa Services SARLU", shortName = "Kasa Services", rccm = "CD/KIN/RCCM/25-B-01234",
            activity = OrgActivity.BOTH, status = OrgStatus.OPEN, myRole = role, sentAt = ago(hours = 2),
            documents = OrgDocKind.entries.map { OrgDocument(it, OrgDocState.RECEIVED) },
            members = listOf(
                member(1, "Alain Mukendi", "AM", 0xFF0A63F0, OrgRole.REPRESENTATIVE, OrgMemberStatus.VERIFIED),
                member(2, "Nadine Bope", "NB", 0xFF1E7A5C, OrgRole.ACCOUNTANT, OrgMemberStatus.VERIFIED),
                member(3, "Jean Kalala", "JK", 0xFFC98200, OrgRole.WORKER, OrgMemberStatus.VERIFIED, Service.ELECTRICITE),
                OrgMember(6, "Paul Ilunga", "PI", 0xFF0F7C8C, OrgRole.WORKER, OrgMemberStatus.VERIFIED, Service.ELECTRICITE),
                OrgMember(4, "Patrick Mavungu", "PM", 0xFF494C95, OrgRole.WORKER, OrgMemberStatus.TO_VERIFY, Service.PLOMBERIE),
                OrgMember(5, "Sarah Lutete", "SL", 0xFFC2416B, OrgRole.MANAGER, OrgMemberStatus.INVITED),
            ),
            representative = "Alain Mukendi",
            email = "contact@kasaservices.cd",
            assignments = mapOf(91 to listOf(3, 6), 92 to listOf(3), 93 to listOf(4)),
            wallet = if (open) orgDemoWallet else Wallet.EMPTY,
            numbers = if (numbers) listOf(
                WithdrawNumber(1, MobileOperator.AIRTEL, "991234567", ago(days = 5)),
                WithdrawNumber(2, MobileOperator.ORANGE, "897654321", now.plus(Duration.ofHours(71)).minus(Duration.ofMinutes(10))),
            ) else emptyList(),
        )
    }
}

/** Le rythme d'un diagnostic de démonstration. */
object DiagnosticStory {
    /** Arrivée confirmée, puis constat et devis, après le choix du client. */
    val DONE_AFTER: Duration = Duration.ofSeconds(20)
    val QUOTE_AFTER: Duration = Duration.ofSeconds(40)
}

/** Le rythme du parcours de démonstration : de quoi montrer chaque étape
 * sur scène sans attendre, et laisser lire l'écran avant qu'il change. */
object FestivalStory {
    val QUOTES_AFTER: Duration = Duration.ofSeconds(8)
    private val ON_THE_WAY: Duration = Duration.ofSeconds(8)
    private val ON_SITE: Duration = Duration.ofSeconds(20)
    private val WORK_DONE: Duration = Duration.ofSeconds(32)

    /** Les étapes franchies, `elapsed` après le paiement. */
    fun steps(paid: Instant, at: Instant): Map<TrackStep, Instant> = buildMap {
        put(TrackStep.PAID, paid)
        if (!at.isBefore(paid.plus(ON_THE_WAY))) put(TrackStep.ON_THE_WAY, paid.plus(ON_THE_WAY))
        if (!at.isBefore(paid.plus(ON_SITE))) put(TrackStep.ON_SITE, paid.plus(ON_SITE))
        if (!at.isBefore(paid.plus(WORK_DONE))) put(TrackStep.WORK_DONE, paid.plus(WORK_DONE))
    }

    /** Créneau proposé : deux heures après la demande. */
    fun slot(requestedAt: Instant): Instant = requestedAt.plus(Duration.ofHours(2))
}

/** Le calcul du devis dans la démonstration, aux mêmes règles que le serveur
 * (`backend/app/devis.py`) : total de ligne = quantité × prix unitaire,
 * arrondi au centime (demi vers le haut) ; commission de 10 % arrondie de
 * même. En mode serveur, seul le serveur calcule. */
object DemoQuoteMath {
    const val COMMISSION_PERCENT = 10L

    fun line(draft: QuoteDraftLine): QuoteLine {
        val hundredths = draft.quantityHundredths ?: 100L
        val total = (hundredths * draft.unitPrice.minorUnits + 50) / 100
        return QuoteLine(draft.description, draft.quantityHundredths, draft.unitPrice,
            Money(total, draft.unitPrice.currency))
    }

    fun preview(draft: QuoteDraft): QuotePreview {
        if (draft.lines.isEmpty()) throw NexisRefusal("quote_lines_empty")
        if (draft.lines.size > QuoteRules.MAX_LINES) throw NexisRefusal("quote_too_many_lines")
        val lines = draft.lines.map { drafted ->
            if (drafted.description.trim().length !in QuoteRules.DESCRIPTION_LENGTH) {
                throw NexisRefusal("quote_line_description")
            }
            if (drafted.quantityHundredths != null && drafted.quantityHundredths <= 0) {
                throw NexisRefusal("quote_line_quantity")
            }
            if (drafted.unitPrice.minorUnits <= 0 || drafted.unitPrice.currency != draft.currency) {
                throw NexisRefusal("quote_line_price")
            }
            // Les francs congolais n'ont pas de centimes : la quantité doit
            // donner un total entier.
            if (draft.currency == Currency.CDF &&
                ((drafted.quantityHundredths ?: 100L) * drafted.unitPrice.minorUnits) % 100 != 0L) {
                throw NexisRefusal("quote_line_price")
            }
            line(drafted)
        }
        val total = lines.sumOf { it.total.minorUnits }
        val commission = (total * COMMISSION_PERCENT + 50) / 100
        return QuotePreview(lines, Money(total, draft.currency), Money(commission, draft.currency),
            Money(total - commission, draft.currency))
    }
}
