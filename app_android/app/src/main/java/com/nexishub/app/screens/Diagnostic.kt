package com.nexishub.app.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Chat
import androidx.compose.material.icons.rounded.CalendarToday
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Phone
import androidx.compose.material.icons.rounded.Place
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.data.Currency
import com.nexishub.app.data.DiagnosticBooking
import com.nexishub.app.data.DiagnosticChoice
import com.nexishub.app.data.DiagnosticEnd
import com.nexishub.app.data.DiagnosticMoney
import com.nexishub.app.data.DiagnosticOffer
import com.nexishub.app.data.DiagnosticPolicy
import com.nexishub.app.data.DiagnosticRules
import com.nexishub.app.data.JobDiagnostic
import com.nexishub.app.data.Mission
import com.nexishub.app.data.MissionStatus
import com.nexishub.app.data.MobileOperator
import com.nexishub.app.data.Money
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.PaymentState
import com.nexishub.app.data.ProviderRequest
import com.nexishub.app.ui.FlowLoading
import com.nexishub.app.ui.FlowScaffold
import com.nexishub.app.ui.Illustration
import com.nexishub.app.ui.IllustrationImage
import com.nexishub.app.ui.InfoNote
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NoteKind
import com.nexishub.app.ui.OutlineButton
import com.nexishub.app.ui.PaymentPill
import com.nexishub.app.ui.PersonHeader
import com.nexishub.app.ui.Pill
import com.nexishub.app.ui.PillTone
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.RoundIconButton
import com.nexishub.app.ui.ChoiceRow
import com.nexishub.app.ui.SectionTitle
import com.nexishub.app.ui.StepItem
import com.nexishub.app.ui.StepList
import com.nexishub.app.ui.StepState
import com.nexishub.app.ui.body
import com.nexishub.app.ui.clock
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.place
import com.nexishub.app.ui.slot
import com.nexishub.app.ui.title
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

// Diagnostic offert ou payant (voir data/Diagnostic.kt). Le serveur fixe le
// prix, garde l'argent et décide de ce qui est encore possible.

/** Capture de la CI : le constat déjà tapé. */
const val DIAGNOSTIC_FINDINGS_CAPTURE = "diagnostic-findings"

/** L'écran qui suit une demande : proposer son diagnostic, ou le devis. */
internal val ProviderRequest.nextRoute: MissionRoute
    get() = if (quoteOpen) MissionRoute.SendQuote(missionId) else MissionRoute.DiagnosticPropose(missionId)

/** « Offert », « 5,00 USD », ou l'invitation à choisir. */
fun AppModel.diagnosticChoiceText(choice: DiagnosticChoice?): String = when (choice) {
    null -> t("diagSettingNone")
    DiagnosticChoice.Offered -> t("diagSettingFree")
    is DiagnosticChoice.Paid -> money(choice.fee)
}

// Client : comparer les propositions

@Composable
fun DiagnosticOffersScreen(missionId: Int) {
    MoneyScreen { DiagnosticOffersContent(missionId) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun DiagnosticOffersContent(missionId: Int) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var mission by remember { mutableStateOf<Mission?>(null) }
    var offers by remember { mutableStateOf<List<DiagnosticOffer>?>(null) }
    /** L'offre gratuite à confirmer. */
    var confirming by remember { mutableStateOf<DiagnosticOffer?>(null) }
    var busy by remember { mutableStateOf(false) }
    LiveRefresh {
        attempt { app.repository.mission(missionId) }?.let { mission = it }
        attempt { app.repository.diagnosticOffers(missionId) }?.let { offers = it }
    }
    /** Une offre gratuite se choisit sans paiement, après confirmation. */
    fun choose(offer: DiagnosticOffer) {
        busy = true
        scope.launch {
            try {
                app.repository.chooseDiagnostic(missionId, offer.id, null)
                app.dataChanged()
                flow.restart(MissionRoute.DiagnosticFollow(missionId))
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (refusal: NexisRefusal) {
                app.dataChanged()
                flow.say(app.t(if (refusal.code == "diagnostic_offer_closed") "diagClosed" else "actionFailed"))
            } catch (_: Exception) {
                flow.say(app.t("actionFailed"))
            }
            busy = false
        }
    }
    val shown = mission
    val list = offers
    if (shown == null || list == null) return FlowLoading(app.t("diagOffersTitle"))
    FlowScaffold(app.t("diagOffersTitle"), onBack = flow::back, subtitle = app.place(shown)) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            shown.wanted?.let { Pill(PillTone.WAIT, it, Icons.Rounded.CalendarToday) }
            Pill(PillTone.WAIT, listOfNotNull(shown.commune, shown.detail).joinToString(", "), Icons.Rounded.Place)
        }
        Text(app.t("diagOffersIntro"), style = body(14, color = p.muted))
        list.forEach { offer ->
            key(offer.id) {
                DiagnosticOfferCard(offer, enabled = !busy) {
                    if (offer.fee == null) confirming = offer else flow.push(MissionRoute.DiagnosticPay(missionId, offer.id))
                }
            }
        }
        if (list.isEmpty()) {
            Column(
                Modifier.fillMaxWidth().padding(vertical = 8.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                IllustrationImage(Illustration.DEMANDE_ENVOYEE)
                Text(app.t("diagOffersNone"), style = title(20, color = p.ink), textAlign = TextAlign.Center)
                Text(app.t("diagOffersNoneText"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
            }
        }
        InfoNote(app.t("diagOffersNote"), icon = Icons.Rounded.VerifiedUser)
    }
    confirming?.let { offer ->
        DiagnosticConfirm(
            app.t("diagChooseTitle", "name" to offer.firstName), app.t("diagChooseText"),
            onDismiss = { confirming = null },
        ) {
            confirming = null
            choose(offer)
        }
    }
}

/** Une proposition : la personne, puis « Offert » ou son prix. */
@Composable
private fun DiagnosticOfferCard(offer: DiagnosticOffer, enabled: Boolean, onChoose: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        PersonHeader(offer.initials, offer.avatarColor, offer.providerName, offer.rating, offer.reviews)
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(app.t("diagTitle"), style = body(14, color = p.muted), modifier = Modifier.weight(1f))
            Text(
                offer.fee?.let { app.money(it) } ?: app.t("diagFree"),
                style = title(20, color = if (offer.fee == null) Nexis.ok else p.ink),
            )
        }
        Text(app.t("diagValidUntil", "when" to app.slot(offer.validUntil)), style = body(13, color = p.muted))
        PrimaryButton(app.t("chooseProvider", "name" to offer.firstName), onChoose, enabled = enabled)
    }
}

/** Une décision à confirmer, avec ce qu'elle entraîne. */
@Composable
private fun DiagnosticConfirm(heading: String, text: String, onDismiss: () -> Unit, onConfirm: () -> Unit) {
    val app = LocalApp.current
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(heading) },
        text = { Text(text) },
        confirmButton = { TextButton(onClick = onConfirm) { Text(app.t("diagConfirm")) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text(app.t("diagKeep")) } },
    )
}

// Client : payer

@Composable
fun DiagnosticPayScreen(missionId: Int, offerId: Int) {
    MoneyScreen { DiagnosticPayContent(missionId, offerId) }
}

@Composable
private fun DiagnosticPayContent(missionId: Int, offerId: Int) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    var mission by remember { mutableStateOf<Mission?>(null) }
    var offer by remember { mutableStateOf<DiagnosticOffer?>(null) }
    LaunchedEffect(app.revision) {
        val readMission = attempt { app.repository.mission(missionId) } ?: return@LaunchedEffect
        val offers = attempt { app.repository.diagnosticOffers(missionId) } ?: return@LaunchedEffect
        val found = offers.firstOrNull { it.id == offerId }
        if (found == null) {
            // Retirée, expirée ou déjà choisie : jamais de paiement pour elle.
            // Sous l'attente de l'opérateur, cet écran ne bouge pas.
            if (flow.path.lastOrNull() == MissionRoute.DiagnosticPay(missionId, offerId)) {
                flow.back()
                flow.say(app.t("diagClosed"))
            }
            return@LaunchedEffect
        }
        mission = readMission
        offer = found
    }
    val shown = mission
    val chosen = offer
    val fee = chosen?.fee
    if (shown == null || chosen == null || fee == null) return FlowLoading(app.t("payTitle"))
    PayForm(
        shown, "${chosen.providerName} · ${app.t("diagTitle")}", fee, chosen.firstName,
        note = app.t("diagPayNote", "name" to chosen.firstName),
    ) { operator -> flow.push(MissionRoute.DiagnosticPending(missionId, offerId, operator)) }
}

@Composable
fun DiagnosticPendingScreen(missionId: Int, offerId: Int, operator: MobileOperator) {
    MoneyScreen { DiagnosticPendingContent(missionId, offerId, operator) }
}

@Composable
private fun DiagnosticPendingContent(missionId: Int, offerId: Int, operator: MobileOperator) {
    val app = LocalApp.current
    var offer by remember { mutableStateOf<DiagnosticOffer?>(null) }
    LaunchedEffect(Unit) {
        offer = attempt { app.repository.diagnosticOffers(missionId) }?.firstOrNull { it.id == offerId }
    }
    val amount = offer?.fee?.let { app.money(it) } ?: ""
    PaymentWaiting(
        operator, amount, offer?.firstName ?: "", securedText = app.t("diagPaidText", "amount" to amount),
    ) {
        app.repository.chooseDiagnostic(missionId, offerId, operator)
        MissionRoute.DiagnosticFollow(missionId)
    }
}

// Client : suivre le diagnostic

@Composable
fun DiagnosticFollowScreen(missionId: Int) {
    MoneyScreen { DiagnosticFollowContent(missionId) }
}

@Composable
private fun DiagnosticFollowContent(missionId: Int) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var mission by remember { mutableStateOf<Mission?>(null) }
    var booking by remember { mutableStateOf<DiagnosticBooking?>(null) }
    /** Ce que le client a demandé, figé à l'ouverture de la confirmation. */
    var ending by remember { mutableStateOf<DiagnosticEnd?>(null) }
    var busy by remember { mutableStateOf(false) }
    LiveRefresh(everyMs = 15_000L) {
        attempt { app.repository.mission(missionId) }?.let { mission = it }
        attempt { app.repository.diagnosticBooking(missionId) }?.let { booking = it }
    }
    /** Le serveur refuse si le diagnostic a avancé depuis : on relit, sans
     * jamais faire l'autre action à la place. */
    fun end(asked: DiagnosticEnd) {
        busy = true
        scope.launch {
            try {
                app.repository.endDiagnostic(missionId, asked)
                app.dataChanged()
                flow.restart(null)
                flow.say(app.t(if (asked == DiagnosticEnd.CANCEL) "diagCancelled" else "diagStopped"))
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (refusal: NexisRefusal) {
                app.dataChanged()
                flow.say(app.t(if (refusal.code == "diagnostic_state_changed") "diagChanged" else "actionFailed"))
            } catch (_: Exception) {
                flow.say(app.t("actionFailed"))
            }
            busy = false
        }
    }
    val shown = mission
    val current = booking
    if (shown == null || current == null) return FlowLoading(app.t("diagTitle"))
    val offer = current.offer
    val closed = shown.status == MissionStatus.CANCELLED
    val quoted = shown.status == MissionStatus.QUOTED
    FlowScaffold(
        app.t("diagTitle"), onBack = flow::back, subtitle = app.place(shown),
        bottom = {
            if (quoted) PrimaryButton(app.t("diagSeeQuote"), { flow.push(MissionRoute.Quotes(missionId)) }, enabled = !busy)
            if (!closed) {
                val end = current.possibleEnd
                OutlineButton(app.t(if (end == DiagnosticEnd.CANCEL) "diagCancel" else "diagStop"), { ending = end }, enabled = !busy)
            }
        },
    ) {
        Column(Modifier.fillMaxWidth().nexisCard(p).padding(14.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            PersonHeader(offer.initials, offer.avatarColor, offer.providerName, offer.rating, offer.reviews) {
                RoundIconButton(Icons.Rounded.Phone, app.t("callLabel")) { flow.comingSoon = app.t("callLabel") }
                RoundIconButton(Icons.AutoMirrored.Rounded.Chat, app.t("messageLabel")) { flow.comingSoon = app.t("messageLabel") }
            }
            BookingPricePill(current, refunded = shown.payment == PaymentState.REFUNDED)
        }
        Box(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp)) {
            StepList(
                listOf(
                    StepItem(
                        app.t("diagStepChosen"), if (current.doneAt == null) app.t("diagStepChosenSub") else null,
                        app.clock(current.chosenAt), if (current.doneAt == null) StepState.NOW else StepState.DONE,
                    ),
                    StepItem(
                        app.t("stepOnSite"), if (current.doneAt == null) null else app.t("arrivalConfirmed"),
                        current.doneAt?.let { app.clock(it) },
                        when {
                            current.doneAt == null -> StepState.TODO
                            current.reportedAt == null -> StepState.NOW
                            else -> StepState.DONE
                        },
                    ),
                    StepItem(
                        app.t("diagStepReport"), null, current.reportedAt?.let { app.clock(it) },
                        if (current.reportedAt == null) StepState.TODO else StepState.DONE,
                    ),
                ),
            )
        }
        current.findings?.let { FindingsCard(app.t("diagFindings"), it) }
        if (current.money == DiagnosticMoney.HELD_UNTIL_DONE && !closed) {
            InfoNote(app.t("diagPayNote", "name" to offer.firstName), icon = Icons.Rounded.VerifiedUser)
        }
    }
    ending?.let { asked ->
        val paid = offer.fee
        val (heading, text) = when (asked) {
            DiagnosticEnd.CANCEL -> app.t("diagCancelTitle") to
                if (paid == null) app.t("diagCancelText") else app.t("diagCancelPaidText", "amount" to app.money(paid))
            DiagnosticEnd.STOP -> app.t("diagStopTitle") to app.t(if (paid == null) "diagStopText" else "diagStopPaidText")
        }
        DiagnosticConfirm(heading, text, onDismiss = { ending = null }) {
            ending = null
            end(asked)
        }
    }
}

/** Où est l'argent du diagnostic, côté client. */
@Composable
private fun BookingPricePill(booking: DiagnosticBooking, refunded: Boolean) {
    val app = LocalApp.current
    val fee = booking.offer.fee
    when {
        fee == null -> Pill(PillTone.OK, app.t("diagFree"), Icons.Rounded.Check)
        refunded -> PaymentPill(PaymentState.REFUNDED, "${app.t("payRefunded")} · ${app.money(fee)}")
        booking.money == DiagnosticMoney.PAID_OUT ->
            PaymentPill(PaymentState.RELEASED, "${app.t("diagPaidOut")} · ${app.money(fee)}")
        else -> PaymentPill(PaymentState.SECURED, app.t("securedAmount", "amount" to app.money(fee)))
    }
}

/** Le constat écrit par le prestataire. */
@Composable
internal fun FindingsCard(heading: String, text: String) {
    val p = LocalPalette.current
    Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(heading, style = body(15, FontWeight.Bold, p.ink))
        Text(text, style = body(15, color = p.ink))
    }
}

/** Au-dessus du devis qui suit un diagnostic : son constat, et le chemin
 * pour ne pas poursuivre. Rien pour une demande sans diagnostic. */
@Composable
internal fun DiagnosticReminder(missionId: Int) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    var booking by remember { mutableStateOf<DiagnosticBooking?>(null) }
    LaunchedEffect(app.revision) { booking = attempt { app.repository.diagnosticBooking(missionId) } }
    val findings = booking?.findings ?: return
    FindingsCard(app.t("diagFindings"), findings)
    TextButton(onClick = { flow.push(MissionRoute.DiagnosticFollow(missionId)) }) {
        Text(app.t("diagStop"), style = body(15, FontWeight.SemiBold, LocalPalette.current.accent))
    }
}

// Prestataire : réglage

@Composable
fun DiagnosticSettingScreen() {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var loaded by remember { mutableStateOf(false) }
    /** `null` : rien de choisi encore. */
    var paid by remember { mutableStateOf<Boolean?>(null) }
    var fee by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    LaunchedEffect(app.revision) {
        if (loaded) return@LaunchedEffect
        // Pas lu : l'écran attend, il n'affiche jamais un réglage inventé.
        val choice = try {
            app.repository.diagnosticChoice()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (_: Exception) {
            flow.say(app.t("actionFailed"))
            return@LaunchedEffect
        }
        paid = choice?.let { it is DiagnosticChoice.Paid }
        if (choice is DiagnosticChoice.Paid) fee = PriceInput.typed(dollarsText(choice.fee), Currency.USD)
        loaded = true
    }
    if (!loaded) return FlowLoading(app.t("diagSetting"))
    val min = app.money(DiagnosticRules.MIN_FEE)
    val price = PriceInput.parse(fee, Currency.USD)?.takeIf(DiagnosticRules::allows)
    val choice = when (paid) {
        null -> null
        false -> DiagnosticChoice.Offered
        true -> price?.let { DiagnosticChoice.Paid(it) }
    }
    FlowScaffold(
        app.t("diagSetting"), onBack = flow::back,
        bottom = {
            PrimaryButton(app.t("diagSettingSave"), {
                val picked = choice ?: return@PrimaryButton
                busy = true
                scope.launch {
                    try {
                        app.repository.setDiagnosticChoice(picked)
                        app.dataChanged()
                        flow.back()
                        flow.say(app.t("diagSettingSaved"))
                    } catch (cancel: CancellationException) {
                        throw cancel
                    } catch (_: Exception) {
                        busy = false
                        flow.say(app.t("actionFailed"))
                    }
                }
            }, enabled = choice != null, loading = busy)
        },
    ) {
        Text(app.t("diagSettingIntro"), style = body(15, color = p.muted))
        ChoiceRow(app.t("diagSettingFree"), paid == false, { paid = false }, app.t("diagSettingFreeSub"), enabled = !busy)
        ChoiceRow(app.t("diagSettingPaid"), paid == true, { paid = true }, app.t("diagSettingPaidSub", "min" to min), enabled = !busy)
        if (paid == true) {
            val wrong = fee.isNotEmpty() && price == null
            OutlinedTextField(
                value = fee,
                onValueChange = { fee = PriceInput.typed(it, Currency.USD) },
                enabled = !busy,
                label = { Text(app.t("diagSettingFee")) },
                textStyle = body(17, FontWeight.SemiBold, p.ink),
                singleLine = true,
                isError = wrong,
                supportingText = {
                    Text(app.t(if (wrong) "diagSettingFeeError" else "diagSettingRate", "min" to min), style = body(13))
                },
                suffix = { Text("USD", style = body(14, FontWeight.SemiBold, p.muted)) },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                shape = RoundedCornerShape(16.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = Nexis.brand, unfocusedBorderColor = p.line,
                    focusedContainerColor = p.surface, unfocusedContainerColor = p.surface,
                ),
                modifier = Modifier.fillMaxWidth(),
            )
            InfoNote(app.t("diagSettingNote"), icon = Icons.Rounded.VerifiedUser)
        }
        InfoNote(app.t("diagSettingKept"), icon = Icons.Rounded.Schedule)
    }
}

/** « 5.50 » : le prix tel que le champ le relit. */
private fun dollarsText(money: Money): String =
    "${money.minorUnits / 100}.${(money.minorUnits % 100).toString().padStart(2, '0')}"

// Prestataire : proposer

/** Les boutons d'une demande qui touche au diagnostic. */
@Composable
internal fun DiagnosticRequestButtons(request: ProviderRequest) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val asked = request.diagnostic ?: return
    if (asked.needsFindings) {
        PrimaryButton(app.t("diagJobWrite"), { flow.push(MissionRoute.SendQuote(request.missionId)) })
        return
    }
    val propose = { flow.push(MissionRoute.DiagnosticPropose(request.missionId)) }
    when (asked.policy) {
        DiagnosticPolicy.REQUIRED -> PrimaryButton(app.t("diagPropose"), propose)
        DiagnosticPolicy.OPTIONAL -> {
            PrimaryButton(app.t("sendAQuote"), { flow.push(MissionRoute.SendQuote(request.missionId)) })
            OutlineButton(app.t("diagPropose"), propose)
        }
        DiagnosticPolicy.NONE -> PrimaryButton(app.t("sendAQuote"), { flow.push(MissionRoute.SendQuote(request.missionId)) })
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun DiagnosticProposeScreen(missionId: Int) {
    val app = LocalApp.current
    val flow = LocalFlow.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var request by remember { mutableStateOf<ProviderRequest?>(null) }
    var choice by remember { mutableStateOf<DiagnosticChoice?>(null) }
    /** Ce que le client paierait, calculé par le serveur. */
    var fee by remember { mutableStateOf<Money?>(null) }
    var loaded by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    LaunchedEffect(app.revision) {
        if (busy) return@LaunchedEffect
        try {
            val read = app.repository.providerRequest(missionId)
            val setting = app.repository.diagnosticChoice()
            // Un prix payant sans son montant ne s'affiche jamais « offert ».
            fee = if (setting is DiagnosticChoice.Paid) {
                app.repository.diagnosticFee(missionId) ?: throw NexisRefusal("unreadable_response")
            } else {
                null
            }
            request = read
            choice = setting
            loaded = true
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (_: Exception) {
            flow.say(app.t("actionFailed"))
        }
    }
    val shown = request
    if (!loaded || shown == null) return FlowLoading(app.t("diagPropose"))
    val setting = choice
    FlowScaffold(
        app.t("diagPropose"), onBack = flow::back, subtitle = "${shown.service.label(app.language)} · ${shown.commune}",
        bottom = {
            PrimaryButton(app.t("diagPropose"), {
                busy = true
                scope.launch {
                    try {
                        app.repository.offerDiagnostic(missionId)
                        app.dataChanged()
                        flow.back()
                        flow.say(app.t("diagProposeSent"))
                    } catch (cancel: CancellationException) {
                        throw cancel
                    } catch (_: Exception) {
                        busy = false
                        flow.say(app.t("actionFailed"))
                    }
                }
            }, enabled = setting != null && !shown.waitsForClient, loading = busy)
        },
    ) {
        Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(shown.description, style = body(15, color = p.ink))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Pill(PillTone.WAIT, shown.wanted, Icons.Rounded.CalendarToday)
                Pill(PillTone.WAIT, shown.commune, Icons.Rounded.Place)
            }
        }
        val required = shown.diagnostic?.policy == DiagnosticPolicy.REQUIRED
        InfoNote(app.t(if (required) "diagProposeRequired" else "diagProposeOptional"), icon = Icons.Rounded.Search)
        SectionTitle(app.t("diagYours"))
        Row(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                val francs = fee
                when {
                    setting == null -> Text(app.t("diagProposeNeedsSetting"), style = body(15, color = p.ink))
                    francs == null -> Text(app.t("diagFree"), style = title(20, color = Nexis.ok))
                    else -> {
                        Text(app.money(francs), style = title(20, color = p.ink))
                        Text(app.diagnosticChoiceText(setting), style = body(13, color = p.muted))
                    }
                }
            }
            TextButton(onClick = { flow.push(MissionRoute.DiagnosticSetting) }, enabled = !busy) {
                Text(app.t("diagChangeSetting"), style = body(15, FontWeight.SemiBold, p.accent))
            }
        }
        InfoNote(app.t("diagProposeNote"), NoteKind.VIOLET, Icons.Rounded.Schedule)
    }
}

// Prestataire : le diagnostic à faire

/** Le prix d'un diagnostic et où il est, sur la mission du prestataire. */
@Composable
internal fun DiagnosticPricePill(diagnostic: JobDiagnostic, detailed: Boolean = false) {
    val app = LocalApp.current
    val fee = diagnostic.fee
    when {
        fee == null -> Pill(PillTone.OK, app.t("diagFree"), Icons.Rounded.Check)
        diagnostic.paidOut && detailed ->
            InfoNote(app.t("diagJobPaidOut", "amount" to app.money(fee)), icon = Icons.Rounded.CheckCircle)
        diagnostic.paidOut -> PaymentPill(PaymentState.RELEASED, app.money(fee))
        else -> PaymentPill(
            PaymentState.SECURED,
            if (detailed) app.t("securedAmount", "amount" to app.money(fee)) else app.money(fee),
        )
    }
}

/** Le champ du constat, au-dessus des lignes du premier devis. */
@Composable
internal fun FindingsField(text: String, enabled: Boolean, onChange: (String) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    SectionTitle(app.t("diagWrite"))
    OutlinedTextField(
        value = text,
        onValueChange = { onChange(it.take(DiagnosticRules.FINDINGS_LENGTH.last)) },
        enabled = enabled,
        placeholder = { Text(app.t("diagWriteHint"), style = body(15, color = p.muted)) },
        supportingText = { Text(app.t("diagWriteNote"), style = body(13, color = p.muted)) },
        textStyle = body(15, color = p.ink),
        minLines = 4,
        maxLines = 10,
        shape = RoundedCornerShape(16.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = Nexis.brand, unfocusedBorderColor = p.line,
            focusedContainerColor = p.surface, unfocusedContainerColor = p.surface,
        ),
        modifier = Modifier.fillMaxWidth(),
    )
}
