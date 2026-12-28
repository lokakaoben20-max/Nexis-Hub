package com.nexishub.app.screens

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.rounded.Redo
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.EditNote
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.ripple
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.unit.coerceAtLeast
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.data.CatalogService
import com.nexishub.app.data.RequestResumption
import com.nexishub.app.ui.Bulle
import com.nexishub.app.ui.BulleIcone
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisPalette
import com.nexishub.app.ui.ServiceTile
import com.nexishub.app.ui.body
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.rememberGeste
import com.nexishub.app.ui.rememberReduceMotion

/** « Demander un service » (choix de Ben du 2026-12-26, variante B de la
 * maquette « Bouton Demander NexisHub ») : un grand bouton bleu à rebord sur
 * toute la largeur, au-dessus de la barre, qui s'enfonce à l'appui comme les
 * autres boutons. Au toucher, il se replie en « × » rond au bord droit, le
 * « + » tourne, et l'éventail des services s'ouvre (choix du 2026-12-25). */
@Composable
fun RequestServiceFab(
    label: String,
    fanOpen: Boolean,
    resuming: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val reduceMotion = rememberReduceMotion()
    var taps by remember { mutableStateOf(0) }
    val t by rememberGeste(taps)
    val turn by animateFloatAsState(
        if (fanOpen) 135f else 0f,
        if (reduceMotion) tween(0) else spring(dampingRatio = 0.72f, stiffness = 380f),
        label = "fab-croix",
    )
    val press = remember { MutableInteractionSource() }
    val down by press.collectIsPressedAsState()
    val sink by animateDpAsState(if (down) 3.dp else 0.dp, tween(80), label = "demande-appui")
    val corner by animateDpAsState(
        if (fanOpen) REQUEST_FACE / 2 else 14.dp, if (reduceMotion) tween(0) else tween(320), label = "demande-coins",
    )
    val shape = RoundedCornerShape(corner)
    Box(
        modifier
            .animateContentSize(if (reduceMotion) tween(0) else tween(320))
            .then(if (fanOpen) Modifier.width(REQUEST_FACE) else Modifier.fillMaxWidth())
            .height(REQUEST_FACE + REQUEST_RIM),
    ) {
        // Le rebord, plus foncé, dépasse sous la face.
        Box(Modifier.matchParentSize().padding(top = REQUEST_RIM).clip(shape).background(REQUEST_RIM_COLOR))
        Row(
            Modifier.fillMaxWidth().height(REQUEST_FACE)
                .graphicsLayer { translationY = sink.toPx() }
                .clip(shape)
                .background(Nexis.brand)
                .clickable(interactionSource = press, indication = ripple(color = Color.White), role = Role.Button) {
                    taps++
                    onClick()
                }
                .semantics { contentDescription = label },
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (resuming && !fanOpen) {
                Icon(Icons.AutoMirrored.Rounded.Redo, contentDescription = null, tint = Color.White)
            } else {
                BulleIcone(
                    Bulle.PLUS, t, size = 22.dp, brush = SolidColor(Color.White),
                    modifier = Modifier.graphicsLayer { rotationZ = turn },
                )
            }
            AnimatedVisibility(
                visible = !fanOpen,
                enter = fadeIn(tween(if (reduceMotion) 0 else 220, delayMillis = if (reduceMotion) 0 else 120)),
                exit = fadeOut(tween(if (reduceMotion) 0 else 100)),
            ) {
                Text(
                    label, style = body(16, FontWeight.Bold, Color.White), maxLines = 1,
                    overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(start = 10.dp),
                )
            }
        }
    }
}

/** Hauteur de la face du bouton « Demander un service », de son rebord, et
 * ses écarts avec le trait du bloc au-dessus et avec les onglets en dessous. */
val REQUEST_FACE = 58.dp
val REQUEST_RIM = 4.dp
val REQUEST_GAP = 12.dp
val REQUEST_TO_TABS = 2.dp

/** Ce qu'il faut glisser dans un sens pour ranger ou ressortir le bouton. */
val TUCK_THRESHOLD = 24.dp
private val REQUEST_RIM_COLOR = Color(0xFF0645B8)

/** La marge de la page d'accueil, que la rangée de pastilles traverse. */
private val PILLS_BLEED = 18.dp

/** Ce que l'éventail montre : les plus récents d'abord ; un service nouveau
 * prend la dernière place s'il n'y est pas ; le catalogue complète. */
fun fanServices(catalog: List<CatalogService>): List<CatalogService> {
    val recent = catalog.filter { it.lastRequested != null }.sortedByDescending { it.lastRequested }
    val fresh = catalog.firstOrNull { item -> item.isNew && recent.take(4).none { it.id == item.id } }
    val room = if (fresh == null) 4 else 3
    val list = recent.take(room).toMutableList()
    for (item in catalog) {
        if (list.size >= room) break
        if (list.none { it.id == item.id } && item.id != fresh?.id) list += item
    }
    if (fresh != null) list += fresh
    return list
}

/** La carte des services du « × » (choix de Ben du 2026-12-26, variante B
 * « Liste » de la maquette « Carte des services au-dessus de la recherche
 * NexisHub ») : elle remplace l'éventail en arc. Le fond s'assombrit, la
 * recherche s'allonge à gauche du « × » et une carte s'ouvre juste au-dessus,
 * avec une ligne par service : les plus récents, et un service nouveau marqué
 * « Nouveau ». « Tout voir » ouvre la page « Tous les services ». Ce qu'on tape
 * remplace la liste par ce qui correspond ; « Décrire mon besoin » reste en bas. */
@Composable
fun ServiceFanLayer(
    app: AppModel,
    open: Boolean,
    onClose: () -> Unit,
    bottom: androidx.compose.ui.unit.Dp,
    /** Ce que le voile laisse net en bas : le bloc du bouton et des onglets. */
    veilBottom: androidx.compose.ui.unit.Dp = 0.dp,
    button: @Composable () -> Unit,
) {
    val p = LocalPalette.current
    val reduceMotion = rememberReduceMotion()
    var catalog by remember { mutableStateOf(emptyList<CatalogService>()) }
    var query by remember { mutableStateOf("") }
    val focus = remember { FocusRequester() }
    val focusManager = LocalFocusManager.current
    LaunchedEffect(Unit) {
        catalog = runCatching { app.repository.serviceCatalog() }.getOrDefault(emptyList())
    }
    LaunchedEffect(open) {
        if (!open) { query = ""; focusManager.clearFocus() }
        else if (app.capture == "fan-search") query = "fuite"
        else if (app.capture == "fan-nomatch") query = "zzzz"
    }
    BackHandler(enabled = open) { onClose() }
    val progress by animateFloatAsState(
        if (open) 1f else 0f, if (reduceMotion) tween(0) else tween(300), label = "carte-fond",
    )
    // La carte monte de quelques points en apparaissant, en un tiers de seconde.
    val cardShown by animateFloatAsState(
        if (open) 1f else 0f, tween(if (reduceMotion) 200 else 340), label = "carte-services",
    )
    val needle = query.trim()
    val entries: List<CatalogService> = if (needle.isEmpty()) fanServices(catalog) else {
        catalog.filter { item ->
            item.label(app.language).contains(needle, true) || item.baseName.contains(needle, true) ||
                item.specialties.any { it.label(app.language).contains(needle, true) }
        }.take(4)
    }
    fun pick(item: CatalogService?) {
        onClose()
        app.pickService(if (item != null) RequestResumption.Service(item.id) else RequestResumption.Describe)
    }
    Box(Modifier.fillMaxSize()) {
        if (progress > 0f) {
            Box(
                Modifier.fillMaxSize().padding(bottom = veilBottom).graphicsLayer { alpha = progress }
                    .background(Color(0xFF020C1E).copy(alpha = 0.42f))
                    .clickable(
                        interactionSource = remember { MutableInteractionSource() }, indication = null,
                        onClickLabel = app.t("close"),
                    ) { onClose() },
            )
        }
        BoxWithConstraints(
            Modifier.align(Alignment.BottomEnd).fillMaxWidth().then(if (open) Modifier.imePadding() else Modifier)
                .padding(start = 16.dp, end = 16.dp, bottom = bottom),
            contentAlignment = Alignment.BottomEnd,
        ) {
            if (cardShown > 0f) {
                ServiceListCard(
                    app, entries, needle,
                    onPick = { pick(it) },
                    onSeeAll = { onClose(); app.pickService() },
                    modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth()
                        .padding(bottom = REQUEST_FACE + REQUEST_RIM + 10.dp)
                        .graphicsLayer {
                            alpha = cardShown
                            if (!reduceMotion) {
                                translationY = (1f - cardShown) * 16.dp.toPx()
                                val scale = 0.97f + 0.03f * cardShown
                                scaleX = scale; scaleY = scale
                                transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0.5f, 1f)
                            }
                        },
                    enabled = open,
                )
            }
            // La recherche s'allonge à gauche du « × ».
            val width = (maxWidth - REQUEST_FACE - 10.dp).coerceAtLeast(160.dp)
            Row(
                Modifier.padding(end = REQUEST_FACE + 10.dp, bottom = REQUEST_RIM).width(width).height(52.dp)
                    .graphicsLayer {
                        alpha = progress
                        scaleX = 0.1f + 0.9f * progress
                        transformOrigin = androidx.compose.ui.graphics.TransformOrigin(1f, 0.5f)
                    }
                    .shadow(8.dp, CircleShape).clip(CircleShape).background(p.surface)
                    .border(1.dp, p.line, CircleShape)
                    .padding(horizontal = 16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded.Search, contentDescription = null, tint = p.muted, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Box(Modifier.weight(1f)) {
                    if (query.isEmpty()) Text(app.t("searchService"), style = body(15, color = p.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    BasicTextField(
                        query, { query = it }, enabled = open, singleLine = true,
                        textStyle = body(15, FontWeight.Medium, p.ink),
                        cursorBrush = SolidColor(Nexis.brand),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { if (needle.isNotEmpty()) pick(entries.firstOrNull()) }),
                        modifier = Modifier.focusRequester(focus).fillMaxWidth(),
                    )
                }
                if (query.isNotEmpty()) {
                    Icon(
                        Icons.Rounded.Close, contentDescription = app.t("close"), tint = p.muted,
                        modifier = Modifier.size(20.dp).clip(CircleShape).clickable { query = "" },
                    )
                }
            }
            button()
        }
    }
}


/** La carte elle-même : un titre avec « Tout voir », une ligne par service,
 * puis « Décrire mon besoin ». */
@Composable
private fun ServiceListCard(
    app: AppModel,
    entries: List<CatalogService>,
    needle: String,
    onPick: (CatalogService?) -> Unit,
    onSeeAll: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val p = LocalPalette.current
    androidx.compose.foundation.layout.Column(
        modifier.shadow(14.dp, RoundedCornerShape(16.dp), clip = false).nexisCard(p).padding(14.dp),
    ) {
        Row(Modifier.fillMaxWidth().heightIn(min = 44.dp), verticalAlignment = Alignment.CenterVertically) {
            val heading = when {
                needle.isEmpty() -> "yourServices"
                entries.isEmpty() -> "noServiceMatches"
                else -> "searchResults"
            }
            Text(app.t(heading), style = com.nexishub.app.ui.title(14, color = p.ink), modifier = Modifier.weight(1f).padding(start = 2.dp))
            if (needle.isEmpty()) {
                Row(
                    Modifier.clip(RoundedCornerShape(8.dp)).clickable(enabled = enabled, role = Role.Button) { onSeeAll() }
                        .heightIn(min = 44.dp).padding(horizontal = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(app.t("seeAll"), style = body(13, FontWeight.SemiBold, p.accent))
                    Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.accent, modifier = Modifier.size(18.dp))
                }
            }
        }
        entries.forEachIndexed { index, item ->
            if (index > 0) Box(Modifier.fillMaxWidth().height(0.5.dp).background(p.line))
            val name = item.label(app.language)
            Row(
                Modifier.fillMaxWidth().clickable(enabled = enabled, role = Role.Button) { onPick(item) }
                    .semantics(mergeDescendants = true) {
                        contentDescription = if (item.isNew) app.t("fanNewService", "service" to name) else name
                    }
                    .padding(vertical = 7.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                ServiceTile(item, size = 42.dp)
                Spacer(Modifier.width(12.dp))
                androidx.compose.foundation.layout.Column(Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(name, style = body(15, FontWeight.SemiBold, p.ink), maxLines = 1, overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f, fill = false))
                        if (item.isNew) {
                            Spacer(Modifier.width(6.dp))
                            Text(
                                app.t("newPill"), style = body(10, FontWeight.Bold, Color.White),
                                modifier = Modifier.background(Nexis.danger, CircleShape).padding(horizontal = 7.dp, vertical = 1.dp),
                            )
                        }
                    }
                    serviceDetail(app, item, needle)?.let {
                        Text(it, style = body(12, color = p.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
                Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.muted, modifier = Modifier.size(20.dp))
            }
        }
        Row(
            Modifier.padding(top = if (entries.isEmpty()) 4.dp else 10.dp).fillMaxWidth().heightIn(min = 46.dp)
                .clip(RoundedCornerShape(14.dp)).background(Nexis.brand.copy(alpha = 0.1f))
                .clickable(enabled = enabled, role = Role.Button) { onPick(null) }
                .padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Rounded.EditNote, contentDescription = null, tint = p.accent, modifier = Modifier.size(22.dp))
            Spacer(Modifier.width(10.dp))
            Text(app.t("describeNeed"), style = body(14, FontWeight.SemiBold, p.ink), modifier = Modifier.weight(1f))
            Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.muted, modifier = Modifier.size(20.dp))
        }
    }
}

/** Sous le nom : la spécialité trouvée pendant une recherche, sinon quand on
 * l'a demandé, ou qu'il est nouveau. */
private fun serviceDetail(app: AppModel, item: CatalogService, needle: String): String? {
    if (needle.isNotEmpty() && !item.label(app.language).contains(needle, true) && !item.baseName.contains(needle, true)) {
        item.specialties.firstOrNull { it.label(app.language).contains(needle, true) }?.let {
            return app.t("searchMatchSpecialty", "name" to it.label(app.language))
        }
    }
    item.lastRequested?.let { return requestedWhen(it, app.language) }
    return if (item.isNew) app.t("serviceJustAdded") else null
}

/** « Il y a 2 jours » : quand un service a été demandé, dans la langue de
 * l'app (pas celle du téléphone), comme sur iPhone. */
fun requestedWhen(date: java.time.Instant, language: String, now: java.time.Instant = java.time.Instant.now()): String {
    val locale = android.icu.util.ULocale.forLanguageTag(language)
    val formatter = android.icu.text.RelativeDateTimeFormatter.getInstance(locale)
    val zone = java.time.ZoneId.systemDefault()
    val days = java.time.temporal.ChronoUnit.DAYS.between(date.atZone(zone).toLocalDate(), now.atZone(zone).toLocalDate())
    val text = when {
        days <= 0 -> formatter.format(
            android.icu.text.RelativeDateTimeFormatter.Direction.THIS, android.icu.text.RelativeDateTimeFormatter.AbsoluteUnit.DAY,
        )
        days == 1L -> formatter.format(
            android.icu.text.RelativeDateTimeFormatter.Direction.LAST, android.icu.text.RelativeDateTimeFormatter.AbsoluteUnit.DAY,
        )
        else -> {
            val (amount, unit) = when {
                days < 7 -> days to android.icu.text.RelativeDateTimeFormatter.RelativeUnit.DAYS
                days < 30 -> days / 7 to android.icu.text.RelativeDateTimeFormatter.RelativeUnit.WEEKS
                days < 365 -> days / 30 to android.icu.text.RelativeDateTimeFormatter.RelativeUnit.MONTHS
                else -> days / 365 to android.icu.text.RelativeDateTimeFormatter.RelativeUnit.YEARS
            }
            formatter.format(amount.toDouble(), android.icu.text.RelativeDateTimeFormatter.Direction.LAST, unit)
        }
    }
    return text.replaceFirstChar { it.titlecase(java.util.Locale.forLanguageTag(language)) }
}

/** Les services en pastilles : le pictogramme du service et son nom dans sa
 * couleur, sur un fond doux de la même couleur. Les plus récents d'abord, un
 * service nouveau avec son point rouge, puis le reste du catalogue. */
@Composable
fun ServicePills() {
    val app = com.nexishub.app.LocalApp.current
    val p = LocalPalette.current
    val dark = p == NexisPalette.Dark
    var catalog by remember { mutableStateOf(emptyList<CatalogService>()) }
    LaunchedEffect(Unit) { catalog = runCatching { app.repository.serviceCatalog() }.getOrDefault(emptyList()) }
    if (catalog.isEmpty()) return
    // Les services choisis à l'inscription passent en premier, en bleu plein
    // (parcours d'entrée, choix de Ben du 2026-12-28).
    val context = androidx.compose.ui.platform.LocalContext.current
    val mine = remember(catalog) {
        com.nexishub.app.data.EntryChoices.services(context).mapNotNull { id -> catalog.firstOrNull { it.id == id } }
    }
    val first = mine + fanServices(catalog).filter { item -> mine.none { it.id == item.id } }
    val ordered = first + catalog.filter { item -> first.none { it.id == item.id } }
    androidx.compose.foundation.layout.Column(verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(10.dp)) {
        Text(app.t("actionServices"), style = com.nexishub.app.ui.title(18, color = p.ink))
        // Les pastilles passent jusqu'au bord de l'écran, des deux côtés, au
        // lieu de s'arrêter à la marge de la page (choix de Ben du 2026-12-26) :
        // la rangée déborde de la marge, et la première pastille reste alignée
        // sur le titre.
        androidx.compose.foundation.lazy.LazyRow(
            modifier = Modifier.layout { measurable, constraints ->
                val bleed = PILLS_BLEED.roundToPx()
                val wide = constraints.copy(
                    minWidth = constraints.minWidth + bleed * 2,
                    maxWidth = if (constraints.hasBoundedWidth) constraints.maxWidth + bleed * 2 else constraints.maxWidth,
                )
                val placeable = measurable.measure(wide)
                layout(placeable.width - bleed * 2, placeable.height) { placeable.place(-bleed, 0) }
            },
            horizontalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(8.dp),
            contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = PILLS_BLEED, vertical = 2.dp),
        ) {
            items(ordered.size) { index ->
                val item = ordered[index]
                // Toutes les pastilles en bleu Nexis, comme Plomberie (choix de Ben du 2026-12-25).
                val tint = Nexis.brand
                val name = item.label(app.language)
                val chosen = mine.any { it.id == item.id }
                Box {
                    Row(
                        Modifier.clip(CircleShape).background(if (chosen) tint else tint.copy(alpha = if (dark) 0.3f else 0.12f))
                            .clickable(role = Role.Button) { app.pickService(RequestResumption.Service(item.id)) }
                            .semantics { contentDescription = if (item.isNew) app.t("fanNewService", "service" to name) else name }
                            .padding(start = 4.dp, end = 14.dp, top = 4.dp, bottom = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        ServiceTile(item, size = 30.dp, fill = Color.White)
                        Spacer(Modifier.width(8.dp))
                        Text(name, style = body(14, FontWeight.SemiBold, if (chosen) Color.White else if (dark) p.ink else tint), maxLines = 1)
                    }
                    if (item.isNew) {
                        Box(
                            Modifier.align(Alignment.TopEnd).offset(x = 2.dp, y = (-2).dp).size(10.dp)
                                .background(Nexis.danger, CircleShape).border(2.dp, p.bg, CircleShape),
                        )
                    }
                }
            }
        }
    }
}
