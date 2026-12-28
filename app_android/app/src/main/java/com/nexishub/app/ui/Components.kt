package com.nexishub.app.ui

import android.provider.Settings
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.draw.drawBehind
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.Construction
import androidx.compose.material3.Icon
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.R
import com.nexishub.app.data.CatalogService
import com.nexishub.app.data.Mission
import com.nexishub.app.data.MissionStatus
import com.nexishub.app.data.PaymentState
import com.nexishub.app.data.Service
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** Pastille ronde du service : le pictogramme bicolore, sans carré, dans un
 * rond (bleu doux par défaut, blanc sur les pastilles de l'accueil ; choix
 * de Ben du 2026-12-26). Un changement de tour déclenche le défilement des
 * pictogrammes du service et le retour à l'icône principale. */
@Composable
fun ServiceTile(icons: List<Int>, size: Dp = 46.dp, tour: Int = 0, delayMs: Long = 0, fill: Color = Color.Unspecified) {
    val p = LocalPalette.current
    // En sombre, un rond clair garde au pictogramme bleu tout son contraste.
    val round = if (fill != Color.Unspecified) fill
        else if (p == NexisPalette.Dark) ROUND_DARK else Nexis.brand.copy(alpha = 0.12f)
    Box(
        Modifier.size(size).clip(CircleShape).background(round).clearAndSetSemantics { },
        contentAlignment = Alignment.Center,
    ) {
        ServicePictogram(icons, size * PICTO_IN_ROUND, tour, delayMs)
    }
}

/** Part du rond occupée par le pictogramme. */
const val PICTO_IN_ROUND = 0.62f

/** Rond des pictogrammes en mode sombre : le bleu clair de l'ancien carré. */
val ROUND_DARK = Color(0xFFD9EAFE)

@Composable
private fun ServicePictogram(icons: List<Int>, size: Dp, tour: Int, delayMs: Long) {
    val reduceMotion = rememberReduceMotion()
    var index by remember(icons) { mutableIntStateOf(0) }
    LaunchedEffect(tour, icons, reduceMotion) {
        if (tour == 0 || icons.size < 2 || reduceMotion) return@LaunchedEffect
        try {
            delay(delayMs)
            for (next in 1 until icons.size) {
                index = next
                delay(TOUR_STEP_MS)
            }
        } finally {
            // Feuille fermée pendant le tour : on revient à l'icône principale.
            index = 0
        }
    }
    val currentIcon = icons.getOrNull(if (reduceMotion) 0 else index) ?: Pictogrammes.fallback.first()
    val modifier = Modifier.size(size).clearAndSetSemantics { }
    if (reduceMotion) {
        Image(painterResource(currentIcon), contentDescription = null, modifier = modifier)
    } else {
        AnimatedContent(
            targetState = currentIcon,
            modifier = modifier,
            transitionSpec = {
                (fadeIn(tween(840)) + scaleIn(tween(840), initialScale = 0.6f)) togetherWith
                    (fadeOut(tween(840)) + scaleOut(tween(840), targetScale = 1.25f))
            },
            label = "pictogramme",
        ) { shown ->
            Image(painterResource(shown), contentDescription = null, modifier = Modifier.size(size))
        }
    }
}

/** Durée d'affichage de chaque objet pendant le tour. */
const val TOUR_STEP_MS = 3_500L

@Composable
fun ServiceTile(item: CatalogService, size: Dp = 46.dp, tour: Int = 0, delayMs: Long = 0, fill: Color = Color.Unspecified) =
    ServiceTile(Pictogrammes.icons(item), size, tour, delayMs, fill)

@Composable
fun ServiceTile(mission: Mission, size: Dp = 46.dp) {
    val item = mission.catalogService
    if (item != null) ServiceTile(item, size) else ServiceTile(Pictogrammes.icons(mission.service), size)
}

@Composable
fun ServiceTile(service: Service, size: Dp = 46.dp) = ServiceTile(Pictogrammes.icons(service), size)

/** « Supprimer les animations » d'Android : les pictogrammes restent fixes. */
@Composable
fun rememberReduceMotion(): Boolean {
    val context = LocalContext.current
    return remember {
        Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f
    }
}

/** Attente Nexis : les pictogrammes des services se relaient au lieu d'un
 * rond qui tourne (choix de Ben du 2026-11-25). Avec « Supprimer les
 * animations », la première icône reste fixe. */
@Composable
fun PictoLoader(label: String, size: Dp = 24.dp, color: Color = Color.White) {
    val reduceMotion = rememberReduceMotion()
    var index by remember { mutableIntStateOf(0) }
    LaunchedEffect(reduceMotion) {
        if (reduceMotion) return@LaunchedEffect
        while (isActive) {
            delay(LOADER_STEP_MS)
            index = (index + 1) % LOADER_ICONS.size
        }
    }
    Box(
        Modifier.size(size).clearAndSetSemantics {
            contentDescription = label
            liveRegion = LiveRegionMode.Polite
        },
        contentAlignment = Alignment.Center,
    ) {
        AnimatedContent(
            targetState = index,
            transitionSpec = {
                (fadeIn(tween(350)) + scaleIn(tween(350), initialScale = 0.55f)) togetherWith
                    (fadeOut(tween(350)) + scaleOut(tween(350), targetScale = 1.25f))
            },
            label = "chargement",
        ) { shown ->
            Icon(painterResource(LOADER_ICONS[shown]), contentDescription = null, tint = color, modifier = Modifier.size(size))
        }
    }
}

/** Les icônes principales des services, dans l'ordre du catalogue. */
val LOADER_ICONS = listOf(
    R.drawable.ph_wrench, R.drawable.ph_lightning, R.drawable.ph_snowflake, R.drawable.ph_laptop, R.drawable.ph_pen_nib,
    R.drawable.ph_scissors, R.drawable.ph_broom, R.drawable.ph_plant, R.drawable.ph_paint_roller, R.drawable.ph_truck,
)
const val LOADER_STEP_MS = 700L

/** « Nouveau » : petite pastille rouge de la maquette. */
@Composable
fun NewBadge() {
    // Un service nouveau : un petit point rouge, sans le mot « Nouveau » (choix
    // de Ben du 2026-12-25). TalkBack dit toujours « Nouveau ».
    val app = LocalApp.current
    val p = LocalPalette.current
    val label = app.t("newBadge")
    Box(
        Modifier.size(12.dp).background(Nexis.danger, CircleShape).border(2.dp, p.surface, CircleShape)
            .semantics { contentDescription = label },
    )
}

/** Bouton principal de l'écran, pleine largeur : bleu Nexis en relief (choix
 * de Ben du 2026-12-23, maquette « Les pièces de l'app NexisHub »). */
@Composable
fun PrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    icon: ImageVector? = null,
    loading: Boolean = false,
) {
    // Pendant l'attente, le bouton garde son bleu : seuls les pictogrammes bougent.
    NexisButton(onClick, modifier, enabled = enabled && !loading, kind = if (loading) NexisButtonKind.LOADING else NexisButtonKind.PRIMARY) {
        if (loading) {
            PictoLoader(label = text, size = 24.dp)
        } else {
            if (icon != null) {
                Icon(icon, contentDescription = null, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
            }
            Text(text, style = body(16, FontWeight.Bold))
        }
    }
}

enum class NexisButtonKind { PRIMARY, SECONDARY, DANGER, LOADING }

/** Bouton de Nexis, le même sur iPhone et Android : aux coins doux, avec un
 * rebord plus foncé dessous ; à l'appui, il descend sur son rebord (maquette
 * « Nouvel aspect NexisHub », choix de Ben du 2026-12-25). */
@Composable
fun NexisButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    kind: NexisButtonKind = NexisButtonKind.PRIMARY,
    tint: Color? = null,
    content: @Composable RowScope.() -> Unit,
) {
    val p = LocalPalette.current
    val source = remember { MutableInteractionSource() }
    val pressed by source.collectIsPressedAsState()
    val down = pressed && enabled
    val ink = tint ?: p.ink
    val (fill, rim, text) = when {
        kind == NexisButtonKind.LOADING -> Triple(Nexis.brand, Color(0xFF0645B8), Color.White)
        !enabled -> Triple(pick(0xFFE6EBF2, 0xFF1E2B42), pick(0xFFCED6E1, 0xFF16223A), pick(0xFF98A2B3, 0xFF6B7A93))
        // Dans l'espace entreprise : le marine du portefeuille.
        kind == NexisButtonKind.PRIMARY && LocalOrgSpace.current -> Triple(Color(0xFF0E3A78), Nexis.navy, Color.White)
        kind == NexisButtonKind.PRIMARY -> Triple(Nexis.brand, Color(0xFF0645B8), Color.White)
        kind == NexisButtonKind.DANGER -> Triple(Color(0xFFE5484D), Color(0xFFB3262B), Color.White)
        else -> Triple(p.surface, p.edgeRim, ink)
    }
    // Bouton blanc : contour fin, comme les cartes.
    val outlined = enabled && kind == NexisButtonKind.SECONDARY
    val sink by animateDpAsState(if (down) 3.dp else 0.dp, tween(80), label = "appui")
    // Le bouton qui devient barre (choix de Ben du 2026-12-24, maquette
    // « Transitions NexisHub ») : pendant l'attente, il se resserre en barre
    // de progression, puis revient.
    val busy = kind == NexisButtonKind.LOADING
    val reduceMotion = rememberReduceMotion()
    val morph = if (reduceMotion) snap<androidx.compose.ui.unit.Dp>() else spring(dampingRatio = 0.8f, stiffness = 500f)
    val faceHeight by animateDpAsState(if (busy) 12.dp else 50.dp, morph, label = "barre-hauteur")
    val radius by animateDpAsState(if (busy) 6.dp else 14.dp, morph, label = "barre-coins")
    val face = RoundedCornerShape(radius)
    val barTint = if (LocalOrgSpace.current) Color(0xFF0E3A78) else Nexis.brand
    Box(modifier.fillMaxWidth().height(54.dp)) {
        if (!busy) {
            Box(Modifier.fillMaxWidth().height(50.dp).offset(y = 4.dp).clip(RoundedCornerShape(14.dp)).background(rim))
        }
        Box(
            Modifier.fillMaxWidth().height(50.dp)
                .graphicsLayer { translationY = sink.toPx() }
                .clickable(interactionSource = source, indication = null, enabled = enabled, role = Role.Button, onClick = onClick),
            contentAlignment = Alignment.Center,
        ) {
            Box(
                Modifier.fillMaxWidth().height(faceHeight).clip(face)
                    .background(if (busy) barTint.copy(alpha = 0.22f) else fill, face)
                    .then(if (outlined && !busy) Modifier.border(1.dp, p.edge, face) else Modifier),
            ) {
                if (busy) NexisBarSweep(barTint, reduceMotion, Modifier.matchParentSize())
            }
            Row(
                Modifier.fillMaxSize().padding(horizontal = 16.dp).graphicsLayer { alpha = if (busy) 0f else 1f },
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                CompositionLocalProvider(LocalContentColor provides text) { content() }
            }
        }
    }
}

/** Le trait qui va et vient dans la barre tant que l'attente dure. */
@Composable
private fun NexisBarSweep(tint: Color, reduceMotion: Boolean, modifier: Modifier) {
    val sweep = rememberInfiniteTransition(label = "barre")
    val t by sweep.animateFloat(
        0f, 1f, infiniteRepeatable(tween(800, easing = FastOutSlowInEasing), RepeatMode.Reverse), label = "trait",
    )
    Box(
        modifier.drawBehind {
            val w = if (reduceMotion) size.width else size.width * 0.35f
            val x = if (reduceMotion) 0f else (size.width - w) * t
            drawRoundRect(
                tint, topLeft = androidx.compose.ui.geometry.Offset(x, 0f),
                size = androidx.compose.ui.geometry.Size(w, size.height),
                cornerRadius = androidx.compose.ui.geometry.CornerRadius(size.height / 2),
            )
        },
    )
}

/** Carte de contenu : surface pleine, coins de 16 et trait fin, sans ombre. */
fun Modifier.nexisCard(palette: NexisPalette, radius: Dp = 16.dp): Modifier {
    val shape = RoundedCornerShape(radius)
    // Le rebord de 2 dp sous la carte, puis la carte et son contour fin.
    return this.drawBehind {
        val r = radius.toPx()
        drawRoundRect(
            palette.edgeRim, topLeft = androidx.compose.ui.geometry.Offset(0f, 2.dp.toPx()), size = size,
            cornerRadius = androidx.compose.ui.geometry.CornerRadius(r, r),
        )
    }.clip(shape).background(palette.surface, shape).border(1.dp, palette.edge, shape)
}

fun MissionStatus.tint(palette: NexisPalette): Color = when (this) {
    MissionStatus.PENDING, MissionStatus.QUOTED, MissionStatus.AWAITING_CONFIRMATION -> Nexis.wait
    MissionStatus.CONFIRMED, MissionStatus.IN_PROGRESS,
    MissionStatus.DIAGNOSTIC_BOOKED, MissionStatus.DIAGNOSING -> palette.accent
    MissionStatus.COMPLETED -> Nexis.ok
    MissionStatus.CANCELLED -> palette.muted
    MissionStatus.DISPUTED -> Nexis.danger
}

fun AppModel.statusLabel(mission: Mission): String = when (mission.status) {
    MissionStatus.PENDING -> when (val offers = mission.diagnosticOffers) {
        null -> t("statusPending")
        0 -> t("diagOffersNone")
        else -> plural("diagOffersReady", offers)
    }
    MissionStatus.DIAGNOSTIC_BOOKED -> t("diagStatusBooked")
    MissionStatus.DIAGNOSING -> t("diagStatusOngoing")
    MissionStatus.QUOTED -> t("statusQuoted", "count" to mission.quotesCount.toString())
    MissionStatus.CONFIRMED -> t("statusConfirmed")
    MissionStatus.IN_PROGRESS -> t("statusInProgress", "name" to (mission.providerName ?: ""))
    MissionStatus.AWAITING_CONFIRMATION -> t("statusAwaiting")
    MissionStatus.COMPLETED -> t("statusCompleted")
    MissionStatus.CANCELLED -> t("statusCancelled")
    MissionStatus.DISPUTED -> t("statusDisputed")
}

fun AppModel.paymentLabel(state: PaymentState): String? = when (state) {
    PaymentState.NONE -> null
    PaymentState.SECURED -> t("paySecured")
    PaymentState.RELEASED -> t("payReleased")
    PaymentState.REFUNDED -> t("payRefunded")
    PaymentState.BLOCKED -> t("payBlocked")
    PaymentState.AVAILABLE -> t("payAvailable")
}

/** « Aujourd'hui », « Hier », sinon la date en chiffres (les noms de mois
 * en lingala ne sont pas encore relus). */
fun AppModel.day(instant: Instant): String {
    val date = instant.atZone(ZoneId.systemDefault()).toLocalDate()
    val today = LocalDate.now()
    return when (date) {
        today -> t("today")
        today.minusDays(1) -> t("yesterday")
        else -> date.format(DateTimeFormatter.ofPattern("dd/MM/yyyy", locale))
    }
}

/** Une mission, façon Winix (choix de Ben du 2026-12-25, maquette « Nexis sur
 * Winix ») : le prix dans un bloc bleu plein à gauche, le service, puis
 * l'état en couleur et la commune. Une mission terminée prend le marine. */
@Composable
fun MissionRow(mission: Mission, modifier: Modifier = Modifier) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val org = LocalOrgSpace.current
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        val amount = mission.amount
        val done = mission.status == MissionStatus.COMPLETED
        val blockFill = when {
            amount == null -> p.grey
            done || org -> if (p == NexisPalette.Dark) Color(0xFF2A4F8F) else Nexis.navy
            else -> Nexis.brand
        }
        Box(
            Modifier.widthIn(min = 92.dp).height(46.dp).clip(RoundedCornerShape(10.dp)).background(blockFill)
                .padding(horizontal = 10.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                when {
                    amount == null -> "—"
                    app.amountsHidden -> "•••"
                    else -> app.money(amount)
                },
                style = body(14, FontWeight.ExtraBold, if (amount == null) p.muted else Color.White), maxLines = 1,
            )
        }
        ServiceTile(mission, 38.dp)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(1.dp)) {
            Text(
                mission.serviceName(app.language), style = body(15, FontWeight.Bold, p.ink),
                maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
            )
            val tint = mission.status.tint(p)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(7.dp).background(tint, CircleShape))
                Spacer(Modifier.width(5.dp))
                Text(
                    app.statusLabel(mission), style = body(13, FontWeight.Bold, tint), maxLines = 1,
                )
                Text(
                    " · ${mission.commune}", style = body(13, FontWeight.Medium, p.muted), maxLines = 1,
                    overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                )
            }
        }
    }
}

/** Écran pas encore construit dans l'app native : on le dit, sans faire
 * semblant (« Bientôt dans l'app »). */
@Composable
fun ComingSoonContent(heading: String, onClose: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Column(
        Modifier.fillMaxWidth().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Box(Modifier.size(64.dp).background(p.soft, CircleShape), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.Construction, contentDescription = null, tint = p.accent, modifier = Modifier.size(30.dp))
        }
        Text(heading, style = title(20, color = p.ink), textAlign = TextAlign.Center)
        Text(app.t("comingSoonText"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
        PrimaryButton(app.t("ok"), onClose, Modifier.padding(top = 8.dp))
    }
}

/** Avatar rond : la photo de profil, ou les initiales sans photo. */
@Composable
fun InitialsAvatar(initials: String, size: Dp = 64.dp, photo: ImageBitmap? = null) {
    Box(
        Modifier.size(size).clip(CircleShape).background(Nexis.brandGradient).clearAndSetSemantics { },
        contentAlignment = Alignment.Center,
    ) {
        if (photo == null) {
            Text(initials, style = title((size.value * 0.34f).toInt(), color = Color.White))
        } else {
            Image(photo, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        }
    }
}

/** Titre de section façon Winix : le titre à gauche, « Tout voir » en gris à droite. */
@Composable
fun SectionHeader(heading: String, onSeeAll: (() -> Unit)? = null) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Row(Modifier.fillMaxWidth().semantics { this.heading() }, verticalAlignment = Alignment.CenterVertically) {
        Text(heading, style = title(17, color = p.ink), modifier = Modifier.weight(1f))
        if (onSeeAll != null) {
            Row(
                Modifier.clip(RoundedCornerShape(10.dp)).clickable(role = Role.Button, onClick = onSeeAll)
                    .padding(horizontal = 6.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(app.t("seeAll"), style = body(13, FontWeight.Medium, p.accent))
                Icon(
                    Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = null, tint = p.accent,
                    modifier = Modifier.size(18.dp),
                )
            }
        }
    }
}

/** Le trait sous la barre du haut : invisible tout en haut de la page, il
 * apparaît en fondu dès que le contenu défile sous la barre (choix de Ben du
 * 2026-12-25). `scrolled` vient d'un `pinnedScrollBehavior` posé sur l'écran. */
@Composable
fun ScrollEdgeLine(scrolled: Boolean) {
    val p = LocalPalette.current
    val shown by androidx.compose.animation.core.animateFloatAsState(if (scrolled) 1f else 0f, tween(180), label = "trait-barre")
    androidx.compose.material3.HorizontalDivider(
        Modifier.graphicsLayer { alpha = shown }, thickness = 1.dp, color = p.edge,
    )
}
