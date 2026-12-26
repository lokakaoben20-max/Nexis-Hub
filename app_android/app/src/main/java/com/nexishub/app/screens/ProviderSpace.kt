package com.nexishub.app.screens

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.slideInVertically
import androidx.compose.material.icons.rounded.AddCircle
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.Inventory2
import androidx.compose.material3.IconButton
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateListOf
import com.nexishub.app.data.QuoteDraft
import com.nexishub.app.data.QuoteDraftLine
import com.nexishub.app.data.QuotePreview
import com.nexishub.app.data.QuoteRules
import androidx.activity.compose.BackHandler
import androidx.compose.ui.graphics.SolidColor
import com.nexishub.app.ui.NexisSound
import com.nexishub.app.ui.rememberGeste
import com.nexishub.app.ui.BulleIcone
import com.nexishub.app.ui.Bulle
import androidx.compose.runtime.mutableIntStateOf
import com.nexishub.app.data.NotificationPage
import com.nexishub.app.data.AppFeature
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Badge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Chat
import androidx.compose.material.icons.rounded.ArrowDropDown
import androidx.compose.material.icons.rounded.CalendarToday
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.NearMe
import androidx.compose.material.icons.rounded.Phone
import androidx.compose.material.icons.rounded.Place
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.material3.TimePicker
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberTimePickerState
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
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.data.Currency
import com.nexishub.app.data.DiagnosticRules
import com.nexishub.app.data.Money
import com.nexishub.app.data.PaymentState
import com.nexishub.app.data.PresenceResult
import com.nexishub.app.data.Profile
import com.nexishub.app.data.ProviderHome
import com.nexishub.app.data.ProviderJob
import com.nexishub.app.data.ProviderRequest
import com.nexishub.app.data.ProviderStep
import com.nexishub.app.ui.CodePhase
import com.nexishub.app.ui.ConfirmedBadge
import com.nexishub.app.ui.DoneBar
import com.nexishub.app.ui.AmountPill
import com.nexishub.app.ui.NexisSwitch
import com.nexishub.app.ui.NexisChoix
import com.nexishub.app.ui.Illustration
import com.nexishub.app.ui.IllustrationImage
import com.nexishub.app.ui.FlowLoading
import com.nexishub.app.ui.FlowScaffold
import com.nexishub.app.ui.HoldToConfirmButton
import com.nexishub.app.ui.InfoNote
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisMotion
import com.nexishub.app.ui.NoteKind
import com.nexishub.app.ui.OutlineButton
import com.nexishub.app.ui.PaymentPill
import com.nexishub.app.ui.PersonHeader
import com.nexishub.app.ui.PhotoSlot
import com.nexishub.app.ui.Pill
import com.nexishub.app.ui.PillTone
import com.nexishub.app.ui.PresenceCodeBoxes
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.RoundIconButton
import com.nexishub.app.ui.SectionTitle
import com.nexishub.app.ui.ServiceTile
import com.nexishub.app.ui.StepItem
import com.nexishub.app.ui.StepList
import com.nexishub.app.ui.StepState
import com.nexishub.app.ui.body
import com.nexishub.app.ui.clock
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.pick
import com.nexishub.app.ui.slot
import com.nexishub.app.ui.title
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZoneOffset
import kotlinx.coroutines.delay

// Espace prestataire, repris des écrans Flutter
// (app_mobile/lib/screens/provider) : accueil « En service », demandes,
// envoi d'un devis et déroulé d'une mission payée.

// Prix tapé

object PriceInput {
    private val francs = Regex("^\\d{1,9}$")
    private val dollars = Regex("^(\\d{1,7})(?:\\.(\\d{1,2}))?$")

    /** Lit le prix tapé : des francs entiers, ou des dollars avec au plus
     * deux décimales. Rien de lisible ou zéro : pas de prix. Même règle que
     * l'app Flutter (`parsePrice`) ; le serveur revérifie. */
    fun parse(text: String, currency: Currency): Money? {
        val clean = text.filterNot { it.isWhitespace() }.replace(',', '.')
        if (clean.isEmpty()) return null
        return when (currency) {
            Currency.CDF -> {
                if (!francs.matches(clean)) return null
                val value = clean.toLong()
                if (value > 0) Money(value, Currency.CDF) else null
            }
            Currency.USD -> {
                val match = dollars.matchEntire(clean) ?: return null
                val cents = match.groupValues[1].toLong() * 100 + match.groupValues[2].padEnd(2, '0').toLong()
                if (cents > 0) Money(cents, Currency.USD) else null
            }
        }
    }

    /** Ce que le champ garde pendant la frappe : les francs groupés par
     * milliers (« 25 000 »), les dollars avec leur virgule. */
    fun typed(text: String, currency: Currency): String = when (currency) {
        Currency.CDF -> {
            val digits = text.filter { it in '0'..'9' }.take(9)
            buildString {
                digits.forEachIndexed { index, digit ->
                    if (index > 0 && (digits.length - index) % 3 == 0) append(' ')
                    append(digit)
                }
            }
        }
        Currency.USD -> text.filter { it in '0'..'9' || it == '.' || it == ',' }.take(10)
    }
}

// Client / Prestataire

/** Passe de l'espace client à l'espace prestataire (même compte). */
@Composable
fun SpaceSwitch() {
    val app = LocalApp.current
    NexisChoix(listOf(false to app.t("spaceClient"), true to app.t("spaceProvider")), app.providerSpace) { value -> app.providerSpace = value }
}

/** « Limete et Gombe », « Limete, Gombe et Ngaliema ». */
fun AppModel.communesList(communes: List<String>): String = when (communes.size) {
    0 -> ""
    1 -> communes.first()
    else -> t("andList", "head" to communes.dropLast(1).joinToString(", "), "last" to communes.last())
}

fun AppModel.requestAge(at: Instant): String {
    val minutes = Duration.between(at, Instant.now()).toMinutes().coerceAtLeast(0)
    return if (minutes < 60) t("minutesAgo", "count" to minutes.toString()) else t("hoursAgo", "count" to (minutes / 60).toString())
}

fun AppModel.jobStatus(job: ProviderJob): String {
    val name = job.clientFirstName
    return when {
        job.diagnostic != null && ProviderStep.FINISHED in job.steps -> t("diagJobSent")
        job.diagnostic != null && ProviderStep.ARRIVED in job.steps -> t("diagJobReport")
        job.diagnostic != null && ProviderStep.LEFT_HOME !in job.steps -> t("diagJobToDo")
        job.releasedAt != null -> t("jobReleasedTitle")
        ProviderStep.FINISHED in job.steps -> t("jobWaitingClient", "name" to name)
        ProviderStep.ARRIVED in job.steps -> t("jobOnSite")
        job.arrivalSignaled -> t("jobArrivalPending", "name" to name)
        ProviderStep.LEFT_HOME in job.steps -> t("jobOnTheWay")
        else -> t("jobToStart")
    }
}

// 11. Accueil prestataire

@Composable
fun ProviderHomeTab(onTab: (Int) -> Unit) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var home by remember { mutableStateOf<ProviderHome?>(null) }
    var profile by remember { mutableStateOf<Profile?>(null) }
    var saving by remember { mutableStateOf(false) }
    var notifications by remember { mutableStateOf(NotificationPage.EMPTY) }
    var showNotifications by remember { mutableStateOf(false) }
    LaunchedEffect(app.revision) {
        app.resumeServiceIfPauseEnded()
        home = attempt { app.repository.providerHome() }
        profile = attempt { app.repository.profile() }
        if (app.has(AppFeature.BELL)) notifications = attempt { app.repository.notifications() } ?: notifications
    }
    val greeting = profile?.let {
        app.t(if (LocalTime.now().hour < 12) "helloHome" else "eveningHome", "name" to it.firstName)
    } ?: "NexisHub"
    var pausing by remember { mutableStateOf(false) }
    // La pause s'ouvre depuis la roue (« Faire une pause »).
    LaunchedEffect(app.servicePauseOpen) { if (app.servicePauseOpen) { app.servicePauseOpen = false; pausing = true } }
    // Le signe « En service » à la place de l'interrupteur (choix de Ben du
    // 2026-12-23) : il ouvre la fenêtre de pause.
    TabScaffold(
        greeting,
        actions = {
            // La cloche, comme sur l'accueil du client (choix de Ben du 2026-12-25).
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
            ProfileSwitchAvatar(
                serviceDot = home?.let {
                    when {
                        it.inService -> Nexis.ok
                        app.servicePausedUntil != null -> Nexis.wait
                        else -> Color(0xFFA9B3C2)
                    }
                },
            )
        },
        flat = true,
    ) { padding ->
        val shown = home
        LazyColumn(
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = padding.calculateTopPadding(), bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (shown == null) return@LazyColumn
            item { ProviderMoneyCard(shown) }
            item {
                Row(Modifier.fillMaxWidth().padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(app.t("newRequests"), style = title(18, color = p.ink), modifier = Modifier.weight(1f))
                    TextButton(onClick = { onTab(1) }) { Text(app.t("seeAll"), style = body(14, FontWeight.SemiBold, p.accent)) }
                }
            }
            when {
                !shown.inService -> item { InfoNote(app.t("offServiceHint")) }
                shown.requests.isEmpty() -> item { EmptyLine(app.t("noRequests")) }
                else -> items(shown.requests, key = { "r${it.missionId}" }) { RequestCard(it) }
            }
            if (shown.jobs.isNotEmpty()) {
                item { Text(app.t("jobsInProgress"), style = title(18, color = p.ink), modifier = Modifier.padding(top = 6.dp)) }
                items(shown.jobs, key = { "j${it.missionId}" }) { JobCard(it) }
            }
        }
    }
    if (pausing) {
        ServicePauseSheet(
            inService = home?.inService ?: true,
            communes = home?.communes.orEmpty(),
            onDismiss = { pausing = false },
            onSettings = {
                app.requestedTab = 3
                app.settingsOpen = true
            },
        )
    }
    if (showNotifications) {
        NotificationsSheet(notifications, onChange = { notifications = it }) { showNotifications = false }
    }
}

@Composable
private fun ProviderMoneyCard(home: ProviderHome) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val gold = Color.White
    // Solde sur la carte bleu Nexis, comme le client (maquette « Nexis en bleu »,
    // choix de Ben du 2026-12-25).
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Nexis.brandGradient)
            .padding(16.dp).semantics(mergeDescendants = true) { },
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Text(
            "${app.t("available")} · ${if (home.available.currency == Currency.CDF) "FC" else "USD"}",
            style = body(13, color = Color.White.copy(alpha = 0.85f)),
        )
        Text(if (app.amountsHidden) "•••" else app.money(home.available), style = title(30, color = Color.White), maxLines = 1)
        Row(
            Modifier.padding(top = 6.dp).fillMaxWidth().clip(RoundedCornerShape(12.dp))
                .background(Color.White.copy(alpha = 0.16f))
                .padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Rounded.Lock, contentDescription = null, tint = gold, modifier = Modifier.size(16.dp))
            Spacer(Modifier.width(8.dp))
            Text(
                app.t("securedUntilConfirm", "amount" to (if (app.amountsHidden) "•••" else app.money(home.secured))),
                style = body(13, FontWeight.SemiBold, gold),
            )
        }
    }
}

@Composable
private fun EmptyLine(text: String) {
    val p = LocalPalette.current
    Text(text, style = body(15, color = p.muted), textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().padding(16.dp))
}

// Missions côté prestataire

@Composable
fun ProviderMissionsTab() {
    val app = LocalApp.current
    val p = LocalPalette.current
    var home by remember { mutableStateOf<ProviderHome?>(null) }
    LaunchedEffect(app.revision) { home = attempt { app.repository.providerHome() } }
    TabScaffold(app.t("myMissions")) { padding ->
        val shown = home
        LazyColumn(
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = padding.calculateTopPadding(), bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (shown == null) return@LazyColumn
            if (shown.jobs.isEmpty() && shown.requests.isEmpty()) {
                item {
                    Box(Modifier.fillMaxWidth().padding(top = 8.dp), contentAlignment = Alignment.Center) {
                        IllustrationImage(Illustration.RIEN_ICI, 170.dp)
                    }
                }
            }
            item { Text(app.t("jobsInProgress"), style = title(18, color = p.ink)) }
            if (shown.jobs.isEmpty()) item { EmptyLine(app.t("noMissions")) }
            items(shown.jobs, key = { "j${it.missionId}" }) { JobCard(it) }
            item { Text(app.t("newRequests"), style = title(18, color = p.ink), modifier = Modifier.padding(top = 6.dp)) }
            if (shown.requests.isEmpty()) item { EmptyLine(app.t("noRequests")) }
            items(shown.requests, key = { "r${it.missionId}" }) { RequestCard(it) }
        }
    }
}

// Cartes

/** Une demande de client : « Nouveau » et le bouton « Envoyer un devis » les
 * dix premières minutes, l'âge ensuite. */
@Composable
private fun RequestCard(request: ProviderRequest) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val fresh = Duration.between(request.receivedAt, Instant.now()).toMinutes() < 10 && !request.quoted
    Column(
        Modifier.fillMaxWidth().nexisCard(p)
            .clickable(enabled = !request.quoted && !request.waitsForClient, role = Role.Button) { flow.push(request.nextRoute) }
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            ServiceTile(request.service, 44.dp)
            Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                Text(
                    "${request.service.label(app.language)} · ${request.commune}",
                    style = body(15, FontWeight.Bold, p.ink), maxLines = 1, overflow = TextOverflow.Ellipsis,
                )
                Text(request.summary, style = body(13, color = p.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            when {
                request.quoted -> Pill(PillTone.OK, app.t("quoteSentPill"), Icons.Rounded.Check)
                request.waitsForClient -> Pill(PillTone.OK, app.t("diagProposed"), Icons.Rounded.Check)
                // Nouveau : un petit point rouge, sans le mot (choix de Ben du 2026-12-25).
                fresh -> {
                    val label = app.t("newPill")
                    Box(Modifier.size(12.dp).background(Nexis.danger, CircleShape).semantics { contentDescription = label })
                }
                else -> Pill(PillTone.WAIT, app.requestAge(request.receivedAt), Icons.Rounded.Schedule)
            }
        }
        if (request.diagnostic != null) {
            if (!request.quoted && !request.waitsForClient) DiagnosticRequestButtons(request)
        } else if (fresh) {
            PrimaryButton(app.t("sendAQuote"), { flow.push(MissionRoute.SendQuote(request.missionId)) })
        }
        if (request.quoted && request.sentQuote != null) {
            OutlineButton(app.t("quoteRevise"), { flow.push(MissionRoute.SendQuote(request.missionId)) })
        }
    }
}

/** Une mission payée, côté prestataire : où elle en est. */
@Composable
private fun JobCard(job: ProviderJob) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    Row(
        Modifier.fillMaxWidth().nexisCard(p).clickable(role = Role.Button) { flow.push(MissionRoute.Job(job.missionId)) }.padding(6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        // Le prix dans un bloc bleu plein à gauche, comme Winix (choix de Ben du 2026-12-25).
        Box(
            Modifier.widthIn(min = 92.dp).height(46.dp).clip(RoundedCornerShape(10.dp)).background(Nexis.brand)
                .padding(horizontal = 10.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                when {
                    // Diagnostic à faire : son prix (ou « Offert »), pas celui d'un travail.
                    job.diagnostic != null && job.diagnostic.fee == null -> app.t("diagFree")
                    app.amountsHidden -> "•••"
                    job.diagnostic != null -> app.money(job.diagnostic.fee!!)
                    else -> app.money(job.amount)
                },
                style = body(14, FontWeight.ExtraBold, Color.White), maxLines = 1,
            )
        }
        Spacer(Modifier.width(10.dp))
        ServiceTile(job.service, 38.dp)
        Column(Modifier.weight(1f).padding(horizontal = 10.dp)) {
            Text(
                "${job.service.label(app.language)} · ${job.commune}",
                style = body(15, FontWeight.Bold, p.ink), maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
            Text(app.jobStatus(job), style = body(13, FontWeight.Medium, p.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

// 12. Envoyer un devis

@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
fun SendQuoteScreen(missionId: Int) {
    MoneyScreen { SendQuoteScreenContent(missionId) }
}

/** Capture de la CI : l'écran « Vérifiez votre devis », trois lignes déjà
 * tapées. */
const val QUOTE_CHECK_CAPTURE = "quote-check"

/** Une ligne en cours de saisie : textes tels que tapés. */
private data class LineInput(val id: Long, val description: String = "", val quantity: String = "", val price: String = "")

/** Le prix tel qu'on le tape : « 18000 », « 12,5 ». */
private fun plainPrice(money: Money): String = when (money.currency) {
    Currency.CDF -> money.minorUnits.toString()
    Currency.USD -> {
        val cents = money.minorUnits % 100
        if (cents == 0L) (money.minorUnits / 100).toString()
        else "${money.minorUnits / 100},${cents.toString().padStart(2, '0')}"
    }
}

/** Créer ou corriger un devis en lignes, puis le vérifier avec le serveur
 * avant de l'envoyer. L'app n'additionne jamais : « Vérifier le devis »
 * demande les totaux, la commission et le net au serveur. */
@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
private fun SendQuoteScreenContent(missionId: Int) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var request by remember { mutableStateOf<ProviderRequest?>(null) }
    var nextId by remember { mutableStateOf(1L) }
    val lines = remember { mutableStateListOf(LineInput(0)) }
    var currency by remember { mutableStateOf(Currency.CDF) }
    var currencyMenu by remember { mutableStateOf(false) }
    var slot by remember { mutableStateOf<Instant?>(null) }
    var custom by remember { mutableStateOf<Instant?>(null) }
    var pickingDay by remember { mutableStateOf(false) }
    var pickedDay by remember { mutableStateOf<LocalDate?>(null) }
    var busy by remember { mutableStateOf(false) }
    /** Le devis calculé par le serveur : l'écran passe en « Vérifiez ». */
    var preview by remember { mutableStateOf<QuotePreview?>(null) }
    /** Le devis envoyé a déjà rempli les champs (correction). */
    var filled by remember { mutableStateOf(false) }
    /** Le constat, demandé avec le premier devis après un diagnostic. */
    var findings by remember { mutableStateOf("") }

    fun draftLines(): List<QuoteDraftLine>? {
        val out = lines.map { line ->
            val description = line.description.trim()
            if (description.length !in QuoteRules.DESCRIPTION_LENGTH) return null
            val quantity = QuantityInput.parse(line.quantity) ?: return null
            val price = PriceInput.parse(line.price, currency) ?: return null
            QuoteDraftLine(description, quantity.hundredths, price)
        }
        return out.ifEmpty { null }
    }

    fun draft(): QuoteDraft? {
        val drafted = draftLines() ?: return null
        val chosen = slot ?: return null
        val report = if (request?.diagnostic?.needsFindings == true) DiagnosticRules.findings(findings) ?: return null else null
        return QuoteDraft(currency, drafted, chosen, report)
    }

    /** « Vérifier le devis » : le serveur calcule, l'app montre. */
    fun check() {
        val current = draft() ?: return
        busy = true
        scope.launch {
            try {
                preview = app.repository.previewQuote(missionId, current)
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (_: Exception) {
                flow.say(app.t("quoteCheckFailed"))
            }
            busy = false
        }
    }

    LaunchedEffect(app.revision) {
        if (busy) return@LaunchedEffect
        val read = attempt { app.repository.providerRequest(missionId) } ?: return@LaunchedEffect
        request = read
        if (filled) return@LaunchedEffect
        filled = true
        val sent = read.sentQuote
        if (sent != null) {
            // Une correction repart du devis envoyé.
            currency = sent.draft.currency
            lines.clear()
            sent.draft.lines.forEach { line ->
                lines.add(LineInput(nextId++, line.description, QuantityInput.field(line.quantityHundredths, app.language),
                    PriceInput.typed(plainPrice(line.unitPrice), line.unitPrice.currency)))
            }
            if (sent.draft.slot !in read.slotChoices) custom = sent.draft.slot
            slot = sent.draft.slot
        } else if (app.capture == QUOTE_CHECK_CAPTURE) {
            lines.clear()
            lines.add(LineInput(nextId++, "Main d'œuvre, 3 pièces", price = "18 000"))
            lines.add(LineInput(nextId++, "Produits d'entretien", quantity = "2", price = "2 500"))
            lines.add(LineInput(nextId++, "Déplacement", price = "2 000"))
            slot = read.slotChoices.firstOrNull()
            check()
        } else if (app.capture == DIAGNOSTIC_FINDINGS_CAPTURE) {
            findings = "Le disjoncteur du salon est grillé et deux prises ont chauffé. Il faut les remplacer et refaire le raccord."
        }
    }
    val shown = request ?: return FlowLoading(app.t("sendAQuote"))
    val revising = shown.sentQuote != null
    val reviewed = preview
    // Le retour du téléphone ramène de « Vérifiez » aux lignes, sans quitter.
    BackHandler(enabled = reviewed != null && !busy) { preview = null }
    val subtitle = "${shown.service.label(app.language)} · ${shown.commune}"
    if (reviewed != null) {
        FlowScaffold(
            app.t("quoteCheckTitle"), onBack = { preview = null }, subtitle = subtitle,
            bottom = {
                PrimaryButton(app.t(if (revising) "quoteSendRevision" else "sendTheQuote"), {
                    val current = draft() ?: return@PrimaryButton
                    busy = true
                    scope.launch {
                        try {
                            if (revising) app.repository.reviseQuote(missionId, current)
                            else app.repository.sendQuote(missionId, current)
                            app.dataChanged()
                            flow.back()
                            flow.say(app.t(if (revising) "quoteRevisedToast" else "quoteSentToast"))
                        } catch (cancel: CancellationException) {
                            throw cancel
                        } catch (_: Exception) {
                            busy = false
                            flow.say(app.t("quoteFailed"))
                        }
                    }
                }, loading = busy)
                OutlineButton(app.t("quoteEdit"), { preview = null }, enabled = !busy)
            },
        ) {
            if (shown.diagnostic?.needsFindings == true) FindingsCard(app.t("diagWrite"), DiagnosticRules.findings(findings).orEmpty())
            Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp)) {
                QuoteLinesList(reviewed.lines, reviewed.total, totalLabel = app.t("quoteTotalClient"))
            }
            Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(app.t("quoteCommission"), style = body(14, color = p.muted), modifier = Modifier.weight(1f))
                    Text(app.money(reviewed.commission), style = body(14, color = p.muted))
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(app.t("quoteNet"), style = body(15, FontWeight.Bold, p.ink), modifier = Modifier.weight(1f))
                    Text(app.money(reviewed.net), style = title(18, color = Nexis.ok))
                }
                slot?.let {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(app.t("yourSlot"), style = body(14, color = p.muted), modifier = Modifier.weight(1f))
                        Text(app.slot(it, capital = true), style = body(14, FontWeight.SemiBold, p.ink))
                    }
                }
            }
            InfoNote(app.t("quoteMaterialWarning", "net" to app.money(reviewed.net)), NoteKind.VIOLET, Icons.Rounded.Inventory2)
            InfoNote(app.t("quoteValidity"), icon = Icons.Rounded.Schedule)
        }
        return
    }
    val ready = draft() != null && shown.quoteOpen && (!shown.quoted || revising)
    val slots = shown.slotChoices + listOfNotNull(custom)
    FlowScaffold(
        app.t(if (revising) "quoteRevise" else "sendAQuote"), onBack = flow::back, subtitle = subtitle,
        bottom = { PrimaryButton(app.t("quoteCheck"), { check() }, enabled = ready, loading = busy) },
    ) {
        Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(shown.description, style = body(15, color = p.ink))
            if (shown.photos > 0) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    repeat(minOf(shown.photos, 3)) {
                        PhotoSlot(Icons.Rounded.Image, app.plural("photosCount", shown.photos)) {
                            flow.comingSoon = app.plural("photosCount", shown.photos)
                        }
                    }
                }
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Pill(PillTone.WAIT, shown.wanted, Icons.Rounded.CalendarToday)
                Pill(PillTone.WAIT, shown.commune, Icons.Rounded.Place)
            }
        }
        if (revising) InfoNote(app.t("quoteReviseNote"), NoteKind.VIOLET, Icons.Rounded.Edit)
        if (shown.diagnostic?.needsFindings == true) FindingsField(findings, enabled = !busy) { findings = it }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { SectionTitle(app.t("yourPrice")) }
            Box {
                TextButton(onClick = { currencyMenu = true }, enabled = !busy,
                    modifier = Modifier.semantics { contentDescription = app.t("quoteCurrency") }) {
                    Text(if (currency == Currency.CDF) "FC" else "USD", style = body(15, FontWeight.SemiBold, p.accent))
                    Icon(Icons.Rounded.ArrowDropDown, contentDescription = null, tint = p.accent)
                }
                DropdownMenu(expanded = currencyMenu, onDismissRequest = { currencyMenu = false }) {
                    for ((value, label) in listOf(Currency.CDF to "FC", Currency.USD to "USD")) {
                        DropdownMenuItem(text = { Text(label) }, onClick = {
                            // Changer de devise efface les prix tapés : ils ne
                            // valent pas la même chose.
                            if (value != currency) {
                                for (index in lines.indices) lines[index] = lines[index].copy(price = "")
                            }
                            currency = value
                            currencyMenu = false
                        })
                    }
                }
            }
        }
        Text(app.t("quoteLinesIntro"), style = body(13, color = p.muted))
        lines.forEachIndexed { index, line ->
            key(line.id) {
                QuoteLineEditor(
                    number = index + 1, line = line, currency = currency, enabled = !busy,
                    removable = lines.size > 1,
                    onChange = { changed -> lines[index] = changed },
                    onRemove = { lines.removeAll { it.id == line.id } },
                )
            }
        }
        if (lines.size < QuoteRules.MAX_LINES) {
            TextButton(onClick = { lines.add(LineInput(nextId++)) }, enabled = !busy, contentPadding = PaddingValues(0.dp)) {
                Icon(Icons.Rounded.AddCircle, contentDescription = null, tint = p.accent, modifier = Modifier.size(20.dp))
                Text(app.t("quoteAddLine"), style = body(15, FontWeight.SemiBold, p.accent), modifier = Modifier.padding(start = 6.dp))
            }
        } else {
            Text(app.t("quoteLinesMax"), style = body(13, color = p.muted))
        }
        SectionTitle(app.t("yourSlot"))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            slots.forEach { choice ->
                SlotChip(app.slot(choice, capital = true), selected = slot == choice, enabled = !busy) { slot = choice }
            }
            SlotChip(app.t("otherSlot"), selected = false, enabled = !busy) { pickingDay = true }
        }
    }
    if (pickingDay) {
        val today = LocalDate.now()
        val dayState = rememberDatePickerState(
            selectableDates = object : SelectableDates {
                override fun isSelectableDate(utcTimeMillis: Long): Boolean {
                    val day = Instant.ofEpochMilli(utcTimeMillis).atZone(ZoneOffset.UTC).toLocalDate()
                    return !day.isBefore(today) && !day.isAfter(today.plusDays(60))
                }
            },
        )
        DatePickerDialog(
            onDismissRequest = { pickingDay = false },
            confirmButton = {
                TextButton(onClick = {
                    pickedDay = dayState.selectedDateMillis?.let { Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate() }
                    pickingDay = false
                }) { Text(app.t("confirmCode")) }
            },
            dismissButton = { TextButton(onClick = { pickingDay = false }) { Text(app.t("close")) } },
        ) { DatePicker(dayState) }
    }
    pickedDay?.let { day ->
        val timeState = rememberTimePickerState(initialHour = 9, initialMinute = 0, is24Hour = app.language != "en")
        AlertDialog(
            onDismissRequest = { pickedDay = null },
            title = { Text(app.t("yourSlot")) },
            text = { TimePicker(timeState) },
            confirmButton = {
                TextButton(onClick = {
                    val chosen = day.atTime(timeState.hour, timeState.minute).atZone(ZoneId.systemDefault()).toInstant()
                    if (chosen.isAfter(Instant.now())) {
                        custom = chosen
                        slot = chosen
                    }
                    pickedDay = null
                }) { Text(app.t("confirmCode")) }
            },
            dismissButton = { TextButton(onClick = { pickedDay = null }) { Text(app.t("close")) } },
        )
    }
}

/** Une ligne du devis : description, quantité facultative, prix unitaire. */
@Composable
private fun QuoteLineEditor(
    number: Int,
    line: LineInput,
    currency: Currency,
    enabled: Boolean,
    removable: Boolean,
    onChange: (LineInput) -> Unit,
    onRemove: () -> Unit,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val colors = OutlinedTextFieldDefaults.colors(
        focusedBorderColor = Nexis.brand, unfocusedBorderColor = p.line,
        focusedContainerColor = p.surface, unfocusedContainerColor = p.surface,
    )
    Column(Modifier.fillMaxWidth().nexisCard(p, 16.dp).padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(app.t("quoteLineTitle", "number" to number.toString()), style = body(13, FontWeight.SemiBold, p.muted),
                modifier = Modifier.weight(1f))
            if (removable) {
                IconButton(onClick = onRemove, enabled = enabled, modifier = Modifier.size(32.dp)) {
                    Icon(Icons.Rounded.DeleteOutline, contentDescription = app.t("quoteLineRemove", "number" to number.toString()),
                        tint = p.muted, modifier = Modifier.size(20.dp))
                }
            }
        }
        OutlinedTextField(
            value = line.description,
            onValueChange = { onChange(line.copy(description = it.take(QuoteRules.DESCRIPTION_LENGTH.last))) },
            enabled = enabled,
            label = { Text(app.t("quoteLineDescription")) },
            placeholder = { Text(app.t("quoteLineDescriptionHint"), style = body(15, color = p.muted)) },
            textStyle = body(15, color = p.ink),
            maxLines = 3,
            shape = RoundedCornerShape(12.dp),
            colors = colors,
            modifier = Modifier.fillMaxWidth(),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedTextField(
                value = line.quantity,
                onValueChange = { onChange(line.copy(quantity = QuantityInput.typed(it))) },
                enabled = enabled,
                label = { Text(app.t("quoteLineQuantity")) },
                placeholder = { Text("1", style = body(15, color = p.muted)) },
                textStyle = body(15, FontWeight.SemiBold, p.ink),
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                shape = RoundedCornerShape(12.dp),
                colors = colors,
                modifier = Modifier.width(104.dp),
            )
            OutlinedTextField(
                value = line.price,
                onValueChange = { onChange(line.copy(price = PriceInput.typed(it, currency))) },
                enabled = enabled,
                label = { Text(app.t("quoteLineUnitPrice")) },
                placeholder = { Text("0", style = body(15, color = p.muted)) },
                textStyle = body(15, FontWeight.SemiBold, p.ink),
                singleLine = true,
                suffix = { Text(if (currency == Currency.CDF) "FC" else "USD", style = body(14, FontWeight.SemiBold, p.muted)) },
                keyboardOptions = KeyboardOptions(keyboardType = if (currency == Currency.CDF) KeyboardType.Number else KeyboardType.Decimal),
                shape = RoundedCornerShape(12.dp),
                colors = colors,
                modifier = Modifier.weight(1f),
            )
        }
    }
}

@Composable
private fun SlotChip(label: String, selected: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val p = LocalPalette.current
    val shape = RoundedCornerShape(12.dp)
    Text(
        label,
        style = body(14, FontWeight.SemiBold, if (selected) p.accent else p.ink),
        modifier = Modifier.clip(shape).background(if (selected) p.soft else p.surface, shape)
            .border(if (selected) 1.5.dp else 1.dp, if (selected) Nexis.brand else p.line, shape)
            .clickable(enabled = enabled, role = Role.RadioButton, onClick = onClick)
            .padding(horizontal = 13.dp, vertical = 9.dp),
    )
}

// 13. Mission côté prestataire

/** L'arrivée suit la règle du serveur : « Je suis arrivé » ne confirme rien
 * seul. Le client confirme sur son téléphone, ou le prestataire tape son
 * code de présence (cinq essais au plus). */
@Composable
fun ProviderJobScreen(missionId: Int) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var job by remember { mutableStateOf<ProviderJob?>(null) }
    var busy by remember { mutableStateOf(false) }
    // Capture de la CI : deux chiffres déjà tapés.
    var code by remember { mutableStateOf(if (app.capture == "job-code") "25" else "") }
    var codeError by remember { mutableStateOf<String?>(null) }
    var codePhase by remember { mutableStateOf(CodePhase.IDLE) }
    // Vibrations de réussite : seulement quand l'écran, déjà ouvert, reçoit du
    // serveur le nouvel état (jamais à l'ouverture d'une mission déjà terminée).
    val haptics = LocalHapticFeedback.current
    LaunchedEffect(app.revision) {
        val loaded = attempt { app.repository.providerJob(missionId) } ?: return@LaunchedEffect
        val old = job
        job = loaded
        if (old != null) {
            val nowFinished = ProviderStep.FINISHED !in old.steps && ProviderStep.FINISHED in loaded.steps
            val nowReleased = old.releasedAt == null && loaded.releasedAt != null
            if (nowFinished || nowReleased) haptics.performHapticFeedback(HapticFeedbackType.Confirm)
            // L'argent est versé : le son, comme pour le client.
            if (nowReleased) NexisSound.moneySecured()
        }
    }
    val shown = job ?: return FlowLoading(app.t("jobTitle"))
    fun perform(action: suspend () -> Unit) {
        busy = true
        scope.launch {
            try {
                action()
                app.dataChanged()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (_: Exception) {
                flow.say(app.t("actionFailed"))
            } finally {
                busy = false
            }
        }
    }
    /** Le quatrième chiffre envoie le code. Bon code : les cases restent
     * vertes un instant, puis l'écran passe à « sur place ». Code faux : la
     * rangée rougit, secoue, puis se vide pour un nouvel essai. */
    fun sendCode(entered: String) {
        if (codePhase != CodePhase.IDLE || busy) return
        busy = true
        codePhase = CodePhase.CHECKING
        scope.launch {
            try {
                val result = app.repository.enterPresenceCode(missionId, entered)
                val after = app.repository.providerJob(missionId)
                when (result) {
                    PresenceResult.CONFIRMED -> {
                        codeError = null
                        codePhase = CodePhase.CONFIRMED
                        delay(CODE_CONFIRMED_PAUSE_MS)
                    }
                    PresenceResult.WRONG_CODE -> {
                        codeError = app.plural("wrongCode", after.codeAttemptsLeft)
                        codePhase = CodePhase.WRONG
                        delay(CODE_WRONG_PAUSE_MS)
                    }
                    PresenceResult.LOCKED -> codeError = app.t("codeLocked", "name" to shown.clientFirstName)
                }
                code = ""
                codePhase = CodePhase.IDLE
                app.dataChanged()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (_: Exception) {
                code = ""
                codePhase = CodePhase.IDLE
                flow.say(app.t("actionFailed"))
            } finally {
                busy = false
            }
        }
    }
    val name = shown.clientFirstName
    val steps = shown.steps
    val arrived = ProviderStep.ARRIVED in steps
    val finished = ProviderStep.FINISHED in steps
    val released = shown.releasedAt != null
    val waitingArrival = shown.arrivalSignaled && !arrived
    val current = ProviderStep.entries.firstOrNull { it !in steps } ?: ProviderStep.FINISHED
    fun item(heading: String, step: ProviderStep, sub: String? = null) = StepItem(
        heading, sub, steps[step]?.let { app.clock(it) },
        when {
            step in steps -> StepState.DONE
            step == current -> StepState.NOW
            else -> StepState.TODO
        },
    )
    val repo = app.repository
    FlowScaffold(
        app.t("jobTitle"), onBack = flow::back, subtitle = "${shown.service.label(app.language)} · ${shown.commune}",
        bottom = {
            when {
                finished -> DoneBar(app.t(if (shown.diagnostic != null) "diagJobSent" else "stepWorkDone"))
                waitingArrival -> Unit
                arrived && shown.diagnostic != null ->
                    PrimaryButton(app.t("diagJobWrite"), { flow.push(MissionRoute.SendQuote(missionId)) }, icon = Icons.Rounded.Edit)
                arrived -> HoldToConfirmButton(
                    app.t("btnFinished"), app.t("holdHint"), app.t("finishConfirmTitle"),
                    app.t("finishConfirmYes"), app.t("cancel"), busy,
                    onConfirm = { perform { repo.finishJob(missionId) } },
                )
                ProviderStep.LEFT_HOME in steps ->
                    PrimaryButton(app.t("btnArrived"), { perform { repo.signalArrival(missionId) } }, icon = Icons.Rounded.Place, loading = busy)
                else -> PrimaryButton(app.t("btnLeave"), { perform { repo.leaveForJob(missionId) } }, icon = Icons.Rounded.NearMe, loading = busy)
            }
            OutlineButton(app.t("callClient", "name" to name), { flow.comingSoon = app.t("callClient", "name" to name) }, icon = Icons.Rounded.Phone)
        },
    ) {
        Column(Modifier.fillMaxWidth().nexisCard(p).padding(14.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            PersonHeader(shown.clientInitials, shown.clientColor, shown.clientName, subtitle = shown.place) {
                RoundIconButton(Icons.AutoMirrored.Rounded.Chat, app.t("messageLabel")) { flow.comingSoon = app.t("messageLabel") }
            }
            if (shown.diagnostic != null) {
                DiagnosticPricePill(shown.diagnostic, detailed = true)
            } else if (released) {
                PaymentPill(PaymentState.RELEASED)
            } else {
                PaymentPill(PaymentState.SECURED, app.t("securedAmount", "amount" to app.money(shown.amount)))
            }
        }
        if (!finished) {
            Row(Modifier.fillMaxWidth().nexisCard(p).padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(38.dp).background(p.soft, CircleShape), contentAlignment = Alignment.Center) {
                    Icon(Icons.Rounded.NearMe, contentDescription = null, tint = p.softInk, modifier = Modifier.size(17.dp))
                }
                Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                    Text(app.t("shareLocation"), style = body(15, FontWeight.Bold, p.ink))
                    Text(app.t("shareLocationSub", "name" to name), style = body(13, color = p.muted))
                }
                NexisSwitch(
                    checked = shown.sharing,
                    enabled = !busy,
                    onCheckedChange = { value -> perform { repo.setSharing(missionId, value) } },
                    tint = Nexis.brand,
                    modifier = Modifier.semantics { contentDescription = app.t("shareLocation") },
                )
            }
        }
        Box(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp)) {
            StepList(
                listOf(
                    item(app.t(if (shown.diagnostic != null) "diagJobChosen" else "pStepPaid"), ProviderStep.CLIENT_PAID),
                    item(app.t("pStepLeft"), ProviderStep.LEFT_HOME),
                    item(
                        app.t(if (arrived) "pStepOnSite" else "pStepArrive"), ProviderStep.ARRIVED,
                        when {
                            arrived -> app.t("arrivalConfirmed")
                            waitingArrival -> app.t("arrivalWaitingSub", "name" to name)
                            else -> null
                        },
                    ),
                    item(app.t(if (shown.diagnostic != null) "diagJobReport" else "pStepDone"), ProviderStep.FINISHED),
                ),
            )
        }
        if (waitingArrival) {
            InfoNote(app.t("arrivalWaiting", "name" to name))
            if (shown.codeAttemptsLeft > 0) {
                Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text(app.t("presenceCode"), style = body(15, FontWeight.SemiBold, p.ink))
                    PresenceCodeBoxes(
                        code, { code = it }, codePhase, app.t("presenceCode"),
                        onComplete = { entered -> sendCode(entered) },
                        modifier = Modifier.align(Alignment.CenterHorizontally),
                    )
                    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        when (codePhase) {
                            CodePhase.CHECKING -> Text(app.t("codeChecking"), style = body(13, FontWeight.SemiBold, p.muted))
                            CodePhase.CONFIRMED -> Pill(PillTone.OK, app.t("arrivalConfirmed"), Icons.Rounded.CheckCircle)
                            else -> codeError?.let { Text(it, style = body(13, FontWeight.SemiBold, Nexis.danger), textAlign = TextAlign.Center) }
                        }
                    }
                }
            } else {
                InfoNote(app.t("codeLocked", "name" to name), NoteKind.DANGER, Icons.Rounded.Lock)
            }
        }
        AnimatedVisibility(finished && !released && shown.diagnostic == null, enter = JobCardEnter, exit = fadeOut(tween(160))) {
            JobStateCard(app.t("finishedWaitTitle", "name" to name), app.t("finishedWaitText")) {
                Box(Modifier.size(84.dp).border(4.dp, Nexis.brand, CircleShape), contentAlignment = Alignment.Center) {
                    Text(app.t("finishedWaitBadge"), style = title(17, color = p.ink))
                }
            }
        }
        AnimatedVisibility(released, enter = JobCardEnter, exit = fadeOut(tween(160))) {
            JobStateCard(app.t("jobReleasedTitle"), app.t("jobReleasedText")) { ConfirmedBadge() }
        }
    }
}

/** Entrée des encadrés d'état : 280 ms, courbe d'entrée, léger glissement. */
private val JobCardEnter = fadeIn(tween(280, easing = NexisMotion.enter)) +
    slideInVertically(tween(280, easing = NexisMotion.enter)) { it / 8 } +
    scaleIn(tween(280, easing = NexisMotion.enter), initialScale = 0.96f)

/** Encadré « 48 h pour confirmer » ou « Mission confirmée ». */
@Composable
private fun JobStateCard(heading: String, text: String, badge: @Composable () -> Unit) {
    val p = LocalPalette.current
    Column(
        Modifier.fillMaxWidth().nexisCard(p).padding(20.dp).semantics(mergeDescendants = true) {},
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(Modifier.clearAndSetSemantics {}) { badge() }
        Text(heading, style = title(17, color = p.ink), textAlign = TextAlign.Center)
        Text(text, style = body(15, color = p.muted), textAlign = TextAlign.Center)
    }
}

/** Le vert reste visible avant le passage à « sur place ». */
private const val CODE_CONFIRMED_PAUSE_MS = 1_200L

/** Secousse (320 ms) puis rangée rouge visible avant qu'elle se vide. */
private const val CODE_WRONG_PAUSE_MS = 920L
