@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.ExperimentalFoundationApi::class)

package com.nexishub.app.screens

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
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
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.data.AppFeature
import com.nexishub.app.data.Mission
import com.nexishub.app.data.Profile
import com.nexishub.app.data.ProviderStatus
import com.nexishub.app.data.Wallet
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisPalette
import com.nexishub.app.ui.NexisRowIcon
import com.nexishub.app.ui.NexisSwitch
import com.nexishub.app.ui.body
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

/** « 9 h », « 8 h 41 » ; en anglais « 9 am », « 8:41 am » (comme sur iPhone). */
fun AppModel.clock(at: Instant): String {
    val time = at.atZone(ZoneId.systemDefault())
    val hour = time.hour
    val mm = "%02d".format(time.minute)
    if (language == "en") {
        val h = if (hour % 12 == 0) 12 else hour % 12
        val suffix = if (hour < 12) "am" else "pm"
        return if (time.minute == 0) "$h $suffix" else "$h:$mm $suffix"
    }
    return if (time.minute == 0) "$hour h" else "$hour h $mm"
}

/** Demain à 7 h. */
fun tomorrowMorning(): Instant =
    LocalDate.now().plusDays(1).atTime(LocalTime.of(7, 0)).atZone(ZoneId.systemDefault()).toInstant()

/** Le signe de la barre du haut : un point vert qui bat doucement en
 * service, orange pendant une pause, gris hors service. */
@Composable
fun ServiceSign(inService: Boolean, onClick: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val beat = rememberInfiniteTransition(label = "en-service")
    val wave by beat.animateFloat(0f, 1f, infiniteRepeatable(tween(1800, easing = LinearEasing), RepeatMode.Restart), label = "onde")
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
            .background(p.surface).border(1.dp, p.line, RoundedCornerShape(12.dp))
            .clickable(role = Role.Button, onClick = onClick).padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(7.dp),
    ) {
        Box(
            Modifier.size(10.dp).drawBehind {
                if (inService) {
                    drawCircle(Nexis.ok.copy(alpha = 0.5f * (1f - wave)), radius = size.minDimension / 2 * (1f + 1.2f * wave))
                }
            }.background(dot, CircleShape),
        )
        Text(label, style = body(13, FontWeight.SemiBold, p.ink), maxLines = 1)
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
                PauseOption(Icons.Rounded.Close, app.t("serviceStop"), app.t("serviceStopSub"), danger = true) {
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

// Profil sur le modèle de la capture de Ben (2026-12-23)

/** Le haut du Profil : grand avatar avec l'appareil photo, nom, commune,
 * étiquettes, puis « Changer de profil » et « Modifier ». */
@Composable
fun ProfileHero(me: Profile, onEdit: () -> Unit, onPhoto: () -> Unit, onLongPress: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    LaunchedEffect(app.revision) { app.loadProfileSpaces() }
    val canSwitch = app.profileSpaces.size > 1
    Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(84.dp).combinedClickable(onClick = onPhoto, onLongClick = onLongPress)
                    .semantics { contentDescription = app.t("myInfo") },
            ) {
                Box(
                    Modifier.size(84.dp).clip(RoundedCornerShape(28.dp)).background(app.currentSpace.fill),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(me.initials, style = title(28, color = Color.White))
                }
                Box(
                    Modifier.align(Alignment.BottomEnd).offset(x = 6.dp, y = 6.dp).size(30.dp)
                        .background(p.surface, RoundedCornerShape(10.dp)).border(2.dp, p.line, RoundedCornerShape(10.dp)),
                    contentAlignment = Alignment.Center,
                ) { Icon(Icons.Rounded.CameraAlt, contentDescription = null, tint = p.accent, modifier = Modifier.size(16.dp)) }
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
                    Tag(app.t(kind), p.accent, p.soft)
                    if (me.isIdentityVerified) Tag(app.t("profileVerified"), Nexis.ok, Nexis.ok.copy(alpha = 0.12f))
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            if (canSwitch) {
                Box(Modifier.weight(1.6f)) {
                    Row(
                        Modifier.fillMaxWidth().heightIn(min = 50.dp).clip(RoundedCornerShape(16.dp)).background(p.soft)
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
            }
            Box(
                Modifier.weight(1f).heightIn(min = 50.dp).clip(RoundedCornerShape(16.dp))
                    .background(if (p == NexisPalette.Dark) Color(0xFF1D2A42) else Color(0xFFEDF0F5))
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
                Stat(
                    app.t("profileStatWallet"), if (app.amountsHidden) "•••" else app.money(available),
                    if (dark) Color(0xFF16233B) else Color(0xFFF3F6FB), p.ink,
                )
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

@Composable
private fun androidx.compose.foundation.layout.RowScope.Stat(heading: String, value: String, fill: Color, ink: Color) {
    val p = LocalPalette.current
    Column(Modifier.weight(1f).background(fill, RoundedCornerShape(16.dp)).padding(horizontal = 14.dp, vertical = 12.dp)) {
        Text(heading, style = body(13, color = p.muted))
        Text(value, style = title(20, color = ink), maxLines = 1)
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
        Column(Modifier.padding(horizontal = 18.dp).padding(bottom = 28.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text(app.t("settingsTitle"), style = title(19, color = p.ink), modifier = Modifier.semantics { heading() })
            Column(Modifier.fillMaxWidth().nexisCard(p)) {
                if (isProvider && app.has(AppFeature.PROVIDER)) {
                    Row(Modifier.fillMaxWidth().padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                        NexisRowIcon(Icons.Rounded.Sensors)
                        Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                            Text(app.t("receiveRequests"), style = body(16, FontWeight.SemiBold, p.ink))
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
                    HorizontalDivider(Modifier.padding(start = 66.dp), color = p.line)
                }
                SettingsLine(Icons.Rounded.Language, app.t("language"), languageName(app.language)) { languages = !languages }
                if (languages) {
                    listOf("fr" to "Français", "ln" to "Lingála", "en" to "English").forEach { (code, name) ->
                        Text(
                            name, style = body(15, if (app.language == code) FontWeight.Bold else FontWeight.Normal, if (app.language == code) p.accent else p.ink),
                            modifier = Modifier.fillMaxWidth().clickable(role = Role.Button) { app.language = code; languages = false }
                                .padding(start = 66.dp, top = 10.dp, bottom = 10.dp),
                        )
                    }
                }
                if (app.has(AppFeature.NOTIFICATIONS)) {
                    HorizontalDivider(Modifier.padding(start = 66.dp), color = p.line)
                    SettingsLine(Icons.Rounded.Notifications, app.t("notifications"), app.t("notificationsSub")) {
                        app.settingsOpen = false; onOpen(MissionRoute.NotificationSettings)
                    }
                }
                HorizontalDivider(Modifier.padding(start = 66.dp), color = p.line)
                SettingsLine(Icons.Rounded.PhoneAndroid, app.t("myDevices"), app.plural("devicesCount", devicesCount)) {
                    app.settingsOpen = false; onOpen(MissionRoute.Devices)
                }
                HorizontalDivider(Modifier.padding(start = 66.dp), color = p.line)
                SettingsLine(Icons.Rounded.Shield, app.t("securityRow"), app.t("securityRowSub")) {
                    app.settingsOpen = false; onOpen(MissionRoute.Security)
                }
            }
        }
    }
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
        Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        NexisRowIcon(icon)
        Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
            Text(heading, style = body(16, FontWeight.SemiBold, p.ink))
            Text(sub, style = body(13, color = p.muted))
        }
        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.ink)
    }
}
