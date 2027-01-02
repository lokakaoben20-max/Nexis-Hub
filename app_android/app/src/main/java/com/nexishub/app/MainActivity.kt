package com.nexishub.app

import com.nexishub.app.data.MemoryKeptRequestStore
import com.nexishub.app.data.KeptRequestStore
import androidx.core.content.edit
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import com.nexishub.app.screens.ProfileSwitchSheet
import androidx.compose.ui.input.pointer.changedToDown
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.unit.dp
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.fragment.app.FragmentActivity
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.nexishub.app.data.AndroidBiometrics
import com.nexishub.app.data.AppSecurity
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.DeviceVerification
import com.nexishub.app.data.PlayIntegrityTokens
import com.nexishub.app.data.KeystoreCodeVault
import com.nexishub.app.data.MemoryCodeVault
import com.nexishub.app.data.OrgDemo
import com.nexishub.app.data.PrefsPendingLinkStore
import com.nexishub.app.data.ServerRepository
import com.nexishub.app.data.Texts
import com.nexishub.app.push.PushSetup
import com.nexishub.app.screens.EntryFlow
import com.nexishub.app.screens.GateSheet
import com.nexishub.app.screens.LockScreen
import com.nexishub.app.screens.MaintenanceScreen
import com.nexishub.app.screens.ProtectScreen
import com.nexishub.app.screens.blockTouches
import com.nexishub.app.screens.Shell
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisTheme
import com.nexishub.app.ui.PictoLoader
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** FragmentActivity : l'invite d'empreinte d'Android (BiometricPrompt) en a besoin. */
class MainActivity : FragmentActivity() {
    private var model: AppModel? = null

    /** L'app était déjà ouverte quand la personne a touché le lien du bot. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        intent.getStringExtra(ENTRY_TOKEN)?.let { model?.entryToken = it }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        val texts = Texts(assets.open("textes.json").bufferedReader().use { it.readText() })
        // Captures d'écran de la CI uniquement (version de débogage) :
        // ouvre directement l'écran demandé avec les données fictives.
        val capture = if (BuildConfig.DEBUG) Capture.from(intent.getStringExtra("capture")) else null
        // La liste des apps ouvertes ne montre pas l'écran (soldes, missions).
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) setRecentsScreenshotEnabled(false)
        val security = if (capture != null) {
            AppSecurity(MemoryCodeVault(), AndroidBiometrics(applicationContext))
        } else {
            AppSecurity(KeystoreCodeVault(applicationContext), AndroidBiometrics(applicationContext))
        }
        // Avec une adresse de serveur (NEXIS_API_BASE_URL à la construction),
        // l'app parle au vrai serveur ; sans, ou pour les captures de la CI,
        // elle reste en démonstration.
        // Un seul client du serveur pour toute l'app (NexisApplication) : le
        // service des notifications s'en sert aussi.
        val api = if (capture == null) (application as NexisApplication).api else null
        val demo = if (api == null) DemoRepository() else null
        val language = intent.getStringExtra("language") ?: AppModel.defaultLanguage()
        lateinit var app: AppModel
        val repository = api?.let {
            ServerRepository(
                it, deviceLabel = "${Build.MANUFACTURER} ${Build.MODEL}".trim(), language = { app.language },
                verification = DeviceVerification(
                    it, PlayIntegrityTokens(applicationContext, BuildConfig.NEXIS_CLOUD_PROJECT_NUMBER),
                ),
                pushReady = PushSetup.configured,
                linkStore = PrefsPendingLinkStore(applicationContext),
            )
        } ?: demo!!
        // Une demande laissée en route reste sur ce téléphone ; pas pour les captures.
        val keptStore = if (capture != null) MemoryKeptRequestStore() else PrefsKeptRequestStore(applicationContext)
        app = AppModel(repository, texts, security, language, keptStore = keptStore)
        model = app
        // Ouverte par le lien du bot ; pas une deuxième fois quand Android
        // recrée l'écran.
        if (savedInstanceState == null) app.entryToken = intent.getStringExtra(ENTRY_TOKEN)
        // Le son de l'argent sécurisé ; les captures restent muettes.
        if (capture == null) com.nexishub.app.ui.NexisSound.init(applicationContext)
        api?.onSessionLost = { runOnUiThread { if (app.signedIn) app.signOut() } }
        api?.onMaintenance = { runOnUiThread { app.serviceRefused() } }
        app.capture = capture?.code
        if (capture?.signedIn == true) app.signIn()
        capture?.code?.let { code ->
            if (code in OrgDemo.profileCaptures || code in OrgDemo.spaceCaptures || code in EMPTY_CAPTURES) demo?.demoPreset(code)
            if (code in OrgDemo.spaceCaptures) app.openOrgSpace(1)
            if (code in MAINTENANCE_CAPTURES) {
                demo?.demoPreset(code)
                app.maintenance = true
            }
        }
        // L'émulateur n'a pas d'empreinte : les captures font comme si.
        when (capture) {
            null, Capture.PROTECT -> Unit
            Capture.PROTECT_BIO -> {
                security.presetForCapture("482916", biometricsOn = false)
                app.finishingProtection = true
            }
            Capture.LOCK -> {
                security.presetForCapture("482916", biometricsOn = true)
                app.locked = true
            }
            else -> if (capture?.signedIn == true) security.presetForCapture("482916", biometricsOn = true)
        }
        setContent {
            NexisTheme {
                CompositionLocalProvider(LocalApp provides app) {
                    NexisRoot(app, capture)
                }
            }
        }
    }

    companion object {
        /** Le jeton du lien du bot, passé par LinkActivity. */
        const val ENTRY_TOKEN = "entryToken"
    }
}

@Composable
fun NexisRoot(app: AppModel, capture: Capture?) {
    val start = remember { capture }
    // Le lancement ne revient pas quand la langue ou la session change.
    var launched by rememberSaveable { mutableStateOf(capture != null) }
    LaunchedEffect(Unit) {
        if (!launched) {
            // Plus d'écran de chargement : dès que la session est relue, l'app
            // s'affiche (et l'ouverture du N joue sur la bienvenue). La
            // maintenance se vérifie à côté et couvre l'écran si besoin.
            launch { app.checkService() }
            app.restoreSession()
            launched = true
        }
    }
    // Déjà connecté : le lien n'a rien à ouvrir de plus.
    LaunchedEffect(app.entryToken, app.signedIn) {
        if (app.signedIn) app.entryToken = null
    }
    // Parcours de démonstration : les écrans se relisent seuls pendant que le
    // prestataire simulé avance (devis, trajet, travail terminé).
    LaunchedEffect(app.signedIn) {
        val demo = app.repository as? com.nexishub.app.data.DemoRepository ?: return@LaunchedEffect
        while (app.signedIn) {
            delay(2_000)
            if (demo.storyInMotion()) app.dataChanged()
        }
    }
    // Hors de l'app au moins une minute : le code est redemandé au retour.
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_STOP -> app.left()
                Lifecycle.Event.ON_START -> {
                    app.cameBack()
                    app.serviceRefused()
                }
                else -> Unit
            }
        }
        lifecycle.addObserver(observer)
        onDispose { lifecycle.removeObserver(observer) }
    }
    val hidden = app.locked || app.covered || app.maintenanceCovers
    Box(
        Modifier.fillMaxSize().pointerInput(Unit) {
            // Le dernier endroit touché : « Changer de profil » en sort.
            awaitPointerEventScope {
                while (true) {
                    val event = awaitPointerEvent(PointerEventPass.Initial)
                    event.changes.firstOrNull { it.changedToDown() }?.let {
                        app.lastTouchX = it.position.x
                        app.lastTouchY = it.position.y
                    }
                }
            }
        },
    ) {
        // Derrière le verrou, rien n'est lu par TalkBack ; derrière la fenêtre
        // « Changer de profil » non plus.
        Box(if (hidden || app.switchingProfile) Modifier.fillMaxSize().clearAndSetSemantics {} else Modifier.fillMaxSize()) {
            // Rien avant la fin du lancement : l'ouverture ne doit pas jouer
            // derrière un autre écran.
            if (launched) {
                Crossfade(targetState = app.signedIn, label = "session") { signedIn ->
                    when {
                        !signedIn -> EntryFlow(start)
                        app.needsProtection || app.finishingProtection -> ProtectScreen()
                        else -> Shell(start)
                    }
                }
            }
        }
        if (app.signedIn && !hidden) ProfileSwitchSheet()
        AnimatedVisibility(visible = app.maintenanceCovers, enter = fadeIn(), exit = fadeOut()) {
            MaintenanceScreen()
        }
        AnimatedVisibility(visible = app.signedIn && app.locked, enter = fadeIn(), exit = fadeOut()) {
            LockScreen()
        }
        if (app.covered) LaunchScreen()
        app.gate?.let { GateSheet(it) }
    }
}

/** Cache l'écran quand l'app passe en arrière-plan : les pictogrammes des
 * services se relaient, en blanc sur le bleu Nexis. */
@Composable
private fun LaunchScreen() {
    Box(Modifier.fillMaxSize().background(Nexis.heroGradient).blockTouches(), contentAlignment = Alignment.Center) {
        PictoLoader(label = "Nexis Hub", size = 84.dp)
    }
}

/** Écrans que la CI photographie (voir .github/workflows/apps-natives.yml). */
enum class Capture(
    val signedIn: Boolean,
    val tab: Int? = null,
    val entry: String? = null,
    val picker: Boolean = false,
    val provider: Boolean = false,
) {
    WELCOME(false, entry = "welcome"),
    CHANNEL(false, entry = "channel"),
    LINK(false, entry = "link"),
    LINK_EXPIRED(false, entry = "link-expired"),
    PHONE(false, entry = "phone"),
    CODE(false, entry = "code"),
    VALIDATED(false, entry = "validated"),
    SIGNUP(false, entry = "signup"),
    SIGNUP_PHOTO(false, entry = "signup-photo"),
    SIGNUP_COMMUNE(false, entry = "signup-commune"),
    SIGNUP_NEEDS(false, entry = "signup-needs"),
    HOME(true, tab = 0),
    HOME_CARDS(true, tab = 0),
    MISSIONS(true, tab = 1),
    WALLET(true, tab = 2),
    PROFILE(true, tab = 3),
    // Changer de profil : la fenêtre des profils, puis l'écran de passage.
    PROFILE_SWITCH(true, tab = 3),
    PROFILE_PASS(true, tab = 3),
    PROFILE_SETTINGS(true, tab = 3),
    SERVICES(true, tab = 0, picker = true),

    // Demande qui part (« Annuler »), demande gardée et recherche par spécialité.
    OUTGOING(true, tab = 1),
    KEPT(true, tab = 0),
    SERVICES_KEPT(true, tab = 0, picker = true),
    SERVICES_SEARCH(true, tab = 0, picker = true),
    SERVICES_NOMATCH(true, tab = 0, picker = true),
    // L'éventail du « × » : ouvert, avec une recherche, sans résultat.
    FAN(true, tab = 0),
    FAN_SEARCH(true, tab = 0),
    FAN_NOMATCH(true, tab = 0),

    // Écrans de mission (voir MissionRoute.forCapture).
    TRACKING(true, tab = 1),
    QUOTES(true, tab = 1),
    SHOWCASE(true, tab = 1),
    QUOTE_DETAIL(true, tab = 1),
    PAY(true, tab = 1),
    PENDING(true, tab = 1),
    PENDING_SECURED(true, tab = 1),
    PENDING_FAILED(true, tab = 1),
    CONFIRM(true, tab = 1),
    REPORT(true, tab = 1),
    MISSION_DONE(true, tab = 1),
    REVIEW(true, tab = 1),
    REVIEW_SENT(true, tab = 1),
    DISPUTE(true, tab = 1),
    DECISION(true, tab = 1),
    PROVIDER(true, tab = 0, provider = true),
    REQUEST(true, tab = 0, provider = true),
    QUOTE_CHECK(true, tab = 0, provider = true),
    JOB(true, tab = 0, provider = true),
    JOB_CODE(true, tab = 0, provider = true),
    JOB_ONSITE(true, tab = 0, provider = true),
    JOB_FINISHED(true, tab = 0, provider = true),
    JOB_RELEASED(true, tab = 0, provider = true),

    // Diagnostic offert ou payant (voir Diagnostic.kt).
    DIAGNOSTIC_OFFERS(true, tab = 1),
    DIAGNOSTIC_PAY(true, tab = 1),
    DIAGNOSTIC_BOOKED(true, tab = 1),
    DIAGNOSTIC_ONGOING(true, tab = 1),
    DIAGNOSTIC_REPORT(true, tab = 1),
    DIAGNOSTIC_PROPOSE(true, tab = 0, provider = true),
    DIAGNOSTIC_JOB(true, tab = 0, provider = true),
    DIAGNOSTIC_JOB_DONE(true, tab = 0, provider = true),
    DIAGNOSTIC_FINDINGS(true, tab = 0, provider = true),
    DIAGNOSTIC_SETTING(true, tab = 3, provider = true),

    // Écrans vides (illustrations) : aucune mission, aucune notification, demande sans devis.
    MISSIONS_EMPTY(true, tab = 1),
    NOTIFICATIONS_EMPTY(true, tab = 0),
    NOTIFICATIONS_OFFLINE(true, tab = 0),

    // Mode maintenance : l'écran illustré, et le bandeau d'un écran d'argent.
    MAINTENANCE(true, tab = 0),
    WALLET_MAINTENANCE(true, tab = 2),
    QUOTES_EMPTY(true, tab = 1),
    PROVIDER_EMPTY(true, tab = 1, provider = true),

    // Écrans du profil.
    INFO(true, tab = 3),
    DEVICES(true, tab = 3),
    ALERTS(true, tab = 3),
    HELP(true, tab = 3),
    LEGAL(true, tab = 3),
    BECOME(true, tab = 3),

    // Étape « Pièce d'identité », figée sans caméra (voir IdentityDemo).
    BECOME_IDENTITY(true, tab = 3),
    BECOME_WRONG_SIDE(true, tab = 3),
    BECOME_VERSO(true, tab = 3),
    BECOME_SELFIE(true, tab = 3),
    BECOME_REVIEW(true, tab = 3),
    BECOME_PASSPORT(true, tab = 3),
    BECOME_WRONG_PAGE(true, tab = 3),

    // Preuves de réalisations (voir PortfolioDemo).
    BECOME_PORTFOLIO(true, tab = 3),
    PORTFOLIO(true, tab = 3),
    PORTFOLIO_LOCKED(true, tab = 3),

    // À propos et espace entreprise (voir OrgDemo).
    ABOUT(true, tab = 3),
    ORG_HOME(true, tab = 0),
    ORG_TEAM(true, tab = 0),
    ORG_INVITE(true, tab = 0),
    ORG_ROLES(true, tab = 0),
    ORG_NUMBERS(true, tab = 0),
    ORG_NUMBER_ADD(true, tab = 0),
    ORG_WITHDRAW(true, tab = 0),
    ORG_MEMBER(true, tab = 0),
    ORG_SPACE_PROFILE(true, tab = 3),
    ORG_PHOTO(true, tab = 3),
    ORG_ASSIGN(true, tab = 1),
    ORG_INTRO(true, tab = 3),
    ORG_STEP1(true, tab = 3),
    ORG_REP_VERIFIED(true, tab = 3),
    ORG_REP_UNVERIFIED(true, tab = 3),
    ORG_DOCS(true, tab = 3),
    ORG_TERMS(true, tab = 3),
    ORG_PENDING(true, tab = 3),
    ORG_CORRECTION(true, tab = 3),
    ORG_APPROVED(true, tab = 3),
    ORG_ACCOUNTANT(true, tab = 0),
    ORG_WORKER(true, tab = 1),

    // Code NexisHub et empreinte.
    PROTECT(true),
    PROTECT_BIO(true),
    LOCK(true, tab = 0),
    SECURITY(true, tab = 3);

    /** Le nom passé par le script de captures (« become-identity »). */
    val code: String get() = name.lowercase().replace('_', '-')

    companion object {
        fun from(value: String?): Capture? = entries.firstOrNull { it.code == value?.lowercase() }
    }
}

/** Captures dont l'état de départ est réglé par le dépôt de démonstration. */
private val EMPTY_CAPTURES = setOf(
    "missions-empty", "quotes-empty", "provider-empty", "notifications-offline",
    "job-code", "job-onsite", "job-finished", "job-released",
    "diagnostic-booked", "diagnostic-ongoing", "diagnostic-report", "diagnostic-job-done", "diagnostic-findings",
)

/** Captures en mode maintenance (voir AppModel.maintenance). */
private val MAINTENANCE_CAPTURES = setOf("maintenance", "wallet-maintenance")

/** La demande laissée en route, dans les réglages privés de l'app. */
private class PrefsKeptRequestStore(context: Context) : KeptRequestStore {
    private val prefs = context.getSharedPreferences("nexis", Context.MODE_PRIVATE)

    override fun load(): String? = prefs.getString(KEY, null)

    override fun save(value: String?) {
        prefs.edit { if (value == null) remove(KEY) else putString(KEY, value) }
    }

    private companion object {
        const val KEY = "demandeGardee"
    }
}
