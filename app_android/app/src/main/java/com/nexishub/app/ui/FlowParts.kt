package com.nexishub.app.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.automirrored.rounded.Undo
import androidx.compose.material.icons.rounded.AccountBalanceWallet
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.Star
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.screens.MaintenanceCard
import com.nexishub.app.screens.showsMaintenanceCard
import com.nexishub.app.data.Mission
import com.nexishub.app.data.MobileOperator
import com.nexishub.app.data.PaymentState
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import kotlin.math.ceil

// Pièces communes aux écrans de mission (suivi, devis, paiement, litige,
// espace prestataire). Mêmes couleurs que l'app Flutter (ui/common.dart,
// ui/parts.dart), posées dans le style Android validé.

// Dates et heures

private val weekdays = mapOf(
    "fr" to listOf("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"),
    "ln" to listOf(
        "mokɔlɔ ya yambo", "mokɔlɔ ya mibale", "mokɔlɔ ya misato", "mokɔlɔ ya minei",
        "mokɔlɔ ya mitano", "mposɔ", "lomingo",
    ),
    "en" to listOf("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
)
private val shortWeekdays = mapOf(
    "fr" to listOf("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."),
    "en" to listOf("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
)

/** « 9 h », « 8 h 41 » ; en anglais « 9 am », « 8:41 am ». */
fun clockText(time: Instant, language: String, zone: ZoneId = ZoneId.systemDefault()): String {
    val local = time.atZone(zone)
    val hour = local.hour
    val minute = local.minute
    val mm = minute.toString().padStart(2, '0')
    if (language == "en") {
        val h = if (hour % 12 == 0) 12 else hour % 12
        val suffix = if (hour < 12) "am" else "pm"
        return if (minute == 0) "$h $suffix" else "$h:$mm $suffix"
    }
    return if (minute == 0) "$hour h" else "$hour h $mm"
}

/** Jours entiers qui restent avant `until` (au moins 1 tant que ce n'est
 * pas passé, 0 ensuite). */
fun daysLeft(until: Instant, now: Instant = Instant.now()): Int {
    val left = Duration.between(now, until)
    if (left.isNegative || left.isZero) return 0
    return ceil(left.toMinutes() / (24.0 * 60)).toInt()
}

fun AppModel.clock(time: Instant): String = clockText(time, language)

/** « samedi 9 h » (ou « Samedi 9 h »). */
fun AppModel.slot(time: Instant, capital: Boolean = false): String {
    val days = weekdays[language] ?: weekdays.getValue("fr")
    val text = "${days[time.atZone(ZoneId.systemDefault()).dayOfWeek.value - 1]} ${clock(time)}"
    return if (capital) text.replaceFirstChar { it.uppercase() } else text
}

/** « 13 h » aujourd'hui, sinon « sam. 13 h » (le lingala garde le jour entier). */
fun AppModel.stamp(time: Instant): String {
    val local = time.atZone(ZoneId.systemDefault())
    if (local.toLocalDate() == LocalDate.now()) return clock(time)
    val days = shortWeekdays[language] ?: weekdays[language] ?: weekdays.getValue("fr")
    return "${days[local.dayOfWeek.value - 1]} ${clock(time)}"
}

/** « 4,9 » (« 4.9 » en anglais). */
fun AppModel.rating(value: Double): String {
    val text = String.format(java.util.Locale.ROOT, "%.1f", value)
    return if (language == "en") text else text.replace('.', ',')
}

/** « Plomberie · Gombe ». */
fun AppModel.place(mission: Mission): String = "${mission.serviceName(language)} · ${mission.commune}"

// Couleurs claires et sombres

@Composable
@ReadOnlyComposable
fun pick(light: Long, dark: Long): Color = Color(if (LocalPalette.current == NexisPalette.Dark) dark else light)

// Pastilles

enum class PillTone(val light: Pair<Long, Long>, val dark: Pair<Long, Long>) {
    SECURED(0xFFE8F0FE to 0xFF0A3D9E, 0xFF1A2B4D to 0xFF8DB4FF),
    OK(0xFFE3F5EA to 0xFF17663A, 0xFF12301F to 0xFF5BD08A),
    INFO(0xFFECECF8 to 0xFF3B3E80, 0xFF22234A to 0xFFB3B5F2),
    WARN(0xFFFFF1D6 to 0xFF7A4E00, 0xFF33270D to 0xFFF2C661),
    WAIT(0xFFEEF1F5 to 0xFF4E5B70, 0xFF1A2740 to 0xFFA9B4C6),
    BAD(0xFFFDECEA to 0xFFB42318, 0xFF3A1715 to 0xFFFF8A80),
}

@Composable
fun Pill(tone: PillTone, text: String, icon: ImageVector? = null) {
    val dark = LocalPalette.current == NexisPalette.Dark
    val (background, foreground) = if (dark) tone.dark else tone.light
    Row(
        Modifier.background(Color(background), RoundedCornerShape(9.dp)).padding(horizontal = 10.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(5.dp),
    ) {
        if (icon != null) Icon(icon, contentDescription = null, tint = Color(foreground), modifier = Modifier.size(13.dp))
        Text(text, style = body(12, FontWeight.SemiBold, Color(foreground)), maxLines = 1)
    }
}

/** L'état de l'argent, avec sa couleur de la charte. */
@Composable
fun PaymentPill(state: PaymentState, text: String? = null) {
    val app = LocalApp.current
    val (icon, tone) = when (state) {
        PaymentState.SECURED -> Icons.Rounded.VerifiedUser to PillTone.SECURED
        PaymentState.RELEASED -> Icons.Rounded.CheckCircle to PillTone.OK
        PaymentState.REFUNDED -> Icons.AutoMirrored.Rounded.Undo to PillTone.INFO
        PaymentState.BLOCKED -> Icons.Rounded.Lock to PillTone.BAD
        PaymentState.AVAILABLE -> Icons.Rounded.AccountBalanceWallet to PillTone.OK
        PaymentState.NONE -> Icons.Rounded.Schedule to PillTone.WAIT
    }
    Pill(tone, text ?: app.paymentLabel(state).orEmpty(), icon)
}

/** Un montant en pastille bleue pleine (modèles de Ben du 2026-12-25), avec le
 * bouclier quand l'argent est sécurisé chez NexisHub. */
@Composable
fun AmountPill(text: String, secured: Boolean = false) {
    val app = LocalApp.current
    Row(
        Modifier.background(if (LocalOrgSpace.current) Color(0xFF0E3A78) else Nexis.brand, CircleShape).padding(horizontal = 10.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (secured) {
            Icon(Icons.Rounded.VerifiedUser, contentDescription = null, tint = Color.White, modifier = Modifier.size(12.dp))
            Spacer(Modifier.width(5.dp))
        }
        Text(if (app.amountsHidden) "•••" else text, style = title(13, color = Color.White), maxLines = 1)
    }
}

// Notes

enum class NoteKind { INFO, VIOLET, DANGER }

/** Encadré d'information (bleu), de décision (violet) ou d'argent bloqué (rouge). */
@Composable
fun InfoNote(text: String, kind: NoteKind = NoteKind.INFO, icon: ImageVector = Icons.Rounded.Info) {
    val (background, foreground) = when (kind) {
        NoteKind.INFO -> pick(0xFFE8F0FE, 0xFF1A2B4D) to pick(0xFF0A3D9E, 0xFF8DB4FF)
        NoteKind.VIOLET -> pick(0xFFECECF8, 0xFF22234A) to pick(0xFF3B3E80, 0xFFB3B5F2)
        NoteKind.DANGER -> pick(0xFFFFF6F5, 0xFF3A1715) to pick(0xFF7A3A33, 0xFFFFB4AB)
    }
    // Le trait de couleur à gauche, la marque des notes Nexis.
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(background)
            .drawBehind { drawRect(foreground, size = androidx.compose.ui.geometry.Size(4.dp.toPx(), size.height)) }
            .padding(start = 18.dp, top = 14.dp, end = 14.dp, bottom = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Icon(icon, contentDescription = null, tint = foreground, modifier = Modifier.size(18.dp))
        Text(text, style = body(14, color = foreground), modifier = Modifier.weight(1f))
    }
}

// Personnes

/** Rond coloré à initiales (couleur donnée par le serveur). */
@Composable
fun PersonAvatar(initials: String, color: Long, size: Dp = 44.dp) {
    Box(Modifier.size(size).background(Color(color), CircleShape).clearAndSetSemantics { }, contentAlignment = Alignment.Center) {
        Text(initials, style = body((size.value / 3).toInt(), FontWeight.Bold, Color.White))
    }
}

/** « ★ 4,9 (128) ». */
@Composable
fun Stars(rating: Double, reviews: Int) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(3.dp)) {
        Icon(Icons.Rounded.Star, contentDescription = null, tint = Color(0xFFE3A008), modifier = Modifier.size(15.dp))
        Text("${app.rating(rating)} ($reviews)", style = body(13, FontWeight.SemiBold, p.ink))
    }
}

/** Une personne et sa note, avec des boutons ronds à droite. */
@Composable
fun PersonHeader(
    initials: String,
    color: Long,
    name: String,
    rating: Double? = null,
    reviews: Int? = null,
    subtitle: String? = null,
    trailing: @Composable RowScope.() -> Unit = {},
) {
    val p = LocalPalette.current
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        PersonAvatar(initials, color)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Text(name, style = body(15, FontWeight.Bold, p.ink))
            if (rating != null && reviews != null) Stars(rating, reviews)
            if (subtitle != null) {
                Text(subtitle, style = body(13, color = p.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        trailing()
    }
}

/** Bouton rond bleu clair (appeler, écrire). */
@Composable
fun RoundIconButton(icon: ImageVector, label: String, size: Dp = 42.dp, onClick: () -> Unit) {
    val p = LocalPalette.current
    Box(
        Modifier.size(size).clip(RoundedCornerShape(size * 0.3f)).background(p.soft)
            .clickable(role = Role.Button, onClickLabel = label, onClick = onClick)
            .semantics { this.contentDescription = label },
        contentAlignment = Alignment.Center,
    ) {
        Icon(icon, contentDescription = null, tint = p.softInk, modifier = Modifier.size(size * 0.45f))
    }
}

// Étapes

enum class StepState { DONE, NOW, TODO }

data class StepItem(val title: String, val sub: String? = null, val time: String? = null, val state: StepState)

/** Frise des étapes : points bleus pleins pour les étapes faites, point
 * entouré pour l'étape en cours, trait bleu entre les faites. */
@Composable
fun StepList(items: List<StepItem>) {
    val p = LocalPalette.current
    val grey = pick(0xFFE3E7EE, 0xFF22314B)
    Column {
        items.forEachIndexed { index, item ->
            Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min).semantics(mergeDescendants = true) { }) {
                Column(Modifier.width(22.dp).fillMaxHeight(), horizontalAlignment = Alignment.CenterHorizontally) {
                    StepDot(item.state, p)
                    if (index < items.lastIndex) {
                        Box(Modifier.width(2.dp).weight(1f).background(if (item.state == StepState.DONE) Nexis.brand else grey))
                    }
                }
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f).padding(top = 1.dp, bottom = if (index < items.lastIndex) 16.dp else 0.dp)) {
                    Text(
                        item.title,
                        style = body(
                            15, if (item.state == StepState.TODO) FontWeight.Medium else FontWeight.Bold,
                            if (item.state == StepState.TODO) pick(0xFF8A94A6, 0xFF7D8AA3) else p.ink,
                        ),
                    )
                    if (item.sub != null) Text(item.sub, style = body(13, color = p.muted))
                }
                if (item.time != null) {
                    Text(item.time, style = body(12, FontWeight.Medium, p.muted), modifier = Modifier.padding(start = 10.dp, top = 2.dp))
                }
            }
        }
    }
}

@Composable
private fun StepDot(state: StepState, p: NexisPalette) {
    when (state) {
        StepState.DONE -> Box(Modifier.size(22.dp).background(Nexis.brand, CircleShape), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.Check, contentDescription = null, tint = Color.White, modifier = Modifier.size(13.dp))
        }
        StepState.NOW -> Box(
            Modifier.size(22.dp).background(p.surface, CircleShape).border(2.dp, Nexis.brand, CircleShape),
            contentAlignment = Alignment.Center,
        ) { Box(Modifier.size(8.dp).background(Nexis.brand, CircleShape)) }
        StepState.TODO -> Box(
            Modifier.size(22.dp).background(p.surface, CircleShape).border(2.dp, pick(0xFFC9D0DB, 0xFF3A4A66), CircleShape),
        )
    }
}

// Choix

/** Rond de choix unique (opérateur, raison du litige). */
@Composable
fun RadioDot(selected: Boolean) {
    val p = LocalPalette.current
    val dot by animateFloatAsState(if (selected) 1f else 0f, spring(dampingRatio = 0.6f), label = "choix")
    TickWhenSelected(selected)
    Box(
        Modifier.size(24.dp).border(2.dp, if (selected) Nexis.brand else p.ink, CircleShape).padding(5.dp)
            .graphicsLayer { scaleX = 0.2f + 0.8f * dot; scaleY = 0.2f + 0.8f * dot; alpha = dot }
            .background(Nexis.brand, CircleShape),
    )
}

/** Ligne de choix dans une carte, bordée de bleu quand elle est choisie. */
@Composable
fun ChoiceRow(
    title: String,
    selected: Boolean,
    onClick: () -> Unit,
    subtitle: String? = null,
    enabled: Boolean = true,
    leading: @Composable () -> Unit = {},
) {
    val p = LocalPalette.current
    val shape = RoundedCornerShape(16.dp)
    Row(
        Modifier.fillMaxWidth().clip(shape).background(p.surface, shape)
            .border(if (selected) 2.dp else 0.5.dp, if (selected) Nexis.brand else p.line, shape)
            .selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 13.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        leading()
        Column(Modifier.weight(1f)) {
            Text(title, style = body(15, if (selected) FontWeight.SemiBold else FontWeight.Medium, p.ink))
            if (subtitle != null) Text(subtitle, style = body(13, color = p.muted))
        }
        RadioDot(selected)
    }
}

/** Pastille de l'opérateur : son logo sur fond blanc (Airtel, Orange Money,
 * M-Pesa) ; Africell reste une lettre en attendant son logo officiel. Les
 * logos sont des marques déposées : le kit officiel des opérateurs les
 * remplacera avant le lancement. */
@Composable
fun OperatorBadge(operator: MobileOperator) {
    val logo = when (operator) {
        MobileOperator.MPESA -> com.nexishub.app.R.drawable.op_mpesa
        MobileOperator.ORANGE -> com.nexishub.app.R.drawable.op_orange
        MobileOperator.AIRTEL -> com.nexishub.app.R.drawable.op_airtel
        MobileOperator.AFRICELL -> null
    }
    val shape = RoundedCornerShape(12.dp)
    if (logo != null) {
        Box(
            Modifier.size(width = 58.dp, height = 40.dp).background(Color.White, shape)
                .border(0.5.dp, pick(0xFFE3E8F0, 0xFF22314B), shape).clearAndSetSemantics { }.padding(6.dp),
            contentAlignment = Alignment.Center,
        ) {
            androidx.compose.foundation.Image(
                painter = androidx.compose.ui.res.painterResource(logo),
                contentDescription = null,
                contentScale = androidx.compose.ui.layout.ContentScale.Fit,
                modifier = Modifier.fillMaxSize(),
            )
        }
    } else {
        Box(
            Modifier.size(width = 58.dp, height = 40.dp).background(Color(0xFF7B2D8E), shape).clearAndSetSemantics { },
            contentAlignment = Alignment.Center,
        ) { Text("Af", style = body(14, FontWeight.ExtraBold, Color.White)) }
    }
}

/** Case photo. L'envoi et l'affichage des photos arrivent avec le serveur :
 * en attendant, la case le dit au lieu de faire semblant. */
@Composable
fun PhotoSlot(icon: ImageVector, label: String, onClick: () -> Unit) {
    val shape = RoundedCornerShape(14.dp)
    Box(
        Modifier.size(64.dp).clip(shape)
            .background(Brush.linearGradient(listOf(pick(0xFFDDE6F0, 0xFF223047), pick(0xFFC8D4E2, 0xFF1A263A))), shape)
            .clickable(role = Role.Button, onClickLabel = label, onClick = onClick)
            .semantics { this.contentDescription = label },
        contentAlignment = Alignment.Center,
    ) { Icon(icon, contentDescription = null, tint = Color(0xFF7B8AA0), modifier = Modifier.size(22.dp)) }
}

/** Bouton bordé (« Signaler un problème », « Appeler Esther ») : le bouton
 * secondaire en relief de Nexis. */
@Composable
fun OutlineButton(text: String, onClick: () -> Unit, enabled: Boolean = true, icon: ImageVector? = null) {
    NexisButton(onClick, enabled = enabled, kind = NexisButtonKind.SECONDARY) {
        if (icon != null) {
            Icon(icon, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(8.dp))
        }
        Text(text, style = body(16, FontWeight.Bold))
    }
}

/** Ligne « libellé · montant » des cartes de confirmation et de décision. */
@Composable
fun AmountRow(label: String, amount: String, color: Color) {
    val p = LocalPalette.current
    Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { }, verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = body(16, FontWeight.Bold, p.ink), modifier = Modifier.weight(1f))
        Text(amount, style = title(16, color = color))
    }
}

/** « Plomberie · Gombe » à gauche, le créneau à droite, puis un trait. */
@Composable
fun PlaceLine(place: String, slot: String?) {
    val p = LocalPalette.current
    Row(Modifier.fillMaxWidth()) {
        Text(place, style = body(14, color = p.muted), modifier = Modifier.weight(1f))
        if (slot != null) Text(slot, style = body(14, FontWeight.SemiBold, p.ink))
    }
    HorizontalDivider(color = p.line)
}

// Cadre des écrans de mission

/** Barre de titre avec retour, contenu qui défile, boutons d'action en bas. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FlowScaffold(
    heading: String,
    onBack: (() -> Unit)?,
    subtitle: String? = null,
    bottom: (@Composable ColumnScope.() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    // Barre blanche : l'heure et la batterie reprennent leur couleur, même
    // ouvertes depuis l'espace entreprise et sa barre marine.
    StatusBarIcons(light = p == NexisPalette.Dark)
    // Suit le défilement du contenu, pour le trait sous la barre.
    val edge = TopAppBarDefaults.pinnedScrollBehavior()
    Scaffold(
        modifier = Modifier.nestedScroll(edge.nestedScrollConnection),
        containerColor = p.bg,
        topBar = {
            // Barre plate de Nexis, la même que celle des onglets : fond plein,
            // trait fin, retour dans un carré bleu clair (maquette « Les pièces
            // de l'app NexisHub »). Le retour d'Android reste.
            Column(Modifier.fillMaxWidth().background(p.surface).statusBarsPadding()) {
                Row(
                    Modifier.fillMaxWidth().height(58.dp).padding(horizontal = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    if (onBack != null) {
                        Box(
                            Modifier.size(40.dp).clip(RoundedCornerShape(12.dp)).background(p.soft)
                                .clickable(role = Role.Button, onClickLabel = app.t("back"), onClick = onBack)
                                .semantics { contentDescription = app.t("back") },
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(Icons.AutoMirrored.Rounded.ArrowBack, contentDescription = null, tint = p.ink, modifier = Modifier.size(22.dp))
                        }
                    } else {
                        Spacer(Modifier.width(6.dp))
                    }
                    Column(Modifier.weight(1f)) {
                        Text(heading, style = title(18, color = p.ink), maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (subtitle != null) Text(subtitle, style = body(12, color = p.muted), maxLines = 1)
                    }
                }
                ScrollEdgeLine(edge.state.overlappedFraction > 0.01f)
            }
        },
        bottomBar = {
            if (bottom != null) {
                Column(
                    Modifier.fillMaxWidth().background(p.bg).navigationBarsPadding().imePadding()
                        .padding(horizontal = 18.dp, vertical = 10.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                    content = bottom,
                )
            }
        },
    ) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).verticalScroll(rememberScrollState())
                .padding(start = 18.dp, end = 18.dp, top = 6.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // Écran d'argent pendant la maintenance : la carte sous le titre.
            if (showsMaintenanceCard()) MaintenanceCard()
            content()
        }
    }
}

/** Attente de lecture : les pictogrammes se relaient au milieu de l'écran. */
@Composable
fun FlowLoading(label: String) {
    val p = LocalPalette.current
    Box(Modifier.fillMaxSize().background(p.bg), contentAlignment = Alignment.Center) {
        PictoLoader(label = label, size = 40.dp, color = p.accent)
    }
}

/** Titre de section des écrans de mission. */
@Composable
fun SectionTitle(text: String) {
    val p = LocalPalette.current
    Text(text, style = body(16, FontWeight.SemiBold, p.ink), modifier = Modifier.padding(top = 4.dp))
}

/** Gros titre centré sous un rond (confirmation, décision). */
@Composable
fun CenteredHeading(heading: String, text: String, badge: @Composable () -> Unit) {
    val p = LocalPalette.current
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(Modifier.padding(vertical = 12.dp)) { badge() }
        Text(heading, style = title(20, color = p.ink), textAlign = TextAlign.Center)
        Text(text, style = body(15, color = p.muted), textAlign = TextAlign.Center)
    }
}

// Choix à deux

/** Choix à deux de Nexis (« En cours » / « Terminées », FC / USD), le même
 * sur iPhone et Android : un bloc bleu en relief glisse sous le choix actif. */
@Composable
fun <T> NexisChoix(options: List<Pair<T, String>>, selected: T, onSelect: (T) -> Unit) {
    val p = LocalPalette.current
    val org = LocalOrgSpace.current
    val reduceMotion = rememberReduceMotion()
    val index = options.indexOfFirst { it.first == selected }.coerceAtLeast(0)
    TickOnChange(index)
    val position by animateFloatAsState(
        index.toFloat(),
        if (reduceMotion) androidx.compose.animation.core.snap() else spring(dampingRatio = 0.7f, stiffness = 500f),
        label = "choix-a-deux",
    )
    // Style Winix (choix de Ben du 2026-12-25) : un rail gris, le choix actif
    // sur une pastille blanche qui glisse.
    androidx.compose.foundation.layout.BoxWithConstraints(
        Modifier.fillMaxWidth().height(42.dp).background(p.grey, RoundedCornerShape(12.dp)).padding(3.dp),
    ) {
        val w = maxWidth / options.size.coerceAtLeast(1)
        val shape = RoundedCornerShape(9.dp)
        Box(
            Modifier.offset(x = w * position).width(w).height(36.dp)
                .shadow(1.dp, shape)
                .background(p.surface, shape),
        )
        Row(Modifier.fillMaxSize()) {
            options.forEachIndexed { i, (value, label) ->
                Box(
                    Modifier.weight(1f).fillMaxHeight().clip(shape)
                        .selectable(selected = i == index, role = Role.Tab) { onSelect(value) },
                    contentAlignment = Alignment.Center,
                ) {
                    Text(label, style = body(14, FontWeight.Bold, if (i == index) p.ink else p.muted), maxLines = 1)
                }
            }
        }
    }
}

// Lignes de liste

/** Icône d'une ligne de liste Nexis, façon Winix (choix de Ben du
 * 2026-12-25) : l'icône seule, sans carré, à la couleur du texte. */
@Composable
fun NexisRowIcon(icon: ImageVector) {
    val p = LocalPalette.current
    Box(Modifier.size(28.dp), contentAlignment = Alignment.Center) {
        Icon(icon, contentDescription = null, tint = p.accent, modifier = Modifier.size(23.dp))
    }
}

// Interrupteur

/** Interrupteur Nexis, le même sur iPhone et Android : carré aux coins doux,
 * bleu Nexis quand il est ouvert. Interrupteur écrasé (choix de Ben du
 * 2026-12-24) : le carré blanc s'étire pendant qu'il glisse. Sans onCheckedChange, c'est la ligne qui
 * le porte qui réagit au toucher. */
@Composable
fun NexisSwitch(
    checked: Boolean,
    onCheckedChange: ((Boolean) -> Unit)?,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    tint: Color = Nexis.brand,
) {
    val reduceMotion = rememberReduceMotion()
    val x by animateFloatAsState(
        if (checked) 1f else 0f,
        if (reduceMotion) androidx.compose.animation.core.snap() else spring(dampingRatio = 0.65f, stiffness = 600f),
        label = "interrupteur",
    )
    val track = if (checked) tint else pick(0xFFD5DCE7, 0xFF2D3D5A)
    ToggleFeel(checked)
    Box(
        modifier.size(width = 54.dp, height = 32.dp)
            .graphicsLayer { alpha = if (enabled) 1f else 0.5f }
            .clip(RoundedCornerShape(11.dp)).background(track)
            .then(
                if (onCheckedChange != null) {
                    Modifier.toggleable(checked, enabled = enabled, role = Role.Switch, onValueChange = onCheckedChange)
                } else Modifier,
            )
            .padding(4.dp),
    ) {
        // Au milieu de sa course, le carré s'étire de 10 dp, puis reprend sa forme.
        val stretch = (1f - kotlin.math.abs(2f * x - 1f)).coerceIn(0f, 1f)
        val thumb = 24.dp + 10.dp * stretch
        Box(
            Modifier.offset(x = (46.dp - thumb) * x)
                .size(width = thumb, height = 24.dp)
                .drawBehind {
                    drawRoundRect(
                        Color(0x2E021937),
                        topLeft = androidx.compose.ui.geometry.Offset(0f, 2.dp.toPx()),
                        cornerRadius = androidx.compose.ui.geometry.CornerRadius(8.dp.toPx()),
                    )
                }
                .background(Color.White, RoundedCornerShape(8.dp)),
        )
    }
}

/** Message court Nexis (maquette « Les pièces de l'app NexisHub ») : un
 * bandeau marine avec la coche, le même sur iPhone. */
@Composable
fun NexisMessage(text: String, modifier: Modifier = Modifier) {
    Row(
        modifier.padding(horizontal = 24.dp)
            .background(Nexis.navy, RoundedCornerShape(14.dp))
            .padding(start = 10.dp, end = 16.dp, top = 11.dp, bottom = 11.dp)
            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(Modifier.size(22.dp).background(Nexis.brand, CircleShape), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.Check, contentDescription = null, tint = Color.White, modifier = Modifier.size(14.dp))
        }
        Text(text, style = body(15, FontWeight.SemiBold, Color.White))
    }
}
