package com.nexishub.app.screens

import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.LocationOn
import androidx.compose.material.icons.rounded.MyLocation
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.nexishub.app.LocalApp
import com.nexishub.app.data.CatalogService
import com.nexishub.app.data.CatalogSpecialty
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.InterventionMode
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.OneShotLocation
import com.nexishub.app.data.PlaceKind
import com.nexishub.app.data.RequestLocation
import com.nexishub.app.data.ServiceRequestDraft
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.PictoParcours
import com.nexishub.app.ui.PictoParcoursIcon
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.ServiceTile
import com.nexishub.app.ui.SpecialiteTile
import com.nexishub.app.ui.body
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.title
import java.util.UUID
import kotlinx.coroutines.launch

private enum class RequestStep { SPECIALTY, MISSING_SPECIALTY, MODE, PLACE, DESCRIBE, ADDRESS, REVIEW }

/**
 * Demande d'un service du catalogue, pas à pas : spécialité, façon
 * d'intervenir, type de lieu, besoin, adresse, puis récapitulatif. Chaque
 * étape n'apparaît que si elle compte pour ce service (une spécialité qui ne
 * se fait que sur place ne demande pas le mode ; à distance, aucune adresse).
 * Rien n'est payé ici.
 */
@Composable
fun RequestFlow(item: CatalogService, onBack: () -> Unit, onDone: () -> Unit) {
    val app = LocalApp.current
    val scope = rememberCoroutineScope()
    var draft by remember { mutableStateOf(ServiceRequestDraft(service = item, commune = "")) }
    var step by remember {
        mutableStateOf(if (item.specialties.isEmpty()) RequestStep.PLACE else RequestStep.SPECIALTY)
    }
    val history = remember { mutableStateListOf<RequestStep>() }
    var sending by remember { mutableStateOf(false) }
    var failure by remember { mutableStateOf<String?>(null) }
    var saved by remember { mutableStateOf(false) }
    val demo = app.repository is DemoRepository

    LaunchedEffect(Unit) {
        // La commune du profil, modifiable à l'étape de l'adresse.
        if (draft.commune.isEmpty()) {
            attempt { app.repository.profile() }?.let { draft = draft.copy(commune = it.commune) }
        }
    }

    fun go(next: RequestStep) {
        failure = null
        history.add(step)
        step = next
    }

    fun back() {
        if (sending) return
        if (history.isEmpty()) onBack() else step = history.removeAt(history.lastIndex)
        failure = null
    }

    fun chooseMode(mode: InterventionMode) {
        draft = if (mode == InterventionMode.REMOTE) {
            // À distance : ni type de lieu ni adresse ne partent avec la demande.
            draft.copy(mode = mode, place = null, location = null)
        } else {
            draft.copy(mode = mode)
        }
        go(if (mode == InterventionMode.REMOTE) RequestStep.DESCRIBE else RequestStep.PLACE)
    }

    fun chooseSpecialty(specialty: CatalogSpecialty) {
        draft = draft.copy(specialty = specialty, mode = null)
        if (specialty.modes.size == 1) chooseMode(specialty.modes.first()) else go(RequestStep.MODE)
    }

    fun send() {
        if (!draft.isComplete || sending) return
        sending = true
        failure = null
        scope.launch {
            try {
                // Même clé de création à chaque essai : jamais deux demandes.
                app.repository.requestService(draft)
                app.dataChanged()
                saved = true
            } catch (refusal: NexisRefusal) {
                failure = if (refusal.code == "destination_outside_service_area") "reqOutsideArea" else "requestNotSent"
            } catch (error: Exception) {
                failure = "requestNotSent"
            }
            sending = false
        }
    }

    Column(Modifier.fillMaxHeight(0.92f).imePadding()) {
        FlowHeader(app.t("requestService"), onBack = if (sending) null else ::back)
        AnimatedContent(targetState = step, label = "demande", modifier = Modifier.weight(1f)) { current ->
            when (current) {
                RequestStep.SPECIALTY -> SpecialtyStep(item, ::chooseSpecialty) { go(RequestStep.MISSING_SPECIALTY) }
                RequestStep.MISSING_SPECIALTY -> MissingSpecialtyStep(item, onDone)
                RequestStep.MODE -> ModeStep(::chooseMode)
                RequestStep.PLACE -> PlaceStep(draft.place) { draft = draft.copy(place = it); go(RequestStep.DESCRIBE) }
                RequestStep.DESCRIBE -> DescribeStep(draft.description, { draft = draft.copy(description = it) }) {
                    go(if (draft.effectiveMode == InterventionMode.ON_SITE) RequestStep.ADDRESS else RequestStep.REVIEW)
                }
                RequestStep.ADDRESS -> AddressStep(draft, { draft = it }) { go(RequestStep.REVIEW) }
                RequestStep.REVIEW -> ReviewStep(draft, demo, sending, failure, ::send)
            }
        }
    }
    if (saved) {
        AlertDialog(
            onDismissRequest = onDone,
            title = { Text(app.t(if (demo) "serviceRequestSaved" else "requestSent")) },
            text = { Text(app.t(if (demo) "serviceRequestSavedText" else "reqSentText"), style = body(15)) },
            confirmButton = { TextButton(onClick = onDone) { Text(app.t("ok")) } },
        )
    }
}

@Composable
private fun FlowHeader(heading: String, onBack: (() -> Unit)?) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (onBack != null) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Rounded.ArrowBack, contentDescription = app.t("back"))
            }
        } else {
            Box(Modifier.size(48.dp))
        }
        Text(heading, style = title(18, color = p.ink), textAlign = TextAlign.Center, modifier = Modifier.weight(1f))
        Box(Modifier.size(48.dp))
    }
}

@Composable
private fun StepColumn(heading: String, hint: String? = null, content: @Composable () -> Unit) {
    val p = LocalPalette.current
    Column(
        Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(heading, style = title(22, color = p.ink))
        if (hint != null) Text(hint, style = body(15, color = p.muted))
        Spacer(Modifier.size(4.dp))
        content()
    }
}

/** Une ligne à choisir : pictogramme, libellé, explication. */
@Composable
private fun ChoiceRow(
    label: String,
    subtitle: String? = null,
    isSelected: Boolean = false,
    onClick: () -> Unit,
    icon: @Composable () -> Unit,
) {
    val p = LocalPalette.current
    Row(
        Modifier.fillMaxWidth().nexisCard(p).clickable(role = Role.Button, onClick = onClick)
            .semantics { selected = isSelected }.padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        icon()
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(label, style = body(16, FontWeight.SemiBold, p.ink))
            if (subtitle != null) Text(subtitle, style = body(13, color = p.muted))
        }
        Icon(
            if (isSelected) Icons.Rounded.CheckCircle else Icons.AutoMirrored.Rounded.KeyboardArrowRight,
            contentDescription = null, tint = if (isSelected) p.accent else p.muted,
        )
    }
}

@Composable
private fun SpecialtyStep(item: CatalogService, choose: (CatalogSpecialty) -> Unit, other: () -> Unit) {
    val app = LocalApp.current
    StepColumn(app.t("reqSpecialtyTitle"), app.t("reqSpecialtyHint")) {
        item.specialties.forEach { specialty ->
            ChoiceRow(specialty.label(app.language), onClick = { choose(specialty) }) {
                SpecialiteTile(item.serverKey ?: item.id, specialty.code, 44.dp)
            }
        }
        ChoiceRow(app.t("reqOtherSpecialty"), app.t("reqOtherSpecialtyHint"), onClick = other) {
            PictoParcoursIcon(PictoParcours.AUTRE_SPECIALITE, 44.dp)
        }
    }
}

@Composable
private fun ModeStep(choose: (InterventionMode) -> Unit) {
    val app = LocalApp.current
    StepColumn(app.t("reqModeTitle")) {
        InterventionMode.entries.forEach { mode ->
            val onSite = mode == InterventionMode.ON_SITE
            ChoiceRow(
                app.t(if (onSite) "reqModeOnSite" else "reqModeRemote"),
                app.t(if (onSite) "reqModeOnSiteSub" else "reqModeRemoteSub"),
                onClick = { choose(mode) },
            ) { PictoParcoursIcon(mode.picto, 44.dp) }
        }
    }
}

@Composable
private fun PlaceStep(selected: PlaceKind?, choose: (PlaceKind) -> Unit) {
    val app = LocalApp.current
    StepColumn(app.t("reqPlaceTitle")) {
        PlaceKind.requestable.forEach { place ->
            ChoiceRow(app.t(place.textKey), isSelected = place == selected, onClick = { choose(place) }) {
                PictoParcoursIcon(place.picto, 44.dp)
            }
        }
    }
}

@Composable
private fun DescribeStep(text: String, onText: (String) -> Unit, next: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val trimmed = text.trim()
    Column {
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                PictoParcoursIcon(PictoParcours.DECRIRE, 40.dp)
                Text(app.t("describeTextLabel"), style = title(20, color = p.ink))
            }
            OutlinedTextField(
                value = text, onValueChange = { onText(it.take(500)) },
                modifier = Modifier.fillMaxWidth().heightIn(min = 140.dp),
                placeholder = { Text(app.t("describeTextHint")) },
                supportingText = { Text("${trimmed.length}/500") },
                shape = RoundedCornerShape(16.dp), textStyle = body(16, color = p.ink),
            )
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            PrimaryButton(app.t("nextStep"), enabled = trimmed.length in 10..500, onClick = next)
        }
    }
}

@Composable
private fun AddressStep(draft: ServiceRequestDraft, onChange: (ServiceRequestDraft) -> Unit, next: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var point by remember { mutableStateOf(draft.location?.let { it.latitude to it.longitude }) }
    var landmark by remember { mutableStateOf(draft.location?.landmark.orEmpty()) }
    var locating by remember { mutableStateOf(false) }
    var notFound by remember { mutableStateOf(false) }
    val cleanLandmark = landmark.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ")
    val valid = point != null && cleanLandmark.length in 3..300 && draft.commune in app.repository.communes

    fun locate() {
        locating = true
        notFound = false
        scope.launch {
            val found = OneShotLocation.current(context)
            if (found != null) point = found.latitude to found.longitude else notFound = true
            locating = false
        }
    }

    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) locate() else notFound = true
    }

    Column {
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                PictoParcoursIcon(PictoParcours.ADRESSE, 40.dp)
                Text(app.t("reqAddressTitle"), style = title(20, color = p.ink))
            }
            CommuneField(draft.commune.takeIf { it.isNotEmpty() }, app.repository.communes) {
                onChange(draft.copy(commune = it))
            }
            OutlinedButton(
                onClick = {
                    if (OneShotLocation.allowed(context)) locate() else permission.launch(Manifest.permission.ACCESS_FINE_LOCATION)
                },
                enabled = !locating,
                modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                shape = RoundedCornerShape(16.dp),
            ) {
                if (locating) {
                    CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                } else {
                    Icon(if (point == null) Icons.Rounded.MyLocation else Icons.Rounded.CheckCircle, contentDescription = null)
                }
                Spacer(Modifier.width(10.dp))
                Text(app.t(if (point == null) "reqUseLocation" else "reqLocationFound"), style = body(15, FontWeight.SemiBold))
            }
            if (notFound) Text(app.t("reqLocationFailed"), style = body(14, color = Nexis.danger))
            InfoLine(Icons.Rounded.LocationOn, app.t("reqLocationWhy"))
            OutlinedTextField(
                value = landmark, onValueChange = { landmark = it.take(600) },
                modifier = Modifier.fillMaxWidth(),
                label = { Text(app.t("reqLandmark")) }, placeholder = { Text(app.t("reqLandmarkHint")) },
                shape = RoundedCornerShape(16.dp), textStyle = body(16, color = p.ink), maxLines = 3,
            )
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            PrimaryButton(app.t("nextStep"), enabled = valid, onClick = {
                val (latitude, longitude) = point ?: return@PrimaryButton
                onChange(draft.copy(location = RequestLocation(latitude, longitude, cleanLandmark)))
                next()
            })
        }
    }
}

@Composable
private fun ReviewStep(draft: ServiceRequestDraft, demo: Boolean, sending: Boolean, failure: String?, send: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val item = draft.service
    Column {
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                val specialty = draft.specialty
                if (specialty != null) SpecialiteTile(item.serverKey ?: item.id, specialty.code, 48.dp) else ServiceTile(item, 48.dp)
                Column {
                    Text(item.label(app.language), style = title(18, color = p.ink))
                    if (specialty != null) Text(specialty.label(app.language), style = body(14, color = p.muted))
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                PictoParcoursIcon(PictoParcours.RECAPITULATIF)
                Text(app.t("serviceRequestReview"), style = title(18, color = p.ink))
            }
            ReviewLine(draft.effectiveMode.picto, app.t("reqMode"),
                app.t(if (draft.effectiveMode == InterventionMode.ON_SITE) "reqModeOnSite" else "reqModeRemote"))
            draft.place?.let { ReviewLine(it.picto, app.t("reqPlace"), app.t(it.textKey)) }
            draft.location?.let { ReviewLine(PictoParcours.ADRESSE, app.t("commune"), "${draft.commune} · ${it.landmark}") }
            ReviewLine(PictoParcours.DECRIRE, app.t("describeTextLabel"), draft.description.trim())
            if (demo) InfoLine(Icons.Rounded.Info, app.t("serviceRequestDemo"))
            InfoLine(Icons.Rounded.Shield, app.t("serviceRequestNoPay"))
            if (draft.effectiveMode == InterventionMode.ON_SITE) InfoLine(Icons.Rounded.LocationOn, app.t("reqLocationWhy"))
            if (failure != null) Text(app.t(failure), style = body(14, color = Nexis.danger))
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            PrimaryButton(app.t("sendRequest"), enabled = draft.isComplete && !sending, loading = sending, onClick = send)
        }
    }
}

@Composable
private fun ReviewLine(picto: PictoParcours, label: String, value: String) {
    val p = LocalPalette.current
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.Top) {
        PictoParcoursIcon(picto)
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(label, style = body(13, color = p.muted))
            Text(value, style = body(16, color = p.ink))
        }
    }
}

/** « Ma spécialité n'est pas dans la liste » : le texte part à l'équipe,
 * sans mission, sans prestataire prévenu, sans paiement. */
@Composable
private fun MissingSpecialtyStep(item: CatalogService, onDone: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var name by remember { mutableStateOf("") }
    var text by remember { mutableStateOf("") }
    // Même clé à chaque nouvel essai du même texte : jamais deux envois.
    var key by remember { mutableStateOf(UUID.randomUUID().toString()) }
    var sending by remember { mutableStateOf(false) }
    var sent by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    val cleanName = name.trim()
    val cleanText = text.trim()
    val valid = cleanName.length in 2..100 && cleanText.length in 10..500

    Column {
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                PictoParcoursIcon(PictoParcours.AUTRE_SPECIALITE, 40.dp)
                Text(app.t("reqOtherSpecialty"), style = title(20, color = p.ink))
            }
            OutlinedTextField(
                value = name, onValueChange = { name = it.take(100); key = UUID.randomUUID().toString() },
                modifier = Modifier.fillMaxWidth(), singleLine = true,
                label = { Text(app.t("reqMissingName")) }, placeholder = { Text(app.t("reqMissingNameHint")) },
                shape = RoundedCornerShape(16.dp), textStyle = body(16, color = p.ink),
            )
            OutlinedTextField(
                value = text, onValueChange = { text = it.take(500); key = UUID.randomUUID().toString() },
                modifier = Modifier.fillMaxWidth().heightIn(min = 140.dp),
                label = { Text(app.t("describeTextLabel")) }, placeholder = { Text(app.t("describeTextHint")) },
                shape = RoundedCornerShape(16.dp), textStyle = body(16, color = p.ink),
            )
            InfoLine(Icons.Rounded.Shield, app.t("describeNoPay"))
            if (failed) Text(app.t("requestNotSent"), style = body(14, color = Nexis.danger))
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            PrimaryButton(app.t("sendRequest"), enabled = valid && !sending, loading = sending, onClick = {
                sending = true
                failed = false
                scope.launch {
                    runCatching { app.repository.reportMissingSpecialty(item, cleanName, cleanText, key) }
                        .onSuccess { sent = true }
                        .onFailure { failed = true }
                    sending = false
                }
            })
        }
    }
    if (sent) {
        AlertDialog(
            onDismissRequest = onDone,
            title = { Text(app.t("reqMissingSent")) },
            text = { Text(app.t("reqMissingSentText"), style = body(15)) },
            confirmButton = { TextButton(onClick = onDone) { Text(app.t("backHome")) } },
        )
    }
}

private val InterventionMode.picto: PictoParcours
    get() = if (this == InterventionMode.ON_SITE) PictoParcours.SUR_PLACE else PictoParcours.A_DISTANCE

private val PlaceKind.picto: PictoParcours
    get() = when (this) {
        PlaceKind.HOUSE -> PictoParcours.MAISON
        PlaceKind.APARTMENT -> PictoParcours.APPARTEMENT
        PlaceKind.OFFICE -> PictoParcours.BUREAU
        PlaceKind.SHOP -> PictoParcours.COMMERCE
        PlaceKind.INDUSTRIAL_SITE -> PictoParcours.SITE_INDUSTRIEL
    }

private val PlaceKind.textKey: String
    get() = when (this) {
        PlaceKind.HOUSE -> "placeHouse"
        PlaceKind.APARTMENT -> "placeApartment"
        PlaceKind.OFFICE -> "placeOffice"
        PlaceKind.SHOP -> "placeShop"
        PlaceKind.INDUSTRIAL_SITE -> "placeIndustrial"
    }
