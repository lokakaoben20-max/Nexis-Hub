package com.nexishub.app.screens

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.wrapContentWidth
import androidx.compose.foundation.layout.height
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
import androidx.compose.runtime.key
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
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.unit.coerceAtLeast
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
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
import com.nexishub.app.ui.rememberGeste
import com.nexishub.app.ui.rememberReduceMotion
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

/** « Demander un service » en bas à droite. Le « + » reste fixé au bord droit :
 * seule la largeur s'ouvre vers la gauche et le texte arrive en fondu. Au
 * toucher, le « + » tourne et devient « × » (choix de Ben du 2026-12-25). */
@Composable
fun RequestServiceFab(
    label: String,
    expanded: Boolean,
    fanOpen: Boolean,
    resuming: Boolean,
    onClick: () -> Unit,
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
    Row(
        Modifier.height(58.dp)
            .shadow(10.dp, CircleShape, ambientColor = Nexis.brand, spotColor = Nexis.brand)
            .clip(CircleShape)
            .background(Nexis.brand)
            .clickable(interactionSource = press, indication = ripple(color = Color.White), role = Role.Button) {
                taps++
                onClick()
            }
            .semantics { contentDescription = label },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        AnimatedVisibility(
            visible = expanded && !fanOpen,
            enter = expandHorizontally(tween(if (reduceMotion) 0 else 380), expandFrom = Alignment.End) +
                fadeIn(tween(if (reduceMotion) 0 else 260, delayMillis = if (reduceMotion) 0 else 80)),
            exit = shrinkHorizontally(tween(if (reduceMotion) 0 else 320), shrinkTowards = Alignment.End) +
                fadeOut(tween(if (reduceMotion) 0 else 120)),
        ) {
            Text(
                label, style = body(15, FontWeight.SemiBold, Color.White), maxLines = 1,
                modifier = Modifier.padding(start = 20.dp),
            )
        }
        Box(Modifier.size(58.dp), contentAlignment = Alignment.Center) {
            if (resuming) {
                Icon(Icons.AutoMirrored.Rounded.Redo, contentDescription = null, tint = Color.White)
            } else {
                BulleIcone(
                    Bulle.PLUS, t, size = 24.dp, brush = SolidColor(Color.White),
                    modifier = Modifier.graphicsLayer { rotationZ = turn },
                )
            }
        }
    }
}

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

/** L'éventail du « × » (choix de Ben du 2026-12-25, variante B de la maquette
 * « Le plus qui devient croix NexisHub ») : le fond s'assombrit, quatre services
 * s'ouvrent en arc autour du bouton, avec un petit point rouge sur un service
 * nouveau, et la recherche s'allonge à gauche du « × ». Ce qu'on tape remplace
 * l'éventail par ce qui correspond, ou par « Décrire mon besoin ». */
@Composable
fun ServiceFanLayer(
    app: AppModel,
    open: Boolean,
    onClose: () -> Unit,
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
        if (open) 1f else 0f, if (reduceMotion) tween(0) else tween(300), label = "eventail-fond",
    )
    val needle = query.trim()
    val entries: List<CatalogService?> = if (needle.isEmpty()) fanServices(catalog) else {
        val found = catalog.filter { item ->
            item.label(app.language).contains(needle, true) || item.baseName.contains(needle, true) ||
                item.specialties.any { it.label(app.language).contains(needle, true) }
        }
        if (found.isEmpty()) listOf(null) else found.take(4)
    }
    fun pick(item: CatalogService?) {
        onClose()
        app.pickService(if (item != null) RequestResumption.Service(item.id) else RequestResumption.Describe)
    }
    Box(Modifier.fillMaxSize()) {
        if (progress > 0f) {
            Box(
                Modifier.fillMaxSize().graphicsLayer { alpha = progress }
                    .background(Color(0xFF020C1E).copy(alpha = 0.42f))
                    .clickable(
                        interactionSource = remember { MutableInteractionSource() }, indication = null,
                        onClickLabel = app.t("close"),
                    ) { onClose() },
            )
        }
        BoxWithConstraints(
            Modifier.align(Alignment.BottomEnd).then(if (open) Modifier.imePadding() else Modifier)
                .padding(end = 16.dp, bottom = 94.dp),
            contentAlignment = Alignment.BottomEnd,
        ) {
            // Les bulles, posées en arc autour du centre du bouton.
            entries.forEachIndexed { index, item ->
                key(item?.id ?: "describe") {
                    val shown = remember { Animatable(0f) }
                    LaunchedEffect(open) {
                        if (open) {
                            kotlinx.coroutines.delay(if (reduceMotion) 0 else index * 35L)
                            shown.animateTo(1f, if (reduceMotion) tween(0) else spring(dampingRatio = 0.78f, stiffness = 320f))
                        } else shown.animateTo(0f, if (reduceMotion) tween(0) else tween(160))
                    }
                    val angle = Math.toRadians(90.0 + index * 22.0)
                    val radius = 240f * shown.value
                    val bubble = 56.dp
                    Box(
                        Modifier.size(bubble).offset {
                            IntOffset(
                                (cos(angle) * radius.dp.toPx()).roundToInt() - 1.dp.roundToPx(),
                                (-sin(angle) * radius.dp.toPx()).roundToInt() - 1.dp.roundToPx(),
                            )
                        }
                            .graphicsLayer {
                                alpha = shown.value.coerceIn(0f, 1f)
                                scaleX = 0.3f + 0.7f * shown.value
                                scaleY = 0.3f + 0.7f * shown.value
                            },
                        contentAlignment = Alignment.Center,
                    ) {
                        val name = item?.label(app.language) ?: app.t("describeNeed")
                        Box(
                            Modifier.fillMaxSize().shadow(8.dp, CircleShape).clip(CircleShape)
                                .background(p.surface)
                                .clickable(enabled = open, role = Role.Button, onClickLabel = name) { pick(item) }
                                .semantics {
                                    contentDescription = if (item?.isNew == true) app.t("fanNewService", "service" to name) else name
                                },
                            contentAlignment = Alignment.Center,
                        ) {
                            if (item != null) ServiceTile(item, size = 40.dp)
                            else Icon(Icons.Rounded.EditNote, contentDescription = null, tint = p.accent, modifier = Modifier.size(26.dp))
                        }
                        if (item?.isNew == true) {
                            Box(
                                Modifier.align(Alignment.TopEnd).offset(x = (-2).dp, y = 2.dp).size(12.dp)
                                    .background(Nexis.danger, CircleShape).border(2.dp, Color.White, CircleShape),
                            )
                        }
                        Text(
                            name, style = body(12, FontWeight.Bold, Color.White), maxLines = 1, softWrap = false,
                            modifier = Modifier.align(if (index == 0) Alignment.TopEnd else Alignment.TopCenter)
                                .wrapContentWidth(if (index == 0) Alignment.End else Alignment.CenterHorizontally, unbounded = true).offset(y = bubble + 4.dp)
                                .background(Color.Black.copy(alpha = 0.45f), CircleShape).padding(horizontal = 7.dp, vertical = 2.dp),
                        )
                    }
                }
            }
            // La recherche s'allonge à gauche du « × ».
            val width = (maxWidth - 58.dp - 10.dp - 16.dp).coerceAtLeast(160.dp)
            Row(
                Modifier.padding(end = 58.dp + 10.dp).width(width).height(52.dp)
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
                        keyboardActions = KeyboardActions(onSearch = { entries.firstOrNull().let { if (needle.isNotEmpty()) pick(it) } }),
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
    val first = fanServices(catalog)
    val ordered = first + catalog.filter { item -> first.none { it.id == item.id } }
    androidx.compose.foundation.layout.Column(verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(10.dp)) {
        Text(app.t("actionServices"), style = com.nexishub.app.ui.title(18, color = p.ink))
        androidx.compose.foundation.lazy.LazyRow(
            horizontalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(8.dp),
            contentPadding = androidx.compose.foundation.layout.PaddingValues(vertical = 2.dp),
        ) {
            items(ordered.size) { index ->
                val item = ordered[index]
                // Toutes les pastilles en bleu Nexis, comme Plomberie (choix de Ben du 2026-12-25).
                val tint = Nexis.brand
                val name = item.label(app.language)
                Box {
                    Row(
                        Modifier.clip(CircleShape).background(tint.copy(alpha = if (dark) 0.3f else 0.12f))
                            .clickable(role = Role.Button) { app.pickService(RequestResumption.Service(item.id)) }
                            .semantics { contentDescription = if (item.isNew) app.t("fanNewService", "service" to name) else name }
                            .padding(start = 4.dp, end = 14.dp, top = 4.dp, bottom = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        ServiceTile(item, size = 30.dp, fill = if (dark) p.surface else Color.White)
                        Spacer(Modifier.width(8.dp))
                        Text(name, style = body(14, FontWeight.SemiBold, if (dark) p.ink else tint), maxLines = 1)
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
