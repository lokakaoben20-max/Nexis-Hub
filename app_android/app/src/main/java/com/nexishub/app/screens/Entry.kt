package com.nexishub.app.screens

import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.platform.LocalContext
import com.nexishub.app.data.CatalogService
import com.nexishub.app.data.EntryChoices
import com.nexishub.app.ui.EntryBackdrop
import com.nexishub.app.ui.entryTransform
import com.nexishub.app.ui.NexisButton
import com.nexishub.app.ui.NexisButtonKind
import com.nexishub.app.ui.OpeningN
import com.nexishub.app.ui.ServiceTile
import com.nexishub.app.ui.ValidationN
import androidx.compose.material.icons.rounded.PhotoCamera
import androidx.compose.material.icons.rounded.MyLocation
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import com.nexishub.app.data.CommuneMap
import com.nexishub.app.data.OneShotLocation
import androidx.compose.material.icons.rounded.PhotoLibrary
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import com.nexishub.app.ui.NexisSwitch
import com.nexishub.app.ui.rememberReduceMotion
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.HorizontalDivider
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
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.nexishub.app.Capture
import com.nexishub.app.LocalApp
import com.nexishub.app.R
import com.nexishub.app.data.Username
import androidx.compose.material.icons.rounded.Refresh
import com.nexishub.app.data.CodeChannel
import com.nexishub.app.data.DrcPhone
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisMessage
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

/** Étapes du parcours d'entrée (maquette « NexisHub, parcours d'entrée »,
 * choix de Ben du 2026-12-28) : la page « Recevoir mon code » ; par WhatsApp ou
 * Telegram, le lien du bot ; par SMS, le numéro et le code ; puis le N validé
 * et l'inscription. Tout le monde s'inscrit comme client. */
sealed interface EntryStep {
    data class Channel(val login: Boolean) : EntryStep
    data class Link(val login: Boolean, val channel: CodeChannel) : EntryStep
    data class Phone(val login: Boolean, val channel: CodeChannel) : EntryStep
    data class Code(val phone: String, val channel: CodeChannel, val login: Boolean) : EntryStep
    data class Validated(val phone: String, val signedIn: Boolean) : EntryStep
    data class Signup(val phone: String, val page: Int = 0) : EntryStep
}

/** La page montrée et sa profondeur (pages au-dessus de la bienvenue). */
private data class EntryPage(val depth: Int, val step: EntryStep?)

/** L'ouverture ne joue qu'une fois par lancement de l'app. */
private var openingPlayed = false

@Composable
fun EntryFlow(start: Capture?) {
    val app = LocalApp.current
    val stack = remember {
        mutableStateListOf<EntryStep>().apply {
            when (start) {
                Capture.CHANNEL -> add(EntryStep.Channel(login = false))
                Capture.LINK -> add(EntryStep.Link(login = false, channel = CodeChannel.WHATSAPP))
                Capture.LINK_EXPIRED -> add(EntryStep.Link(login = false, channel = CodeChannel.TELEGRAM))
                Capture.PHONE -> add(EntryStep.Phone(login = false, channel = CodeChannel.SMS))
                Capture.CODE -> {
                    add(EntryStep.Phone(login = false, channel = CodeChannel.SMS))
                    add(EntryStep.Code("+243991112222", CodeChannel.SMS, login = false))
                }
                Capture.VALIDATED -> add(EntryStep.Validated("+243991112222", signedIn = false))
                Capture.SIGNUP -> add(EntryStep.Signup("+243991112222"))
                Capture.SIGNUP_PHOTO -> add(EntryStep.Signup("+243991112222", page = 1))
                Capture.SIGNUP_COMMUNE -> add(EntryStep.Signup("+243991112222", page = 2))
                Capture.SIGNUP_NEEDS -> add(EntryStep.Signup("+243991112222", page = 3))
                else -> Unit
            }
        }
    }
    // Pages passées depuis la bienvenue, pour la bande de N : la page de
    // l'inscription qui remplace le N validé compte pour une page de plus, et
    // chaque page de l'inscription aussi.
    var lifted by remember { mutableIntStateOf(0) }
    var signupPage by remember { mutableIntStateOf(0) }
    val pop: () -> Unit = {
        if (stack.last() is EntryStep.Signup) { lifted = 0; signupPage = 0 }
        stack.removeAt(stack.lastIndex)
    }
    BackHandler(enabled = stack.isNotEmpty()) { pop() }
    val back: () -> Unit = pop
    // Le lien du bot vient d'être touché : retour à son étape, même si
    // Android avait fermé l'app entre-temps.
    var linkToken by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(app.entryToken) {
        val token = app.entryToken ?: return@LaunchedEffect
        app.entryToken = null
        // Déjà entré, en pleine inscription : le lien n'apporte rien.
        if (stack.any { it is EntryStep.Validated || it is EntryStep.Signup }) return@LaunchedEffect
        openingPlayed = true
        if (stack.lastOrNull() !is EntryStep.Link) {
            val pending = app.repository.pendingLink
            val login = pending?.login ?: false
            stack.clear()
            lifted = 0
            signupPage = 0
            stack.add(EntryStep.Channel(login))
            stack.add(EntryStep.Link(login, pending?.channel ?: CodeChannel.WHATSAPP))
        }
        linkToken = token
    }
    val context = LocalContext.current
    val depth = stack.size + if (stack.lastOrNull() is EntryStep.Signup) lifted + signupPage else 0
    val p = LocalPalette.current
    val dark = p == com.nexishub.app.ui.NexisPalette.Dark
    val reduceMotion = rememberReduceMotion()
    // La bande de N et son courant sont derrière toutes les pages, qui glissent
    // de côté (choix de Ben du 2026-12-29 et du 2026-12-30).
    Box(Modifier.fillMaxSize().background(p.bg)) {
    EntryBackdrop(
        depth = depth, line = p.tileLine,
        light = if (dark) Color(0xFF5B8CFF) else Nexis.brand, glow = Nexis.halo,
    )
    AnimatedContent(
        targetState = EntryPage(stack.size, stack.lastOrNull()),
        transitionSpec = { entryTransform(targetState.depth >= initialState.depth, reduceMotion) },
        contentKey = { it.depth to it.step },
        label = "parcours",
    ) { page ->
    when (val step = page.step) {
        null -> WelcomeScreen(onStart = { stack.add(EntryStep.Channel(login = false)) }, onLogin = { stack.add(EntryStep.Channel(login = true)) })
        is EntryStep.Channel -> ChannelScreen(step.login, back) { channel ->
            // Un serveur d'avant le lien garde le numéro et le code.
            stack.add(if (channel in app.repository.linkChannels) EntryStep.Link(step.login, channel) else EntryStep.Phone(step.login, channel))
        }
        is EntryStep.Link -> LinkScreen(
            step, linkToken, onTokenTaken = { linkToken = null }, onBack = back,
            onValidated = { phone, signedIn -> stack.add(EntryStep.Validated(phone, signedIn)) },
            onSignup = { phone -> stack.add(EntryStep.Signup(phone)) },
        )
        is EntryStep.Phone -> PhoneScreen(step.login, step.channel, back) { phone, channel -> stack.add(EntryStep.Code(phone, channel, step.login)) }
        is EntryStep.Code -> CodeScreen(
            step, back,
            onValidated = { signedIn -> stack.add(EntryStep.Validated(step.phone, signedIn)) },
            onSignup = { stack.add(EntryStep.Signup(step.phone)) },
            onChangeNumber = back,
        )
        is EntryStep.Validated -> ValidationScreen {
            if (app.capture == "validated") return@ValidationScreen
            if (step.signedIn) {
                // Le pseudo et les besoins du compte, gardés par le serveur.
                app.repository.savedChoices?.let { EntryChoices.save(context, it.pseudo.orEmpty(), it.services) }
                app.signIn()
            } else {
                // Le N validé ne revient pas au retour : on remplace l'étape.
                stack.removeAt(stack.lastIndex)
                lifted = 1
                stack.add(EntryStep.Signup(step.phone))
            }
        }
        // Les pages de l'inscription se suivent dans le même écran.
        is EntryStep.Signup -> SignupScreen(step.phone, step.page, back) { signupPage = it }
    }
    }
    }
    if (!openingPlayed && start == null) {
        var showing by remember { mutableStateOf(true) }
        if (showing) {
            OpeningN(p.bg, p.ink, if (p == com.nexishub.app.ui.NexisPalette.Dark) Nexis.halo else Nexis.brand) {
                openingPlayed = true
                showing = false
            }
        }
    }
}

// Bienvenue

/** Le slogan reste en anglais dans toutes les langues (choix de Ben du 2026-12-28). */
private const val SLOGAN = "Where trust meets service."

@Composable
private fun WelcomeScreen(onStart: () -> Unit, onLogin: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val dark = p == com.nexishub.app.ui.NexisPalette.Dark
    // Le grand N en filigrane (« le logo va en arrière-plan ») est dans le décor du parcours.
    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().padding(bottom = 12.dp)) {
            Row(
                Modifier.fillMaxWidth().padding(start = 20.dp, end = 8.dp, top = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Image(
                    painterResource(if (dark) R.drawable.logo_couleur_sombre else R.drawable.logo_couleur_clair),
                    contentDescription = "Nexis Hub",
                    modifier = Modifier.height(22.dp).semantics { heading() },
                )
                Spacer(Modifier.weight(1f))
                LanguageMenu()
            }
            Spacer(Modifier.weight(1f))
            Column(
                Modifier.padding(horizontal = 24.dp).drawBehind {
                    // Un voile du fond sous le slogan : le courant ne gêne jamais la lecture.
                    val top = -110.dp.toPx()
                    drawRect(
                        androidx.compose.ui.graphics.Brush.verticalGradient(0f to p.bg.copy(alpha = 0f), 0.55f to p.bg, startY = top, endY = size.height + 30.dp.toPx()),
                        topLeft = androidx.compose.ui.geometry.Offset(-24.dp.toPx(), top),
                        size = androidx.compose.ui.geometry.Size(size.width + 48.dp.toPx(), size.height + 30.dp.toPx() - top),
                    )
                },
            ) {
                Text(SLOGAN, style = title(32, FontWeight.SemiBold, p.ink).copy(lineHeight = 36.sp, letterSpacing = (-0.6).sp))
                Text(app.t("welcomeIntro"), style = body(16, color = p.muted), modifier = Modifier.padding(top = 14.dp))
            }
            Column(Modifier.padding(start = 20.dp, end = 20.dp, top = 26.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                PrimaryButton(app.t("start"), onStart)
                NexisButton(onLogin, kind = NexisButtonKind.SECONDARY) {
                    Text(app.t("haveAccount"), style = body(16, FontWeight.Bold))
                }
            }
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
    /** Image au-dessus du titre ; le titre et le texte sont alors centrés. */
    picture: (@Composable () -> Unit)? = null,
    content: @Composable () -> Unit,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    Scaffold(
        // Transparent : le décor du parcours (le grand N) passe derrière.
        containerColor = Color.Transparent,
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
                colors = TopAppBarDefaults.topAppBarColors(containerColor = Color.Transparent, scrolledContainerColor = p.bg),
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
            val centered = picture != null
            val align = if (centered) TextAlign.Center else TextAlign.Start
            val width = if (centered) Modifier.fillMaxWidth() else Modifier
            picture?.let { Box(Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 20.dp), contentAlignment = Alignment.Center) { it() } }
            Text(heading, style = title(28, color = p.ink), textAlign = align, modifier = width.semantics { this.heading() })
            if (intro != null) Text(intro, style = body(15, color = p.muted), textAlign = align, modifier = width.padding(top = 8.dp))
            content()
        }
    }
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

/** Couleur et sous-titre de chaque moyen de recevoir le code. */
private fun channelLook(channel: CodeChannel): Pair<ImageVector, Color> = when (channel) {
    CodeChannel.WHATSAPP -> Icons.AutoMirrored.Rounded.Chat to Color(0xFF1F8F55)
    CodeChannel.TELEGRAM -> Icons.AutoMirrored.Rounded.Send to Color(0xFF1F7FC4)
    CodeChannel.SMS -> Icons.Rounded.Sms to Color(0xFF5B6680)
}

/** Logos officiels de WhatsApp et Telegram, sans fond ni changement de couleur. */
private fun channelLogo(channel: CodeChannel): Int? = when (channel) {
    CodeChannel.WHATSAPP -> R.drawable.logo_whatsapp
    CodeChannel.TELEGRAM -> R.drawable.logo_telegram
    CodeChannel.SMS -> null
}

/** Carte blanche au trait fin et au rebord dessous, qui passe en bleu doux
 * quand elle est choisie (style de l'app, choix de Ben du 2026-12-25). */
@Composable
private fun ChoiceCard(selected: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val p = LocalPalette.current
    val shape = RoundedCornerShape(16.dp)
    val rim = if (selected) Color(0xFF0645B8) else p.edgeRim
    Box(
        modifier.fillMaxWidth()
            .drawBehind {
                drawRoundRect(rim, topLeft = androidx.compose.ui.geometry.Offset(0f, 2.dp.toPx()), size = size,
                    cornerRadius = androidx.compose.ui.geometry.CornerRadius(16.dp.toPx()))
            }
            .clip(shape)
            .background(if (selected) p.soft else p.surface, shape)
            .border(if (selected) 1.5.dp else 1.dp, if (selected) Nexis.brand else p.edge, shape)
            .selectable(selected = selected, role = Role.RadioButton, onClick = onClick),
    ) { content() }
}

// Recevoir mon code (page à part, choix de Ben du 2026-12-28)

@Composable
private fun ChannelScreen(login: Boolean, onBack: () -> Unit, onPick: (CodeChannel) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    // Canaux proposés par le serveur (tous ceux de la démonstration).
    var channels by remember { mutableStateOf(app.repository.codeChannels) }
    var loading by remember { mutableStateOf(true) }
    var picked by rememberSaveable { mutableStateOf<CodeChannel?>(null) }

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
        if (app.capture == "channel" && picked == null) picked = channels.firstOrNull()
        loading = false
    }
    LaunchedEffect(Unit) { loadChannels() }

    FormScreen(
        heading = app.t("receiveMyCode"),
        onBack = onBack,
        intro = app.t("receiveMyCodeIntro"),
        bottom = {
            PrimaryButton(app.t("entryContinue"), enabled = picked in channels, onClick = { picked?.let(onPick) })
        },
    ) {
        Column(Modifier.padding(top = 24.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (channels.isEmpty() && !loading) {
                Text(app.t("noCodeChannel"), style = body(14, color = p.muted))
                TextButton(onClick = { scope.launch { loadChannels() } }) {
                    Text(app.t("retry"), style = body(14, FontWeight.SemiBold, p.accent))
                }
            }
            channels.forEach { item ->
                val (icon, color) = channelLook(item)
                val selected = picked == item
                ChoiceCard(selected, onClick = { picked = item }) {
                    Row(
                        Modifier.fillMaxWidth().padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        val brand = channelLogo(item)
                        if (brand != null) {
                            // Logo officiel, tel quel (packs envoyés par Ben le 2026-12-30).
                            Image(painterResource(brand), contentDescription = null, modifier = Modifier.size(44.dp))
                        } else {
                            Box(Modifier.size(46.dp).background(color, RoundedCornerShape(14.dp)), contentAlignment = Alignment.Center) {
                                Icon(icon, contentDescription = null, tint = Color.White, modifier = Modifier.size(22.dp))
                            }
                        }
                        Column(Modifier.weight(1f)) {
                            Text(item.displayName, style = body(16, FontWeight.SemiBold, p.ink))
                            Text(
                                when (item) {
                                    CodeChannel.SMS -> app.t("smsCodeSub")
                                    in app.repository.linkChannels -> app.t("botLinkSub")
                                    else -> app.t("botCodeSub")
                                },
                                style = body(13, color = p.muted),
                            )
                        }
                        Box(
                            Modifier.size(22.dp).border(if (selected) 7.dp else 2.dp, if (selected) Nexis.brand else p.edge, CircleShape),
                        )
                    }
                }
            }
        }
    }
}

// Le lien du bot (WhatsApp et Telegram), sans numéro ni code à taper

@Composable
private fun LinkScreen(
    step: EntryStep.Link, token: String?, onTokenTaken: () -> Unit, onBack: () -> Unit,
    onValidated: (String, Boolean) -> Unit, onSignup: (String) -> Unit,
) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    val uriHandler = LocalUriHandler.current
    val name = step.channel.displayName
    val telegram = step.channel == CodeChannel.TELEGRAM
    var busy by remember { mutableStateOf(false) }
    var refusal by remember {
        mutableStateOf(if (app.capture == "link-expired") app.t("linkExpired", "channel" to name) else null)
    }
    var newPhone by rememberSaveable { mutableStateOf<String?>(null) }

    fun refusalText(code: String): String = when (code) {
        "login_link_invalid", "login_link_expired", "code_expired" -> app.t("linkExpired", "channel" to name)
        "too_many_attempts", "rate_limited" -> app.t("codeTooManyTries")
        else -> app.t("actionFailed")
    }

    /** Une demande à la fois ; un refus se lit sous les étapes. */
    fun attempt(action: suspend () -> Unit) {
        if (busy) return
        busy = true
        refusal = null
        scope.launch {
            try {
                action()
            } catch (e: CancellationException) {
                throw e
            } catch (e: NexisRefusal) {
                refusal = refusalText(e.code)
            } catch (e: Exception) {
                refusal = app.t("actionFailed")
            } finally {
                busy = false
            }
        }
    }

    suspend fun enter(link: String) {
        val entry = app.repository.verifyLink(link)
        when {
            entry.hasProfile -> onValidated(entry.phone, true)
            // « J'ai déjà un compte », mais ce numéro n'en a pas.
            step.login -> newPhone = entry.phone
            else -> onValidated(entry.phone, false)
        }
    }

    LaunchedEffect(token, busy) {
        if (token == null || busy) return@LaunchedEffect
        onTokenTaken()
        attempt { enter(token) }
    }

    FormScreen(
        heading = app.t("linkOpenTitle", "channel" to name),
        onBack = onBack,
        intro = app.t(if (telegram) "linkTelegramIntro" else "linkWhatsappIntro"),
        picture = {
            // Le logo officiel, tel quel (packs envoyés par Ben le 2026-12-30).
            channelLogo(step.channel)?.let { Image(painterResource(it), contentDescription = null, modifier = Modifier.size(66.dp)) }
        },
        bottom = {
            PrimaryButton(app.t("openChannel", "channel" to name), loading = busy, onClick = {
                attempt {
                    val request = app.repository.startLink(step.channel, step.login)
                    request.url?.let { openChannel(uriHandler, it) }
                    request.demoToken?.let { enter(it) }
                }
            })
        },
    ) {
        Column(Modifier.padding(top = 24.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf(
                app.t("openChannel", "channel" to name),
                app.t(if (telegram) "linkStepShare" else "linkStepSend"),
                app.t("linkStepTap"),
            ).forEachIndexed { index, text ->
                Row(
                    Modifier.fillMaxWidth().nexisCard(p, 14.dp).padding(horizontal = 14.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(Modifier.size(26.dp).border(1.5.dp, p.line, CircleShape), contentAlignment = Alignment.Center) {
                        Text("${index + 1}", style = title(12, color = p.ink))
                    }
                    Text(text, style = body(15, color = p.ink))
                }
            }
        }
        refusal?.let {
            Text(
                it, style = body(14, color = Nexis.danger),
                modifier = Modifier.padding(top = 14.dp).semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
    }
    newPhone?.let { phone ->
        AlertDialog(
            onDismissRequest = { newPhone = null },
            title = { Text(app.t("noAccountTitle")) },
            text = { Text(app.t("linkNoAccountHint", "channel" to name), style = body(15)) },
            confirmButton = { TextButton(onClick = { newPhone = null; onSignup(phone) }) { Text(app.t("signupCreateProfile")) } },
            dismissButton = { TextButton(onClick = { newPhone = null; onBack() }) { Text(app.t("cancel")) } },
        )
    }
}

// Numéro (A2)

@Composable
private fun PhoneScreen(login: Boolean, channel: CodeChannel, onBack: () -> Unit, onSent: (String, CodeChannel) -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val uriHandler = LocalUriHandler.current
    var phone by rememberSaveable { mutableStateOf("") }
    var sending by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val parsed = DrcPhone.parse(phone)
    val focus = remember { FocusRequester() }
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    val bot = channel != CodeChannel.SMS

    FormScreen(
        heading = if (login) app.t("signInTitle") else app.t("yourNumber"),
        onBack = onBack,
        // WhatsApp et Telegram ne passent ici qu'avec un serveur d'avant le
        // lien : le bot vérifie que ce numéro est celui du compte.
        intro = if (bot) app.t("botNumberIntro", "channel" to channel.displayName) else app.t("yourNumberIntro"),
        bottom = {
            PrimaryButton(
                if (bot) app.t("openChannel", "channel" to channel.displayName) else app.t("receiveCode"),
                enabled = parsed.isValid,
                loading = sending,
                onClick = {
                    if (parsed.isValid && !sending) {
                        val number = parsed.e164
                        sending = true
                        failed = false
                        // Le serveur envoie le code ; on n'avance qu'une fois l'envoi confirmé.
                        scope.launch {
                            try {
                                val link = app.repository.sendCode(number, channel)
                                onSent(number, channel)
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
        val shape = RoundedCornerShape(14.dp)
        Row(
            Modifier.padding(top = 8.dp).fillMaxWidth()
                .drawBehind {
                    drawRoundRect(
                        if (focused) Color(0xFF0645B8) else p.edgeRim,
                        topLeft = androidx.compose.ui.geometry.Offset(0f, 2.dp.toPx()), size = size,
                        cornerRadius = androidx.compose.ui.geometry.CornerRadius(14.dp.toPx()),
                    )
                }
                .height(58.dp).clip(shape).background(p.surface, shape)
                .border(if (focused) 1.5.dp else 1.dp, if (focused) Nexis.brand else p.edge, shape)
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
        if (failed) Text(app.t("actionFailed"), style = body(14, color = Nexis.danger), modifier = Modifier.padding(top = 12.dp))
    }
}

// Code (A3)

/** Délai avant de pouvoir redemander un code : 60 s (choix de Ben). */
private const val RESEND_DELAY = 60

@Composable
private fun CodeScreen(step: EntryStep.Code, onBack: () -> Unit, onValidated: (Boolean) -> Unit, onSignup: () -> Unit, onChangeNumber: () -> Unit) {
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
                // Le N et sa coche, avec le son, puis l'accueil ou l'inscription.
                when {
                    app.repository.verifyCode(step.phone, digits) -> onValidated(true)
                    step.login -> noAccount = true
                    else -> onValidated(false)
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
    val sent = if (channel == CodeChannel.SMS) {
        app.t("codeSentBySms", "phone" to number)
    } else if (app.repository.codeComesFromChannelLink) {
        app.t("codeOpenChannel", "channel" to channel.displayName)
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
            app.repository.codeChannels.filter { it != channel && it !in app.repository.linkChannels }.forEach { other ->
                TextButton(
                    onClick = { send(other, app.t("codeSentToast", "channel" to other.displayName)) },
                    enabled = !resending,
                ) { Text(app.t("receiveInstead", "channel" to other.displayName), style = body(14, FontWeight.SemiBold, p.accent)) }
            }
        }
        notice?.let {
            NexisMessage(it, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = 24.dp))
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

// Le N validé, après le code

@Composable
private fun ValidationScreen(onDone: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val dark = p == com.nexishub.app.ui.NexisPalette.Dark
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        ValidationN(p.ink, if (dark) Nexis.halo else Nexis.brand, app.t("numberVerifiedA11y"), onDone = onDone)
    }
}

// Inscription (quatre pages : qui vous êtes, votre photo, votre commune, vos besoins)

/** Champ du parcours : étiquette au-dessus, case blanche au trait fin et au
 * rebord dessous, bleue quand on écrit dedans. */
@Composable
private fun EntryField(
    label: @Composable () -> Unit,
    value: String,
    placeholder: String,
    onChange: (String) -> Unit,
    description: String,
    capitalization: KeyboardCapitalization = KeyboardCapitalization.Words,
) {
    val p = LocalPalette.current
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    val shape = RoundedCornerShape(14.dp)
    Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        label()
        Box(
            Modifier.fillMaxWidth()
                .drawBehind {
                    drawRoundRect(
                        if (focused) Color(0xFF0645B8) else p.edgeRim,
                        topLeft = androidx.compose.ui.geometry.Offset(0f, 2.dp.toPx()), size = size,
                        cornerRadius = androidx.compose.ui.geometry.CornerRadius(14.dp.toPx()),
                    )
                }
                .height(52.dp).clip(shape).background(p.surface, shape)
                .border(if (focused) 1.5.dp else 1.dp, if (focused) Nexis.brand else p.edge, shape)
                .padding(horizontal = 16.dp),
            contentAlignment = Alignment.CenterStart,
        ) {
            if (value.isEmpty()) Text(placeholder, style = body(16, FontWeight.Medium, p.muted))
            BasicTextField(
                value = value, onValueChange = onChange, singleLine = true,
                textStyle = body(16, FontWeight.Medium, p.ink), cursorBrush = SolidColor(Nexis.brand),
                keyboardOptions = KeyboardOptions(capitalization = capitalization),
                interactionSource = interaction,
                modifier = Modifier.fillMaxWidth().semantics { contentDescription = description },
            )
        }
    }
}

/** Nom d'utilisateur (choix de Ben du 2026-12-29, à la place du pseudo et de
 * son bouton « i ») : « @ » devant, proposé d'office à partir du prénom, la
 * flèche ronde propose une autre idée, une ligne d'aide dessous. */
@Composable
private fun UsernameField(value: String, canSuggest: Boolean, onChange: (String) -> Unit, onAnother: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    val shape = RoundedCornerShape(14.dp)
    Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        EntryLabel(app.t("usernameLabel"))
        Row(
            Modifier.fillMaxWidth()
                .drawBehind {
                    drawRoundRect(
                        if (focused) Color(0xFF0645B8) else p.edgeRim,
                        topLeft = androidx.compose.ui.geometry.Offset(0f, 2.dp.toPx()), size = size,
                        cornerRadius = androidx.compose.ui.geometry.CornerRadius(14.dp.toPx()),
                    )
                }
                .height(52.dp).clip(shape).background(p.surface, shape)
                .border(if (focused) 1.5.dp else 1.dp, if (focused) Nexis.brand else p.edge, shape)
                .padding(start = 14.dp, end = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("@", style = body(16, FontWeight.SemiBold, p.muted))
            Box(Modifier.weight(1f).padding(start = 2.dp), contentAlignment = Alignment.CenterStart) {
                if (value.isEmpty()) Text(app.t("usernamePlaceholder"), style = body(15, color = p.muted), maxLines = 1)
                BasicTextField(
                    value = value, onValueChange = onChange, singleLine = true,
                    textStyle = body(16, FontWeight.Medium, p.ink), cursorBrush = SolidColor(Nexis.brand),
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, autoCorrectEnabled = false, keyboardType = KeyboardType.Ascii),
                    interactionSource = interaction,
                    modifier = Modifier.fillMaxWidth().semantics { contentDescription = app.t("usernameLabel") },
                )
            }
            IconButton(onClick = onAnother, enabled = canSuggest) {
                Icon(
                    Icons.Rounded.Refresh, contentDescription = app.t("usernameAnother"),
                    tint = if (canSuggest) p.accent else p.edge,
                )
            }
        }
        Text(app.t("usernameHelp"), style = body(13, color = p.muted))
    }
}

/** Les quatre traits en haut des pages de l'inscription. */
@Composable
private fun SignupProgress(page: Int) {
    val p = LocalPalette.current
    Row(Modifier.fillMaxWidth().padding(bottom = 18.dp).clearAndSetSemantics { }, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        repeat(4) { i ->
            Box(
                Modifier.weight(1f).height(4.dp).clip(CircleShape)
                    .background(if (i <= page) Nexis.brand.copy(alpha = if (i == page) 0.55f else 1f) else p.grey),
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun SignupScreen(phone: String, startPage: Int, onBack: () -> Unit, onPage: (Int) -> Unit = {}) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val repo = app.repository
    val context = LocalContext.current
    var page by rememberSaveable { mutableIntStateOf(startPage) }
    // Les captures ouvrent directement une page plus loin : un nom d'exemple, comme sur iPhone.
    var firstName by rememberSaveable { mutableStateOf(if (startPage > 0) "Grâce" else "") }
    var lastName by rememberSaveable { mutableStateOf(if (startPage > 0) "Mbuyi" else "") }
    // Nom d'utilisateur proposé à partir du prénom (choix de Ben du 2026-12-29) :
    // il suit le prénom et le nom tant que la personne ne l'écrit pas elle-même.
    var pseudo by rememberSaveable { mutableStateOf("") }
    var usernameMine by rememberSaveable { mutableStateOf(false) }
    var usernameIdea by rememberSaveable { mutableIntStateOf(0) }
    var commune by rememberSaveable { mutableStateOf<String?>(null) }
    var communeMenu by remember { mutableStateOf(false) }
    // « Utiliser ma position » : la commune se cherche sur le téléphone, dans
    // la carte OpenStreetMap rangée dans l'app ; la position ne part nulle part.
    var locating by remember { mutableStateOf(false) }
    var foundCommune by rememberSaveable { mutableStateOf<String?>(null) }
    var locationProblem by rememberSaveable { mutableStateOf<String?>(null) }
    val chosen = remember { mutableStateListOf<String>() }
    var accepted by rememberSaveable { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var sending by remember { mutableStateOf(false) }
    var communes by remember { mutableStateOf(repo.communes) }
    var catalog by remember { mutableStateOf(emptyList<CatalogService>()) }
    val scope = rememberCoroutineScope()
    var readingTerms by remember { mutableStateOf(false) }
    // La photo choisie attend que le compte existe pour partir au serveur.
    var photoJpeg by remember { mutableStateOf<ByteArray?>(null) }
    var photoImage by remember { mutableStateOf<ImageBitmap?>(null) }
    var photoProblem by remember { mutableStateOf<String?>(null) }
    var photoBusy by remember { mutableStateOf(false) }
    val sources = rememberPhotoSources(
        onPicked = { uri, temporaryFile ->
            photoBusy = true
            photoProblem = null
            scope.launch {
                try {
                    val image = readPickedPhoto(context, uri, maxSide = 1600)
                    val jpeg = image?.let { profileJpeg(it) }
                    when {
                        image == null -> photoProblem = "photoSendFailed"
                        jpeg == null -> photoProblem = "photoTooSmall"
                        else -> {
                            photoJpeg = jpeg
                            photoImage = image.asImageBitmap()
                        }
                    }
                } finally {
                    temporaryFile?.delete()
                    photoBusy = false
                }
            }
        },
        onError = { photoProblem = it },
    )
    // Les communes viennent du serveur : rechargées si le réseau a manqué.
    LaunchedEffect(Unit) {
        if (communes.isEmpty()) {
            runCatching { repo.prepare() }.exceptionOrNull()?.let { if (it is CancellationException) throw it }
            communes = repo.communes
        }
        if (app.capture == "signup-needs" && commune == null) commune = communes.firstOrNull()
    }
    LaunchedEffect(page) {
        if (page == 3 && catalog.isEmpty()) {
            catalog = runCatching { repo.serviceCatalog() }.getOrElse { if (it is CancellationException) throw it else emptyList() }
            if (app.capture == "signup-needs" && chosen.isEmpty()) catalog.take(2).forEach { chosen.add(it.id) }
        }
    }
    BackHandler(enabled = page > 0) { page -= 1 }
    // La bande de N avance d'une page à chaque page de l'inscription.
    LaunchedEffect(page) { onPage(page) }
    LaunchedEffect(firstName, lastName, usernameIdea, usernameMine) {
        if (!usernameMine) {
            val ideas = Username.ideas(firstName, lastName)
            pseudo = if (ideas.isEmpty()) "" else ideas[usernameIdea % ideas.size]
        }
    }
    val reduceMotion = rememberReduceMotion()
    val termsDate = repo.signupTermsVersion.format(DateTimeFormatter.ofPattern("dd/MM/yyyy", app.locale))
    val namesDone = firstName.isNotBlank() && lastName.isNotBlank()

    fun create() {
        val place = commune
        if (!namesDone || place == null || !accepted || sending) return
        sending = true
        failed = false
        scope.launch {
            try {
                repo.registerClient(phone, firstName.trim(), lastName.trim(), place, repo.signupTermsVersion, pseudo, chosen.toList())
                // Gardés aussi sur ce téléphone, pour l'accueil.
                EntryChoices.save(context, pseudo, chosen.toList())
                // La photo part une fois le compte créé. Si elle ne part pas,
                // elle reste à ajouter depuis le Profil.
                photoJpeg?.let { jpeg ->
                    try {
                        val state = repo.setProfilePhoto(jpeg)
                        app.showMyPhoto(photoImage, state)
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Exception) {
                        // Le compte est créé : on continue sans la photo.
                    }
                }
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

    AnimatedContent(
        targetState = page,
        transitionSpec = { entryTransform(targetState >= initialState, reduceMotion) },
        label = "inscription",
    ) { shown ->
    when (shown) {
        0 -> FormScreen(
            heading = app.t("knowYouTitle"),
            onBack = onBack,
            intro = app.t("knowYouIntro"),
            bottom = { PrimaryButton(app.t("entryContinue"), enabled = namesDone, onClick = { page = 1 }) },
        ) {
            Box(Modifier.padding(top = 16.dp)) { SignupProgress(0) }
            EntryField({ EntryLabel(app.t("signupFirstName")) }, firstName, app.t("signupFirstName"), { firstName = it }, app.t("signupFirstName"))
            EntryField({ EntryLabel(app.t("signupLastName")) }, lastName, app.t("signupLastName"), { lastName = it }, app.t("signupLastName"))
            UsernameField(
                value = pseudo,
                canSuggest = firstName.isNotBlank(),
                onChange = { typed ->
                    pseudo = Username.clean(typed)
                    usernameMine = pseudo.isNotEmpty()
                },
                onAnother = {
                    usernameMine = false
                    usernameIdea += 1
                },
            )
        }
        1 -> FormScreen(
            heading = app.t("photoStepTitle"),
            onBack = { page = 0 },
            intro = app.t("photoStepIntro"),
            bottom = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    if (photoImage == null) {
                        if (sources.hasCamera) {
                            PrimaryButton(app.t("photoTake"), { photoProblem = null; sources.takePhoto() }, icon = Icons.Rounded.PhotoCamera, enabled = !photoBusy)
                        }
                        NexisButton({ photoProblem = null; sources.choosePhoto() }, enabled = !photoBusy, kind = if (sources.hasCamera) NexisButtonKind.SECONDARY else NexisButtonKind.PRIMARY) {
                            Icon(Icons.Rounded.PhotoLibrary, contentDescription = null, modifier = Modifier.size(20.dp))
                            Spacer(Modifier.width(8.dp))
                            Text(app.t("photoChoose"), style = body(16, FontWeight.Bold))
                        }
                        TextButton(onClick = { page = 2 }, modifier = Modifier.fillMaxWidth()) {
                            Text(app.t("entryLater"), style = body(15, FontWeight.SemiBold, p.muted))
                        }
                    } else {
                        PrimaryButton(app.t("entryContinue"), { page = 2 })
                        NexisButton({ photoProblem = null; sources.choosePhoto() }, enabled = !photoBusy, kind = NexisButtonKind.SECONDARY) {
                            Text(app.t("photoStepChange"), style = body(16, FontWeight.Bold))
                        }
                    }
                }
            },
        ) {
            Box(Modifier.padding(top = 16.dp)) { SignupProgress(1) }
            Box(Modifier.fillMaxWidth().padding(top = 24.dp), contentAlignment = Alignment.Center) {
                val ring = if (photoImage != null) Nexis.brand else p.edge
                Box(
                    Modifier.size(196.dp).border(2.dp, ring, CircleShape).padding(8.dp).clip(CircleShape).background(p.soft),
                    contentAlignment = Alignment.Center,
                ) {
                    val shown = photoImage
                    if (shown != null) {
                        Image(shown, contentDescription = app.t("photoProfileTitle"), contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                    } else {
                        val initials = (firstName.trim().take(1) + lastName.trim().take(1)).uppercase()
                        Text(initials.ifEmpty { "?" }, style = title(56, color = Nexis.brand), modifier = Modifier.clearAndSetSemantics { })
                    }
                    if (photoBusy) CircularProgressIndicator(Modifier.size(36.dp), color = Nexis.brand, strokeWidth = 3.dp)
                }
            }
            photoProblem?.let {
                Text(app.t(it), style = body(14, color = Nexis.danger), modifier = Modifier.padding(top = 16.dp).semantics { liveRegion = LiveRegionMode.Polite })
            }
        }
        2 -> {
            fun locate() {
                locating = true
                locationProblem = null
                scope.launch {
                    // Une position approximative suffit pour une commune.
                    val found = OneShotLocation.current(context, maxAccuracyMeters = 3000f)
                    val name = found?.let { CommuneMap.communeAt(context, it.latitude, it.longitude) }
                    when {
                        found == null -> locationProblem = "communeLocationFailed"
                        name == null || name !in communes -> locationProblem = "communeOutside"
                        else -> { commune = name; foundCommune = name }
                    }
                    locating = false
                }
            }
            val askLocation = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
                if (granted.values.any { it }) locate() else locationProblem = "communeLocationFailed"
            }
            FormScreen(
                heading = app.t("yourCommuneTitle"),
                onBack = { page = 1 },
                intro = app.t("yourCommuneIntro"),
                bottom = { PrimaryButton(app.t("entryContinue"), enabled = commune != null, onClick = { page = 3 }) },
            ) {
            Box(Modifier.padding(top = 16.dp)) { SignupProgress(2) }
            val shownFound = foundCommune?.takeIf { it == commune }
            NexisButton(
                {
                    if (OneShotLocation.allowedApproximate(context)) {
                        locate()
                    } else {
                        askLocation.launch(arrayOf(android.Manifest.permission.ACCESS_FINE_LOCATION, android.Manifest.permission.ACCESS_COARSE_LOCATION))
                    }
                },
                modifier = Modifier.padding(top = 8.dp),
                enabled = !locating,
                kind = NexisButtonKind.SECONDARY,
            ) {
                if (locating) {
                    CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
                } else {
                    Icon(if (shownFound != null) Icons.Rounded.CheckCircle else Icons.Rounded.MyLocation, contentDescription = null, tint = Nexis.brand, modifier = Modifier.size(20.dp))
                }
                Spacer(Modifier.width(8.dp))
                Text(
                    when {
                        locating -> app.t("communeLocating")
                        shownFound != null -> app.t("communeLocationFound", "commune" to shownFound)
                        else -> app.t("communeUseLocation")
                    },
                    style = body(16, FontWeight.Bold),
                )
            }
            locationProblem?.let {
                Text(app.t(it), style = body(14, color = Nexis.danger), modifier = Modifier.padding(top = 10.dp).semantics { liveRegion = LiveRegionMode.Polite })
            }
            Row(Modifier.fillMaxWidth().padding(vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                HorizontalDivider(Modifier.weight(1f), color = p.edge)
                Text(app.t("orLabel"), style = body(13, FontWeight.Medium, p.muted), modifier = Modifier.padding(horizontal = 12.dp))
                HorizontalDivider(Modifier.weight(1f), color = p.edge)
            }
            EntryLabel(app.t("communeChoose"))
            Box(Modifier.padding(top = 6.dp)) {
                ChoiceCard(selected = false, onClick = { communeMenu = true }) {
                    Row(Modifier.fillMaxWidth().height(54.dp).padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(commune ?: "—", style = body(16, FontWeight.Medium, if (commune == null) p.muted else p.ink), modifier = Modifier.weight(1f))
                        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, contentDescription = app.t("commune"), tint = p.muted)
                    }
                }
                DropdownMenu(expanded = communeMenu, onDismissRequest = { communeMenu = false }) {
                    communes.forEach { item ->
                        DropdownMenuItem(text = { Text(item, style = body(15)) }, onClick = {
                            commune = item
                            communeMenu = false
                        })
                    }
                }
            }
            Text(app.t("communeLocationPrivate"), style = body(13, color = p.muted), modifier = Modifier.padding(top = 12.dp))
            Text(app.t("osmCredit"), style = body(11, color = p.muted), modifier = Modifier.padding(top = 18.dp))
        }
        }
        else -> FormScreen(
            heading = app.t("needsTitle"),
            onBack = { page = 2 },
            intro = app.t("needsIntro"),
            bottom = { PrimaryButton(app.t("signupCreateProfile"), enabled = accepted && commune != null && namesDone, loading = sending, onClick = { create() }) },
        ) {
            Box(Modifier.padding(top = 16.dp)) { SignupProgress(3) }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                catalog.forEach { item ->
                    val on = item.id in chosen
                    val shape = CircleShape
                    Row(
                        Modifier
                            .drawBehind {
                                drawRoundRect(
                                    if (on) Color(0xFF0645B8) else p.edgeRim,
                                    topLeft = androidx.compose.ui.geometry.Offset(0f, 2.dp.toPx()), size = size,
                                    cornerRadius = androidx.compose.ui.geometry.CornerRadius(size.height / 2),
                                )
                            }
                            .clip(shape)
                            .background(if (on) Nexis.brand else p.surface, shape)
                            .border(1.dp, if (on) Nexis.brand else p.edge, shape)
                            .toggleable(on, role = Role.Checkbox) { if (it) chosen.add(item.id) else chosen.remove(item.id) }
                            .padding(start = 4.dp, end = 14.dp, top = 4.dp, bottom = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        ServiceTile(item, size = 28.dp, fill = Color.White)
                        Spacer(Modifier.width(8.dp))
                        Text(item.label(app.language), style = body(14, FontWeight.SemiBold, if (on) Color.White else p.ink), maxLines = 1)
                    }
                }
            }
            Box(Modifier.padding(top = 22.dp).fillMaxWidth().nexisCard(p)) {
                Column {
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
                        NexisSwitch(checked = accepted, onCheckedChange = null)
                    }
                }
            }
            if (failed) Text(app.t("signupFailed"), style = body(14, color = Nexis.danger), modifier = Modifier.padding(top = 12.dp))
            Text(app.t("signupDemoNotice"), style = body(13, color = p.muted), modifier = Modifier.padding(top = 16.dp))
        }
    }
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
 * navigateur, rien ne s'ouvre : l'écran dit où aller. */
private fun openChannel(handler: UriHandler, link: String) {
    try {
        handler.openUri(link)
    } catch (e: ActivityNotFoundException) {
        // Ni Telegram ni WhatsApp ni navigateur : la personne y va elle-même.
    }
}
