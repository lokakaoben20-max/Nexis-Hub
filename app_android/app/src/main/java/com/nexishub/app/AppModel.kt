package com.nexishub.app

import android.graphics.BitmapFactory
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import com.nexishub.app.data.AppFeature
import com.nexishub.app.data.AppSecurity
import com.nexishub.app.data.CodeRules
import com.nexishub.app.data.Currency
import com.nexishub.app.data.KeptRequest
import com.nexishub.app.data.KeptRequestStore
import com.nexishub.app.data.MemoryKeptRequestStore
import com.nexishub.app.data.Money
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.NexisRepository
import com.nexishub.app.data.OutgoingRequest
import com.nexishub.app.data.ProfilePhotoState
import com.nexishub.app.data.ProfileSpace
import com.nexishub.app.data.ProfileSpaceItem
import com.nexishub.app.data.RequestResumption
import com.nexishub.app.data.ServiceRequestDraft
import com.nexishub.app.data.Texts
import java.time.Instant
import java.util.Locale
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** État partagé de l'app : langue, session, réglages d'affichage du
 * portefeuille, et accès aux données. */
class AppModel(
    val repository: NexisRepository,
    private val texts: Texts,
    /** Code NexisHub et empreinte de ce téléphone. */
    val security: AppSecurity,
    language: String = defaultLanguage(),
    /** Travaux qui survivent à l'écran qui les lance (fermer la session). */
    private val background: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Default),
    /** Où la demande laissée en route attend sur ce téléphone. */
    private val keptStore: KeptRequestStore = MemoryKeptRequestStore(),
    /** La demande envoyée qui attend son « Annuler », hors de tout écran. */
    private val requests: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate),
    /** Le temps laissé pour « Annuler » avant que la demande parte. */
    val undoMillis: Long = 5_000L,
) {
    /** « fr », « ln » ou « en ». Le français est la langue par défaut. */
    var language by mutableStateOf(language)
    var signedIn by mutableStateOf(false)
        private set

    /** Le jeton du lien touché dans la messagerie, en attente du parcours
     * d'entrée (EntryFlow). Oublié si la personne est déjà connectée. */
    var entryToken by mutableStateOf<String?>(null)
    var walletCurrency by mutableStateOf(Currency.CDF)
    var amountsHidden by mutableStateOf(false)

    /** Espace prestataire ouvert (seulement pour un compte prestataire). */
    var providerSpace by mutableStateOf(false)

    /** Espace d'une entreprise ouvert (numéro de l'entreprise), ou aucun. */
    var orgSpaceId by mutableStateOf<Int?>(null)

    // Comme sur iOS, les photos d'entreprise restent en mémoire de session
    // tant que les entreprises ne sont pas branchées au serveur.
    private val orgPhotos = mutableStateMapOf<Int, ImageBitmap>()

    /** Photo de profil de la personne, lue sur le serveur (`loadMyPhoto`). */
    var myPhoto by mutableStateOf<ImageBitmap?>(null)
        private set

    /** État de sa photo (en vérification, acceptée, refusée). */
    var myPhotoState by mutableStateOf(ProfilePhotoState())
        private set

    /** Relit la photo de la personne sur le serveur. Sans réseau, l'écran
     * garde ce qu'il montrait. */
    suspend fun loadMyPhoto() {
        val state = try {
            repository.profilePhotoState()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (_: Exception) {
            return
        }
        val image = if (state.status == null) null else try {
            repository.profilePhoto()?.let { decodePhoto(it) }
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (_: Exception) {
            return
        }
        if (!signedIn) return
        myPhotoState = state
        myPhoto = image
    }

    /** Montre tout de suite la photo envoyée ou retirée, avec l'état rendu
     * par le serveur. */
    fun showMyPhoto(image: ImageBitmap?, state: ProfilePhotoState) {
        if (!signedIn) return
        myPhotoState = state
        myPhoto = image
    }

    private suspend fun decodePhoto(jpeg: ByteArray): ImageBitmap? = withContext(Dispatchers.Default) {
        BitmapFactory.decodeByteArray(jpeg, 0, jpeg.size)?.asImageBitmap()
    }

    fun orgPhoto(id: Int): ImageBitmap? = orgPhotos[id]

    fun setOrgPhoto(id: Int, photo: ImageBitmap?) {
        if (!signedIn) return
        if (photo == null) orgPhotos.remove(id) else orgPhotos[id] = photo
    }

    fun openClientSpace() {
        providerSpace = false
        orgSpaceId = null
    }

    fun openProviderSpace() {
        orgSpaceId = null
        providerSpace = true
    }

    fun openOrgSpace(id: Int) {
        providerSpace = false
        orgSpaceId = id
    }

    /** Fenêtre « Changer de profil » ouverte (carte du Profil, avatar de
     * l'accueil, double toucher sur l'onglet Profil). */
    var switchingProfile by mutableStateOf(false)
    /** Où le doigt a touché l'écran en dernier (pixels de la fenêtre) : la
     * fenêtre « Changer de profil » sort de là. Négatif tant qu'on ne sait pas. */
    var lastTouchX = -1f
    var lastTouchY = -1f

    /** Les profils de la personne : client, prestataire, entreprises. */
    var profileSpaces by mutableStateOf(emptyList<ProfileSpaceItem>())

    /** Profil vers lequel on passe : l'écran de passage le montre. */
    var profilePassing by mutableStateOf<ProfileSpaceItem?>(null)

    /** « Vous êtes dans votre profil … », en haut de l'écran après le passage. */
    var profileToast by mutableStateOf<String?>(null)

    /** « Créer un espace entreprise » touché dans la fenêtre des profils. */
    var orgCreateRequested by mutableStateOf(false)

    /** « Devenir prestataire » touché dans la fenêtre des profils. */
    var providerCreateRequested by mutableStateOf(false)

    /** Le compte n'a pas encore de profil prestataire : la fenêtre des
     * profils propose d'en créer un. */
    var canBecomeProvider by mutableStateOf(false)

    /** Fenêtre « Réglages » du Profil ouverte (roue en haut du Profil, ou
     * « Changer dans les réglages » depuis le signe « En service »). */
    var settingsOpen by mutableStateOf(false)
    /** Demande d'ouvrir la fenêtre de pause du prestataire (depuis la roue). */
    var servicePauseOpen by mutableStateOf(false)

    /** Fin d'une pause du prestataire (« Pause d'une heure », « jusqu'à
     * demain matin ») : les demandes reprennent à cette heure. */
    var servicePausedUntil by mutableStateOf<Instant?>(null)

    /** Le profil ouvert. */
    val currentSpace: ProfileSpace
        get() = orgSpaceId?.let { ProfileSpace.Org(it) } ?: if (providerSpace) ProfileSpace.Provider else ProfileSpace.Client

    /** Nouveautés des profils qui ne sont pas ouverts : le point rouge. */
    val otherSpacesNews: Int
        get() = profileSpaces.filter { it.space != currentSpace }.sumOf { it.newCount }

    /** Passe à un profil : la fenêtre se ferme, l'écran de passage montre
     * l'avatar, l'app change de profil, puis un mot confirme où l'on est. */
    fun switchProfile(item: ProfileSpaceItem) {
        switchingProfile = false
        if (item.space == currentSpace) return
        requests.launch {
            delay(320)
            profilePassing = item
            delay(850)
            when (val space = item.space) {
                ProfileSpace.Client -> openClientSpace()
                ProfileSpace.Provider -> openProviderSpace()
                is ProfileSpace.Org -> openOrgSpace(space.id)
            }
            delay(450)
            profilePassing = null
            val toast = t("profileNow", "kind" to t(item.space.kindKey))
            profileToast = toast
            delay(2_400)
            if (profileToast == toast) profileToast = null
        }
    }

    /** Onglet demandé par un écran (« Voir mon portefeuille ») ; le cadre
     * l'ouvre puis l'efface. */
    var requestedTab by mutableStateOf<Int?>(null)

    /** L'app demande le code (ou l'empreinte) avant de montrer quoi que ce soit. */
    var locked by mutableStateOf(false)

    /** Cache posé quand l'app passe en arrière-plan. */
    var covered by mutableStateOf(false)
        private set

    /** Sortie d'argent en attente de confirmation par le code ou l'empreinte. */
    var gate by mutableStateOf<MoneyGate?>(null)
        private set

    /** Écran de protection encore ouvert après la création du code
     * (empreinte, puis « Votre compte est protégé »). */
    var finishingProtection by mutableStateOf(false)

    private var leftAt: Instant? = null

    /** NexisHub en maintenance : l'écran « Maintenance en cours » couvre
     * l'app. Un écran d'argent ouvert reste à sa place avec un simple
     * bandeau, sans illustration. Jamais pour un admin : il doit pouvoir
     * confirmer la réouverture sur ce téléphone. */
    var maintenance by mutableStateOf(false)

    /** Écrans d'argent ouverts (portefeuille, devis, paiement, litige,
     * retrait) : voir `MoneyScreen`. */
    var moneyScreens by mutableIntStateOf(0)
        private set

    val maintenanceCovers: Boolean get() = maintenance && moneyScreens == 0

    fun moneyScreenAppeared() {
        moneyScreens += 1
    }

    fun moneyScreenGone() {
        moneyScreens = maxOf(0, moneyScreens - 1)
    }

    private var checkingService = false

    /** Relit l'état du service. Sans réponse (réseau absent), rien ne change.
     * Un refus « maintenance » arrivé pendant la lecture ne la relance pas. */
    suspend fun checkService() {
        if (checkingService) return
        checkingService = true
        try {
            val under = try {
                repository.serviceInMaintenance()
            } catch (error: NexisRefusal) {
                return
            }
            val admin = under && signedIn && try {
                repository.isTeamMember()
            } catch (error: NexisRefusal) {
                false
            }
            maintenance = under && !admin
        } finally {
            checkingService = false
        }
    }

    /** Un refus « maintenance » du serveur : l'état est relu plutôt que posé,
     * pour qu'un admin connecté ne soit jamais couvert (une demande sans
     * session, comme le catalogue, est refusée même à un admin). */
    fun serviceRefused() {
        requests.launch { checkService() }
    }

    init {
        // Le code part avec la session : sans session gardée sur ce
        // téléphone, un code resté d'une session précédente ne sert plus.
        if (!repository.hasStoredSession) security.erase()
    }

    /** Au lancement : reprend la session gardée sur ce téléphone. Le code
     * NexisHub (ou l'empreinte) est demandé avant de montrer quoi que ce soit. */
    suspend fun restoreSession() {
        if (signedIn || !repository.hasStoredSession) return
        if (repository.restoreSession()) {
            if (security.hasCode) locked = true
            signedIn = true
            verifyDevice()
            requests.launch { loadMyPhoto() }
        } else {
            security.erase()
        }
    }

    /** La partie de l'app est-elle branchée (toujours vrai en démonstration) ? */
    fun has(feature: AppFeature): Boolean = feature in repository.features

    /** Écran ouvert d'emblée pour les captures de la CI (version de débogage). */
    var capture: String? = null

    /** Change quand des données changent : les écrans relisent alors le dépôt. */
    var revision by mutableIntStateOf(0)
        private set

    /** Locale des dates et des nombres (le lingala emprunte le français). */
    val locale: Locale get() = Locale.forLanguageTag(if (language == "ln") "fr" else language)

    fun t(key: String, vararg args: Pair<String, String>): String = texts.text(key, language, args.toMap())

    fun plural(key: String, count: Int, vararg args: Pair<String, String>): String =
        texts.plural(key, language, count, args.toMap())

    fun money(value: Money): String = value.formatted(language)

    fun dataChanged() {
        revision++
    }

    // Demande de service

    /** Feuille « Demander un service » ouverte, et ce qu'elle doit reprendre. */
    var pickingService by mutableStateOf(false)
    var resumption by mutableStateOf<RequestResumption?>(null)
    /** L'éventail des services autour du « × » (choix de Ben du 2026-12-25). */
    var serviceFanOpen by mutableStateOf(false)
    /** La carte « De quoi avez-vous besoin ? » est à l'écran : le bouton du bas se cache. */
    var firstRequestCardShown by mutableStateOf(false)

    /** Demande commencée puis laissée, gardée sur ce téléphone. */
    var keptRequest by mutableStateOf(keptStore.load()?.let { KeptRequest.fromJson(it) })
        private set

    /** Demande qui attend son « Annuler » ou part au serveur. */
    var outgoing by mutableStateOf<OutgoingRequest?>(null)
        private set

    /** Monte à chaque demande arrivée au serveur : la liste des missions la
     * met en avant, une vibration le confirme. */
    var deliveries by mutableIntStateOf(0)
        private set

    private var outgoingJob: Job? = null

    /** Ouvre la feuille des services, sur une demande à reprendre s'il y en a une. */
    fun pickService(resuming: RequestResumption? = null) {
        resumption = resuming
        pickingService = true
    }

    /** Garde la demande en cours sur ce téléphone, ou l'oublie avec `null`.
     * Une demande où rien n'est encore choisi ne remplace pas celle gardée. */
    fun keep(draft: ServiceRequestDraft?) {
        if (draft != null && !KeptRequest.worthKeeping(draft)) return
        val request = draft?.let { KeptRequest.of(it) }
        if (request == keptRequest) return
        keptRequest = request
        keptStore.save(request?.toJson())
    }

    /** « Envoyer la demande » : la feuille se ferme tout de suite et la
     * demande attend `undoMillis` sur le téléphone avant de partir. */
    fun submit(draft: ServiceRequestDraft) {
        outgoingJob?.cancel()
        keep(null)
        outgoing = OutgoingRequest(draft, OutgoingRequest.Stage.Waiting(System.currentTimeMillis() + undoMillis))
        outgoingJob = requests.launch {
            delay(undoMillis)
            deliver()
        }
    }

    /** « Annuler » : rien n'est parti, la demande redevient un brouillon. */
    fun cancelOutgoing() {
        val current = outgoing ?: return
        if (current.stage !is OutgoingRequest.Stage.Waiting) return
        outgoingJob?.cancel()
        outgoingJob = null
        outgoing = null
        keep(current.draft)
    }

    /** Envoie la demande qui attend. Toujours la même clé de création : un
     * nouvel essai après une coupure rend la même mission, jamais deux. */
    suspend fun deliver() {
        val current = outgoing ?: return
        if (current.stage !is OutgoingRequest.Stage.Waiting) return
        outgoing = current.copy(stage = OutgoingRequest.Stage.Sending)
        try {
            // À distance, la commune n'est jamais demandée : celle du profil
            // part avec la demande. Profil illisible : rien n'est envoyé.
            var draft = current.draft
            if (draft.commune !in repository.communes) {
                val commune = repository.profile().commune
                if (commune !in repository.communes) {
                    outgoing = current.copy(stage = OutgoingRequest.Stage.Failed("profile_commune_missing"))
                    return
                }
                draft = draft.copy(commune = commune)
                outgoing = current.copy(draft = draft, stage = OutgoingRequest.Stage.Sending)
            }
            repository.requestService(draft)
            outgoing = null
            deliveries++
            dataChanged()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (refusal: NexisRefusal) {
            outgoing = current.copy(stage = OutgoingRequest.Stage.Failed(refusal.code))
        } catch (error: Exception) {
            outgoing = current.copy(stage = OutgoingRequest.Stage.Failed("network"))
        }
    }

    /** « Reprendre » une demande qui n'est pas partie : elle revient au
     * récapitulatif, avec le refus expliqué. */
    fun resumeFailed() {
        val current = outgoing ?: return
        val stage = current.stage as? OutgoingRequest.Stage.Failed ?: return
        outgoing = null
        pickService(RequestResumption.Failed(current.draft, stage.refusal))
    }

    /** Captures de la CI : la demande reste figée sur son « Annuler ». */
    fun holdOutgoingForCapture(draft: ServiceRequestDraft) {
        outgoing = OutgoingRequest(draft, OutgoingRequest.Stage.Waiting(Long.MAX_VALUE))
    }

    fun signIn() {
        signedIn = true
        verifyDevice()
        requests.launch { loadMyPhoto() }
    }

    /** Vérification de ce téléphone par Google, en arrière-plan : elle ne
     * retarde jamais l'ouverture de l'app. */
    private fun verifyDevice() {
        val repository = repository
        background.launch { runCatching { repository.verifyDevice() } }
    }

    /** Le compte est ouvert mais ce téléphone n'a pas encore de code. */
    val needsProtection: Boolean get() = signedIn && !security.hasCode

    /** L'app passe en arrière-plan. */
    fun left(at: Instant = Instant.now()) {
        if (!signedIn) return
        leftAt = at
        covered = true
    }

    /** L'app revient : verrou si elle est restée fermée au moins une minute. */
    fun cameBack(at: Instant = Instant.now()) {
        covered = false
        if (signedIn && security.hasCode && CodeRules.shouldLock(leftAt, at)) {
            locked = true
            finishGate(false)
        }
        leftAt = null
    }

    /** Demande le code ou l'empreinte avant une sortie d'argent. Faux si la
     * personne annule : rien ne part. */
    suspend fun confirmMoneyOut(reason: String): Boolean {
        if (!security.hasCode) return false
        finishGate(false)
        val pending = MoneyGate(reason)
        gate = pending
        return pending.answer.await()
    }

    /** Termine la demande en cours, une seule fois. */
    fun finishGate(confirmed: Boolean) {
        val pending = gate ?: return
        gate = null
        pending.answer.complete(confirmed)
    }

    /** Ferme la session sur ce téléphone, et sur le serveur en arrière-plan. */
    fun signOut() {
        val repository = repository
        background.launch { runCatching { repository.signOut() } }
        finishGate(false)
        security.erase()
        locked = false
        covered = false
        finishingProtection = false
        leftAt = null
        signedIn = false
        orgPhotos.clear()
        myPhoto = null
        myPhotoState = ProfilePhotoState()
        amountsHidden = false
        walletCurrency = Currency.CDF
        providerSpace = false
        orgSpaceId = null
        requestedTab = null
        outgoingJob?.cancel()
        outgoingJob = null
        outgoing = null
        pickingService = false
        resumption = null
        keep(null)
    }

    companion object {
        val languages = listOf("fr", "ln", "en")

        fun defaultLanguage(): String =
            Locale.getDefault().language.takeIf { it in languages } ?: "fr"
    }
}

/** Une sortie d'argent qui attend le code ou l'empreinte. */
class MoneyGate(val reason: String) {
    val answer = CompletableDeferred<Boolean>()
}

val LocalApp = staticCompositionLocalOf<AppModel> { error("AppModel absent") }
