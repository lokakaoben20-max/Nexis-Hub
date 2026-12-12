package com.nexishub.app.screens

import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import com.nexishub.app.ui.rememberReduceMotion
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.TopAppBar
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.text.input.KeyboardCapitalization
import com.nexishub.app.ui.pick
import kotlinx.coroutines.delay
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.automirrored.rounded.Chat
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Language
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material.icons.rounded.Sms
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LargeTopAppBar
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.nexishub.app.Capture
import com.nexishub.app.LocalApp
import com.nexishub.app.R
import com.nexishub.app.data.CodeChannel
import com.nexishub.app.data.DrcPhone
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.body
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.title
import java.time.format.DateTimeFormatter
import android.content.ActivityNotFoundException
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import com.nexishub.app.data.NexisRefusal
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection

/** Étapes du parcours d'entrée. */
sealed interface EntryStep {
    data class Phone(val login: Boolean) : EntryStep
    data class Code(val phone: String, val channel: CodeChannel, val login: Boolean) : EntryStep
    data class Signup(val phone: String) : EntryStep
}

@Composable
fun EntryFlow(start: Capture?) {
    val stack = remember {
        mutableStateListOf<EntryStep>().apply {
            when (start) {
                Capture.PHONE -> add(EntryStep.Phone(login = false))
                Capture.CODE -> {
                    add(EntryStep.Phone(login = false))
                    add(EntryStep.Code("+243991112222", CodeChannel.WHATSAPP, login = false))
                }
                Capture.SIGNUP -> add(EntryStep.Signup("+243991112222"))
                else -> Unit
            }
        }
    }
    BackHandler(enabled = stack.isNotEmpty()) { stack.removeAt(stack.lastIndex) }
    val back: () -> Unit = { stack.removeAt(stack.lastIndex) }
    when (val step = stack.lastOrNull()) {
        null -> WelcomeScreen(onStart = { stack.add(EntryStep.Phone(login = false)) }, onLogin = { stack.add(EntryStep.Phone(login = true)) })
        is EntryStep.Phone -> PhoneScreen(step.login, back) { phone, channel -> stack.add(EntryStep.Code(phone, channel, step.login)) }
        is EntryStep.Code -> CodeScreen(step, back, onSignup = { stack.add(EntryStep.Signup(step.phone)) }, onChangeNumber = back)
        is EntryStep.Signup -> SignupScreen(step.phone, back)
    }
}

// Bienvenue

@Composable
private fun WelcomeScreen(onStart: () -> Unit, onLogin: () -> Unit) {
    val app = LocalApp.current
    Box(Modifier.fillMaxSize().background(Nexis.heroGradient)) {
        Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(bottom = 12.dp)) {
            Row(
                Modifier.fillMaxWidth().padding(start = 20.dp, end = 8.dp, top = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Image(
                    painterResource(R.drawable.logo_blanc), contentDescription = "Nexis Hub",
                    modifier = Modifier.height(17.dp).semantics { heading() },
                )
                Spacer(Modifier.weight(1f))
                LanguageMenu(onBrand = true)
            }
            Galet(Modifier.weight(1f).fillMaxWidth().padding(vertical = 12.dp))
            Column(Modifier.padding(horizontal = 24.dp)) {
                androidx.compose.material3.Button(
                    onClick = onStart,
                    modifier = Modifier.fillMaxWidth().height(56.dp),
                    shape = CircleShape,
                    colors = androidx.compose.material3.ButtonDefaults.buttonColors(containerColor = Color.White, contentColor = Nexis.brand),
                ) { Text(app.t("start"), style = body(16, FontWeight.SemiBold)) }
                Spacer(Modifier.height(12.dp))
                OutlinedButton(
                    onClick = onLogin,
                    modifier = Modifier.fillMaxWidth().height(56.dp),
                    shape = CircleShape,
                    border = androidx.compose.foundation.BorderStroke(1.dp, Color.White.copy(alpha = 0.6f)),
                    colors = androidx.compose.material3.ButtonDefaults.outlinedButtonColors(
                        containerColor = Color.White.copy(alpha = 0.14f), contentColor = Color.White,
                    ),
                ) { Text(app.t("haveAccount"), style = body(16, FontWeight.SemiBold)) }
            }
        }
    }
}

/** Icônes de l'ouverture : variantes transparentes ouverture_2d_* produites par
 * outils/pictogrammes_ouverture.py. Même liste, même ordre que l'app iOS. */
internal val OUVERTURE_ICONES = listOf(
    R.drawable.ouverture_2d_plomberie,
    R.drawable.ouverture_2d_electricite,
    R.drawable.ouverture_2d_nettoyage,
    R.drawable.ouverture_2d_coiffure,
    R.drawable.ouverture_2d_climatisation,
    R.drawable.ouverture_2d_peinture,
    R.drawable.ouverture_2d_informatique,
    R.drawable.ouverture_2d_jardinage,
    R.drawable.ouverture_2d_demenagement,
)

/** Formes du galet, comme un border-radius CSS : rayons horizontaux des coins
 * (haut gauche, haut droit, bas droit, bas gauche) en part de la largeur, puis
 * rayons verticaux en part de la hauteur. Mêmes valeurs que l'app iOS. */
private val GALET_FORMES = listOf(
    floatArrayOf(0.42f, 0.58f, 0.63f, 0.37f, 0.41f, 0.44f, 0.56f, 0.59f),
    floatArrayOf(0.58f, 0.42f, 0.38f, 0.62f, 0.52f, 0.61f, 0.39f, 0.48f),
    floatArrayOf(0.36f, 0.64f, 0.55f, 0.45f, 0.62f, 0.38f, 0.62f, 0.38f),
    floatArrayOf(0.63f, 0.37f, 0.48f, 0.52f, 0.39f, 0.55f, 0.45f, 0.61f),
    floatArrayOf(0.47f, 0.53f, 0.66f, 0.34f, 0.55f, 0.42f, 0.58f, 0.45f),
    floatArrayOf(0.55f, 0.45f, 0.34f, 0.66f, 0.44f, 0.63f, 0.37f, 0.56f),
)
private val GALET_ANGLES = listOf(-4f, 5f, -2f, 6f, -6f, 3f)
private const val GALET_PAS_MS = 2_600L
/** Mesures de la maquette, pour une scène de 390 × 330 dp. */
private const val SCENE_LARGEUR = 390f
private const val SCENE_HAUTEUR = 330f
private val DEFORMATION = CubicBezierEasing(0.45f, 0f, 0.2f, 1f)

/** Galet : rectangle aux quatre coins elliptiques, comme un border-radius CSS
 * à huit valeurs. Chaque coin est un quart d'ellipse en courbe de Bézier. */
private class GaletShape(private val r: FloatArray) : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val w = size.width
        val h = size.height
        val kappa = 0.5523f
        val path = Path()
        // Quart d'ellipse de (x0, y0) à (x1, y1) autour du coin (cx, cy).
        fun coin(x0: Float, y0: Float, cx: Float, cy: Float, x1: Float, y1: Float) {
            path.cubicTo(
                x0 + (cx - x0) * kappa, y0 + (cy - y0) * kappa,
                x1 + (cx - x1) * kappa, y1 + (cy - y1) * kappa,
                x1, y1,
            )
        }
        path.moveTo(r[0] * w, 0f)
        path.lineTo(w - r[1] * w, 0f)
        coin(w - r[1] * w, 0f, w, 0f, w, r[5] * h)
        path.lineTo(w, h - r[6] * h)
        coin(w, h - r[6] * h, w, h, w - r[2] * w, h)
        path.lineTo(r[3] * w, h)
        coin(r[3] * w, h, 0f, h, 0f, h - r[7] * h)
        path.lineTo(0f, r[4] * h)
        coin(0f, r[4] * h, 0f, 0f, r[0] * w, 0f)
        path.close()
        return Outline.Generic(path)
    }
}

/** Les huit rayons d'une forme, animés vers la forme visée. */
@Composable
private fun animerForme(cible: FloatArray, reduceMotion: Boolean): FloatArray {
    val spec = if (reduceMotion) snap<Float>() else tween(1_400, easing = DEFORMATION)
    val rayons = FloatArray(8)
    for (i in 0 until 8) rayons[i] = animateFloatAsState(cible[i], spec, label = "galet $i").value
    return rayons
}

/** Ouverture « Galet » (maquette A choisie par Ben le 2026-12-12) : une seule
 * grande icône de service, sans carré, posée sur un galet blanc. Toutes les
 * 2,6 secondes l'icône passe au service suivant et le galet se déforme, avec
 * une ombre de galet plus claire qui bouge en décalé. Avec « Supprimer les
 * animations », l'icône reste la plomberie et rien ne bouge. */
@Composable
private fun Galet(modifier: Modifier = Modifier) {
    val reduceMotion = rememberReduceMotion()
    var etape by remember { mutableIntStateOf(0) }
    LaunchedEffect(reduceMotion) {
        if (reduceMotion) {
            etape = 0
        } else {
            while (true) {
                delay(GALET_PAS_MS)
                etape += 1
            }
        }
    }
    val forme = etape % GALET_FORMES.size
    val decale = etape % 2 == 1
    val spec = if (reduceMotion) snap<Float>() else tween<Float>(1_400, easing = DEFORMATION)
    val devant = animerForme(GALET_FORMES[forme], reduceMotion)
    val derriere = animerForme(GALET_FORMES[(forme + 3) % GALET_FORMES.size], reduceMotion)
    val angle by animateFloatAsState(GALET_ANGLES[forme], spec, label = "angle")
    val decalageX by animateFloatAsState(if (decale) 14f else -12f, spec, label = "décalage x")
    val decalageY by animateFloatAsState(if (decale) 10f else -8f, spec, label = "décalage y")
    BoxWithConstraints(modifier.clearAndSetSemantics { }, contentAlignment = Alignment.Center) {
        val k = minOf(1f, maxWidth.value / SCENE_LARGEUR, maxHeight.value / SCENE_HAUTEUR)
        Box(
            Modifier
                .size((300 * k).dp, (290 * k).dp)
                .graphicsLayer {
                    translationX = decalageX * k * density
                    translationY = decalageY * k * density
                    rotationZ = -angle * 2
                }
                .background(Color.White.copy(alpha = 0.16f), GaletShape(derriere)),
        )
        val formeDevant = GaletShape(devant)
        Box(
            Modifier
                .size((262 * k).dp, (252 * k).dp)
                .graphicsLayer { rotationZ = angle }
                .shadow((18 * k).dp, formeDevant, ambientColor = Nexis.navy, spotColor = Nexis.navy)
                .background(Color.White, formeDevant),
        )
        AnimatedContent(
            targetState = OUVERTURE_ICONES[etape % OUVERTURE_ICONES.size],
            transitionSpec = {
                (fadeIn(tween(700)) + scaleIn(tween(700), initialScale = 0.82f)) togetherWith
                    (fadeOut(tween(700)) + scaleOut(tween(700), targetScale = 0.82f))
            },
            label = "icône",
        ) { icone ->
            Image(painterResource(icone), contentDescription = null, modifier = Modifier.size((250 * k).dp))
        }
    }
}

/** Pastille de langue : FR, LN ou EN, et un menu des trois langues. */
@Composable
fun LanguageMenu(onBrand: Boolean = false) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var open by remember { mutableStateOf(false) }
    Box {
        TextButton(onClick = { open = true }) {
            Icon(Icons.Rounded.Language, contentDescription = app.t("language"), tint = if (onBrand) Color.White else p.ink)
            Spacer(Modifier.width(6.dp))
            Text(app.language.uppercase(), style = body(14, FontWeight.SemiBold, if (onBrand) Color.White else p.ink))
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            for ((code, name) in listOf("fr" to "Français", "ln" to "Lingála", "en" to "English")) {
                DropdownMenuItem(
                    text = { Text(name, style = body(15)) },
                    onClick = { app.language = code; open = false },
                    trailingIcon = { if (code == app.language) Icon(Icons.Rounded.CheckCircle, null, tint = p.accent) },
                )
            }
        }
    }
}

/** Cadre des écrans d'entrée (maquettes A2 à A4) : retour à gauche, langue
 * à droite, titre dans le contenu, bouton d'action en bas. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FormScreen(
    heading: String,
    onBack: (() -> Unit)?,
    intro: String? = null,
    bottom: @Composable () -> Unit = {},
    content: @Composable () -> Unit,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Scaffold(
        containerColor = p.bg,
        topBar = {
            TopAppBar(
                title = {},
                navigationIcon = {
                    if (onBack != null) {
                        IconButton(
                            onClick = onBack,
                            modifier = Modifier.padding(start = 6.dp).size(44.dp)
                                .background(p.surface, CircleShape).border(1.dp, p.line, CircleShape),
                        ) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, contentDescription = app.t("back"), tint = p.ink) }
                    }
                },
                actions = { Box(Modifier.padding(end = 12.dp)) { LanguageMenu() } },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = p.bg, scrolledContainerColor = p.bg),
            )
        },
        bottomBar = {
            Box(Modifier.navigationBarsPadding().imePadding().padding(horizontal = 20.dp, vertical = 8.dp)) { bottom() }
        },
    ) { padding ->
        Column(
            Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState())
                .padding(start = 20.dp, end = 20.dp, top = 8.dp, bottom = 24.dp),
        ) {
            Text(heading, style = title(28, color = p.ink), modifier = Modifier.semantics { this.heading() })
            if (intro != null) Text(intro, style = body(15, color = p.muted), modifier = Modifier.padding(top = 8.dp))
            content()
        }
    }
}

/** Carte blanche aux coins de 20, comme dans les maquettes. */
@Composable
private fun EntryCard(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val p = LocalPalette.current
    Column(modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(p.surface)) { content() }
}

@Composable
private fun EntryLabel(text: String, modifier: Modifier = Modifier) {
    val p = LocalPalette.current
    Text(text, style = body(13, FontWeight.SemiBold, p.muted), modifier = modifier)
}

private val CodeChannel.displayName: String
    get() = when (this) {
        CodeChannel.WHATSAPP -> "WhatsApp"
        CodeChannel.TELEGRAM -> "Telegram"
        CodeChannel.SMS -> "SMS"
    }

// Numéro (A2)

@Composable
private fun PhoneScreen(login: Boolean, onBack: () -> Unit, onSent: (String, CodeChannel) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val uriHandler = LocalUriHandler.current
    // Canaux proposés par le serveur (tous ceux de la démonstration).
    var channels by remember { mutableStateOf(app.repository.codeChannels) }
    var loading by remember { mutableStateOf(true) }
    var phone by rememberSaveable { mutableStateOf("") }
    var picked by remember { mutableStateOf<CodeChannel?>(null) }
    val channel = picked?.takeIf { it in channels } ?: channels.firstOrNull()
    var sending by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    /** Canaux, communes et CGU en vigueur, avant d'aller plus loin. */
    suspend fun loadChannels() {
        loading = true
        try {
            app.repository.prepare()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            // Le bouton « Réessayer » s'affiche.
        }
        channels = app.repository.codeChannels
        loading = false
    }
    LaunchedEffect(Unit) { loadChannels() }
    val parsed = DrcPhone.parse(phone)
    val focus = remember { FocusRequester() }
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }

    FormScreen(
        heading = if (login) app.t("signInTitle") else app.t("yourNumber"),
        onBack = onBack,
        intro = app.t("yourNumberIntro"),
        bottom = {
            PrimaryButton(
                app.t("receiveCode"),
                enabled = parsed.isValid && channel != null,
                loading = sending,
                onClick = {
                    val chosen = channel
                    if (chosen != null && parsed.isValid && !sending) {
                        val number = parsed.e164
                        sending = true
                        failed = false
                        // Le serveur envoie le code ; on n'avance qu'une fois l'envoi confirmé.
                        scope.launch {
                            try {
                                val link = app.repository.sendCode(number, chosen)
                                onSent(number, chosen)
                                // Le code arrive dans Telegram ou WhatsApp : on l'ouvre.
                                link?.let { openChannel(uriHandler, it) }
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: Exception) {
                                failed = true
                            } finally {
                                sending = false
                            }
                        }
                    }
                },
            )
        },
    ) {
        EntryLabel(app.t("phone"), Modifier.padding(top = 24.dp))
        val shape = RoundedCornerShape(18.dp)
        Row(
            Modifier.padding(top = 8.dp).fillMaxWidth()
                .then(if (focused) Modifier.border(4.dp, Nexis.brand.copy(alpha = 0.12f), RoundedCornerShape(22.dp)).padding(4.dp) else Modifier.padding(4.dp))
                .height(60.dp).clip(shape).background(p.surface, shape)
                .border(if (focused) 2.dp else 1.dp, if (focused) Nexis.brand else p.line, shape)
                .padding(horizontal = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("🇨🇩", style = body(20), modifier = Modifier.clearAndSetSemantics { })
            Text("+243", style = body(17, FontWeight.SemiBold, p.ink))
            Box(Modifier.width(1.dp).height(26.dp).background(p.line))
            Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                if (phone.isEmpty()) Text("81 234 5678", style = body(19, FontWeight.Medium, p.muted))
                BasicTextField(
                    value = parsed.formatted,
                    onValueChange = { phone = DrcPhone.parse(it).digits },
                    enabled = !sending,
                    singleLine = true,
                    textStyle = body(19, FontWeight.Medium, p.ink),
                    cursorBrush = SolidColor(Nexis.brand),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                    interactionSource = interaction,
                    modifier = Modifier.fillMaxWidth().focusRequester(focus).semantics { contentDescription = app.t("phone") },
                )
            }
        }
        if (!parsed.prefixKnown) {
            Text(app.t("numberNotCongolese"), style = body(13, color = Nexis.danger), modifier = Modifier.padding(top = 8.dp))
        }
        EntryLabel(app.t("receiveCodeBy"), Modifier.padding(top = 26.dp))
        EntryCard(Modifier.padding(top = 8.dp)) {
            if (channels.isEmpty() && !loading) {
                Text(app.t("noCodeChannel"), style = body(14, color = p.muted), modifier = Modifier.padding(start = 16.dp, top = 16.dp, end = 16.dp))
                TextButton(onClick = { scope.launch { loadChannels() } }, modifier = Modifier.padding(start = 4.dp, bottom = 4.dp)) {
                    Text(app.t("retry"), style = body(14, FontWeight.SemiBold, p.accent))
                }
            }
            channels.forEachIndexed { index, item ->
                val (icon, color, sub) = when (item) {
                    CodeChannel.WHATSAPP -> Triple(Icons.AutoMirrored.Rounded.Chat, Color(0xFF25D366), app.t("whatsappSub"))
                    CodeChannel.TELEGRAM -> Triple(Icons.AutoMirrored.Rounded.Send, Color(0xFF229ED9), app.t("telegramSub"))
                    CodeChannel.SMS -> Triple(Icons.Rounded.Sms, Color(0xFF5B667A), app.t("smsSub"))
                }
                Row(
                    Modifier.fillMaxWidth()
                        .selectable(selected = channel == item, enabled = !sending, role = Role.RadioButton, onClick = { picked = item })
                        .padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(14.dp),
                ) {
                    Box(Modifier.size(38.dp).background(color, RoundedCornerShape(11.dp)), contentAlignment = Alignment.Center) {
                        Icon(icon, contentDescription = null, tint = Color.White, modifier = Modifier.size(20.dp))
                    }
                    Column(Modifier.weight(1f)) {
                        Text(item.displayName, style = body(16, FontWeight.SemiBold, p.ink))
                        Text(sub, style = body(13, color = p.muted))
                    }
                    if (channel == item) {
                        Icon(Icons.Rounded.CheckCircle, contentDescription = null, tint = Nexis.brand, modifier = Modifier.size(26.dp))
                    } else {
                        Box(Modifier.padding(2.dp).size(22.dp).border(2.dp, pick(0xFFC9D0DB, 0xFF3A4A66), CircleShape))
                    }
                }
                if (index < channels.lastIndex) HorizontalDivider(Modifier.padding(start = 68.dp), color = p.line)
            }
        }
        if (failed) Text(app.t("actionFailed"), style = body(14, color = Nexis.danger), modifier = Modifier.padding(top = 12.dp))
    }
}

// Code (A3)

/** Délai avant de pouvoir redemander un code : 60 s (choix de Ben). */
private const val RESEND_DELAY = 60

@Composable
private fun CodeScreen(step: EntryStep.Code, onBack: () -> Unit, onSignup: () -> Unit, onChangeNumber: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var code by remember { mutableStateOf("") }
    var channel by remember { mutableStateOf(step.channel) }
    var noAccount by remember { mutableStateOf(false) }
    var left by remember { mutableIntStateOf(RESEND_DELAY) }
    var round by remember { mutableIntStateOf(0) }
    var resending by remember { mutableStateOf(false) }
    var notice by remember { mutableStateOf<String?>(null) }
    var checking by remember { mutableStateOf(false) }
    var refusal by remember { mutableStateOf<String?>(null) }
    val uriHandler = LocalUriHandler.current
    val focus = remember { FocusRequester() }
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    // Le compte à rebours repart à chaque nouvel envoi.
    LaunchedEffect(round) {
        left = RESEND_DELAY
        while (left > 0) {
            delay(1_000)
            left -= 1
        }
    }
    LaunchedEffect(notice) {
        val shown = notice ?: return@LaunchedEffect
        delay(2_500)
        if (notice == shown) notice = null
    }

    fun refusalText(code: String): String = when (code) {
        "invalid_code" -> app.t("codeIncorrect")
        "code_expired" -> app.t("codeExpired")
        "too_many_attempts", "rate_limited" -> app.t("codeTooManyTries")
        else -> app.t("actionFailed")
    }

    /** Le serveur vérifie le code et ouvre la session ; ensuite, l'accueil
     * si le compte a un profil, sinon l'inscription. */
    fun verify(digits: String) {
        if (checking) return
        checking = true
        refusal = null
        scope.launch {
            try {
                when {
                    app.repository.verifyCode(step.phone, digits) -> app.signIn()
                    step.login -> noAccount = true
                    else -> onSignup()
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: NexisRefusal) {
                code = ""
                refusal = refusalText(e.code)
                runCatching { focus.requestFocus() }
            } catch (e: Exception) {
                code = ""
                refusal = app.t("actionFailed")
                runCatching { focus.requestFocus() }
            } finally {
                checking = false
            }
        }
    }

    fun send(target: CodeChannel, text: String) {
        resending = true
        scope.launch {
            try {
                val link = app.repository.sendCode(step.phone, target)
                code = ""
                refusal = null
                link?.let { openChannel(uriHandler, it) }
                channel = target
                round += 1
                notice = text
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                notice = app.t("actionFailed")
            } finally {
                resending = false
            }
        }
    }

    val number = "+243 " + DrcPhone.parse(step.phone).formatted
    val sent = if (app.repository.codeComesFromChannelLink) {
        app.t("codeOpenChannel", "channel" to channel.displayName)
    } else if (channel == CodeChannel.SMS) {
        app.t("codeSentBySms", "phone" to number)
    } else {
        app.t("codeSentTo", "channel" to channel.displayName, "phone" to number)
    }
    Box(Modifier.fillMaxSize()) {
        FormScreen(heading = app.t("enterCode"), onBack = onBack, intro = sent) {
            Box(Modifier.padding(top = 20.dp)) {
                Row(Modifier.fillMaxWidth().clearAndSetSemantics { }, horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                    repeat(6) { index ->
                        val shape = RoundedCornerShape(14.dp)
                        val current = index == code.length
                        Box(
                            Modifier.weight(1f).height(58.dp).clip(shape).background(p.surface, shape)
                                .border(if (current) 2.dp else 1.dp, if (current) Nexis.brand else p.line, shape),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(code.getOrNull(index)?.toString().orEmpty(), style = title(24, color = p.ink))
                        }
                    }
                }
                BasicTextField(
                    value = code,
                    onValueChange = { value ->
                        if (!checking) {
                            code = value.filter { it.isDigit() }.take(6)
                            if (code.length == 6) verify(code)
                        }
                    },
                    enabled = !checking,
                    singleLine = true,
                    textStyle = body(1, color = Color.Transparent),
                    cursorBrush = SolidColor(Color.Transparent),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
                    modifier = Modifier.matchParentSize().focusRequester(focus).semantics { contentDescription = app.t("enterCode") },
                )
            }
            if (checking) {
                Box(Modifier.fillMaxWidth().padding(top = 16.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(Modifier.size(24.dp), color = Nexis.brand, strokeWidth = 2.5.dp)
                }
            }
            refusal?.let {
                Text(
                    it, style = body(14, color = Nexis.danger),
                    modifier = Modifier.padding(top = 12.dp).semantics { liveRegion = LiveRegionMode.Polite },
                )
            }
            Column(Modifier.padding(top = 20.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                InfoLine(Icons.Rounded.Schedule, app.t("codeHint"))
                InfoLine(Icons.Rounded.VerifiedUser, app.t("neverAskCode"))
            }
            Row(Modifier.fillMaxWidth().padding(top = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                TextButton(
                    onClick = { send(channel, app.t("codeResentToast", "channel" to channel.displayName)) },
                    enabled = left == 0 && !resending,
                ) {
                    Text(
                        if (left == 0) app.t("resendNow") else app.t("resendIn", "time" to "%d:%02d".format(left / 60, left % 60)),
                        style = body(14, if (left == 0) FontWeight.SemiBold else FontWeight.Normal, if (left == 0) p.accent else p.muted),
                    )
                }
                Spacer(Modifier.weight(1f))
                TextButton(onClick = onChangeNumber) { Text(app.t("changeLoginNumber"), style = body(14, FontWeight.SemiBold, p.accent)) }
            }
            app.repository.codeChannels.filter { it != channel }.forEach { other ->
                TextButton(
                    onClick = { send(other, app.t("codeSentToast", "channel" to other.displayName)) },
                    enabled = !resending,
                ) { Text(app.t("receiveInstead", "channel" to other.displayName), style = body(14, FontWeight.SemiBold, p.accent)) }
            }
        }
        notice?.let {
            Text(
                it, style = body(15, FontWeight.Medium, Color.White),
                modifier = Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = 24.dp, start = 24.dp, end = 24.dp)
                    .background(Nexis.navy.copy(alpha = 0.94f), CircleShape).padding(horizontal = 18.dp, vertical = 12.dp)
                    .semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
    }
    if (noAccount) {
        AlertDialog(
            onDismissRequest = { noAccount = false },
            title = { Text(app.t("noAccountTitle")) },
            text = { Text(app.t("noAccountHint"), style = body(15)) },
            confirmButton = { TextButton(onClick = { noAccount = false; onSignup() }) { Text(app.t("signupCreateProfile")) } },
            dismissButton = { TextButton(onClick = { noAccount = false; onChangeNumber() }) { Text(app.t("changeLoginNumber")) } },
        )
    }
}

@Composable
fun InfoLine(icon: ImageVector, text: String) {
    val p = LocalPalette.current
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Icon(icon, contentDescription = null, tint = p.muted, modifier = Modifier.size(18.dp))
        Text(text, style = body(13, color = p.muted))
    }
}

// Inscription (A4)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SignupScreen(phone: String, onBack: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val repo = app.repository
    var firstName by rememberSaveable { mutableStateOf("") }
    var lastName by rememberSaveable { mutableStateOf("") }
    var commune by rememberSaveable { mutableStateOf<String?>(null) }
    var communeMenu by remember { mutableStateOf(false) }
    var accepted by rememberSaveable { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var sending by remember { mutableStateOf(false) }
    var communes by remember { mutableStateOf(repo.communes) }
    val scope = rememberCoroutineScope()
    var readingTerms by remember { mutableStateOf(false) }
    // Les communes viennent du serveur : rechargées si le réseau a manqué.
    LaunchedEffect(Unit) {
        if (communes.isEmpty()) {
            runCatching { repo.prepare() }.exceptionOrNull()?.let { if (it is CancellationException) throw it }
            communes = repo.communes
        }
    }
    val complete = firstName.isNotBlank() && lastName.isNotBlank() && commune != null && accepted
    val termsDate = repo.signupTermsVersion.format(DateTimeFormatter.ofPattern("dd/MM/yyyy", app.locale))

    @Composable
    fun FieldRow(label: String, value: @Composable () -> Unit) {
        Row(Modifier.fillMaxWidth().height(54.dp).padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(label, style = body(14, color = p.muted), modifier = Modifier.width(84.dp).clearAndSetSemantics { })
            Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) { value() }
        }
    }

    @Composable
    fun NameField(label: String, value: String, onChange: (String) -> Unit) {
        FieldRow(label) {
            if (value.isEmpty()) Text(label, style = body(16, FontWeight.Medium, p.muted))
            BasicTextField(
                value = value, onValueChange = onChange, singleLine = true,
                textStyle = body(16, FontWeight.Medium, p.ink), cursorBrush = SolidColor(Nexis.brand),
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words),
                modifier = Modifier.fillMaxWidth().semantics { contentDescription = label },
            )
        }
    }

    FormScreen(
        heading = app.t("signupTitle"),
        onBack = onBack,
        bottom = {
            PrimaryButton(app.t("signupCreateProfile"), enabled = complete, loading = sending, onClick = {
                val chosen = commune
                if (complete && chosen != null && !sending) {
                    sending = true
                    failed = false
                    scope.launch {
                        try {
                            repo.registerClient(phone, firstName, lastName, chosen, if (accepted) repo.signupTermsVersion else null)
                            app.signIn()
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            failed = true
                        } finally {
                            sending = false
                        }
                    }
                }
            })
        },
    ) {
        Row(
            Modifier.padding(top = 12.dp).background(pick(0xFFE6F4EC, 0xFF12301F), CircleShape).padding(horizontal = 11.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(Icons.Rounded.CheckCircle, contentDescription = null, tint = Nexis.ok, modifier = Modifier.size(16.dp))
            Text(
                app.t("numberVerified", "phone" to "+243 " + DrcPhone.parse(phone).formatted),
                style = body(13, FontWeight.SemiBold, Nexis.ok),
            )
        }
        EntryCard(Modifier.padding(top = 22.dp)) {
            NameField(app.t("signupFirstName"), firstName) { firstName = it; failed = false }
            HorizontalDivider(Modifier.padding(start = 16.dp), color = p.line)
            NameField(app.t("signupLastName"), lastName) { lastName = it; failed = false }
            HorizontalDivider(Modifier.padding(start = 16.dp), color = p.line)
            Box {
                Row(
                    Modifier.fillMaxWidth().clickable(role = Role.Button) { communeMenu = true }
                        .semantics(mergeDescendants = true) { },
                ) {
                    FieldRow(app.t("commune")) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(commune ?: "—", style = body(16, FontWeight.Medium, if (commune == null) p.muted else p.ink), modifier = Modifier.weight(1f))
                            Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = app.t("commune"), tint = p.muted)
                        }
                    }
                }
                DropdownMenu(expanded = communeMenu, onDismissRequest = { communeMenu = false }) {
                    communes.forEach { item ->
                        DropdownMenuItem(text = { Text(item, style = body(15)) }, onClick = {
                            commune = item
                            communeMenu = false
                            failed = false
                        })
                    }
                }
            }
        }
        EntryCard(Modifier.padding(top = 16.dp)) {
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(Modifier.size(38.dp).background(p.soft, RoundedCornerShape(11.dp)), contentAlignment = Alignment.Center) {
                    Icon(Icons.Rounded.Description, contentDescription = null, tint = Nexis.brand, modifier = Modifier.size(21.dp))
                }
                Column(Modifier.weight(1f).padding(horizontal = 12.dp)) {
                    Text(app.t("legalTerms"), style = body(15, FontWeight.SemiBold, p.ink))
                    Text(app.t("termsVersion", "date" to termsDate), style = body(13, color = p.muted))
                }
                TextButton(onClick = { readingTerms = true }) {
                    Text(app.t("signupReadTerms"), style = body(14, FontWeight.SemiBold, p.accent))
                }
            }
            HorizontalDivider(Modifier.padding(start = 16.dp), color = p.line)
            Row(
                Modifier.fillMaxWidth().height(54.dp).toggleable(accepted, role = Role.Switch) { accepted = it }
                    .padding(horizontal = 16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(app.t("signupAcceptTerms"), style = body(15, color = p.ink), modifier = Modifier.weight(1f))
                Switch(checked = accepted, onCheckedChange = null, colors = SwitchDefaults.colors(checkedTrackColor = Nexis.brand))
            }
        }
        if (failed) Text(app.t("signupFailed"), style = body(14, color = Nexis.danger), modifier = Modifier.padding(top = 12.dp))
        Text(app.t("signupDemoNotice"), style = body(13, color = p.muted), modifier = Modifier.padding(top = 16.dp))
    }
    if (readingTerms) {
        ModalBottomSheet(onDismissRequest = { readingTerms = false }, containerColor = p.surface) {
            Column(Modifier.padding(horizontal = 24.dp).padding(bottom = 32.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(app.t("legalTerms"), style = title(20, color = p.ink))
                Text(app.t("termsVersion", "date" to termsDate), style = body(13, color = p.muted))
                Text(app.t("signupDemoTerms"), style = body(16, color = p.ink))
            }
        }
    }
}

/** Choix de la commune parmi les 24 communes de Kinshasa. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CommuneField(value: String?, communes: List<String>, onPick: (String) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var open by remember { mutableStateOf(false) }
    ExposedDropdownMenuBox(expanded = open, onExpandedChange = { open = it }) {
        OutlinedTextField(
            value = value ?: "",
            onValueChange = {},
            readOnly = true,
            label = { Text(app.t("commune")) },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = open) },
            modifier = Modifier.fillMaxWidth().menuAnchor(MenuAnchorType.PrimaryNotEditable),
            shape = RoundedCornerShape(16.dp),
            textStyle = body(16, color = p.ink),
        )
        ExposedDropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            communes.forEach { item ->
                DropdownMenuItem(text = { Text(item, style = body(15)) }, onClick = { onPick(item); open = false })
            }
        }
    }
}

/** Ouvre Telegram ou WhatsApp sur le message préparé. Sans l'app ni un
 * navigateur, rien ne s'ouvre : l'écran du code dit où aller. */
private fun openChannel(handler: UriHandler, link: String) {
    try {
        handler.openUri(link)
    } catch (e: ActivityNotFoundException) {
        // Ni Telegram ni WhatsApp ni navigateur : la personne y va elle-même.
    }
}
