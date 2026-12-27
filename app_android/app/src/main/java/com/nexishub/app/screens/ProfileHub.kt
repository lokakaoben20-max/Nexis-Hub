@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.ExperimentalFoundationApi::class)

package com.nexishub.app.screens

import androidx.compose.material.icons.rounded.AccountBalanceWallet
import androidx.compose.material.icons.rounded.Work
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.animation.core.spring
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.animation.core.tween
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.VolumeUp
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.Bedtime
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Language
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.Pause
import androidx.compose.material.icons.rounded.PhoneAndroid
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Sensors
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material.icons.rounded.SwapHoriz
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Sensors
import androidx.compose.material.icons.outlined.Language
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.PhoneAndroid
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.PauseCircle
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.data.AppFeature
import com.nexishub.app.data.Mission
import com.nexishub.app.data.MissionStatus
import com.nexishub.app.data.Profile
import com.nexishub.app.data.ProviderStatus
import com.nexishub.app.data.Wallet
import com.nexishub.app.ui.NexisSound
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisPalette
import com.nexishub.app.ui.NexisRowIcon
import com.nexishub.app.ui.NexisSwitch
import com.nexishub.app.ui.body
import com.nexishub.app.ui.clock
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.title
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlinx.coroutines.launch

// Signe « En service » (choix de Ben du 2026-12-23)
//
// L'interrupteur quitte l'accueil du prestataire : un point vert en haut dit
// qu'il reçoit les demandes. Il le touche pour faire une pause (une heure,
// jusqu'à demain matin) ou arrêter ; l'interrupteur se retrouve dans les
// réglages du Profil. Maquette « Changements NexisHub ».

/** Met le prestataire en service ou en pause, jusqu'à `until` s'il y a une
 * fin. Le serveur ne garde que « en service » ou non : la fin de la pause
 * reste sur ce téléphone. */
suspend fun AppModel.setService(on: Boolean, until: Instant? = null) {
    if (attempt { repository.setInService(on) } != null) {
        servicePausedUntil = if (on) null else until
        dataChanged()
    }
}

/** Une pause arrivée à sa fin : les demandes reprennent. */
suspend fun AppModel.resumeServiceIfPauseEnded() {
    val end = servicePausedUntil ?: return
    if (!end.isAfter(Instant.now())) setService(true)
}

/** Demain à 7 h. */
fun tomorrowMorning(): Instant =
    LocalDate.now().plusDays(1).atTime(LocalTime.of(7, 0)).atZone(ZoneId.systemDefault()).toInstant()

/** Le signe de la barre du haut : un point vert figé, sans animation, en
 * service (demande de Ben du 2026-12-24), orange pendant une pause, gris hors service. À chaque arrivée sur
 * l'accueil, le mot se montre 2 secondes puis se replie et laisse le point
 * seul (choix de Ben du 2026-12-24, maquette « Signe En service NexisHub »). */
@Composable
fun ServiceSign(inService: Boolean, onClick: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var open by remember { mutableStateOf(true) }
    LaunchedEffect(Unit) {
        kotlinx.coroutines.delay(2_000)
        open = false
    }
    val frame by androidx.compose.animation.animateColorAsState(if (open) p.line else Color.Transparent, label = "bord-signe")
    val fill by androidx.compose.animation.animateColorAsState(if (open) p.surface else Color.Transparent, label = "fond-signe")
    val paused = app.servicePausedUntil
    val dot = when {
        inService -> Nexis.ok
        paused != null -> Nexis.wait
        else -> Color(0xFFA9B3C2)
    }
    val label = when {
        inService -> app.t("inService")
        paused != null -> app.t("servicePausedUntil", "time" to app.clock(paused))
        else -> app.t("offService")
    }
    Row(
        Modifier.padding(end = 4.dp).height(36.dp).clip(RoundedCornerShape(12.dp))
            .background(fill).border(1.dp, frame, RoundedCornerShape(12.dp))
            .clickable(role = Role.Button, onClickLabel = label, onClick = onClick)
            .semantics { contentDescription = label }
            .animateContentSize(spring(dampingRatio = 0.75f, stiffness = 400f))
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(10.dp).background(dot, CircleShape))
        androidx.compose.animation.AnimatedVisibility(
            open,
            enter = androidx.compose.animation.fadeIn() + androidx.compose.animation.expandHorizontally(),
            exit = androidx.compose.animation.fadeOut() + androidx.compose.animation.shrinkHorizontally(),
        ) {
            Text(label, style = body(13, FontWeight.SemiBold, p.ink), maxLines = 1, modifier = Modifier.padding(start = 7.dp))
        }
    }
}

/** La fenêtre du signe : pause, arrêt, reprise, et le lien vers les réglages. */
@Composable
fun ServicePauseSheet(inService: Boolean, communes: List<String>, onDismiss: () -> Unit, onSettings: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    fun run(block: suspend () -> Unit) {
        onDismiss()
        scope.launch { block() }
    }
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = p.bg,
        shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
    ) {
        Column(Modifier.padding(horizontal = 18.dp).padding(bottom = 28.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(
                app.t(if (inService) "inService" else "servicePausedTitle"), style = title(18, color = p.ink),
                modifier = Modifier.semantics { heading() },
            )
            Text(
                if (inService) app.t("inServiceSub", "communes" to app.communesList(communes)) else app.t("servicePausedSub"),
                style = body(14, color = p.muted),
            )
            if (inService) {
                val inOneHour = Instant.now().plusSeconds(3600)
                PauseOption(Icons.Rounded.Pause, app.t("servicePauseHour"), app.t("servicePauseHourSub", "time" to app.clock(inOneHour))) {
                    run { app.setService(false, inOneHour) }
                }
                val morning = tomorrowMorning()
                PauseOption(Icons.Rounded.Bedtime, app.t("servicePauseMorning"), app.t("servicePauseMorningSub", "time" to app.clock(morning))) {
                    run { app.setService(false, morning) }
                }
                // Maintenir pour confirmer (choix de Ben du 2026-12-24) : on garde le
                // doigt appuyé, la ligne se remplit de rouge ; lâchée trop tôt,
                // elle se vide et rien ne s'arrête.
                HoldToConfirmRow(Icons.Rounded.Close, app.t("serviceStop"), app.t("serviceStopHold")) {
                    run { app.setService(false) }
                }
            } else {
                PauseOption(Icons.Rounded.PlayArrow, app.t("serviceResume"), app.t("serviceResumeSub")) {
                    run { app.setService(true) }
                }
            }
            Text(
                app.t("serviceInSettings"), style = body(15, FontWeight.SemiBold, p.accent),
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button) {
                    onDismiss()
                    onSettings()
                }.padding(vertical = 8.dp),
            )
        }
    }
}

@Composable
private fun PauseOption(icon: ImageVector, heading: String, sub: String, danger: Boolean = false, onClick: () -> Unit) {
    val p = LocalPalette.current
    val ink = if (danger) Nexis.danger else p.ink
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(p.surface)
            .border(1.dp, p.line, RoundedCornerShape(16.dp)).clickable(role = Role.Button, onClick = onClick).padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            Modifier.size(40.dp).background(if (danger) Nexis.danger.copy(alpha = 0.1f) else p.soft, RoundedCornerShape(12.dp)),
            contentAlignment = Alignment.Center,
        ) { Icon(icon, contentDescription = null, tint = ink) }
        Column(Modifier.weight(1f)) {
            Text(heading, style = body(15, FontWeight.SemiBold, ink))
            Text(sub, style = body(13, color = p.muted))
        }
    }
}

/** Une ligne rouge qui ne s'active qu'en gardant le doigt appuyé 1,2 seconde.
 * TalkBack l'active d'un double toucher, comme un bouton. */
@Composable
fun HoldToConfirmRow(icon: ImageVector, heading: String, sub: String, onConfirm: () -> Unit) {
    val p = LocalPalette.current
    val haptics = androidx.compose.ui.platform.LocalHapticFeedback.current
    val reduceMotion = com.nexishub.app.ui.rememberReduceMotion()
    val fill = remember { androidx.compose.animation.core.Animatable(0f) }
    val scope = androidx.compose.runtime.rememberCoroutineScope()
    var pressing by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(16.dp)
    Row(
        Modifier.fillMaxWidth()
            .graphicsLayer { val s = if (pressing) 0.98f else 1f; scaleX = s; scaleY = s }
            .clip(shape)
            .drawBehind {
                drawRect(p.surface)
                drawRect(Nexis.danger.copy(alpha = 0.16f), size = size.copy(width = size.width * fill.value))
            }
            .border(1.dp, Nexis.danger.copy(alpha = if (pressing) 0.6f else 0.25f), shape)
            .pointerInput(Unit) {
                detectTapGestures(onPress = {
                    pressing = true
                    val hold = scope.launch {
                        val left = (1200 * (1f - fill.value)).toInt().coerceAtLeast(1)
                        if (reduceMotion) kotlinx.coroutines.delay(left.toLong()) else fill.animateTo(1f, tween(left, easing = androidx.compose.animation.core.LinearEasing))
                        haptics.performHapticFeedback(androidx.compose.ui.hapticfeedback.HapticFeedbackType.LongPress)
                        onConfirm()
                    }
                    tryAwaitRelease()
                    pressing = false
                    if (hold.isActive) {
                        hold.cancel()
                        scope.launch { fill.animateTo(0f, tween(250)) }
                    }
                })
            }
            .semantics(mergeDescendants = true) {
                role = Role.Button
                onClick(label = heading) { onConfirm(); true }
            }
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            Modifier.size(40.dp).background(Nexis.danger.copy(alpha = 0.1f), RoundedCornerShape(12.dp)),
            contentAlignment = Alignment.Center,
        ) { Icon(icon, contentDescription = null, tint = Nexis.danger) }
        Column(Modifier.weight(1f)) {
            Text(heading, style = body(15, FontWeight.SemiBold, Nexis.danger))
            Text(sub, style = body(13, color = p.muted))
        }
    }
}

// Profil sur le modèle de la capture de Ben (2026-12-23)

/** Le haut du Profil : grand avatar avec l'appareil photo, nom, commune,
 * étiquettes, puis « Changer de profil » et « Modifier ». */
@Composable
fun ProfileHero(me: Profile, onEdit: () -> Unit, onPhoto: () -> Unit, onLongPress: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    LaunchedEffect(app.revision) { app.loadProfileSpaces() }
    Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(72.dp).combinedClickable(onClick = onPhoto, onLongClick = onLongPress)
                    .semantics { contentDescription = app.t("myInfo") },
            ) {
                // Avatar rond, comme Winix (choix de Ben du 2026-12-25).
                Box(
                    Modifier.size(72.dp).clip(CircleShape).background(app.currentSpace.fill),
                    contentAlignment = Alignment.Center,
                ) {
                    val photo = app.myPhoto
                    if (photo == null) {
                        Text(me.initials, style = title(24, color = Color.White))
                    } else {
                        Image(photo, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                    }
                }
                Box(
                    Modifier.align(Alignment.BottomEnd).offset(x = 2.dp, y = 2.dp).size(26.dp)
                        .background(p.surface, CircleShape).border(1.dp, p.line, CircleShape),
                    contentAlignment = Alignment.Center,
                ) { Icon(Icons.Rounded.CameraAlt, contentDescription = null, tint = p.accent, modifier = Modifier.size(14.dp)) }
            }
            Spacer(Modifier.width(16.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("${me.firstName} ${me.lastName}", style = title(19, color = p.ink))
                Text(me.commune, style = body(14, color = p.muted))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    val kind = when {
                        me.providerStatus == ProviderStatus.PENDING -> "providerPending"
                        app.providerSpace -> "spaceProvider"
                        else -> "clientBadge"
                    }
                    // La ligne d'état en couleur, comme Winix (choix de Ben du 2026-12-25).
                    Text(app.t(kind), style = body(13, FontWeight.SemiBold, p.accent))
                    if (me.isIdentityVerified) {
                        Text("•", style = body(13, FontWeight.SemiBold, p.muted))
                        Text(app.t("profileVerified"), style = body(13, FontWeight.SemiBold, Nexis.ok))
                    }
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            // Toujours là, comme sur les captures : avec un seul profil,
            // la fenêtre propose de devenir prestataire ou de créer un espace.
            Box(Modifier.weight(1.6f)) {
                Row(
                    Modifier.fillMaxWidth().heightIn(min = 46.dp).clip(RoundedCornerShape(14.dp)).background(p.soft)
                        .clickable(role = Role.Button) { app.switchingProfile = true },
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                ) {
                    Icon(Icons.Rounded.SwapHoriz, contentDescription = null, tint = p.accent)
                    Text(app.t("profileSwitchTitle"), style = body(15, FontWeight.Bold, p.accent), maxLines = 1)
                }
                if (app.otherSpacesNews > 0) {
                    NewsDot(app.otherSpacesNews, Modifier.align(Alignment.TopEnd).offset(x = 6.dp, y = (-6).dp))
                }
            }
            Box(
                Modifier.weight(1f).heightIn(min = 46.dp).clip(RoundedCornerShape(14.dp))
                    .background(p.grey)
                    .clickable(role = Role.Button, onClick = onEdit),
                contentAlignment = Alignment.Center,
            ) { Text(app.t("editProfile"), style = body(15, FontWeight.Bold, p.ink)) }
        }
        ProfileStats()
    }
}

@Composable
private fun Tag(text: String, ink: Color, fill: Color) {
    Text(
        text, style = body(12, FontWeight.SemiBold, ink),
        modifier = Modifier.background(fill, RoundedCornerShape(9.dp)).padding(horizontal = 9.dp, vertical = 3.dp),
    )
}

/** Les chiffres du Profil : les missions, l'argent disponible et sécurisé. */
@Composable
private fun ProfileStats() {
    val app = LocalApp.current
    val p = LocalPalette.current
    var missions by remember { mutableStateOf<List<Mission>?>(null) }
    var wallet by remember { mutableStateOf<Wallet?>(null) }
    LaunchedEffect(app.revision) {
        if (app.has(AppFeature.REQUESTS)) missions = attempt { app.repository.missions() }
        if (app.has(AppFeature.MONEY)) wallet = attempt { app.repository.wallet() }
    }
    val dark = p == NexisPalette.Dark
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            if (app.has(AppFeature.REQUESTS)) {
                Stat(app.t("navMissions"), "${missions?.size ?: 0}", p.soft, p.accent)
            }
            val available = wallet?.available?.get(app.walletCurrency)
            if (app.has(AppFeature.MONEY) && available != null) {
                Stat(app.t("profileStatWallet"), if (app.amountsHidden) "•••" else app.money(available), p.grey, p.ink)
            } else if (app.has(AppFeature.REQUESTS)) {
                // Sans portefeuille branché : les missions en cours, jamais un montant inventé.
                val ongoing = missions.orEmpty().count { it.status != MissionStatus.COMPLETED && it.status != MissionStatus.CANCELLED }
                Stat(app.t("tabOngoing"), "$ongoing", p.grey, p.ink)
            }
        }
        val secured = wallet?.secured?.get(app.walletCurrency)
        if (app.has(AppFeature.MONEY) && secured != null && !secured.isZero) {
            Box(
                Modifier.fillMaxWidth().heightIn(min = 44.dp)
                    .background(if (dark) Color(0xFF2E2412) else Color(0xFFFFF6E5), RoundedCornerShape(16.dp)),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    app.t("profileStatHeld", "amount" to if (app.amountsHidden) "•••" else app.money(secured)),
                    style = body(14, FontWeight.Bold, if (dark) Color(0xFFF2C36B) else Color(0xFF9A5B00)),
                )
            }
        }
    }
}

/** Un chiffre clé, avec son icône de couleur (modèles de Ben du 2026-12-25). */
@Composable
private fun androidx.compose.foundation.layout.RowScope.Stat(heading: String, value: String, fill: Color, ink: Color) {
    // Façon Winix (choix de Ben du 2026-12-25) : le mot en petit, le chiffre
    // dessous, pour que les mots longs ne se coupent pas.
    Column(
        Modifier.weight(1f).heightIn(min = 58.dp).background(fill, RoundedCornerShape(12.dp))
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        Text(heading, style = body(13, FontWeight.SemiBold, ink.copy(alpha = 0.8f)), maxLines = 1, overflow = TextOverflow.Ellipsis)
        // Un grand montant se resserre pour rester entier.
        Text(value, style = title(if (value.length > 10) 16 else 18, color = ink), maxLines = 1, softWrap = false)
    }
}

/** Les réglages du Profil (la roue en haut) : recevoir des demandes, la
 * langue, les notifications, les appareils, le code et la sécurité. */
@Composable
fun ProfileSettingsSheet(isProvider: Boolean, devicesCount: Int, onOpen: (MissionRoute) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    if (!app.settingsOpen) return
    var inService by remember { mutableStateOf<Boolean?>(null) }
    LaunchedEffect(Unit) {
        if (isProvider && app.has(AppFeature.PROVIDER)) inService = attempt { app.repository.providerHome() }?.inService
    }
    var languages by remember { mutableStateOf(false) }
    ModalBottomSheet(
        onDismissRequest = { app.settingsOpen = false },
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = p.bg,
        shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
    ) {
        // Groupes sous de petits titres gris, comme Winix (choix de Ben du
        // 2026-12-25, maquette « Nexis sur Winix »).
        Column(
            Modifier.padding(horizontal = 18.dp).padding(bottom = 28.dp)
                .verticalScroll(androidx.compose.foundation.rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Text(app.t("settingsTitle"), style = title(19, color = p.ink), modifier = Modifier.semantics { heading() })
            SettingsGroupTitle(app.t("settingsDisplay"))
            Column(Modifier.fillMaxWidth().nexisCard(p)) {
                if (isProvider && app.has(AppFeature.PROVIDER)) {
                    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                        NexisRowIcon(Icons.Outlined.Sensors)
                        Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                            Text(app.t("receiveRequests"), style = body(15, FontWeight.Medium, p.ink))
                            Text(app.t("spaceProvider"), style = body(13, color = p.muted))
                        }
                        NexisSwitch(
                            checked = inService ?: true,
                            onCheckedChange = { value ->
                                inService = value
                                scope.launch { app.setService(value) }
                            },
                            modifier = Modifier.semantics { contentDescription = app.t("receiveRequests") },
                        )
                    }
                    HorizontalDivider(Modifier.padding(start = 54.dp), color = p.line)
                    // La pause était sur le point vert de l'accueil ; le point est
                    // maintenant sur la photo (choix de Ben du 2026-12-25).
                    val pauseState = when {
                        inService ?: true -> app.t("inService")
                        app.servicePausedUntil != null -> app.t("servicePausedUntil", "time" to app.clock(app.servicePausedUntil!!))
                        else -> app.t("offService")
                    }
                    SettingsLine(Icons.Outlined.PauseCircle, app.t("servicePauseRow"), pauseState) {
                        app.settingsOpen = false
                        app.requestedTab = 0
                        app.servicePauseOpen = true
                    }
                    HorizontalDivider(Modifier.padding(start = 54.dp), color = p.line)
                }
                SettingsLine(Icons.Outlined.Language, app.t("language"), languageName(app.language)) { languages = !languages }
                if (languages) {
                    listOf("fr" to "Français", "ln" to "Lingála", "en" to "English").forEach { (code, name) ->
                        Text(
                            name, style = body(15, if (app.language == code) FontWeight.Bold else FontWeight.Normal, if (app.language == code) p.accent else p.ink),
                            modifier = Modifier.fillMaxWidth().clickable(role = Role.Button) { app.language = code; languages = false }
                                .padding(start = 54.dp, top = 10.dp, bottom = 10.dp),
                        )
                    }
                }
                HorizontalDivider(Modifier.padding(start = 54.dp), color = p.line)
                Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                    NexisRowIcon(Icons.AutoMirrored.Outlined.VolumeUp)
                    Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                        Text(app.t("moneySound"), style = body(15, FontWeight.Medium, p.ink))
                        Text(app.t("moneySoundSub"), style = body(13, color = p.muted))
                    }
                    NexisSwitch(
                        checked = NexisSound.enabled,
                        onCheckedChange = { NexisSound.choose(it) },
                        modifier = Modifier.semantics { contentDescription = app.t("moneySound") },
                    )
                }
            }
            if (app.has(AppFeature.NOTIFICATIONS)) {
                SettingsGroupTitle(app.t("notifications"))
                Column(Modifier.fillMaxWidth().nexisCard(p)) {
                    SettingsLine(Icons.Outlined.Notifications, app.t("notifications"), app.t("notificationsSub")) {
                        app.settingsOpen = false; onOpen(MissionRoute.NotificationSettings)
                    }
                }
            }
            SettingsGroupTitle(app.t("settingsSecurity"))
            Column(Modifier.fillMaxWidth().nexisCard(p)) {
                SettingsLine(Icons.Outlined.PhoneAndroid, app.t("myDevices"), app.plural("devicesCount", devicesCount)) {
                    app.settingsOpen = false; onOpen(MissionRoute.Devices)
                }
                HorizontalDivider(Modifier.padding(start = 54.dp), color = p.line)
                SettingsLine(Icons.Outlined.Lock, app.t("securityRow"), app.t("securityRowSub")) {
                    app.settingsOpen = false; onOpen(MissionRoute.Security)
                }
            }
            SettingsGroupTitle(app.t("settingsHelpInfo"))
            Column(Modifier.fillMaxWidth().nexisCard(p)) {
                // Aide et litiges reste en bas du Profil (choix de Ben).
                SettingsLine(Icons.Outlined.Info, app.t("aboutRow"), app.t("aboutRowSub")) {
                    app.settingsOpen = false; onOpen(MissionRoute.About)
                }
            }
            SettingsGroupTitle(app.t("settingsSession"))
            Row(
                Modifier.fillMaxWidth().nexisCard(p).clickable(role = Role.Button) { app.settingsOpen = false; app.signOut() }
                    .padding(horizontal = 14.dp, vertical = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Icon(Icons.AutoMirrored.Outlined.Logout, contentDescription = null, tint = Nexis.danger, modifier = Modifier.size(23.dp))
                Text(app.t("signOut"), style = body(15, FontWeight.SemiBold, Nexis.danger))
            }
        }
    }
}

@Composable
private fun SettingsGroupTitle(text: String) {
    val p = LocalPalette.current
    Text(
        text.uppercase(), style = body(12, FontWeight.SemiBold, p.accent),
        modifier = Modifier.padding(start = 4.dp, top = 12.dp, bottom = 1.dp).semantics { heading() },
    )
}

private fun languageName(code: String) = when (code) {
    "ln" -> "Lingála"
    "en" -> "English"
    else -> "Français"
}

@Composable
private fun SettingsLine(icon: ImageVector, heading: String, sub: String, onClick: () -> Unit) {
    val p = LocalPalette.current
    Row(
        Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).padding(horizontal = 14.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        NexisRowIcon(icon)
        Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
            Text(heading, style = body(15, FontWeight.Medium, p.ink))
            Text(sub, style = body(13, color = p.muted))
        }
        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.muted)
    }
}
