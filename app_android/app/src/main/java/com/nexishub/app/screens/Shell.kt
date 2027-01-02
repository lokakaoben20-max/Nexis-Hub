package com.nexishub.app.screens

import com.nexishub.app.ui.StatusBarIcons
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material.icons.rounded.HeadsetMic
import com.nexishub.app.ui.LocalOrgSpace
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AddBusiness
import androidx.compose.material.icons.outlined.AdminPanelSettings
import androidx.compose.material.icons.outlined.Business
import androidx.compose.material.icons.outlined.HeadsetMic
import androidx.compose.material.icons.outlined.HourglassTop
import androidx.compose.material.icons.outlined.PhotoLibrary
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.Work
import androidx.compose.material.icons.automirrored.outlined.HelpOutline
import androidx.compose.material.icons.automirrored.rounded.Help
import androidx.compose.material.icons.rounded.Business
import androidx.compose.material.icons.rounded.AddBusiness
import androidx.compose.material.icons.rounded.SwapHoriz
import androidx.compose.material.icons.rounded.PhotoLibrary
import androidx.compose.material.icons.rounded.Work
import androidx.compose.material.icons.rounded.AdminPanelSettings
import androidx.compose.material.icons.rounded.PhoneAndroid
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.HourglassTop
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.rounded.ListAlt
import androidx.compose.material.icons.outlined.AccountBalanceWallet
import androidx.compose.material.icons.outlined.AccountCircle
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import com.nexishub.app.data.ProviderStatus
import com.nexishub.app.data.AppFeature
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.semantics.stateDescription
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.AppNotification
import com.nexishub.app.data.NotificationPage
import androidx.compose.material.icons.rounded.AccountBalanceWallet
import androidx.compose.material.icons.rounded.AccountCircle
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Apps
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Download
import androidx.compose.material.icons.rounded.History
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.MoreHoriz
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.automirrored.rounded.Undo
import androidx.compose.material.icons.rounded.Upload
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LargeTopAppBar
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBarDefaults
import com.nexishub.app.ui.ScrollEdgeLine
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import androidx.compose.runtime.DisposableEffect
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.nexishub.app.push.syncPush
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.ui.NexisChoix
import com.nexishub.app.ui.SectionHeader
import com.nexishub.app.ui.NexisRowIcon
import com.nexishub.app.ui.Illustration
import com.nexishub.app.ui.IllustrationImage
import com.nexishub.app.ui.rememberReduceMotion
import androidx.compose.ui.layout.positionInParent
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.draw.drawBehind
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.animation.animateColorAsState
import com.nexishub.app.data.ProfileSpace
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.fadeOut
import androidx.compose.animation.fadeIn
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.Animatable
import androidx.compose.runtime.key
import androidx.compose.animation.animateContentSize
import com.nexishub.app.data.OutgoingRequest
import com.nexishub.app.data.RequestLocation
import com.nexishub.app.data.PlaceKind
import com.nexishub.app.data.ServiceRequestDraft
import com.nexishub.app.data.RequestResumption
import androidx.compose.material.icons.automirrored.rounded.Redo
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import com.nexishub.app.Capture
import com.nexishub.app.LocalApp
import com.nexishub.app.data.Currency
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.DiagnosticChoice
import com.nexishub.app.data.OrgStatus
import com.nexishub.app.data.Organization
import com.nexishub.app.data.DrcPhone
import com.nexishub.app.data.Mission
import com.nexishub.app.data.MissionStatus
import com.nexishub.app.data.Money
import com.nexishub.app.data.Movement
import com.nexishub.app.data.MovementKind
import com.nexishub.app.data.PaymentState
import com.nexishub.app.data.Profile
import com.nexishub.app.data.Wallet
import com.nexishub.app.ui.InfoNote
import com.nexishub.app.ui.ComingSoonContent
import com.nexishub.app.ui.InitialsAvatar
import com.nexishub.app.ui.Bulle
import com.nexishub.app.ui.NexisBarreOnglets
import com.nexishub.app.ui.Onglet
import com.nexishub.app.ui.OngletItem
import com.nexishub.app.ui.BulleIcone
import com.nexishub.app.ui.bulleGelee
import com.nexishub.app.ui.bulleReflet
import com.nexishub.app.ui.rememberGeste
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.animation.core.tween
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisPalette
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.body
import com.nexishub.app.ui.day
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.paymentLabel
import com.nexishub.app.ui.title

/** Les quatre onglets dans la barre de navigation Material 3 et
 * « Demander un service », l'action principale, en grand bouton au-dessus. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun Shell(start: Capture?) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var tab by rememberSaveable { mutableIntStateOf(start?.tab ?: 0) }
    var comingSoon by remember { mutableStateOf<String?>(null) }
    val flow = remember { MissionFlow() }
    // Captures de la CI : l'espace, la feuille et l'écran de mission demandés.
    LaunchedEffect(Unit) {
        if (start?.provider == true) app.providerSpace = true
        if (start == Capture.PROVIDER_EMPTY) {
            // Le changement d'espace ramène à l'accueil : on attend qu'il soit fait.
            kotlinx.coroutines.delay(600)
            app.requestedTab = 1
        }
        MissionRoute.forCapture(app.capture)?.let { flow.path.addAll(it) }
        when (start) {
            Capture.OUTGOING -> captureDraft(app)?.let { app.holdOutgoingForCapture(it) }
            Capture.KEPT, Capture.SERVICES_KEPT -> captureDraft(app)?.let { app.keep(it) }
            else -> Unit
        }
        if (start?.picker == true) app.pickService()
        if (start == Capture.FAN || start == Capture.FAN_SEARCH || start == Capture.FAN_NOMATCH) {
            kotlinx.coroutines.delay(1500)
            app.serviceFanOpen = true
        }
        if (start == Capture.PROFILE_SWITCH) app.switchingProfile = true
        if (start == Capture.PROFILE_SETTINGS) app.settingsOpen = true
        if (start == Capture.PROFILE_PASS) {
            app.loadProfileSpaces()
            app.profilePassing = app.profileSpaces.firstOrNull { it.space == ProfileSpace.Provider } ?: app.profileSpaces.firstOrNull()
        }
    }
    // Notifications push : le serveur a le jeton de ce téléphone tant que la
    // personne est connectée et que le téléphone les affiche ; vérifié à
    // l'ouverture et à chaque retour dans l'app (réglages changés).
    if (app.capture == null) {
        val pushContext = LocalContext.current
        LaunchedEffect(Unit) { syncPush(pushContext, force = true) }
        val lifecycle = LocalLifecycleOwner.current.lifecycle
        val pushScope = rememberCoroutineScope()
        DisposableEffect(lifecycle) {
            val observer = LifecycleEventObserver { _, event ->
                if (event == Lifecycle.Event.ON_RESUME) pushScope.launch { syncPush(pushContext) }
            }
            lifecycle.addObserver(observer)
            onDispose { lifecycle.removeObserver(observer) }
        }
    }
    // La demande qui part, puis celle qui arrive au serveur, se sentent.
    val haptics = LocalHapticFeedback.current
    val outgoingKey = app.outgoing?.draft?.creationKey
    LaunchedEffect(outgoingKey) { if (outgoingKey != null) haptics.performHapticFeedback(HapticFeedbackType.VirtualKey) }
    var deliveriesFelt by remember { mutableIntStateOf(app.deliveries) }
    LaunchedEffect(app.deliveries) {
        if (app.deliveries > deliveriesFelt) haptics.performHapticFeedback(HapticFeedbackType.Confirm)
        deliveriesFelt = app.deliveries
    }
    // Changer d'espace ramène à son accueil.
    var shownSpace by remember { mutableStateOf(app.providerSpace to app.orgSpaceId) }
    if (shownSpace != (app.providerSpace to app.orgSpaceId)) {
        shownSpace = app.providerSpace to app.orgSpaceId
        tab = 0
    }
    // Onglets dont la partie n'est pas encore branchée au serveur : masqués,
    // jamais remplis de données fictives.
    fun shown(index: Int) = when (index) {
        1 -> app.has(AppFeature.REQUESTS)
        2 -> app.has(AppFeature.MONEY)
        else -> true
    }
    LaunchedEffect(app.requestedTab) {
        app.requestedTab?.let {
            if (shown(it)) tab = it
            app.requestedTab = null
        }
    }
    if (!shown(tab)) tab = 0
    LaunchedEffect(tab) { app.serviceFanOpen = false }
    // Côté prestataire, rien à demander : pas de bouton « + ». Sans demandes
    // branchées, l'accueil ouvre seulement le catalogue.
    val showFab = tab <= 1 && !app.providerSpace && app.orgSpaceId == null && app.has(AppFeature.REQUESTS) &&
        !(tab == 0 && app.firstRequestCardShown)
    // Une demande laissée en route se reprend du même bouton.
    val kept = app.keptRequest
    // Le grand bouton se range quand on descend dans la page et revient dès
    // qu'on remonte (choix de Ben du 2026-12-26). En douceur : il faut avoir
    // glissé d'une petite distance dans le même sens pour qu'il bouge, afin
    // qu'un doigt qui hésite ne le fasse pas clignoter.
    var tucked by remember { mutableStateOf(false) }
    LaunchedEffect(tab) { tucked = false }
    val tuckRun = with(androidx.compose.ui.platform.LocalDensity.current) { TUCK_THRESHOLD.toPx() }
    val scrollWatch = remember(tuckRun) {
        object : androidx.compose.ui.input.nestedscroll.NestedScrollConnection {
            // Distance parcourue dans le sens actuel du défilement (vers le bas : négatif).
            var run = 0f
            override fun onPreScroll(
                available: androidx.compose.ui.geometry.Offset,
                source: androidx.compose.ui.input.nestedscroll.NestedScrollSource,
            ): androidx.compose.ui.geometry.Offset {
                val step = available.y
                if (step != 0f) {
                    run = if ((run >= 0f) == (step >= 0f)) run + step else step
                    if (run < -tuckRun) tucked = true
                    if (run > tuckRun) tucked = false
                }
                if (step != 0f && app.serviceFanOpen) app.serviceFanOpen = false
                return androidx.compose.ui.geometry.Offset.Zero
            }

            override fun onPostScroll(
                consumed: androidx.compose.ui.geometry.Offset,
                available: androidx.compose.ui.geometry.Offset,
                source: androidx.compose.ui.input.nestedscroll.NestedScrollSource,
            ): androidx.compose.ui.geometry.Offset {
                // Arrivé en haut de la page, le bouton revient toujours.
                if (available.y > 0f) { run = 0f; tucked = false }
                return androidx.compose.ui.geometry.Offset.Zero
            }
        }
    }
    val reduceMotion = com.nexishub.app.ui.rememberReduceMotion()
    val buttonShown = showFab && (!tucked || app.serviceFanOpen)
    // Un seul bloc blanc en bas, avec un trait fin en haut : le grand bouton
    // au-dessus des onglets, comme le bouton « Jouer » de Chess.com (choix de
    // Ben du 2026-12-26). Quand le bouton se range, le bloc redevient les
    // onglets seuls ; la page s'arrête toujours au-dessus du bloc.
    val hide by androidx.compose.animation.core.animateFloatAsState(
        if (buttonShown) 0f else 1f,
        if (reduceMotion) tween(0) else tween(380, easing = androidx.compose.animation.core.FastOutSlowInEasing),
        label = "demande-rangee",
    )
    val buttonRoom by androidx.compose.animation.core.animateDpAsState(
        if (buttonShown) REQUEST_GAP + REQUEST_FACE + REQUEST_RIM + REQUEST_TO_TABS else 0.dp,
        if (reduceMotion) tween(0) else tween(380, easing = androidx.compose.animation.core.FastOutSlowInEasing),
        label = "demande-place",
    )
    // Hauteur du bloc entier (bouton et onglets) et des onglets seuls.
    var barHeight by remember { mutableStateOf(0.dp) }
    var tabsHeight by remember { mutableStateOf(0.dp) }
    val density = androidx.compose.ui.platform.LocalDensity.current

    // Barre Nexis (choix de Ben du 2026-12-23) : icônes pleines ou au trait,
    // et une bulle de verre qui glisse d'un onglet à l'autre (ui/Onglets.kt).
    val items = listOf(
        OngletItem(0, app.t("navHome"), Onglet.ACCUEIL),
        OngletItem(1, app.t("navMissions"), Onglet.MISSIONS),
        OngletItem(2, app.t("navWallet"), Onglet.PORTEFEUILLE),
        OngletItem(3, app.t("navProfile"), Onglet.PROFIL),
    )
    // Espace entreprise : le marine du portefeuille partout dans l'espace.
    androidx.compose.runtime.CompositionLocalProvider(LocalOrgSpace provides (app.orgSpaceId != null)) {
        MissionFlowHost(flow) {
          Box(Modifier.fillMaxSize()) {
            Scaffold(
                containerColor = p.bg,
                bottomBar = {
                    // La barre prend la couleur du profil ouvert : bleu client,
                    // le même bleu pour le prestataire, marine entreprise.
                    Column(Modifier.fillMaxWidth()) {
                        // La place du grand bouton, dans le même blanc que les onglets ;
                        // le bouton lui-même est posé par-dessus, avec l'éventail.
                        if (app.orgSpaceId == null) {
                            HorizontalDivider(thickness = 0.5.dp, color = p.line)
                            Box(Modifier.fillMaxWidth().height(buttonRoom).background(p.surface))
                        }
                        NexisBarreOnglets(
                            items.filter { shown(it.index) }, tab,
                            navy = app.orgSpaceId != null,
                            topLine = false,
                            // Deux touchers sur le Profil : « Changer de profil », comme sur Facebook.
                            onDoubleTap = { if (it == 3 && app.profileSpaces.size > 1) app.switchingProfile = true },
                            onSelect = { tab = it },
                            modifier = Modifier.onSizeChanged { tabsHeight = with(density) { it.height.toDp() } },
                        )
                    }
                },
            ) { padding ->
                barHeight = padding.calculateBottomPadding()
                Box(
                    Modifier.padding(bottom = barHeight)
                        .nestedScroll(scrollWatch),
                ) {
                    val orgId = app.orgSpaceId
                    when {
                        orgId != null && tab == 0 -> OrgHomeTab(orgId, onTab = { tab = it })
                        orgId != null && tab == 1 -> OrgMissionsTab(orgId)
                        orgId != null && tab == 2 -> OrgWalletTab(orgId)
                        orgId != null -> OrgProfileTab(orgId)
                        tab == 0 && app.providerSpace -> ProviderHomeTab(onTab = { tab = it })
                        tab == 0 -> HomeTab(
                            onPick = { app.pickService() }, onTab = { tab = it }, onComingSoon = { comingSoon = it },
                        )
                        tab == 1 && app.providerSpace -> ProviderMissionsTab()
                        tab == 1 -> MissionsTab()
                        tab == 2 -> WalletTab()
                        else -> ProfileTab(onComingSoon = { comingSoon = it })
                    }
                }
            }
            // « Demander un service » et l'éventail du « × » (choix de Ben du
            // 2026-12-25), dans le bloc du bas : le fond s'assombrit au-dessus.
            if (showFab) {
                val label = kept?.let { app.t("reqResumeKept", "service" to it.serviceName(app.language)) }
                    ?: app.t("requestService")
                ServiceFanLayer(
                    app, app.serviceFanOpen, onClose = { app.serviceFanOpen = false },
                    bottom = tabsHeight + REQUEST_TO_TABS,
                    // Le bloc du bas reste net : le « × » s'y trouve.
                    veilBottom = barHeight,
                ) {
                    if (hide < 1f) {
                        RequestServiceFab(
                            label = if (app.serviceFanOpen) app.t("close") else label,
                            fanOpen = app.serviceFanOpen,
                            resuming = kept != null,
                            onClick = {
                                if (kept != null) app.pickService(RequestResumption.Kept(kept))
                                else app.serviceFanOpen = !app.serviceFanOpen
                            },
                            modifier = Modifier.graphicsLayer {
                                // Il s'efface un peu avant que sa place ne se referme,
                                // et descend doucement derrière les onglets.
                                alpha = (1f - hide * 1.6f).coerceIn(0f, 1f)
                                translationY = hide * (REQUEST_FACE / 2).toPx()
                            },
                        )
                    }
                }
            }
          }
        }
    }
    // « Changer de profil » (la carte du Profil, l'avatar des accueils, le
    // double toucher sur l'onglet Profil) s'ouvre par-dessus tout, depuis
    // NexisRoot, pour sortir de l'endroit touché.
    // Les profils de la personne, pour l'avatar, le point rouge et le double toucher.
    LaunchedEffect(app.revision) { app.loadProfileSpaces() }
    LaunchedEffect(app.orgCreateRequested, app.providerCreateRequested) {
        if (!app.orgCreateRequested && !app.providerCreateRequested) return@LaunchedEffect
        // « Créer un espace entreprise » et « Devenir prestataire » se font depuis le Profil du compte.
        if (app.orgSpaceId != null || app.providerSpace) {
            app.openClientSpace()
            kotlinx.coroutines.delay(80)
        }
        tab = 3
    }
    AnimatedVisibility(app.profilePassing != null, enter = fadeIn(), exit = fadeOut()) {
        var shownItem by remember { mutableStateOf(app.profilePassing) }
        app.profilePassing?.let { shownItem = it }
        shownItem?.let { ProfilePassScreen(it) }
    }
    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.TopCenter) {
        AnimatedVisibility(
            app.profileToast != null,
            enter = slideInVertically { -it } + fadeIn(),
            exit = slideOutVertically { -it } + fadeOut(),
        ) {
            var shownToast by remember { mutableStateOf(app.profileToast.orEmpty()) }
            app.profileToast?.let { shownToast = it }
            ProfileToast(shownToast, app.currentSpace.tint())
        }
    }
    if (app.pickingService) {
        ServicePickerSheet(onDismiss = { app.pickingService = false }, onRequested = {
            app.pickingService = false
            if (shown(1)) tab = 1
        })
    }
    comingSoon?.let { heading ->
        ModalBottomSheet(onDismissRequest = { comingSoon = null }, containerColor = p.surface) {
            ComingSoonContent(heading) { comingSoon = null }
        }
    }
}

/** Captures de la CI : une demande de plomberie prête à partir. */
private suspend fun captureDraft(app: AppModel): ServiceRequestDraft? {
    val item = attempt { app.repository.serviceCatalog() }?.firstOrNull { it.specialties.isNotEmpty() } ?: return null
    val specialty = item.specialties.first()
    return ServiceRequestDraft(
        service = item, commune = "Limete", specialty = specialty, mode = specialty.modes.first(),
        place = PlaceKind.HOUSE, location = RequestLocation(-4.33, 15.32, "Près du marché"),
        description = "Fuite sous l’évier de la cuisine depuis ce matin.",
    )
}

/** Barre plate du haut de chaque onglet, assortie à la barre d'onglets du
 * bas (choix de Ben du 2026-12-23 : maquette « Barre du haut NexisHub », puis
 * « sur tous les onglets »). flat = false garde l'ancien grand titre en
 * Unbounded qui se replie au défilement. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TabScaffold(
    heading: String,
    actions: @Composable () -> Unit = {},
    flat: Boolean = true,
    content: @Composable (PaddingValues) -> Unit,
) {
    val p = LocalPalette.current
    val org = LocalOrgSpace.current
    val scroll = TopAppBarDefaults.exitUntilCollapsedScrollBehavior()
    if (flat) {
        // Suit le défilement du contenu, pour le trait sous la barre.
        val edge = TopAppBarDefaults.pinnedScrollBehavior()
        Scaffold(
            modifier = Modifier.nestedScroll(edge.nestedScrollConnection),
            containerColor = p.bg,
            topBar = {
                // Espace entreprise : la barre prend le marine du portefeuille,
                // jusqu'en haut de l'écran, avec l'heure et la batterie en blanc.
                if (org) StatusBarIcons(light = true)
                Column(
                    Modifier.fillMaxWidth()
                        .then(if (org) Modifier.background(Nexis.orgGradient) else Modifier.background(p.surface))
                        .statusBarsPadding(),
                ) {
                    Row(
                        Modifier.fillMaxWidth().height(60.dp)
                            .padding(start = 16.dp, end = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            heading, style = title(20, color = if (org) Color.White else p.ink), maxLines = 1,
                            modifier = Modifier.weight(1f).semantics { this.heading() },
                        )
                        actions()
                    }
                    if (!org) ScrollEdgeLine(edge.state.overlappedFraction > 0.01f)
                }
            },
            contentWindowInsets = androidx.compose.foundation.layout.WindowInsets(0),
        ) { inner ->
            // Un peu d'air entre la barre et la première carte.
            content(PaddingValues(top = inner.calculateTopPadding() + 14.dp, bottom = inner.calculateBottomPadding()))
        }
        return
    }
    Scaffold(
        modifier = Modifier.nestedScroll(scroll.nestedScrollConnection),
        containerColor = p.bg,
        topBar = {
            Column {
                LargeTopAppBar(
                    title = { Text(heading, maxLines = 1) },
                    actions = { actions() },
                    colors = TopAppBarDefaults.largeTopAppBarColors(containerColor = p.bg, scrolledContainerColor = p.surface),
                    scrollBehavior = scroll,
                )
                // Écran d'argent pendant la maintenance : la carte sous le titre.
                if (showsMaintenanceCard()) {
                    MaintenanceCard(Modifier.background(p.bg).padding(start = 18.dp, end = 18.dp, bottom = 8.dp))
                }
            }
        },
        contentWindowInsets = androidx.compose.foundation.layout.WindowInsets(0),
        content = content,
    )
}

// Accueil

@Composable
private fun HomeTab(onPick: () -> Unit, onTab: (Int) -> Unit, onComingSoon: (String) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var profile by remember { mutableStateOf<Profile?>(null) }
    var wallet by remember { mutableStateOf(Wallet.EMPTY) }
    var missions by remember { mutableStateOf(emptyList<Mission>()) }
    var loaded by remember { mutableStateOf(false) }
    var showDone by rememberSaveable { mutableStateOf(false) }
    var notifications by remember { mutableStateOf(NotificationPage.EMPTY) }
    var showNotifications by remember { mutableStateOf(app.capture == "notifications-empty" || app.capture == "notifications-offline") }
    LiveRefresh {
        profile = attempt { app.repository.profile() } ?: profile
        if (app.has(AppFeature.MONEY)) wallet = attempt { app.repository.wallet() } ?: wallet
        if (app.has(AppFeature.REQUESTS)) missions = attempt { app.repository.missions() } ?: missions
        // Hors ligne : la cloche garde ce qu'elle montrait.
        if (app.has(AppFeature.BELL)) notifications = attempt { app.repository.notifications() } ?: notifications
        loaded = true
    }
    val outgoing = if (showDone) null else app.outgoing
    // Le titre de l'accueil reprend le nom de l'onglet, sans salutation
    // (choix de Ben du 2026-12-26).
    val greeting = app.t("navHome")
    val list = if (showDone) missions.filter { it.status == MissionStatus.COMPLETED } else missions.filter { it.isActive }
    val shown = 2

    TabScaffold(
        greeting,
        flat = true,
        actions = {
            // La cloche : un point rouge quand une notification n'a pas été lue,
            // et elle sonne seule tant qu'il en reste (choix de Ben du 2026-12-23).
            if (app.has(AppFeature.BELL)) {
                var bellTaps by remember { mutableIntStateOf(0) }
                val unread = notifications.unreadCount > 0
                val bellT by rememberGeste(bellTaps, sonne = unread)
                IconButton(
                    onClick = { bellTaps++; showNotifications = true },
                    modifier = Modifier.semantics { contentDescription = app.t("notifications") },
                ) {
                    BadgedBox(badge = { if (unread) Badge(containerColor = Nexis.danger) }) {
                        BulleIcone(Bulle.CLOCHE, bellT, size = 24.dp, brush = SolidColor(p.ink))
                    }
                }
            }
            // Le rond du profil (initiales tant qu'il n'y a pas de photo) ouvre
            // « Changer de profil » quand la personne en a plusieurs, le Profil sinon.
            profile?.let { me ->
                LaunchedEffect(app.revision) { app.loadProfileSpaces() }
                val canSwitch = app.profileSpaces.size > 1
                IconButton(
                    onClick = { if (canSwitch) app.switchingProfile = true else onTab(3) },
                    modifier = Modifier.padding(end = 8.dp).semantics {
                        contentDescription = app.t(if (canSwitch) "profileSwitchTitle" else "navProfile")
                    },
                ) {
                    BadgedBox(badge = { if (app.otherSpacesNews > 0) Badge(containerColor = Nexis.newBadge) }) {
                        InitialsAvatar(me.initials, size = 34.dp, photo = app.myPhoto)
                    }
                }
            }
        },
    ) { padding ->
        LazyColumn(
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = padding.calculateTopPadding(), bottom = 96.dp),
            verticalArrangement = Arrangement.spacedBy(22.dp),
        ) {
            if (app.has(AppFeature.MONEY)) {
                // Retirer est sur la carte du solde, comme Winix : plus de
                // rangée d'actions rapides en double.
                item { WalletCard(wallet) { onComingSoon(app.t("actionWithdraw")) } }
            }
            // Les cartes qui défilent ; sans annonce, rien ne reste à leur place.
            // Le compte des captures est déjà prestataire : on y montre tout.
            val cards = HomeCard.visible(app.repository.features, app.canBecomeProvider || app.capture != null)
            if (cards.isNotEmpty()) item { HomeCards(cards) }
            // Les services en pastilles de couleur, les plus récents d'abord :
            // un toucher ouvre la demande (modèles de Ben du 2026-12-25).
            if (app.has(AppFeature.REQUESTS)) item { ServicePills() }
            if (!app.has(AppFeature.REQUESTS)) {
                // Demandes pas encore branchées au serveur : le catalogue se
                // regarde, et la personne sait où demander en attendant.
                item {
                    Column(
                        Modifier.fillMaxWidth().nexisCard(p).padding(22.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        Text(app.t("comingSoon"), style = title(20, color = p.ink), textAlign = TextAlign.Center)
                        Text(app.t("servicesComingSoon"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
                        PrimaryButton(app.t("actionServices"), onPick, icon = Icons.Rounded.Apps)
                    }
                }
            } else if (!loaded) {
                // Les deux dernières prestations, pendant la première lecture.
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        SectionHeader(app.t("lastServices"))
                        MissionRowsPlaceholder(shown, Modifier.nexisCard(p))
                    }
                }
            } else if (missions.isEmpty() && app.outgoing == null) {
                item {
                    Column(
                        Modifier.fillMaxWidth().nexisCard(p).padding(22.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        // Cette carte porte déjà « Demander un service » : le bouton du bas se cache.
                        androidx.compose.runtime.DisposableEffect(Unit) {
                            app.firstRequestCardShown = true
                            onDispose { app.firstRequestCardShown = false }
                        }
                        Text(app.t("firstRequestTitle"), style = title(20, color = p.ink), textAlign = TextAlign.Center)
                        Text(app.t("pickServiceHint"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
                        PrimaryButton(app.t("requestService"), onPick, icon = Icons.Rounded.Add)
                    }
                }
            } else {
                item {
                    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        SectionHeader(app.t("lastServices")) { onTab(1) }
                        OngoingDoneSwitch(showDone) { showDone = it }
                        if (list.isEmpty() && outgoing == null) {
                            EmptyMissions(190.dp)
                        } else {
                            MissionList(list.take(shown), p, outgoing)
                            if (list.size > shown) {
                                TextButton(onClick = { onTab(1) }, modifier = Modifier.fillMaxWidth()) {
                                    Text(app.t("seeMissions", "count" to list.size.toString()), style = body(15, FontWeight.SemiBold))
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    if (showNotifications) {
        NotificationsSheet(notifications, onChange = { notifications = it }) { showNotifications = false }
    }
}

/** Les missions, une carte chacune comme Winix, la demande qui part en tête. */
@Composable
private fun MissionList(missions: List<Mission>, p: NexisPalette, outgoing: OutgoingRequest?, highlighted: Int? = null) {
    Column(Modifier.animateContentSize(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (outgoing != null) {
            Box(Modifier.fillMaxWidth().nexisCard(p)) { OutgoingRow(outgoing) }
        }
        missions.forEach { mission ->
            key(mission.id) {
                Box(Modifier.fillMaxWidth().nexisCard(p)) { MissionEntry(mission, highlighted = mission.id == highlighted) }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun OngoingDoneSwitch(showDone: Boolean, onChange: (Boolean) -> Unit) {
    val app = LocalApp.current
    NexisChoix(listOf(false to app.t("tabOngoing"), true to app.t("tabDone")), showDone) { value -> onChange(value) }
}

/** Action rapide « Bulle de verre » : la bulle rebondit, un reflet passe et
 * l'icône fait son geste au toucher (maquette du 2026-12-23). */
@Composable
fun androidx.compose.foundation.layout.RowScope.QuickAction(bulle: Bulle, label: String, onClick: () -> Unit) {
    val p = LocalPalette.current
    val org = LocalOrgSpace.current
    var taps by remember { mutableIntStateOf(0) }
    val t by rememberGeste(taps)
    val shape = RoundedCornerShape(18.dp)
    Column(
        Modifier.weight(1f).clip(RoundedCornerShape(16.dp))
            .clickable(role = Role.Button, onClickLabel = label) { taps++; onClick() }
            .padding(vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (org) {
            // Espace entreprise : carré marine plat, icône blanche (style Winix).
            Box(
                Modifier.size(54.dp).bulleGelee(t)
                    .clip(shape).background(Nexis.orgGradient, shape),
                contentAlignment = Alignment.Center,
            ) {
                BulleIcone(bulle, t, size = 24.dp, brush = SolidColor(Color.White))
            }
        } else {
            Box(
                Modifier.size(54.dp).bulleGelee(t).clip(shape).background(p.soft, shape).bulleReflet(t),
                contentAlignment = Alignment.Center,
            ) {
                BulleIcone(bulle, t, size = 24.dp)
            }
        }
        Text(label, style = body(12, FontWeight.Medium, p.ink), textAlign = TextAlign.Center, maxLines = 2)
    }
}

@Composable
fun androidx.compose.foundation.layout.RowScope.QuickAction(icon: ImageVector, label: String, onClick: () -> Unit) {
    val p = LocalPalette.current
    Column(
        Modifier.weight(1f).clip(RoundedCornerShape(16.dp)).clickable(role = Role.Button, onClickLabel = label, onClick = onClick).padding(vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        val org = LocalOrgSpace.current
        Box(
            Modifier.size(54.dp).then(
                if (org) Modifier.background(Nexis.orgGradient, RoundedCornerShape(18.dp))
                else Modifier.background(p.soft, RoundedCornerShape(18.dp)),
            ),
            contentAlignment = Alignment.Center,
        ) {
            Icon(icon, contentDescription = null, tint = if (org) Color.White else p.accent, modifier = Modifier.size(22.dp))
        }
        Text(label, style = body(12, FontWeight.Medium, p.ink), textAlign = TextAlign.Center, maxLines = 2)
    }
}

/** La carte du portefeuille, partagée par l'accueil et l'onglet
 * Portefeuille : devise au choix, montants masquables, et l'explication
 * de l'argent bloqué pour les missions en cours. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun WalletCard(wallet: Wallet, org: Boolean = false, caption: String? = null, onWithdraw: (() -> Unit)? = null) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var explaining by remember { mutableStateOf(false) }
    fun shown(money: Money?) = if (app.amountsHidden) "••••" else app.money(money ?: Money(0, app.walletCurrency))
    // Le solde sur une carte au bleu Nexis, marine dans l'espace entreprise
    // (maquette « Nexis en bleu », choix de Ben du 2026-12-25).
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))
            .background(if (org) Nexis.orgGradient else Nexis.brandGradient).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(caption ?: app.t("available"), style = body(14, FontWeight.Medium, Color.White.copy(alpha = 0.85f)), modifier = Modifier.weight(1f))
            CurrencySwitch(app.walletCurrency) { app.walletCurrency = it }
            IconButton(onClick = { app.amountsHidden = !app.amountsHidden }) {
                Icon(
                    if (app.amountsHidden) Icons.Rounded.VisibilityOff else Icons.Rounded.Visibility,
                    contentDescription = if (app.amountsHidden) app.t("showAmounts") else app.t("hideAmounts"),
                    tint = Color.White,
                )
            }
        }
        Text(shown(wallet.available[app.walletCurrency]), style = title(30, color = Color.White), maxLines = 1)
        val secured = wallet.secured[app.walletCurrency]
        val hasSecured = secured != null && !secured.isZero
        if (hasSecured || onWithdraw != null) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                val tile = RoundedCornerShape(12.dp)
                if (hasSecured) {
                    Row(
                        Modifier.weight(1f).heightIn(min = 44.dp).clip(tile)
                            .background(Color.White.copy(alpha = 0.16f))
                            .clickable(onClickLabel = app.t("heldWhy")) { explaining = true }
                            .padding(horizontal = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally),
                    ) {
                        val gold = Color.White
                        Icon(Icons.Rounded.Lock, contentDescription = null, tint = gold, modifier = Modifier.size(16.dp))
                        Text(app.t("heldShort", "amount" to shown(secured)), style = body(13, FontWeight.Bold, gold), maxLines = 1)
                    }
                }
                if (onWithdraw != null) {
                    Row(
                        Modifier.weight(1f).heightIn(min = 44.dp).clip(tile)
                            .background(Color.White)
                            .clickable(role = Role.Button, onClick = onWithdraw),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally),
                    ) {
                        val ink = if (org) Nexis.navy else Nexis.brand
                        Icon(Icons.Rounded.Upload, contentDescription = null, tint = ink, modifier = Modifier.size(16.dp))
                        Text(app.t("actionWithdraw"), style = body(13, FontWeight.Bold, ink), maxLines = 1)
                    }
                }
            }
        }
    }
    if (explaining) {
        ModalBottomSheet(onDismissRequest = { explaining = false }, containerColor = p.surface) {
            Column(Modifier.padding(horizontal = 24.dp).padding(bottom = 32.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(app.t("heldWhy"), style = title(18, color = p.ink))
                Text(app.t("heldTip"), style = body(16, color = p.ink))
                Text(app.t("walletExplanation"), style = body(14, color = p.muted))
                PrimaryButton(app.t("ok"), { explaining = false }, Modifier.padding(top = 8.dp))
            }
        }
    }
}

// Missions

/** FC ou USD : la pastille blanche glisse d'une devise à l'autre (sans
 * glisser avec « Supprimer les animations »). */
@Composable
private fun CurrencySwitch(selected: Currency, onSelect: (Currency) -> Unit) {
    val reduceMotion = rememberReduceMotion()
    val pillFill = Color.White
    val bounds = remember { mutableStateMapOf<Currency, Pair<Float, Float>>() }
    val x = remember { Animatable(0f) }
    val width = remember { Animatable(0f) }
    val target = bounds[selected]
    LaunchedEffect(target) {
        val (left, wide) = target ?: return@LaunchedEffect
        if (width.value == 0f || reduceMotion) {
            x.snapTo(left)
            width.snapTo(wide)
        } else {
            val motion = spring<Float>(dampingRatio = 0.85f, stiffness = 600f)
            launch { x.animateTo(left, motion) }
            width.animateTo(wide, motion)
        }
    }
    Row(
        Modifier.clip(CircleShape).background(Color.White.copy(alpha = 0.18f)).padding(3.dp).drawBehind {
            if (width.value > 0f) {
                drawRoundRect(pillFill, Offset(x.value, 0f), Size(width.value, size.height), CornerRadius(size.height / 2))
            }
        },
    ) {
        for ((currency, label) in listOf(Currency.CDF to "FC", Currency.USD to "USD")) {
            val isOn = selected == currency
            val ink by animateColorAsState(if (isOn) Nexis.brand else Color.White.copy(alpha = 0.8f), label = "devise")
            Text(
                label,
                style = body(13, FontWeight.SemiBold, ink),
                modifier = Modifier
                    .onGloballyPositioned { bounds[currency] = it.positionInParent().x to it.size.width.toFloat() }
                    .clip(CircleShape)
                    .clickable(role = Role.Tab) { onSelect(currency) }
                    .padding(horizontal = 12.dp, vertical = 6.dp),
            )
        }
    }
}

/** La cloche : les notifications de la personne, les plus récentes d'abord,
 * ou un écran vide tant qu'il n'y en a pas. Toucher une ligne non lue la
 * marque comme lue sur le serveur ; la suite se charge en descendant. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun NotificationsSheet(page: NotificationPage, onChange: (NotificationPage) -> Unit, onDismiss: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var loading by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    // Échec dû à l'absence de réseau (et non à un refus du serveur).
    var offline by remember { mutableStateOf(false) }
    // `page` peut changer pendant un appel : on lit toujours la dernière.
    val current by rememberUpdatedState(page)

    suspend fun reload() {
        loading = true
        try {
            onChange(app.repository.notifications())
            failed = false
            offline = false
        } catch (error: NexisRefusal) {
            // Hors ligne : on garde ce qui est montré, avec « Réessayer ».
            failed = true
            offline = error.code == "offline"
        } finally {
            loading = false
        }
    }

    suspend fun loadMore() {
        val before = current.nextBefore ?: return
        if (loading) return
        loading = true
        try {
            onChange(current.appending(app.repository.notifications(before)))
            failed = false
        } catch (error: NexisRefusal) {
            failed = true
        } finally {
            loading = false
        }
    }

    LaunchedEffect(Unit) { reload() }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = p.bg,
    ) {
        Column(Modifier.fillMaxSize().padding(horizontal = 18.dp)) {
            Text(app.t("notifications"), style = title(24, color = p.ink), modifier = Modifier.padding(top = 4.dp, bottom = 16.dp))
            if (page.items.isEmpty() && loading) {
                Box(Modifier.fillMaxWidth().padding(top = 72.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = p.accent)
                }
            } else if (page.items.isEmpty()) {
                Column(
                    Modifier.fillMaxWidth().padding(top = 72.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    IllustrationImage(if (offline) Illustration.PAS_DE_CONNEXION else Illustration.AUCUNE_NOTIFICATION, 200.dp)
                    Text(app.t(if (offline) "offlineTitle" else "notifications"), style = title(20, color = p.ink), textAlign = TextAlign.Center)
                    Text(
                        app.t(if (failed) "notificationsLoadFailed" else "noNotifications"),
                        style = body(16, color = p.muted), textAlign = TextAlign.Center,
                    )
                    if (failed) TextButton(onClick = { scope.launch { reload() } }) { Text(app.t("retry")) }
                }
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), contentPadding = PaddingValues(bottom = 32.dp)) {
                    items(page.items, key = { it.id }) { item ->
                        NotificationRow(item) {
                            if (!item.read) scope.launch {
                                // Lue sur le serveur d'abord : la ligne ne change que s'il l'a noté.
                                val updated = attempt { app.repository.markNotificationRead(item.id) } ?: return@launch
                                onChange(current.marking(updated))
                            }
                        }
                        if (item.id == page.items.last().id) LaunchedEffect(item.id) { loadMore() }
                    }
                    if (failed) {
                        item { TextButton(onClick = { scope.launch { loadMore() } }) { Text(app.t("retry")) } }
                    } else if (page.nextBefore != null) {
                        item {
                            Box(Modifier.fillMaxWidth().padding(8.dp), contentAlignment = Alignment.Center) {
                                CircularProgressIndicator(color = p.accent, modifier = Modifier.size(24.dp))
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NotificationRow(item: AppNotification, onClick: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val unread = app.t("notificationUnread")
    Row(
        Modifier.fillMaxWidth().nexisCard(p)
            .background(if (item.read) Color.Transparent else p.soft, RoundedCornerShape(20.dp))
            .clickable(role = Role.Button, onClick = onClick)
            .semantics(mergeDescendants = true) { if (!item.read) stateDescription = unread }
            .padding(16.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(
            Modifier.padding(top = 6.dp).size(8.dp).clip(CircleShape)
                .background(if (item.read) Color.Transparent else p.accent),
        )
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(item.title, style = body(15, FontWeight.SemiBold, p.ink))
            Text(item.message, style = body(14, color = p.muted))
            Text(app.day(item.at), style = body(12, color = p.muted))
        }
    }
}

@Composable
private fun MissionsTab() {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    var missions by remember { mutableStateOf(emptyList<Mission>()) }
    var loaded by remember { mutableStateOf(false) }
    var showDone by rememberSaveable { mutableStateOf(false) }
    // La mission qui vient d'arriver au serveur, mise en avant un instant.
    var highlighted by remember { mutableStateOf<Int?>(null) }
    var seenDeliveries by remember { mutableStateOf<Int?>(null) }
    LiveRefresh {
        val fresh = attempt { app.repository.missions() }
        if (fresh == null) {
            loaded = true
            return@LiveRefresh
        }
        val known = missions.map { it.id }.toSet()
        val arrived = seenDeliveries?.let { app.deliveries > it } ?: false
        seenDeliveries = app.deliveries
        missions = fresh
        loaded = true
        // La demande arrivée prend la place de sa ligne « Envoi… ».
        if (arrived) {
            fresh.firstOrNull { it.id !in known && it.isActive }?.let { new ->
                highlighted = new.id
                delay(2_500)
                if (highlighted == new.id) highlighted = null
            }
        }
    }
    var toasted by remember { mutableIntStateOf(app.deliveries) }
    LaunchedEffect(app.deliveries) {
        if (app.deliveries > toasted) flow.say(app.t("requestSent"))
        toasted = app.deliveries
    }
    val list = if (showDone) missions.filter { it.status == MissionStatus.COMPLETED } else missions.filter { it.isActive }
    val outgoing = if (showDone) null else app.outgoing
    TabScaffold(app.t("myMissions")) { padding ->
        LazyColumn(
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = padding.calculateTopPadding(), bottom = 96.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item { OngoingDoneSwitch(showDone) { showDone = it } }
            item {
                when {
                    !loaded -> MissionRowsPlaceholder(modifier = Modifier.nexisCard(p))
                    list.isEmpty() && outgoing == null -> EmptyMissions(200.dp)
                    else -> MissionList(list, p, outgoing, highlighted)
                }
            }
        }
    }
}

/** Liste de missions vide : l'illustration, puis la phrase. */
@Composable
private fun EmptyMissions(height: androidx.compose.ui.unit.Dp) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        IllustrationImage(Illustration.AUCUNE_MISSION, height)
        Text(app.t("noMissions"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
    }
}

// Portefeuille

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun WalletTab() {
    MoneyScreen { WalletTabContent() }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun WalletTabContent() {
    val app = LocalApp.current
    val p = LocalPalette.current
    var wallet by remember { mutableStateOf(Wallet.EMPTY) }
    var movements by remember { mutableStateOf(emptyList<Movement>()) }
    var withdrawSoon by remember { mutableStateOf(false) }
    LaunchedEffect(app.revision) {
        wallet = app.repository.wallet()
        movements = app.repository.movements()
    }
    if (withdrawSoon) {
        ModalBottomSheet(onDismissRequest = { withdrawSoon = false }, containerColor = p.surface) {
            ComingSoonContent(app.t("actionWithdraw")) { withdrawSoon = false }
        }
    }
    TabScaffold(app.t("navWallet")) { padding ->
        LazyColumn(
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = padding.calculateTopPadding(), bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item { WalletCard(wallet) { withdrawSoon = true } }
            item { Text(app.t("recentMovements"), style = title(18, color = p.ink), modifier = Modifier.padding(top = 6.dp)) }
            item {
                if (movements.isEmpty()) {
                    Text(app.t("noMissions"), style = body(15, color = p.muted))
                } else {
                    Column(Modifier.nexisCard(p)) {
                        movements.forEachIndexed { index, movement ->
                            MovementRow(movement, app, p)
                            if (index < movements.lastIndex) HorizontalDivider(Modifier.padding(start = 70.dp), color = p.line)
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun MovementRow(movement: Movement, app: AppModel, p: NexisPalette) {
    val tint = when (movement.state) {
        PaymentState.SECURED -> p.accent
        PaymentState.REFUNDED, PaymentState.AVAILABLE -> Nexis.ok
        PaymentState.BLOCKED -> Nexis.danger
        else -> p.muted
    }
    val icon = when (movement.kind) {
        MovementKind.PAYMENT -> Icons.Rounded.Shield
        MovementKind.REFUND -> Icons.AutoMirrored.Rounded.Undo
        MovementKind.RELEASE -> Icons.Rounded.CheckCircle
        MovementKind.DEPOSIT -> Icons.Rounded.Download
        MovementKind.WITHDRAWAL -> Icons.Rounded.Upload
    }
    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(40.dp).background(tint.copy(alpha = 0.12f), CircleShape), contentAlignment = Alignment.Center) {
            Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(18.dp))
        }
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(movement.label, style = body(15, FontWeight.SemiBold, p.ink))
            Text(listOfNotNull(app.day(movement.at), app.paymentLabel(movement.state)).joinToString(" · "), style = body(13, color = p.muted))
        }
        val positive = movement.amount.minorUnits > 0
        Text(
            if (app.amountsHidden) "•••" else (if (positive) "+" else "") + app.money(movement.amount),
            // Les « + » en vert, les « − » en rouge (choix de Ben du 2026-12-25).
            style = title(14, color = if (positive) Nexis.ok else if (movement.amount.minorUnits < 0) Nexis.danger else p.ink),
        )
    }
}

// Profil

@Composable
private fun ProfileTab(onComingSoon: (String) -> Unit) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    var profile by remember { mutableStateOf<Profile?>(null) }
    var devicesCount by remember { mutableStateOf(1) }
    var worksAsked by remember { mutableStateOf(false) }
    var diagnosticChoice by remember { mutableStateOf<DiagnosticChoice?>(null) }
    var orgs by remember { mutableStateOf(emptyList<Organization>()) }
    var team by remember { mutableStateOf(false) }
    val hasOrgs = orgs.any { it.isOpen }
    LaunchedEffect(app.revision) {
        profile = attempt { app.repository.profile() } ?: profile
        if (app.has(AppFeature.ORGANIZATIONS)) orgs = attempt { app.repository.organizations() }.orEmpty()
        devicesCount = attempt { app.repository.devices() }?.size ?: 1
        team = attempt { app.repository.isTeamMember() } ?: team
        if (app.has(AppFeature.PROVIDER)) {
            worksAsked = attempt { app.repository.portfolioRequest() } != null
            diagnosticChoice = attempt { app.repository.diagnosticChoice() }
        }
    }
    LaunchedEffect(app.orgCreateRequested) {
        if (!app.orgCreateRequested) return@LaunchedEffect
        app.orgCreateRequested = false
        flow.push(MissionRoute.OrgCreate)
    }
    LaunchedEffect(app.providerCreateRequested) {
        if (!app.providerCreateRequested) return@LaunchedEffect
        app.providerCreateRequested = false
        flow.push(MissionRoute.BecomeProvider)
    }
    val scope = rememberCoroutineScope()
    ProfileSettingsSheet(isProvider = profile?.isProvider == true, devicesCount = devicesCount) { route ->
        scope.launch {
            kotlinx.coroutines.delay(300)
            flow.push(route)
        }
    }
    TabScaffold(
        app.t("navProfile"),
        actions = {
            // L'aide et les réglages en haut, sur le modèle choisi par Ben (2026-12-23).
            if (app.has(AppFeature.HELP)) {
                IconButton(onClick = { flow.push(MissionRoute.Help) }, modifier = Modifier.semantics { contentDescription = app.t("help") }) {
                    Icon(Icons.Outlined.HeadsetMic, contentDescription = null, tint = p.ink)
                }
            }
            IconButton(onClick = { app.settingsOpen = true }, modifier = Modifier.semantics { contentDescription = app.t("settingsTitle") }) {
                Icon(Icons.Outlined.Settings, contentDescription = null, tint = p.ink)
            }
        },
    ) { padding ->
        LazyColumn(
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = padding.calculateTopPadding(), bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            profile?.let { me ->
                // Le haut du Profil : grand avatar, étiquettes, « Changer de
                // profil », « Modifier », puis les chiffres.
                item {
                    ProfileHero(
                        me,
                        onEdit = { flow.push(MissionRoute.ProfileInfo) },
                        onPhoto = { flow.push(MissionRoute.ProfilePhoto) },
                        // Démonstration : un appui long sur l'avatar remet le parcours à zéro.
                        onLongPress = {
                            (app.repository as? DemoRepository)?.resetDemo()
                            app.dataChanged()
                        },
                    )
                }
            }
            if (profile?.providerStatus == ProviderStatus.PENDING) {
                item { InfoNote(app.t("providerPendingHint"), icon = Icons.Outlined.HourglassTop) }
            }
            if (team) {
                // Admins NexisHub seulement : la console d'équipe et ses confirmations.
                item {
                    SettingsGroup(p, listOf(
                        SettingsRow(app.t("teamSpace"), app.t("teamSpaceSub"), icon = Icons.Outlined.AdminPanelSettings) { flow.push(MissionRoute.Team) },
                    ))
                }
            }
            if (!app.has(AppFeature.PROVIDER)) {
                // Devenir prestataire : pas encore branché au serveur.
            } else if (profile != null && profile?.providerStatus == null) {
                item {
                    SettingsGroup(p, listOf(
                        SettingsRow(app.t("becomeProvider"), app.t("becomeProviderSub"), icon = Icons.Outlined.Work) { flow.push(MissionRoute.BecomeProvider) },
                    ))
                }
            } else if (profile != null) {
                // Preuves de réalisations : vues seulement par l'équipe.
                item {
                    SettingsGroup(p, listOf(
                        SettingsRow(app.t("myWorks"), app.t(if (worksAsked) "worksAskedShort" else "myWorksSub"), icon = Icons.Outlined.PhotoLibrary) {
                            flow.push(MissionRoute.Works)
                        },
                        // Diagnostic offert ou payant : au choix du prestataire.
                        SettingsRow(app.t("diagSetting"), app.diagnosticChoiceText(diagnosticChoice)) {
                            flow.push(MissionRoute.DiagnosticSetting)
                        },
                    ))
                }
            }
            if (profile != null && app.has(AppFeature.ORGANIZATIONS)) {
                item {
                    // Une demande en cours, l'espace à changer, et la création d'un nouvel espace.
                    SettingsGroup(p, buildList {
                        orgs.filter { !it.isOpen }.forEach { org ->
                            add(SettingsRow(org.shortName, app.t(if (org.status == OrgStatus.CORRECTION) "orgFixTitle" else "orgTimeReview"), icon = Icons.Outlined.Business) {
                                flow.push(MissionRoute.OrgStatus(org.id))
                            })
                        }
                        // « Changer d'espace » faisait doublon avec la carte « Changer de profil ».
                        add(SettingsRow(app.t("orgCreateRow"), app.t("orgCreateRowSub"), icon = Icons.Outlined.AddBusiness) { flow.push(MissionRoute.OrgCreate) })
                    })
                }
            }
            // À propos est dans la roue, sous Aide et informations (style Winix).
            if (app.has(AppFeature.HELP)) {
                // Langue, notifications, appareils et sécurité sont dans les
                // réglages (la roue en haut). Aide et litiges tout en bas :
                // le casque du haut y mène déjà.
                item {
                    SettingsGroup(p, listOf(
                        SettingsRow(app.t("helpDisputes"), app.t("helpDisputesSub"), icon = Icons.AutoMirrored.Outlined.HelpOutline) { flow.push(MissionRoute.Help) },
                    ))
                }
            }
            // Se déconnecter est dans la roue, sous Session (style Winix).
        }
    }
}

private class SettingsRow(val heading: String, val sub: String?, val icon: ImageVector? = null, val onOpen: () -> Unit)

@Composable
private fun SettingsGroup(p: NexisPalette, rows: List<SettingsRow>) {
    Column(Modifier.fillMaxWidth().nexisCard(p)) {
        rows.forEachIndexed { index, row ->
            // Ligne Nexis : icône pleine dans un carré bleu clair, flèche marine.
            ListItem(
                leadingContent = row.icon?.let { icon -> { NexisRowIcon(icon) } },
                headlineContent = { Text(row.heading, style = body(16, FontWeight.SemiBold, p.ink)) },
                supportingContent = row.sub?.let { sub -> { Text(sub, style = body(13, color = p.muted)) } },
                trailingContent = {
                    Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.ink)
                },
                colors = ListItemDefaults.colors(containerColor = Color.Transparent),
                modifier = Modifier.clickable(role = Role.Button, onClick = row.onOpen),
            )
            if (index < rows.lastIndex) HorizontalDivider(color = p.line)
        }
    }
}
