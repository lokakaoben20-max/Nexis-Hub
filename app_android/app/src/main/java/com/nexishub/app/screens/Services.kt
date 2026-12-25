package com.nexishub.app.screens

import android.content.Context
import androidx.compose.animation.AnimatedContent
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
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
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
import androidx.compose.ui.layout.layout
import androidx.compose.ui.unit.Constraints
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
import com.nexishub.app.ui.NewBadge
import com.nexishub.app.ui.Pictogrammes
import com.nexishub.app.ui.PictoParcours
import com.nexishub.app.ui.PictoParcoursIcon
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
    Column(Modifier.fillMaxHeight(0.92f)) {
        SheetHeader(app.t("whichService"), onBack = null, onClose = onClose)
        LazyVerticalGrid(
            columns = GridCells.Adaptive(minSize = 100.dp),
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, bottom = 32.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item(span = { GridItemSpan(maxLineSpan) }) {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text(app.t(if (canRequest) "pickServiceHint" else "servicesComingSoon"), style = body(15, color = p.muted))
                    OutlinedTextField(
                        value = query, onValueChange = { query = it },
                        modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text(app.t("searchService")) },
                        leadingIcon = { Icon(Icons.Rounded.Search, contentDescription = null) },
                        singleLine = true, shape = RoundedCornerShape(28.dp), textStyle = body(16, color = p.ink),
                    )
                    if (canRequest && needle.isEmpty() && kept != null) {
                        KeptCard(kept, onResume = { resume(kept) }, onDelete = { app.keep(null) })
                    }
                    if (filtered.isEmpty()) {
                        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            IllustrationImage(Illustration.AUCUN_RESULTAT, 170.dp)
                            Text(app.t("noServiceMatches"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
                        }
                    }
                }
            }
            items(filtered, key = { it.id }) { item ->
                ServiceCell(
                    item, tours[item.id] ?: 0, delays[item.id] ?: 0L, if (canRequest) ({ onPick(item) }) else null,
                    match = specialtyMatch(item),
                )
            }
            if (canRequest) item(span = { GridItemSpan(maxLineSpan) }) {
                Row(
                    Modifier.fillMaxWidth().nexisCard(p).clickable(role = Role.Button, onClick = onDescribe).padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(Modifier.size(44.dp).background(p.soft, RoundedCornerShape(14.dp)), contentAlignment = Alignment.Center) {
                        PictoParcoursIcon(PictoParcours.DECRIRE, size = 38.dp)
                    }
                    Column(Modifier.weight(1f).padding(horizontal = 14.dp)) {
                        Text(app.t("cantFindService"), style = body(15, FontWeight.SemiBold, p.ink))
                        Text(app.t("cantFindHint"), style = body(13, color = p.muted))
                    }
                    Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.muted)
                }
            }
        }
    }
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
private fun ServiceCell(item: CatalogService, tour: Int, delayMs: Long, onClick: (() -> Unit)?, match: String? = null) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val shape = RoundedCornerShape(20.dp)
    Column(
        Modifier.heightIn(min = 112.dp).clip(shape).background(p.surface, shape).border(0.5.dp, p.line, shape)
            .then(if (onClick != null) Modifier.clickable(role = Role.Button, onClick = onClick) else Modifier)
            .padding(vertical = 12.dp, horizontal = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box {
            ServiceTile(item, 52.dp, tour, delayMs)
            // La pastille déborde sur le coin du carré sans prendre de place :
            // le carré reste centré dans la case, comme les autres.
            if (item.isNew) {
                Box(
                    Modifier.align(Alignment.TopEnd).layout { measurable, constraints ->
                        val badge = measurable.measure(constraints.copy(minWidth = 0, maxWidth = Constraints.Infinity))
                        layout(0, 0) { badge.place(-badge.width + 16.dp.roundToPx(), -4.dp.roundToPx()) }
                    },
                ) { NewBadge() }
            }
        }
        Text(item.label(app.language), style = body(13, FontWeight.SemiBold, p.ink), textAlign = TextAlign.Center, maxLines = 2)
        if (match != null) {
            Text(
                app.t("searchMatchSpecialty", "name" to match), style = body(12, color = p.accent),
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
