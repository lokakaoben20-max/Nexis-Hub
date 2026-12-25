package com.nexishub.app.screens

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.OpenInNew
import androidx.compose.material.icons.rounded.Call
import androidx.compose.material.icons.automirrored.rounded.Chat
import androidx.compose.material.icons.rounded.LocationOn
import androidx.compose.material.icons.rounded.RequestQuote
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.currentStateAsState
import com.nexishub.app.LocalApp
import com.nexishub.app.data.Mission
import com.nexishub.app.data.MissionStatus
import com.nexishub.app.data.OutgoingRequest
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.MissionRow
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.ServiceTile
import com.nexishub.app.ui.body
import com.nexishub.app.ui.rememberReduceMotion
import kotlinx.coroutines.delay

// Relecture tant que l'écran est ouvert

/** Lit l'écran, puis le relit toutes les `everyMs` tant qu'il est à l'écran
 * et que l'app est au premier plan : les devis, l'arrivée du prestataire et
 * les changements d'état apparaissent d'eux-mêmes. */
@Composable
fun LiveRefresh(everyMs: Long = 20_000L, load: suspend () -> Unit) {
    val app = LocalApp.current
    val state by LocalLifecycleOwner.current.lifecycle.currentStateAsState()
    val resumed = state.isAtLeast(Lifecycle.State.RESUMED)
    val latest by rememberUpdatedState(load)
    LaunchedEffect(app.revision, resumed) {
        latest()
        // Les captures de la CI restent fixes.
        if (!resumed || app.capture != null) return@LaunchedEffect
        while (true) {
            delay(everyMs)
            latest()
        }
    }
}

// Silhouettes de chargement

/** Lignes de missions pendant la première lecture : leur forme, grisée, qui
 * respire doucement (immobile avec « Supprimer les animations »). */
@Composable
fun MissionRowsPlaceholder(count: Int = 3, modifier: Modifier = Modifier) {
    val p = LocalPalette.current
    val reduceMotion = rememberReduceMotion()
    val pulse = rememberInfiniteTransition(label = "silhouette")
    val breathing by pulse.animateFloat(
        initialValue = 0.9f, targetValue = 0.45f,
        animationSpec = infiniteRepeatable(tween(900), RepeatMode.Reverse), label = "souffle",
    )
    val shade = p.line
    Column(modifier.alpha(if (reduceMotion) 0.8f else breathing).clearAndSetSemantics { }) {
        repeat(count) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                Box(Modifier.size(44.dp).background(shade, RoundedCornerShape(14.dp)))
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Box(Modifier.width(150.dp).height(14.dp).background(shade, RoundedCornerShape(7.dp)))
                    Box(Modifier.width(110.dp).height(11.dp).background(shade, RoundedCornerShape(6.dp)))
                    Box(Modifier.width(90.dp).height(11.dp).background(shade, RoundedCornerShape(6.dp)))
                }
            }
        }
    }
}

// Appui long sur une mission

/** Une mission de la liste. L'appui long ouvre ses raccourcis : l'écran qui
 * suit son état, et l'appel ou le message quand un prestataire est choisi.
 * La mission qui vient d'arriver au serveur est mise en avant un instant. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
fun MissionEntry(mission: Mission, highlighted: Boolean = false) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    var menu by remember { mutableStateOf(false) }
    val glow by animateColorAsState(if (highlighted) p.accent.copy(alpha = 0.10f) else Color.Transparent, tween(600), label = "nouvelle")
    Box {
        MissionRow(
            mission,
            Modifier.fillMaxWidth().background(glow)
                .combinedClickable(
                    role = Role.Button,
                    onLongClickLabel = app.t("missionOpen"),
                    // La vibration de l'appui long vient du système.
                    onLongClick = { menu = true },
                    onClick = { flow.open(mission, app) },
                )
                .padding(horizontal = 16.dp, vertical = 12.dp),
        )
        DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
            val (openKey, openIcon) = when (mission.status) {
                MissionStatus.QUOTED -> "compareQuotes" to Icons.Rounded.RequestQuote
                MissionStatus.DIAGNOSTIC_BOOKED, MissionStatus.DIAGNOSING -> "diagTitle" to Icons.Rounded.Search
                MissionStatus.CONFIRMED, MissionStatus.IN_PROGRESS, MissionStatus.AWAITING_CONFIRMATION ->
                    "trackTitle" to Icons.Rounded.LocationOn
                else -> "missionOpen" to Icons.AutoMirrored.Rounded.OpenInNew
            }
            DropdownMenuItem(
                text = { Text(app.t(openKey), style = body(15)) },
                leadingIcon = { Icon(openIcon, contentDescription = null) },
                onClick = { menu = false; flow.open(mission, app) },
            )
            if (mission.chosen != null && mission.isActive) {
                DropdownMenuItem(
                    text = { Text(app.t("callLabel"), style = body(15)) },
                    leadingIcon = { Icon(Icons.Rounded.Call, contentDescription = null) },
                    onClick = { menu = false; flow.comingSoon = app.t("callLabel") },
                )
                DropdownMenuItem(
                    text = { Text(app.t("messageLabel"), style = body(15)) },
                    leadingIcon = { Icon(Icons.AutoMirrored.Rounded.Chat, contentDescription = null) },
                    onClick = { menu = false; flow.comingSoon = app.t("messageLabel") },
                )
            }
        }
    }
}

// Demande qui part

/** La demande qui vient d'être envoyée, en tête des missions : quelques
 * secondes pour l'annuler, puis « Envoi… », ou « Reprendre » si elle n'est
 * pas partie. */
@Composable
fun OutgoingRow(outgoing: OutgoingRequest) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val draft = outgoing.draft
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        ServiceTile(draft.service, 44.dp)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(draft.specialty?.label(app.language) ?: draft.service.label(app.language), style = body(16, FontWeight.SemiBold, p.ink), maxLines = 1, overflow = TextOverflow.Ellipsis)
            when (val stage = outgoing.stage) {
                is OutgoingRequest.Stage.Waiting -> {
                    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
                    LaunchedEffect(stage) {
                        while (true) {
                            delay(250)
                            now = System.currentTimeMillis()
                        }
                    }
                    val max = (app.undoMillis / 1_000).toInt()
                    val left = ((stage.untilMs - now + 999) / 1_000).coerceIn(1L, max.toLong())
                    Text(
                        app.t("reqSendingIn", "seconds" to left.toString()), style = body(13, FontWeight.Medium, p.muted),
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
                OutgoingRequest.Stage.Sending -> Text(app.t("reqSending"), style = body(13, FontWeight.Medium, p.muted))
                is OutgoingRequest.Stage.Failed -> Text(
                    app.t(if (stage.refusal == "destination_outside_service_area") "reqOutsideArea" else "requestNotSent"),
                    style = body(13, FontWeight.Medium, Nexis.danger),
                )
            }
        }
        when (outgoing.stage) {
            is OutgoingRequest.Stage.Waiting -> OutlinedButton(
                onClick = { app.cancelOutgoing() },
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
            ) { Text(app.t("cancel"), style = body(14, FontWeight.SemiBold, p.accent)) }
            OutgoingRequest.Stage.Sending -> CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.5.dp, color = p.accent)
            is OutgoingRequest.Stage.Failed -> Button(
                onClick = { app.resumeFailed() },
                colors = ButtonDefaults.buttonColors(containerColor = p.accent, contentColor = Color.White),
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
            ) { Text(app.t("reqKeptResume"), style = body(14, FontWeight.SemiBold)) }
        }
    }
}
