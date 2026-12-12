package com.nexishub.app.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.height
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.foundation.Image
import androidx.compose.material3.HorizontalDivider
import androidx.compose.ui.res.painterResource
import com.nexishub.app.ui.PictogrammesSpecialites
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.DisposableEffect
import androidx.activity.compose.BackHandler
import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.ui.graphics.graphicsLayer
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
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.LocationOn
import androidx.compose.material.icons.rounded.MyLocation
import androidx.compose.material.icons.rounded.RadioButtonUnchecked
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.ui.draw.scale
import com.nexishub.app.ui.rememberReduceMotion
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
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

/** Première étape encore à remplir, dans l'ordre du parcours ; `null` quand
 * la demande peut être relue. Après un « Modifier » du récapitulatif, le
 * parcours ne repasse que par ce qui manque. */
private fun firstMissing(draft: ServiceRequestDraft, communes: List<String>): RequestStep? {
    val specialties = draft.service.specialties
    if (specialties.isNotEmpty() && draft.specialty == null) return RequestStep.SPECIALTY
    val specialty = draft.specialty
    if (specialty != null && (draft.mode == null || draft.mode !in specialty.modes)) return RequestStep.MODE
    val onSite = draft.effectiveMode == InterventionMode.ON_SITE
    // À distance, aucune commune n'est demandée : celle du profil part avec la demande.
    if (onSite && (draft.commune !in communes || draft.place == null)) return RequestStep.PLACE
    if (draft.description.trim().length !in 10..500) return RequestStep.DESCRIBE
    if (onSite && draft.location == null) return RequestStep.ADDRESS
    return null
}

/**
 * Demande d'un service du catalogue, pas à pas : prestation (avec sa fiche
 * « i »), façon d'intervenir, bâtiment et commune, besoin, adresse, puis
 * récapitulatif où chaque ligne se modifie. Chaque étape n'apparaît que si
 * elle compte pour ce service (une spécialité qui ne se fait que sur place ne
 * demande pas le mode ; à distance, ni bâtiment ni adresse). Rien n'est payé ici.
 */
@Composable
fun RequestFlow(
    item: CatalogService,
    onBack: () -> Unit,
    onDone: () -> Unit,
    /** Demande laissée en route ou qui n'est pas partie : elle s'ouvre à la
     * première étape encore à remplir (ou au récapitulatif), avec les étapes
     * d'avant derrière le retour. */
    resuming: ServiceRequestDraft? = null,
    /** Refus à expliquer en rouvrant une demande qui n'est pas partie. */
    refusal: String? = null,
) {
    val app = LocalApp.current
    val start = remember {
        resuming?.let { resumed ->
            val communes = app.repository.communes
            val first = firstMissing(resumed, communes) ?: RequestStep.REVIEW
            first to requestRoute(resumed, communes).takeWhile { it != first }
        }
    }
    var draft by remember { mutableStateOf(resuming ?: ServiceRequestDraft(service = item, commune = "")) }
    var step by remember {
        mutableStateOf(start?.first ?: if (item.specialties.isEmpty()) RequestStep.PLACE else RequestStep.SPECIALTY)
    }
    val history = remember { mutableStateListOf<RequestStep>().apply { start?.let { addAll(it.second) } } }
    // Profondeur de l'historique au premier récapitulatif : un « Modifier »
    // y revient directement, sans repasser par les étapes déjà remplies.
    var reviewDepth by remember {
        mutableStateOf(start?.takeIf { it.first == RequestStep.REVIEW }?.second?.size)
    }
    var sending by remember { mutableStateOf(false) }
    var failure by remember { mutableStateOf<String?>(null) }
    var notice by remember { mutableStateOf<String?>(null) }
    // Envoyée (ou transmise comme spécialité manquante) : rien à garder.
    var finished by remember { mutableStateOf(false) }
    val demo = app.repository is DemoRepository

    LaunchedEffect(Unit) {
        // La commune du profil, modifiable avec le bâtiment ou au récapitulatif.
        if (draft.commune.isEmpty()) {
            attempt { app.repository.profile() }?.let { draft = draft.copy(commune = it.commune) }
        }
    }
    // Une feuille baissée en cours de route garde la demande : le bouton
    // « Demander un service » propose ensuite de la reprendre.
    LaunchedEffect(draft) { if (!finished) app.keep(draft) }
    val latest by rememberUpdatedState(draft)
    val done by rememberUpdatedState(finished)
    DisposableEffect(Unit) { onDispose { if (!done) app.keep(latest) } }

    fun go(next: RequestStep) {
        failure = null
        history.add(step)
        step = next
        if (next == RequestStep.REVIEW && reviewDepth == null) reviewDepth = history.size
    }

    /** Étape suivante du parcours ; après un « Modifier », retour au
     * récapitulatif dès que la demande est complète. */
    fun advance(next: RequestStep) {
        val depth = reviewDepth
        if (depth == null) {
            go(next)
            return
        }
        val missing = firstMissing(draft, app.repository.communes)
        if (missing != null) {
            go(missing)
            return
        }
        failure = null
        while (history.size > depth) history.removeAt(history.lastIndex)
        step = RequestStep.REVIEW
    }

    fun back() {
        if (sending) return
        if (history.isEmpty()) onBack() else step = history.removeAt(history.lastIndex)
        failure = null
        notice = null
    }

    fun chooseMode(mode: InterventionMode) {
        draft = if (mode == InterventionMode.REMOTE) {
            // À distance : ni bâtiment ni adresse ne partent avec la demande.
            draft.copy(mode = mode, place = null, location = null)
        } else {
            draft.copy(mode = mode)
        }
        advance(if (mode == InterventionMode.ON_SITE) RequestStep.PLACE else RequestStep.DESCRIBE)
    }

    fun chooseSpecialty(specialty: CatalogSpecialty) {
        notice = null
        val keepMode = draft.mode?.takeIf { it in specialty.modes }
        draft = draft.copy(specialty = specialty, mode = keepMode)
        when {
            specialty.modes.size == 1 -> chooseMode(specialty.modes.first())
            keepMode != null && reviewDepth != null -> chooseMode(keepMode)
            else -> advance(RequestStep.MODE)
        }
    }

    /** Le catalogue a changé depuis sa lecture (fiche republiée, spécialité
     * retirée) : rien n'est créé. On relit le catalogue et la personne choisit
     * de nouveau ; le reste de sa demande est gardé. */
    suspend fun specialtyChanged() {
        val key = draft.service.serverKey
        val fresh = attempt {
            app.repository.prepare()
            app.repository.serviceCatalog().firstOrNull { it.serverKey == key }
        }
        if (fresh == null || fresh.specialties.isEmpty()) {
            failure = "requestNotSent"
            return
        }
        app.dataChanged()
        draft = draft.copy(service = fresh, specialty = null, mode = null)
        notice = "reqSpecialtyChanged"
        go(RequestStep.SPECIALTY)
    }

    /** La feuille se ferme tout de suite : la demande attend quelques
     * secondes sur le téléphone (« Annuler »), puis part au serveur. */
    fun send() {
        if (!draft.isComplete || sending) return
        finished = true
        app.submit(draft)
        onDone()
    }

    // Demande rouverte après un refus : on dit pourquoi elle n'est pas partie,
    // ou on fait choisir de nouveau la spécialité si le catalogue a changé.
    // Même clé de création au prochain envoi : jamais deux demandes.
    LaunchedEffect(refusal) {
        val code = refusal ?: return@LaunchedEffect
        when (code) {
            in SPECIALTY_REFUSALS -> {
                sending = true
                specialtyChanged()
                sending = false
            }
            "destination_outside_service_area" -> failure = "reqOutsideArea"
            else -> failure = "requestNotSent"
        }
    }
    // Le retour du téléphone revient à l'étape d'avant, comme la flèche.
    BackHandler(enabled = history.isNotEmpty() && !sending) { back() }

    Column(Modifier.fillMaxHeight(0.92f).imePadding()) {
        FlowHeader(app.t("requestService"), onBack = if (sending) null else ::back)
        AnimatedContent(targetState = step, label = "demande", modifier = Modifier.weight(1f)) { current ->
            when (current) {
                RequestStep.SPECIALTY -> SpecialtyStep(draft.service, draft.specialty, notice, ::chooseSpecialty) {
                    go(RequestStep.MISSING_SPECIALTY)
                }
                RequestStep.MISSING_SPECIALTY -> MissingSpecialtyStep(draft.service) {
                    finished = true
                    app.keep(null)
                    onDone()
                }
                RequestStep.MODE -> ModeStep(draft.mode, ::chooseMode)
                RequestStep.PLACE -> PlaceStep(draft) { place, commune ->
                    draft = draft.copy(place = place, commune = commune)
                    advance(RequestStep.DESCRIBE)
                }
                RequestStep.DESCRIBE -> DescribeStep(draft.description, { draft = draft.copy(description = it) }) {
                    advance(if (draft.effectiveMode == InterventionMode.ON_SITE) RequestStep.ADDRESS else RequestStep.REVIEW)
                }
                RequestStep.ADDRESS -> AddressStep(draft, { draft = it }) { advance(RequestStep.REVIEW) }
                RequestStep.REVIEW -> ReviewStep(draft, demo, sending, failure, edit = ::go, send = ::send)
            }
        }
    }
}

/** Les étapes que cette demande traverse, dans l'ordre du parcours. */
private fun requestRoute(draft: ServiceRequestDraft, communes: List<String>): List<RequestStep> = buildList {
    if (draft.service.specialties.isNotEmpty()) {
        add(RequestStep.SPECIALTY)
        if ((draft.specialty?.modes?.size ?: 2) > 1) add(RequestStep.MODE)
    }
    val onSite = draft.effectiveMode == InterventionMode.ON_SITE
    // À distance, aucune commune n'est demandée : celle du profil part avec la demande.
    if (onSite) add(RequestStep.PLACE)
    add(RequestStep.DESCRIBE)
    if (onSite) add(RequestStep.ADDRESS)
    add(RequestStep.REVIEW)
}

/** Refus du serveur qui veulent dire « le catalogue a changé » : la même
 * liste que les bots (telegram_bot/mission.py, whatsapp_bot/demande.py). */
private val SPECIALTY_REFUSALS = setOf("specialty_required", "invalid_specialty", "mode_not_offered", "sheet_version_outdated")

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

/** Un exemple dans l'explication d'une question (bâtiment, façon d'intervenir). */
private data class WhyExample(val picto: PictoParcours, val label: String, val detail: String)

/** Ce que montre le « i » d'une question : pourquoi on la pose, avec des exemples. */
private data class Why(val picto: PictoParcours, val text: String, val examples: List<WhyExample>)

/** Titre d'étape, avec un « i » quand la question mérite une explication. */
@Composable
private fun StepHeading(heading: String, why: Why?) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var open by remember { mutableStateOf(false) }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(heading, style = title(22, color = p.ink), modifier = Modifier.weight(1f))
        if (why != null) {
            IconButton(onClick = { open = true }) {
                Icon(Icons.Outlined.Info, contentDescription = app.t("reqWhyTitle"), tint = p.accent)
            }
        }
    }
    if (open && why != null) WhySheet(why) { open = false }
}

/** Feuille « Pourquoi cette question ? » : pictogramme animé au centre,
 * explication, exemples, « J'ai compris ». */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun WhySheet(why: Why, onDismiss: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = p.bg,
    ) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp).navigationBarsPadding().padding(bottom = 12.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            SheetHero { PictoParcoursIcon(why.picto, 84.dp) }
            Text(app.t("reqWhyTitle"), style = title(20, color = p.ink), textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth())
            Text(why.text, style = body(15, color = p.ink))
            why.examples.forEach { example ->
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    PictoParcoursIcon(example.picto, 40.dp)
                    Column(Modifier.weight(1f)) {
                        Text(example.label, style = body(15, FontWeight.SemiBold, p.ink))
                        Text(example.detail, style = body(13, color = p.muted))
                    }
                }
            }
            PrimaryButton(app.t("understood"), onClick = onDismiss)
        }
    }
}

/** Grand pictogramme centré en haut d'une feuille : il apparaît en
 * rebondissant puis flotte doucement. */
@Composable
private fun SheetHero(content: @Composable () -> Unit) {
    val appear = remember { Animatable(0.6f) }
    LaunchedEffect(Unit) { appear.animateTo(1f, spring(dampingRatio = 0.5f, stiffness = 300f)) }
    val drift by rememberInfiniteTransition(label = "flotte").animateFloat(
        initialValue = -3f, targetValue = 3f,
        animationSpec = infiniteRepeatable(tween(1600, easing = FastOutSlowInEasing), RepeatMode.Reverse),
        label = "flotte",
    )
    Box(Modifier.fillMaxWidth().padding(top = 4.dp), contentAlignment = Alignment.Center) {
        Box(Modifier.graphicsLayer {
            scaleX = appear.value
            scaleY = appear.value
            alpha = ((appear.value - 0.6f) / 0.4f).coerceIn(0f, 1f)
            translationY = drift * density
        }) { content() }
    }
}

@Composable
private fun StepColumn(heading: String, hint: String? = null, why: Why? = null, content: @Composable () -> Unit) {
    val p = LocalPalette.current
    Column(
        Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        StepHeading(heading, why)
        if (hint != null) Text(hint, style = body(15, color = p.muted))
        Spacer(Modifier.size(4.dp))
        content()
    }
}

/** Une ligne à choisir : pictogramme, libellé, explication, et parfois un « i ». */
@Composable
private fun ChoiceRow(
    label: String,
    subtitle: String? = null,
    isSelected: Boolean = false,
    /** Choix unique sur la même page : un rond qui se coche, pas de flèche. */
    radio: Boolean = false,
    info: Pair<String, () -> Unit>? = null,
    infoExpansion: Float = 0f,
    onClick: () -> Unit,
    icon: @Composable () -> Unit,
) {
    val p = LocalPalette.current
    Row(
        Modifier.fillMaxWidth().nexisCard(p).clickable(role = Role.Button, onClick = onClick)
            .semantics { selected = isSelected }.padding(start = 14.dp, top = 14.dp, bottom = 14.dp, end = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        icon()
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(label, style = body(16, FontWeight.SemiBold, p.ink))
            if (subtitle != null) Text(subtitle, style = body(13, color = p.muted))
        }
        if (info != null) {
            IconButton(onClick = info.second, modifier = Modifier.size(width = 54.dp, height = 48.dp)) {
                Box(Modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = info.first }) {
                    Box(Modifier.width((24 + 28 * infoExpansion).dp).height(24.dp)
                        .clip(RoundedCornerShape(12.dp)).background(p.accent.copy(alpha = 0.12f))) {
                        Text("i", Modifier.width(24.dp).align(Alignment.CenterStart),
                            style = body(14, FontWeight.Bold, p.accent), textAlign = TextAlign.Center)
                        if (infoExpansion > 0f) Text("nfo", Modifier.align(Alignment.CenterStart)
                            .padding(start = 24.dp).alpha(infoExpansion), softWrap = false, maxLines = 1,
                            style = body(14, FontWeight.Bold, p.accent))
                    }
                }
            }
        } else {
            Icon(
                when {
                    isSelected -> Icons.Rounded.CheckCircle
                    radio -> Icons.Rounded.RadioButtonUnchecked
                    else -> Icons.AutoMirrored.Rounded.KeyboardArrowRight
                },
                contentDescription = null, tint = if (isSelected) p.accent else p.muted,
                modifier = Modifier.padding(end = 8.dp),
            )
        }
    }
}

@Composable
private fun SpecialtyStep(
    item: CatalogService,
    selected: CatalogSpecialty?,
    notice: String?,
    choose: (CatalogSpecialty) -> Unit,
    other: () -> Unit,
) {
    val app = LocalApp.current
    var reading by remember { mutableStateOf<CatalogSpecialty?>(null) }
    val reduced = rememberReduceMotion()
    val expansion = remember(item.id) { Animatable(if (reduced) 0f else 1f) }
    LaunchedEffect(expansion, reduced) {
        if (reduced) expansion.snapTo(0f)
        else if (expansion.value > 0f) {
            kotlinx.coroutines.delay(850)
            expansion.animateTo(0f, tween(450))
        }
    }
    StepColumn(app.t("reqSpecialtyTitle"), app.t("reqSpecialtyHint")) {
        if (notice != null) InfoLine(Icons.Rounded.Info, app.t(notice))
        item.specialties.forEach { specialty ->
            val label = specialty.label(app.language)
            ChoiceRow(
                label,
                isSelected = specialty.code == selected?.code,
                infoExpansion = if (reduced) 0f else expansion.value,
                info = specialty.sheet?.let { app.t("sheetOpen", "name" to label) to { reading = specialty } },
                onClick = { choose(specialty) },
            ) {
                SpecialiteTile(item.serverKey ?: item.id, specialty.code, 44.dp)
            }
        }
        ChoiceRow(app.t("reqOtherSpecialty"), app.t("reqOtherSpecialtyHint"), onClick = other) {
            PictoParcoursIcon(PictoParcours.AUTRE_SPECIALITE, 44.dp)
        }
    }
    reading?.let { specialty ->
        SpecialtySheetView(item, specialty, onDismiss = { reading = null }) {
            reading = null
            choose(specialty)
        }
    }
}

/** Fiche « i » d'une spécialité : ce qu'elle couvre, ce qu'elle ne couvre pas. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SpecialtySheetView(item: CatalogService, specialty: CatalogSpecialty, onDismiss: () -> Unit, choose: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val text = specialty.sheet?.text(app.language) ?: return
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = p.bg,
    ) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp).navigationBarsPadding().padding(bottom = 12.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // Le pictogramme seul, sans le carré du catalogue (choix de Ben, 04/12),
            // qui apparaît en rebondissant puis flotte (PR 82).
            SheetHero {
                val service = item.serverKey ?: item.id
                Image(painterResource(PictogrammesSpecialites.ressourceFiche(service, specialty.code)
                    ?: PictogrammesSpecialites.ressource(service, specialty.code)),
                    contentDescription = null, modifier = Modifier.size(84.dp).testTag("specialty-sheet-picto"))
            }
            Text(specialty.label(app.language), style = body(19, FontWeight.SemiBold, p.ink),
                modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center)
            Text(text.description, style = body(15, color = p.ink))
            HorizontalDivider()
            SheetList(app.t("sheetIncluded"), text.included)
            if (text.excluded.isNotEmpty()) {
                HorizontalDivider()
                SheetList(app.t("sheetExcluded"), text.excluded)
            }
            PrimaryButton(app.t("sheetChoose"), onClick = choose)
        }
    }
}

@Composable
private fun SheetList(heading: String, lines: List<String>) {
    val p = LocalPalette.current
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(heading, style = body(14, FontWeight.SemiBold, p.muted))
        lines.forEach { line ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.Top) {
                Text("•", style = body(15, color = p.muted), modifier = Modifier.clearAndSetSemantics {})
                Text(line, style = body(15, color = p.ink), modifier = Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun ModeStep(selected: InterventionMode?, choose: (InterventionMode) -> Unit) {
    val app = LocalApp.current
    val why = Why(PictoParcours.SUR_PLACE, app.t("reqModeWhy"), InterventionMode.entries.map { mode ->
        val onSite = mode == InterventionMode.ON_SITE
        WhyExample(mode.picto, app.t(if (onSite) "reqModeOnSite" else "reqModeRemote"),
            app.t(if (onSite) "reqModeOnSiteSub" else "reqModeRemoteSub"))
    })
    StepColumn(app.t("reqModeTitle"), why = why) {
        InterventionMode.entries.forEach { mode ->
            val onSite = mode == InterventionMode.ON_SITE
            ChoiceRow(
                app.t(if (onSite) "reqModeOnSite" else "reqModeRemote"),
                app.t(if (onSite) "reqModeOnSiteSub" else "reqModeRemoteSub"),
                isSelected = mode == selected,
                onClick = { choose(mode) },
            ) { PictoParcoursIcon(mode.picto, 44.dp) }
        }
    }
}

/** Bâtiment et commune sur le même écran (sur place seulement). */
@Composable
private fun PlaceStep(draft: ServiceRequestDraft, done: (PlaceKind, String) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var place by remember { mutableStateOf(draft.place) }
    var commune by remember { mutableStateOf(draft.commune.takeIf { it in app.repository.communes }) }
    val why = Why(PictoParcours.ADRESSE, app.t("reqPlaceWhy"), PlaceKind.requestable.map {
        WhyExample(it.picto, app.t(it.textKey), app.t("${it.textKey}Sub"))
    })
    Column {
        Column(Modifier.weight(1f)) {
            StepColumn(app.t("reqPlaceTitle"), why = why) {
                PlaceKind.requestable.forEach { kind ->
                    ChoiceRow(
                        app.t(kind.textKey), app.t("${kind.textKey}Sub"),
                        isSelected = kind == place, radio = true, onClick = { place = kind },
                    ) { PictoParcoursIcon(kind.picto, 44.dp) }
                }
                Spacer(Modifier.size(4.dp))
                Text(app.t("reqCommuneQuestion"), style = title(18, color = p.ink))
                CommuneField(commune, app.repository.communes) { commune = it }
            }
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            val chosenPlace = place
            val chosenCommune = commune
            PrimaryButton(
                app.t("nextStep"),
                enabled = chosenPlace != null && chosenCommune != null,
                onClick = { if (chosenPlace != null && chosenCommune != null) done(chosenPlace, chosenCommune) },
            )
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

/** Position exacte et repère écrit ; la commune est choisie avec le bâtiment. */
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
    val valid = point != null && cleanLandmark.length in 3..300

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

/** Récapitulatif : chaque ligne a son « Modifier », qui mène à l'étape puis
 * revient ici. */
@Composable
private fun ReviewStep(
    draft: ServiceRequestDraft,
    demo: Boolean,
    sending: Boolean,
    failure: String?,
    edit: (RequestStep) -> Unit,
    send: () -> Unit,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val item = draft.service
    val specialty = draft.specialty
    val onSite = draft.effectiveMode == InterventionMode.ON_SITE
    val editable = !sending
    Column {
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                PictoParcoursIcon(PictoParcours.RECAPITULATIF)
                Text(app.t("serviceRequestReview"), style = title(18, color = p.ink))
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                if (specialty != null) SpecialiteTile(item.serverKey ?: item.id, specialty.code, 40.dp) else ServiceTile(item, 40.dp)
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(app.t("reqSpecialty"), style = body(13, color = p.muted))
                    Text(specialty?.label(app.language) ?: item.label(app.language), style = body(16, color = p.ink))
                    if (specialty != null) Text(item.label(app.language), style = body(13, color = p.muted))
                }
                if (specialty != null && editable) EditLink { edit(RequestStep.SPECIALTY) }
            }
            ReviewLine(
                draft.effectiveMode.picto, app.t("reqMode"),
                app.t(if (onSite) "reqModeOnSite" else "reqModeRemote"),
                onEdit = if (editable && specialty != null && specialty.modes.size > 1) ({ edit(RequestStep.MODE) }) else null,
            )
            draft.place?.let {
                ReviewLine(it.picto, app.t("reqPlace"), app.t(it.textKey),
                    onEdit = if (editable) ({ edit(RequestStep.PLACE) }) else null)
            }
            if (onSite) {
                ReviewLine(PictoParcours.ADRESSE, app.t("commune"), draft.commune,
                    onEdit = if (editable) ({ edit(RequestStep.PLACE) }) else null)
            }
            draft.location?.let {
                ReviewLine(PictoParcours.ADRESSE, app.t("reqLandmark"), it.landmark,
                    onEdit = if (editable) ({ edit(RequestStep.ADDRESS) }) else null)
            }
            ReviewLine(PictoParcours.DECRIRE, app.t("describeTextLabel"), draft.description.trim(),
                onEdit = if (editable) ({ edit(RequestStep.DESCRIBE) }) else null)
            if (demo) InfoLine(Icons.Rounded.Info, app.t("serviceRequestDemo"))
            InfoLine(Icons.Rounded.Shield, app.t("serviceRequestNoPay"))
            if (onSite) InfoLine(Icons.Rounded.LocationOn, app.t("reqLocationWhy"))
            if (failure != null) Text(app.t(failure), style = body(14, color = Nexis.danger))
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            PrimaryButton(app.t("sendRequest"), enabled = draft.isComplete && !sending, loading = sending, onClick = send)
        }
    }
}

@Composable
private fun EditLink(onClick: () -> Unit) {
    val app = LocalApp.current
    TextButton(onClick = onClick) { Text(app.t("reqEdit"), style = body(14, FontWeight.SemiBold)) }
}

@Composable
private fun ReviewLine(picto: PictoParcours, label: String, value: String, onEdit: (() -> Unit)? = null) {
    val p = LocalPalette.current
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
        PictoParcoursIcon(picto)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(label, style = body(13, color = p.muted))
            Text(value, style = body(16, color = p.ink))
        }
        if (onEdit != null) EditLink(onEdit)
    }
}

/** « Votre besoin n'est pas dans la liste ? » : le texte part à l'équipe,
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
                Text(app.t("reqOtherTitle"), style = title(20, color = p.ink), modifier = Modifier.weight(1f))
            }
            Text(app.t("reqOtherIntro"), style = body(15, color = p.muted))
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
                supportingText = { Text("${cleanText.length}/500") },
                shape = RoundedCornerShape(16.dp), textStyle = body(16, color = p.ink),
            )
            InfoLine(Icons.Rounded.Shield, app.t("describeNoPay"))
            if (failed) Text(app.t("requestNotSent"), style = body(14, color = Nexis.danger))
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            PrimaryButton(app.t("reqMissingSend"), enabled = valid && !sending, loading = sending, onClick = {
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
