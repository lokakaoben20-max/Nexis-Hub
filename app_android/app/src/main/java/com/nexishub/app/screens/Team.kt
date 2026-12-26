package com.nexishub.app.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.Computer
import androidx.compose.material.icons.rounded.QrCodeScanner
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.data.ConsoleCode
import com.nexishub.app.data.ConsoleComputer
import com.nexishub.app.data.ConsoleLoginRequest
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.SwitchName
import com.nexishub.app.data.TeamConfirmation
import com.nexishub.app.data.TeamDecision
import com.nexishub.app.data.TeamOutcome
import com.nexishub.app.ui.FlowLoading
import com.nexishub.app.ui.FlowScaffold
import com.nexishub.app.ui.InfoNote
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NoteKind
import com.nexishub.app.ui.OutlineButton
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.SectionTitle
import com.nexishub.app.ui.body
import com.nexishub.app.ui.clock
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.title
import java.time.Instant
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

// Espace équipe (admins NexisHub), ouvert depuis le Profil. La console
// d'équipe travaille sur l'ordinateur ; ce téléphone l'ouvre (code scanné)
// et confirme chacune de ses décisions d'argent, en choisissant le nombre
// affiché sur l'ordinateur, après le code NexisHub ou l'empreinte.

/** Texte d'un refus du serveur sur les écrans de l'équipe. */
private fun AppModel.teamRefusal(code: String): String = when (code) {
    "wrong_number" -> t("teamWrongNumber")
    "confirmation_closed", "confirmation_not_found" -> t("teamExpired")
    "console_login_expired", "console_login_not_found" -> t("teamLinkExpired")
    "device_not_attested" -> t("teamNotVerified")
    "new_device_locked" -> t("teamNewDevice")
    else -> t("actionFailed")
}

@Composable
fun TeamScreen() {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var confirmations by remember { mutableStateOf<List<TeamConfirmation>?>(null) }
    var computers by remember { mutableStateOf(emptyList<ConsoleComputer>()) }
    var linking by remember { mutableStateOf<ConsoleLoginRequest?>(null) }
    var opened by remember { mutableStateOf<TeamConfirmation?>(null) }
    var busy by remember { mutableStateOf(false) }

    // Relu toutes les 3 secondes tant que l'écran est ouvert : une décision
    // préparée sur l'ordinateur apparaît ici sans rien toucher.
    LaunchedEffect(app.revision) {
        while (true) {
            confirmations = attempt { app.repository.teamConfirmations() } ?: confirmations ?: emptyList()
            computers = attempt { app.repository.consoleComputers() } ?: computers
            delay(3_000)
        }
    }

    linking?.let { request ->
        LinkComputer(request) {
            linking = null
            app.dataChanged()
        }
        return
    }
    opened?.let { confirmation ->
        ConfirmDecision(confirmation) {
            opened = null
            app.dataChanged()
        }
        return
    }
    val waiting = confirmations ?: return FlowLoading(app.t("teamSpace"))

    fun scan() {
        val options = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
        GmsBarcodeScanning.getClient(context, options).startScan()
            .addOnSuccessListener { barcode ->
                val code = ConsoleCode.parse(barcode.rawValue)
                if (code == null) {
                    flow.say(app.t("teamScanWrong"))
                    return@addOnSuccessListener
                }
                busy = true
                scope.launch {
                    try {
                        linking = app.repository.lookConsoleLogin(code)
                    } catch (cancel: CancellationException) {
                        throw cancel
                    } catch (refusal: NexisRefusal) {
                        flow.say(app.teamRefusal(refusal.code))
                    } catch (_: Exception) {
                        flow.say(app.t("actionFailed"))
                    } finally {
                        busy = false
                    }
                }
            }
            .addOnFailureListener { flow.say(app.t("actionFailed")) }
    }

    FlowScaffold(app.t("teamSpace"), onBack = flow::back) {
        SectionTitle(app.t("teamWaiting"))
        if (waiting.isEmpty()) {
            Text(app.t("teamNothingWaiting"), style = body(15, color = p.muted))
        } else {
            Column(Modifier.fillMaxWidth().nexisCard(p)) {
                waiting.forEachIndexed { index, confirmation ->
                    Row(
                        Modifier.fillMaxWidth().heightIn(min = 56.dp)
                            .clickable(role = Role.Button) { opened = confirmation }
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Icon(Icons.Rounded.Shield, contentDescription = null, tint = p.accent)
                        Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                            Text(app.decisionTitle(confirmation.decision), style = body(15, FontWeight.SemiBold, p.ink))
                            confirmation.browser?.let { Text(it, style = body(13, color = p.muted)) }
                        }
                        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.muted)
                    }
                    if (index < waiting.lastIndex) HorizontalDivider(Modifier.padding(start = 16.dp), color = p.line)
                }
            }
        }

        SectionTitle(app.t("teamConnect"))
        Text(app.t("teamConnectHint"), style = body(15, color = p.muted))
        OutlineButton(app.t("teamConnect"), ::scan, enabled = !busy, icon = Icons.Rounded.QrCodeScanner)

        SectionTitle(app.t("teamComputers"))
        if (computers.isEmpty()) {
            Text(app.t("teamNoComputer"), style = body(15, color = p.muted))
        }
        computers.forEach { computer ->
            Column(Modifier.fillMaxWidth().nexisCard(p).padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(44.dp).background(p.soft, RoundedCornerShape(13.dp)), contentAlignment = Alignment.Center) {
                        Icon(Icons.Rounded.Computer, contentDescription = null, tint = p.softInk, modifier = Modifier.size(22.dp))
                    }
                    Column(Modifier.weight(1f).padding(start = 12.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                        Text(computer.browser, style = body(15, FontWeight.Bold, p.ink))
                        Text(app.t("teamComputerUntil", "time" to app.clock(computer.closesAt)), style = body(13, color = p.muted))
                        Text(
                            app.t(if (computer.confirmsHere) "teamConfirmsHere" else "teamConfirmsElsewhere"),
                            style = body(13, color = p.muted),
                        )
                    }
                }
                OutlineButton(app.t("teamDisconnect"), enabled = !busy, onClick = {
                    busy = true
                    scope.launch {
                        try {
                            app.repository.closeConsole(computer.id)
                            computers = computers.filter { it.id != computer.id }
                            flow.say(app.t("teamDisconnected"))
                        } catch (cancel: CancellationException) {
                            throw cancel
                        } catch (_: Exception) {
                            flow.say(app.t("actionFailed"))
                        } finally {
                            busy = false
                        }
                    }
                })
            }
        }
    }
}

/** Titre d'une décision, tel que le téléphone la présente. */
private fun AppModel.decisionTitle(decision: TeamDecision): String = when (decision) {
    is TeamDecision.Payout -> t(if (decision.approve) "teamPayoutApprove" else "teamPayoutReject", "name" to decision.name)
    is TeamDecision.Dispute -> when (decision.decision) {
        "refund" -> t("teamDisputeRefund", "name" to decision.client)
        "release" -> t("teamDisputeRelease", "name" to decision.provider)
        else -> t("teamDisputeSplit", "mission" to missionLabel(decision.missionId))
    }
    is TeamDecision.Mismatch -> if (decision.toWallet || decision.missionId == null) {
        t("teamMismatchWallet", "name" to decision.client)
    } else {
        t("teamMismatchPay", "mission" to missionLabel(decision.missionId))
    }
    is TeamDecision.SwitchOpen -> t(
        when (decision.name) {
            SwitchName.COLLECTIONS -> "teamSwitchOpenCollections"
            SwitchName.PAYOUTS -> "teamSwitchOpenPayouts"
            SwitchName.SERVICE -> "teamSwitchOpenService"
        }
    )
    is TeamDecision.Rate -> t("teamRateTitle", "rate" to decision.new.formatted(language))
    is TeamDecision.HeldDiagnostic ->
        if (decision.refund) t("teamDisputeRefund", "name" to decision.client)
        else t("teamDisputeRelease", "name" to decision.provider)
    TeamDecision.Unavailable -> t("teamUnavailable")
}

private fun missionLabel(id: Int): String = "NXH-%04d".format(id)

/** Lignes « libellé · valeur » de la décision. */
private fun AppModel.decisionRows(decision: TeamDecision): List<Pair<String, String>> = when (decision) {
    is TeamDecision.Payout -> listOfNotNull(
        decision.net?.let { t("teamRowSend") to money(it) },
        t("teamRowTo") to "${decision.operator} ${decision.phone}".trim(),
        decision.reason?.takeIf { it.isNotBlank() }?.let { t("teamRowReason") to it },
    )
    is TeamDecision.Dispute -> listOfNotNull(
        t("teamRowMission") to missionLabel(decision.missionId),
        t("teamRowClient") to decision.client,
        t("teamRowProvider") to decision.provider,
        decision.paid?.let { t("teamRowPaid") to money(it) },
        when (decision.decision) {
            "release" -> decision.providerShare?.let { t("teamRowShare") to money(it) }
            "split" -> decision.percentage?.let { t("teamRowShare") to "$it %" }
            else -> null
        },
    )
    is TeamDecision.Mismatch -> listOfNotNull(
        t("teamRowClient") to decision.client,
        decision.asked?.let { t("teamRowAsked") to money(it) },
        decision.received?.let { t("teamRowReceived") to money(it) },
        decision.from.takeIf { it.isNotBlank() }?.let { t("teamRowFrom") to it },
    )
    is TeamDecision.SwitchOpen -> listOf(t("teamRowReason") to decision.reason)
    is TeamDecision.Rate -> listOf(
        t("teamRowRateNew") to decision.new.formatted(language),
        t("teamRowRateCurrent") to (decision.current?.formatted(language) ?: t("teamRateNone")),
        t("teamRowReason") to decision.reason,
    )
    is TeamDecision.HeldDiagnostic -> listOf(
        t("teamRowMission") to missionLabel(decision.missionId),
        t("teamRowClient") to decision.client,
        t("teamRowProvider") to decision.provider,
        t("teamRowHeld") to money(decision.amount),
    )
    TeamDecision.Unavailable -> emptyList()
}

@Composable
private fun Rows(rows: List<Pair<String, String>>) {
    val p = LocalPalette.current
    Column(Modifier.fillMaxWidth().nexisCard(p, radius = 16.dp).padding(horizontal = 16.dp, vertical = 4.dp)) {
        rows.forEachIndexed { index, (label, value) ->
            Row(Modifier.fillMaxWidth().padding(vertical = 11.dp).semantics(mergeDescendants = true) { }) {
                Text(label, style = body(14, color = p.muted), modifier = Modifier.weight(1f))
                Text(value, style = body(14, FontWeight.SemiBold, p.ink), textAlign = TextAlign.End, modifier = Modifier.weight(1.4f))
            }
            if (index < rows.lastIndex) HorizontalDivider(color = p.line)
        }
    }
}

// Connecter un ordinateur

@Composable
private fun LinkComputer(request: ConsoleLoginRequest, onDone: () -> Unit) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var busy by remember { mutableStateOf(false) }

    fun cancel() {
        // L'ordinateur voit tout de suite « refusé ». Sans réseau, le code
        // expire seul en deux minutes.
        scope.launch { runCatching { app.repository.refuseConsoleLogin(request.code) } }
        onDone()
    }

    FlowScaffold(app.t("teamSpace"), onBack = ::cancel, bottom = {
        PrimaryButton(app.t("teamLinkConfirm"), loading = busy, onClick = {
            busy = true
            scope.launch {
                try {
                    if (app.confirmMoneyOut(app.t("teamLinkGate"))) {
                        app.repository.approveConsoleLogin(request.code)
                        flow.say(app.t("teamLinked"))
                        onDone()
                    }
                } catch (cancel: CancellationException) {
                    throw cancel
                } catch (refusal: NexisRefusal) {
                    flow.say(app.teamRefusal(refusal.code))
                    onDone()
                } catch (_: Exception) {
                    flow.say(app.t("actionFailed"))
                } finally {
                    busy = false
                }
            }
        })
        TextButton(onClick = ::cancel, enabled = !busy, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(app.t("cancel"), style = body(16, FontWeight.SemiBold, p.accent))
        }
    }) {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Box(Modifier.padding(top = 12.dp).size(72.dp).background(p.soft, RoundedCornerShape(22.dp)), contentAlignment = Alignment.Center) {
                Icon(Icons.Rounded.Computer, contentDescription = null, tint = p.accent, modifier = Modifier.size(36.dp))
            }
            Text(
                app.t("teamLinkTitle"), style = title(22, color = p.ink), textAlign = TextAlign.Center,
                modifier = Modifier.semantics { heading() },
            )
            Rows(listOf(
                app.t("teamLinkBrowser") to request.browser,
                app.t("teamLinkDuration") to app.t("teamLinkHours", "hours" to request.sessionHours.toString()),
            ))
            Text(app.t("teamLinkText"), style = body(14, color = p.muted), textAlign = TextAlign.Center)
        }
    }
}

// Confirmer une décision de la console

@Composable
private fun ConfirmDecision(confirmation: TeamConfirmation, onDone: () -> Unit) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var picked by remember(confirmation.id) { mutableStateOf<Int?>(null) }
    var busy by remember { mutableStateOf(false) }
    val available = confirmation.decision != TeamDecision.Unavailable

    // Deux minutes au plus : passé ce délai, l'ordinateur doit recommencer.
    LaunchedEffect(confirmation.id) {
        while (Instant.now().isBefore(confirmation.expiresAt)) delay(1_000)
        if (!busy) {
            flow.say(app.t("teamExpired"))
            onDone()
        }
    }

    fun refuse() {
        busy = true
        scope.launch {
            try {
                app.repository.refuseTeamDecision(confirmation.id)
                flow.say(app.t("teamRefused"))
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (refusal: NexisRefusal) {
                flow.say(app.teamRefusal(refusal.code))
            } catch (_: Exception) {
                flow.say(app.t("actionFailed"))
            } finally {
                busy = false
                onDone()
            }
        }
    }

    fun confirm() {
        val number = picked
        if (number == null) {
            flow.say(app.t("teamPickNumber"))
            return
        }
        busy = true
        scope.launch {
            try {
                if (!app.confirmMoneyOut(app.t("teamConfirmGate"))) return@launch
                when (app.repository.confirmTeamDecision(confirmation.id, number)) {
                    TeamOutcome.Done -> flow.say(app.t("teamDone"))
                    is TeamOutcome.Failed -> flow.say(app.t("teamFailed"))
                }
                onDone()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (refusal: NexisRefusal) {
                flow.say(app.teamRefusal(refusal.code))
                onDone()
            } catch (_: Exception) {
                flow.say(app.t("actionFailed"))
            } finally {
                busy = false
            }
        }
    }

    FlowScaffold(app.t("teamSpace"), onBack = onDone, bottom = {
        if (available) PrimaryButton(app.t("teamConfirm"), onClick = ::confirm, loading = busy, enabled = picked != null)
        TextButton(onClick = ::refuse, enabled = !busy, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(app.t("teamRefuse"), style = body(16, FontWeight.SemiBold, Nexis.danger))
        }
    }) {
        Column(
            Modifier.fillMaxWidth()
                .background(Brush.linearGradient(listOf(Color(0xFF0E3A78), Color(0xFF021937))), RoundedCornerShape(20.dp))
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.Shield, contentDescription = null, tint = Color(0xFF7FD3A1), modifier = Modifier.size(16.dp))
                Text(app.t("teamFromConsole"), style = body(13, color = Color(0xFFB7C6DE)), modifier = Modifier.padding(start = 8.dp))
            }
            Text(
                app.decisionTitle(confirmation.decision), style = title(22, color = Color.White),
                modifier = Modifier.semantics { heading() },
            )
        }
        val rows = app.decisionRows(confirmation.decision) +
            listOfNotNull(confirmation.browser?.let { app.t("teamRowFrom") to it })
        if (rows.isNotEmpty()) Rows(rows)
        if (available) {
            Text(app.t("teamWhichNumber"), style = body(15, FontWeight.SemiBold, p.ink))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                confirmation.choices.forEach { number ->
                    val chosen = picked == number
                    Box(
                        Modifier.weight(1f).heightIn(min = 72.dp).clip(RoundedCornerShape(16.dp))
                            .background(if (chosen) p.soft else p.surface, RoundedCornerShape(16.dp))
                            .border(
                                BorderStroke(if (chosen) 2.dp else 1.dp, if (chosen) Nexis.brand else p.line),
                                RoundedCornerShape(16.dp),
                            )
                            .semantics { selected = chosen }
                            .clickable(role = Role.RadioButton, enabled = !busy) { picked = number },
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(number.toString(), style = title(26, FontWeight.Bold, p.ink))
                    }
                }
            }
            InfoNote(app.t("teamNotThere"), NoteKind.DANGER, Icons.Rounded.Shield)
        }
    }
}
