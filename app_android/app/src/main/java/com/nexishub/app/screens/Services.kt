package com.nexishub.app.screens

import android.content.Context
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.nexishub.app.LocalApp
import com.nexishub.app.data.ServiceRequestDraft
import com.nexishub.app.data.RequestResumption
import com.nexishub.app.data.KeptRequest
import androidx.compose.ui.graphics.Color
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Button
import androidx.compose.material.icons.rounded.EditNote
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.foundation.shape.CircleShape
import com.nexishub.app.data.AppFeature
import com.nexishub.app.data.CatalogService
import com.nexishub.app.ui.Illustration
import com.nexishub.app.ui.IllustrationImage
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Pictogrammes
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.ServiceTile
import com.nexishub.app.ui.body
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.title
import androidx.core.content.edit
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private const val TOUR_SEEN_KEY = "tourPictogrammesVu"

private sealed interface PickerStep {
    data object Grid : PickerStep
    data class Request(val item: CatalogService) : PickerStep
    data object Describe : PickerStep
    /** Demande laissée en route ou qui n'est pas partie. */
    data class Resume(val draft: ServiceRequestDraft, val refusal: String?) : PickerStep
}

/** « Quel service ? » : le catalogue publié par le serveur, en grille,
 * avec recherche, dans une feuille Material 3. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ServicePickerSheet(onDismiss: () -> Unit, onRequested: () -> Unit) {
    val p = LocalPalette.current
    val state = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val app = LocalApp.current
    // Ce que le bouton « Reprendre » ou la liste des missions demande de rouvrir.
    var step by remember {
        val failed = app.resumption as? RequestResumption.Failed
        mutableStateOf<PickerStep>(
            when {
                failed != null -> PickerStep.Resume(failed.draft, failed.refusal)
                app.resumption is RequestResumption.Describe -> PickerStep.Describe
                else -> PickerStep.Grid
            },
        )
    }
    // La demande gardée se rouvre depuis la grille, une fois le catalogue lu.
    LaunchedEffect(Unit) { if (app.resumption is RequestResumption.Failed || app.resumption is RequestResumption.Describe) app.resumption = null }
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = state, containerColor = p.bg) {
        AnimatedContent(targetState = step, label = "picker") { current ->
            when (current) {
                PickerStep.Grid -> ServiceGrid(
                    onClose = onDismiss, onPick = { step = PickerStep.Request(it) },
                    onDescribe = { step = PickerStep.Describe },
                    onResume = { step = PickerStep.Resume(it, null) },
                )
                is PickerStep.Request -> RequestFlow(current.item, onBack = { step = PickerStep.Grid }, onDone = onRequested)
                is PickerStep.Resume -> RequestFlow(
                    current.draft.service, onBack = { step = PickerStep.Grid }, onDone = onRequested,
                    resuming = current.draft, refusal = current.refusal,
                )
                PickerStep.Describe -> DescribeForm(onBack = { step = PickerStep.Grid }, onDone = onDismiss)
            }
        }
    }
}

@Composable
private fun SheetHeader(heading: String, onBack: (() -> Unit)?, onClose: (() -> Unit)?) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (onBack != null) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, contentDescription = app.t("back")) }
        } else {
            Box(Modifier.size(48.dp))
        }
        Text(heading, style = title(18, color = p.ink), textAlign = TextAlign.Center, modifier = Modifier.weight(1f))
        if (onClose != null) {
            IconButton(onClick = onClose) { Icon(Icons.Rounded.Close, contentDescription = app.t("close")) }
        } else {
            Box(Modifier.size(48.dp))
        }
    }
}

@Composable
private fun ServiceGrid(
    onClose: () -> Unit,
    onPick: (CatalogService) -> Unit,
    onDescribe: () -> Unit,
    onResume: (ServiceRequestDraft) -> Unit,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val context = LocalContext.current
    var catalog by remember { mutableStateOf(emptyList<CatalogService>()) }
    var query by remember { mutableStateOf("") }
    // Compteur de tours par service (un changement lance un tour) et décalage
    // de départ de chaque carré.
    val tours = remember { mutableStateMapOf<String, Int>() }
    val delays = remember { mutableStateMapOf<String, Long>() }
    // Demandes pas encore branchées : le catalogue se regarde seulement, sans
    // rien qui fasse semblant d'envoyer.
    val canRequest = app.has(AppFeature.REQUESTS)
    /** Rouvre la demande gardée sur le catalogue du jour ; un service retiré l'efface. */
    fun resume(kept: KeptRequest) {
        // Catalogue illisible (coupure) : la demande reste gardée.
        if (catalog.isEmpty()) return
        val draft = kept.draft(catalog)
        if (draft == null) app.keep(null) else onResume(draft)
    }
    LaunchedEffect(Unit) {
        catalog = attempt { app.repository.serviceCatalog() }.orEmpty()
        if (app.capture == "services-search") query = "fuite"
        if (app.capture == "services-nomatch") query = "zzzz"
        (app.resumption as? RequestResumption.Kept)?.let { resume(it.request) }
        // Un service touché dans l'éventail du « × » : sa demande s'ouvre directement.
        (app.resumption as? RequestResumption.Service)?.let { s -> catalog.firstOrNull { it.id == s.id }?.let(onPick) }
        app.resumption = null
    }
    // La première fois (une seule fois par appareil), chaque carré fait un tour
    // de ses objets, l'un après l'autre, puis se fixe. Ensuite, tant que la
    // feuille reste ouverte sans recherche, un seul carré refait de temps en
    // temps un tour discret. « Supprimer les animations » coupe tout (ServiceTile).
    LaunchedEffect(catalog) {
        val animated = catalog.filter { Pictogrammes.icons(it).size > 1 }
        if (animated.isEmpty()) return@LaunchedEffect
        val prefs = context.getSharedPreferences("nexis", Context.MODE_PRIVATE)
        if (!prefs.getBoolean(TOUR_SEEN_KEY, false)) {
            prefs.edit { putBoolean(TOUR_SEEN_KEY, true) }
            animated.forEachIndexed { position, item ->
                delays[item.id] = 1_000L + position * 400L
                tours[item.id] = (tours[item.id] ?: 0) + 1
            }
        }
        while (true) {
            delay(25_000)
            if (query.isNotBlank()) continue
            val item = animated.random()
            delays[item.id] = 0L
            tours[item.id] = (tours[item.id] ?: 0) + 1
        }
    }
    val needle = query.trim()
    // La spécialité qui a fait trouver un service, quand ce n'est pas son nom :
    // « fuite » trouve la plomberie.
    fun specialtyMatch(item: CatalogService): String? {
        if (needle.isEmpty() || item.label(app.language).contains(needle, ignoreCase = true) ||
            item.baseName.contains(needle, ignoreCase = true)
        ) return null
        return item.specialties.map { it.label(app.language) }.firstOrNull { it.contains(needle, ignoreCase = true) }
    }
    // La recherche accepte le nom affiché, le nom d'origine du catalogue et
    // le nom des spécialités.
    val filtered = if (needle.isEmpty()) catalog else catalog.filter {
        it.label(app.language).contains(needle, ignoreCase = true) || it.baseName.contains(needle, ignoreCase = true) ||
            specialtyMatch(it) != null
    }
    val kept = app.keptRequest
    // Familles dans l'ordre du catalogue du serveur.
    val families = filtered.groupBy { serviceFamilyKey(it.category) }.toList()
    val list = rememberLazyListState()
    val focusManager = LocalFocusManager.current
    var searching by remember { mutableStateOf(false) }
    // La recherche se range en loupe à côté du titre quand on descend, et
    // revient en haut de page ou au toucher de la loupe (choix de Ben du 2026-12-26).
    var compact by remember { mutableStateOf(false) }
    val density = androidx.compose.ui.platform.LocalDensity.current
    LaunchedEffect(list) {
        snapshotFlow { list.firstVisibleItemIndex to list.firstVisibleItemScrollOffset }.collect { (index, offset) ->
            val atTop = index == 0 && offset <= with(density) { 4.dp.toPx() }
            val past = index > 0 || offset > with(density) { TUCK_THRESHOLD.toPx() }
            if (atTop) compact = false else if (past && !searching && query.isEmpty()) compact = true
        }
    }
    val reduceMotion = com.nexishub.app.ui.rememberReduceMotion()
    val motion = if (reduceMotion) tween<Float>(200) else tween(380, easing = FastOutSlowInEasing)
    val titleSize by animateFloatAsState(if (compact) 13.5f else 16f, motion, label = "titre-services")
    val searchFocus = remember { FocusRequester() }
    val scope = rememberCoroutineScope()
    Column(Modifier.fillMaxHeight(0.92f)) {
        // Le titre, avec la loupe quand la recherche est rangée.
        Row(
            Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RoundIconButton(Icons.Rounded.Close, app.t("close"), onClose)
            Spacer(Modifier.width(12.dp))
            Text(
                app.t("allServices"), style = title(16, color = p.ink).copy(fontSize = titleSize.sp), maxLines = 1,
                modifier = Modifier.weight(1f),
            )
            AnimatedVisibility(
                compact, enter = fadeIn(tween(250)) + scaleIn(initialScale = 0.6f),
                exit = fadeOut(tween(200)) + scaleOut(targetScale = 0.6f),
            ) {
                RoundIconButton(Icons.Rounded.Search, app.t("searchService")) {
                    compact = false
                    scope.launch { delay(250); runCatching { searchFocus.requestFocus() } }
                }
            }
        }
        if (compact) Box(Modifier.fillMaxWidth().height(0.5.dp).background(p.line))
        AnimatedVisibility(
            !compact,
            enter = if (reduceMotion) fadeIn(tween(200)) else expandVertically(tween(380)) + fadeIn(tween(300)),
            exit = if (reduceMotion) fadeOut(tween(200)) else shrinkVertically(tween(380)) + fadeOut(tween(250)),
        ) {
            Row(
                Modifier.padding(horizontal = 16.dp).padding(bottom = 4.dp).fillMaxWidth().height(48.dp).nexisCard(p)
                    .padding(horizontal = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded.Search, contentDescription = null, tint = p.muted, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Box(Modifier.weight(1f)) {
                    if (query.isEmpty()) Text(app.t("searchService"), style = body(15, color = p.muted), maxLines = 1)
                    BasicTextField(
                        query, { query = it }, singleLine = true, textStyle = body(15, color = p.ink),
                        cursorBrush = SolidColor(Nexis.brand),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { focusManager.clearFocus() }),
                        modifier = Modifier.fillMaxWidth().focusRequester(searchFocus).onFocusChanged { searching = it.isFocused },
                    )
                }
                if (query.isNotEmpty()) {
                    Icon(
                        Icons.Rounded.Close, contentDescription = app.t("close"), tint = p.muted,
                        modifier = Modifier.size(20.dp).clip(CircleShape).clickable { query = "" },
                    )
                }
            }
        }
        LazyColumn(
            state = list, modifier = Modifier.weight(1f),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (!canRequest) item { Text(app.t("servicesComingSoon"), style = body(14, color = p.muted)) }
            if (canRequest && needle.isEmpty() && kept != null) item {
                KeptCard(kept, onResume = { resume(kept) }, onDelete = { app.keep(null) })
            }
            if (filtered.isEmpty()) item {
                Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    IllustrationImage(Illustration.AUCUN_RESULTAT, 170.dp)
                    Text(app.t("noServiceMatches"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
                }
            }
            items(families, key = { it.first }) { (family, items) ->
                Column(Modifier.fillMaxWidth().nexisCard(p).padding(start = 10.dp, end = 10.dp, top = 12.dp, bottom = 8.dp)) {
                    Text(serviceFamilyTitle(family, app), style = title(12, color = p.muted).copy(fontSize = 11.5.sp), modifier = Modifier.padding(horizontal = 4.dp))
                    Spacer(Modifier.height(8.dp))
                    items.chunked(3).forEach { row ->
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            row.forEach { item ->
                                ServiceCell(
                                    item, tours[item.id] ?: 0, delays[item.id] ?: 0L,
                                    if (canRequest) ({ onPick(item) }) else null,
                                    match = specialtyMatch(item), modifier = Modifier.weight(1f),
                                )
                            }
                            repeat(3 - row.size) { Spacer(Modifier.weight(1f)) }
                        }
                    }
                }
            }
        }
        // « Décrire mon besoin », fixé en bas pendant tout le défilement.
        if (canRequest) {
            Box(Modifier.fillMaxWidth().height(0.5.dp).background(p.line))
            Row(
                Modifier.background(p.surface).padding(start = 16.dp, end = 16.dp, top = 10.dp, bottom = 8.dp)
                    .navigationBarsPadding().fillMaxWidth().heightIn(min = 48.dp)
                    .clip(RoundedCornerShape(14.dp)).background(Nexis.brand.copy(alpha = 0.1f))
                    .clickable(role = Role.Button, onClickLabel = app.t("cantFindHint"), onClick = onDescribe)
                    .padding(horizontal = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded.EditNote, contentDescription = null, tint = p.accent, modifier = Modifier.size(22.dp))
                Spacer(Modifier.width(10.dp))
                Text(app.t("describeNeed"), style = body(14, FontWeight.SemiBold, p.ink), modifier = Modifier.weight(1f))
                Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.muted)
            }
        }
    }
}

/** Bouton rond à contour fin, pour fermer la page ou rouvrir la recherche. */
@Composable
private fun RoundIconButton(icon: androidx.compose.ui.graphics.vector.ImageVector, label: String, onClick: () -> Unit) {
    val p = LocalPalette.current
    Box(
        Modifier.size(40.dp).clip(CircleShape).background(p.surface, CircleShape).border(1.dp, p.edge, CircleShape)
            .clickable(role = Role.Button, onClickLabel = label, onClick = onClick)
            .semantics { contentDescription = label },
        contentAlignment = Alignment.Center,
    ) { Icon(icon, contentDescription = null, tint = p.ink, modifier = Modifier.size(19.dp)) }
}

/** La famille d'un service, telle que le serveur la publie. */
fun serviceFamilyKey(category: String?): String = category?.trim()?.takeIf { it.isNotEmpty() } ?: "Autre"

/** Le titre d'une famille dans la langue de l'app ; une famille que l'app ne
 * connaît pas garde le nom du serveur. */
fun serviceFamilyTitle(key: String, app: com.nexishub.app.AppModel): String = when (key) {
    "Maison" -> app.t("familyHome")
    "Digital" -> app.t("familyDigital")
    "Beauté" -> app.t("familyBeauty")
    "Autre" -> app.t("familyOther")
    else -> key
}

/** La demande laissée en route, à reprendre ou à effacer. */
@Composable
private fun KeptCard(kept: KeptRequest, onResume: () -> Unit, onDelete: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Row(Modifier.fillMaxWidth().nexisCard(p).padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(40.dp).background(p.soft, CircleShape), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.EditNote, contentDescription = null, tint = p.accent)
        }
        Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
            Text(app.t("reqKeptTitle", "service" to kept.serviceName(app.language)), style = body(15, FontWeight.SemiBold, p.ink))
            Text(app.t("reqKeptHint"), style = body(13, color = p.muted))
        }
        IconButton(onClick = onDelete) {
            Icon(Icons.Rounded.DeleteOutline, contentDescription = app.t("reqKeptDelete"), tint = p.muted)
        }
        Button(
            onClick = onResume,
            colors = ButtonDefaults.buttonColors(containerColor = p.accent, contentColor = Color.White),
            contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
        ) { Text(app.t("reqKeptResume"), style = body(14, FontWeight.SemiBold)) }
    }
}

@Composable
private fun ServiceCell(
    item: CatalogService, tour: Int, delayMs: Long, onClick: (() -> Unit)?, match: String? = null,
    modifier: Modifier = Modifier,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val name = item.label(app.language)
    Column(
        modifier.heightIn(min = 70.dp).clip(RoundedCornerShape(12.dp))
            .then(if (onClick != null) Modifier.clickable(role = Role.Button, onClick = onClick) else Modifier)
            .semantics(mergeDescendants = true) {
                contentDescription = if (item.isNew) app.t("fanNewService", "service" to name) else name
            }
            .padding(vertical = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(5.dp),
    ) {
        // Ronds de 40 dp et noms en 9,5 (choix de Ben du 2026-12-26).
        Box {
            ServiceTile(item, 40.dp, tour, delayMs)
            if (item.isNew) {
                Box(
                    Modifier.align(Alignment.TopEnd).size(9.dp)
                        .background(Nexis.danger, CircleShape).border(2.dp, p.surface, CircleShape),
                )
            }
        }
        Text(name, style = body(10, FontWeight.Medium, p.ink).copy(fontSize = 9.5.sp, lineHeight = 12.sp), textAlign = TextAlign.Center, maxLines = 2)
        if (match != null) {
            Text(
                app.t("searchMatchSpecialty", "name" to match), style = body(9, color = p.accent),
                textAlign = TextAlign.Center, maxLines = 2,
            )
        }
    }
}

/** « Décrire mon besoin » : une demande libre transmise à l'équipe. */
@Composable
private fun DescribeForm(onBack: () -> Unit, onDone: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var heading by remember { mutableStateOf("") }
    var text by remember { mutableStateOf("") }
    // Même clé à chaque nouvel essai du même texte : jamais deux envois.
    var key by remember { mutableStateOf(java.util.UUID.randomUUID().toString()) }
    var sending by remember { mutableStateOf(false) }
    var sent by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    val valid = heading.isNotBlank() && text.trim().length >= 10

    Column(Modifier.fillMaxHeight(0.92f).imePadding()) {
        SheetHeader(app.t("describeNeed"), onBack = onBack, onClose = null)
        Column(
            Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(app.t("describeLead"), style = body(15, color = p.muted))
            OutlinedTextField(
                value = heading, onValueChange = { heading = it; key = java.util.UUID.randomUUID().toString() }, modifier = Modifier.fillMaxWidth(),
                label = { Text(app.t("describeTypeLabel")) }, placeholder = { Text(app.t("describeTypeHint")) },
                singleLine = true, shape = RoundedCornerShape(16.dp), textStyle = body(16, color = p.ink),
            )
            OutlinedTextField(
                value = text, onValueChange = { text = it.take(500); key = java.util.UUID.randomUUID().toString() },
                modifier = Modifier.fillMaxWidth().heightIn(min = 140.dp),
                label = { Text(app.t("describeTextLabel")) }, placeholder = { Text(app.t("describeTextHint")) },
                shape = RoundedCornerShape(16.dp), textStyle = body(16, color = p.ink),
            )
            InfoLine(Icons.Rounded.Shield, app.t("describeNoPay"))
            if (failed) Text(app.t("requestNotSent"), style = body(14, color = Nexis.danger))
        }
        Box(Modifier.navigationBarsPadding().padding(horizontal = 20.dp, vertical = 8.dp)) {
            PrimaryButton(app.t("sendRequest"), enabled = valid, loading = sending, onClick = {
                sending = true
                scope.launch {
                    runCatching { app.repository.sendFreeRequest(heading, text, key) }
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
            title = { Text(app.t("requestSent")) },
            text = { Text(app.t("requestSentText"), style = body(15)) },
            confirmButton = { TextButton(onClick = onDone) { Text(app.t("backHome")) } },
        )
    }
}
