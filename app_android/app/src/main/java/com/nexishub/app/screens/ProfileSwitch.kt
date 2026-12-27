@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class)

package com.nexishub.app.screens

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import com.nexishub.app.ui.rememberReduceMotion
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.SwapHoriz
import androidx.compose.material.icons.rounded.Work
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.nexishub.app.AppModel
import com.nexishub.app.LocalApp
import com.nexishub.app.data.AppFeature
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.DrcPhone
import com.nexishub.app.data.Organization
import com.nexishub.app.data.Profile
import com.nexishub.app.data.ProfileSpace
import com.nexishub.app.data.ProfileSpaceItem
import com.nexishub.app.data.ProviderStatus
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisPalette
import com.nexishub.app.ui.body
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.title

// Changer de profil (choix de Ben du 2026-12-23)
//
// Façon Facebook : la carte du Profil, l'avatar de l'accueil et un double
// toucher sur l'onglet Profil ouvrent la même fenêtre « Changer de profil ».
// On choisit un profil, un écran de passage montre son avatar, puis l'app
// arrive dans ce profil avec la barre d'onglets à sa couleur : bleu pour le
// client et le prestataire, marine pour l'entreprise. Maquette
// « Changer de profil NexisHub ».

/** Relit les profils de la personne : son compte, son espace prestataire,
 * ses entreprises ouvertes. */
suspend fun AppModel.loadProfileSpaces() {
    val profile = attempt { repository.profile() } ?: return
    val name = "${profile.firstName} ${profile.lastName}"
    canBecomeProvider = has(AppFeature.PROVIDER) && profile.providerStatus == null
    val items = mutableListOf(
        ProfileSpaceItem(ProfileSpace.Client, name, t("spaceClient"), profile.commune, profile.initials),
    )
    if (profile.isProvider) {
        val requests = if (has(AppFeature.PROVIDER)) attempt { repository.providerHome() }?.requests?.size ?: 0 else 0
        items += ProfileSpaceItem(ProfileSpace.Provider, name, t("spaceProvider"), profile.commune, profile.initials, requests)
    }
    if (has(AppFeature.ORGANIZATIONS)) {
        attempt { repository.organizations() }.orEmpty().filter { it.isOpen }.forEach { org ->
            items += ProfileSpaceItem(
                ProfileSpace.Org(org.id), org.name, t("spaceOrg"), roleName(org.myRole), orgInitials(org.name),
            )
        }
    }
    profileSpaces = items
}

fun orgInitials(name: String): String =
    Organization.shortName(name).split(" ").filter { it.isNotEmpty() }.take(2).joinToString("") { it.take(1) }.uppercase()

/** La couleur du profil : la bulle de la barre d'onglets, l'anneau, l'étiquette. */
@Composable
fun ProfileSpace.tint(): Color {
    val p = LocalPalette.current
    return when (this) {
        ProfileSpace.Client -> p.accent
        // Le bleu du client (choix de Ben du 2026-12-23).
        ProfileSpace.Provider -> p.accent
        is ProfileSpace.Org -> p.ink
    }
}

/** Le fond de l'avatar, toujours assez sombre pour des initiales blanches. */
val ProfileSpace.fill: Brush
    get() = when (this) {
        ProfileSpace.Client -> Nexis.brandGradient
        ProfileSpace.Provider -> Nexis.brandGradient
        is ProfileSpace.Org -> Nexis.orgGradient
    }

/** L'avatar d'un profil : la photo d'entreprise, ou les initiales sur la couleur du profil. */
@Composable
fun ProfileSpaceAvatar(item: ProfileSpaceItem, size: Dp = 44.dp) {
    val app = LocalApp.current
    val photo = (item.space as? ProfileSpace.Org)?.let { app.orgPhoto(it.id) }
    Box(
        Modifier.size(size).clip(RoundedCornerShape(size * 0.32f)).background(item.space.fill).clearAndSetSemantics { },
        contentAlignment = Alignment.Center,
    ) {
        if (photo != null) {
            Image(photo, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        } else {
            Text(item.initials, style = title((size.value * 0.34f).toInt(), color = Color.White))
        }
    }
}

/** Le point rouge des nouveautés, avec son nombre. */
@Composable
fun NewsDot(count: Int, modifier: Modifier = Modifier) {
    val p = LocalPalette.current
    Box(
        modifier.defaultMinSize(19.dp, 19.dp).background(Nexis.newBadge, CircleShape)
            .border(2.dp, p.surface, CircleShape).padding(horizontal = 5.dp).clearAndSetSemantics { },
        contentAlignment = Alignment.Center,
    ) {
        Text(if (count > 9) "9+" else "$count", style = body(11, FontWeight.Bold, Color.White))
    }
}

// La fenêtre des profils

@Composable
fun ProfileSwitchSheet() {
    val app = LocalApp.current
    val p = LocalPalette.current
    val reduceMotion = rememberReduceMotion()
    // La fenêtre qui sort du bouton (choix de Ben du 2026-12-24, maquette
    // « Transitions NexisHub ») : elle grandit depuis l'endroit touché
    // (l'avatar, la carte du Profil, l'onglet) et y retourne en se fermant.
    val progress = remember { Animatable(0f) }
    var shown by remember { mutableStateOf(false) }
    var origin by remember { mutableStateOf<androidx.compose.ui.geometry.Offset?>(null) }
    var card by remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
    LaunchedEffect(app.switchingProfile) {
        if (app.switchingProfile) {
            origin = if (app.lastTouchX >= 0f) androidx.compose.ui.geometry.Offset(app.lastTouchX, app.lastTouchY) else null
            shown = true
            if (reduceMotion) progress.snapTo(1f) else progress.animateTo(1f, spring(dampingRatio = 0.78f, stiffness = 420f))
        } else if (shown) {
            if (reduceMotion) progress.snapTo(0f) else progress.animateTo(0f, tween(220))
            shown = false
        }
    }
    LaunchedEffect(shown) { if (shown) app.loadProfileSpaces() }
    if (!shown) return
    androidx.activity.compose.BackHandler { app.switchingProfile = false }
    Box(Modifier.fillMaxSize()) {
        Box(
            Modifier.fillMaxSize()
                .graphicsLayer { alpha = progress.value.coerceIn(0f, 1f) }
                .background(Color(0x66021937))
                .pointerInput(Unit) { detectTapGestures { app.switchingProfile = false } },
        )
        Column(
            Modifier.align(Alignment.BottomCenter).fillMaxWidth()
                .navigationBarsPadding().padding(10.dp)
                .onGloballyPositioned { card = it.boundsInRoot() }
                .graphicsLayer {
                    val r = card
                    val o = origin
                    transformOrigin = if (r != null && o != null && r.width > 0f && r.height > 0f) {
                        TransformOrigin((o.x - r.left) / r.width, (o.y - r.top) / r.height)
                    } else {
                        TransformOrigin(0.5f, 1f)
                    }
                    val scale = 0.08f + 0.92f * progress.value
                    scaleX = scale
                    scaleY = scale
                    alpha = (progress.value * 2.5f).coerceIn(0f, 1f)
                }
                .clip(RoundedCornerShape(28.dp)).background(p.bg)
                .pointerInput(Unit) { detectTapGestures { } }
                .semantics { paneTitle = app.t("profileSwitchTitle") },
        ) {
            Box(
                Modifier.padding(top = 10.dp).size(width = 36.dp, height = 5.dp)
                    .background(p.line, RoundedCornerShape(3.dp)).align(Alignment.CenterHorizontally),
            )
            Column(
                Modifier.padding(horizontal = 18.dp).padding(top = 10.dp, bottom = 22.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                Text(
                    app.t("profileSwitchTitle"), style = title(19, color = p.ink),
                    modifier = Modifier.semantics { heading() },
                )
                Column(Modifier.fillMaxWidth().nexisCard(p)) {
                    app.profileSpaces.forEachIndexed { index, item ->
                        if (index > 0) HorizontalDivider(Modifier.padding(start = 74.dp), color = p.line)
                        ProfileSpaceRow(item)
                    }
                }
                // Pour un compte seul, la fenêtre propose les profils à créer.
                if (app.canBecomeProvider) {
                    CreateProfileRow(Icons.Rounded.Work, app.t("becomeProvider")) {
                        app.switchingProfile = false
                        app.providerCreateRequested = true
                    }
                }
                CreateProfileRow(Icons.Rounded.Add, app.t("orgCreateRow")) {
                    app.switchingProfile = false
                    app.orgCreateRequested = true
                }
            }
        }
    }
}

@Composable
private fun CreateProfileRow(icon: androidx.compose.ui.graphics.vector.ImageVector, label: String, onClick: () -> Unit) {
    val p = LocalPalette.current
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))
            .clickable(role = Role.Button, onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Box(Modifier.size(48.dp).background(p.soft, RoundedCornerShape(15.dp)), contentAlignment = Alignment.Center) {
            Icon(icon, contentDescription = null, tint = p.ink)
        }
        Text(label, style = body(16, FontWeight.SemiBold, p.ink))
    }
}

@Composable
private fun ProfileSpaceRow(item: ProfileSpaceItem) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val current = item.space == app.currentSpace
    val news = item.newCount > 0 && !current
    val sub = when {
        news -> {
            val count = if (item.newCount == 1) app.t("profileNewMission")
            else app.t("profileNewMissions", "count" to item.newCount.toString())
            "${item.kind} · $count"
        }
        item.detail.isEmpty() -> item.kind
        else -> "${item.kind} · ${item.detail}"
    }
    Row(
        Modifier.fillMaxWidth().clickable(role = Role.Button) { app.switchProfile(item) }
            .semantics { selected = current }
            .padding(horizontal = 14.dp, vertical = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        ProfileSpaceAvatar(item, 46.dp)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Text(item.title, style = body(16, FontWeight.SemiBold, p.ink), maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(sub, style = body(13, color = if (news) item.space.tint() else p.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        when {
            current -> Box(
                Modifier.size(26.dp).background(item.space.fill, CircleShape),
                contentAlignment = Alignment.Center,
            ) { Icon(Icons.Rounded.Check, contentDescription = null, tint = Color.White, modifier = Modifier.size(16.dp)) }
            news -> NewsDot(item.newCount)
        }
    }
}

// La carte du Profil

/** En haut du Profil : la personne, son profil ouvert, et le bouton de
 * changement quand elle a plus d'un profil. */
@Composable
fun ProfileSwitchCard(me: Profile) {
    val app = LocalApp.current
    val p = LocalPalette.current
    LaunchedEffect(app.revision) { app.loadProfileSpaces() }
    val canSwitch = app.profileSpaces.size > 1
    val tint = app.currentSpace.tint()
    Row(
        Modifier.fillMaxWidth().nexisCard(p)
            .clip(RoundedCornerShape(20.dp))
            .clickable(enabled = canSwitch, role = Role.Button, onClickLabel = app.t("profileSwitchTitle")) {
                app.switchingProfile = true
            }
            .padding(16.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        // Démonstration : un appui long sur l'avatar remet le parcours à zéro.
        Box(Modifier.pointerInput(Unit) {
            detectTapGestures(
                onLongPress = {
                    (app.repository as? DemoRepository)?.resetDemo()
                    app.dataChanged()
                },
                onTap = { if (canSwitch) app.switchingProfile = true },
            )
        }) {
            com.nexishub.app.ui.InitialsAvatar(me.initials, photo = app.myPhoto)
            Box(
                Modifier.align(Alignment.BottomEnd).size(16.dp).background(tint, CircleShape)
                    .border(3.dp, p.surface, CircleShape),
            )
        }
        Spacer(Modifier.width(16.dp))
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("${me.firstName} ${me.lastName}", style = title(19, color = p.ink))
            Text("+243 ${DrcPhone.parse(me.phone).formatted} · ${me.commune}", style = body(14, color = p.muted))
            Text(
                app.t(
                    when {
                        me.providerStatus == ProviderStatus.PENDING -> "providerPending"
                        app.providerSpace -> "spaceProvider"
                        else -> "clientBadge"
                    },
                ),
                style = body(12, FontWeight.SemiBold, tint),
                modifier = Modifier.background(tint.copy(alpha = 0.12f), RoundedCornerShape(9.dp))
                    .padding(horizontal = 10.dp, vertical = 4.dp),
            )
        }
        if (canSwitch) {
            Box {
                Box(
                    Modifier.size(40.dp).background(p.soft, RoundedCornerShape(12.dp)),
                    contentAlignment = Alignment.Center,
                ) { Icon(Icons.Rounded.SwapHoriz, contentDescription = null, tint = p.ink) }
                if (app.otherSpacesNews > 0) {
                    NewsDot(app.otherSpacesNews, Modifier.align(Alignment.TopEnd).offset(x = 7.dp, y = (-7).dp))
                }
            }
        }
    }
}

// L'avatar des accueils

/** Dans la barre du haut des accueils : l'avatar du profil ouvert. Il ouvre
 * la fenêtre des profils quand la personne en a plusieurs. */
@Composable
fun ProfileSwitchAvatar(serviceDot: Color? = null) {
    val app = LocalApp.current
    val p = LocalPalette.current
    LaunchedEffect(app.revision) { app.loadProfileSpaces() }
    val item = app.profileSpaces.firstOrNull { it.space == app.currentSpace }
    if (app.profileSpaces.size <= 1 || item == null) return
    Box(
        Modifier.padding(end = 8.dp).size(44.dp).clip(CircleShape)
            .clickable(role = Role.Button) { app.switchingProfile = true }
            .semantics { contentDescription = app.t("profileSwitchTitle") },
        contentAlignment = Alignment.Center,
    ) {
        Box(
            // Sur la barre marine de l'entreprise, un bord blanc le détache.
            if (com.nexishub.app.ui.LocalOrgSpace.current) {
                Modifier.border(2.dp, Color.White.copy(alpha = 0.85f), RoundedCornerShape(34.dp * 0.32f))
            } else {
                Modifier
            },
        ) { ProfileSpaceAvatar(item, 34.dp) }
        if (app.otherSpacesNews > 0) {
            Box(
                Modifier.align(Alignment.TopEnd).offset(x = (-2).dp, y = 2.dp).size(12.dp)
                    .background(Nexis.newBadge, CircleShape).border(2.dp, p.surface, CircleShape),
            )
        }
        // Le point En service du prestataire, en petit sur la photo (choix de Ben du 2026-12-25).
        if (serviceDot != null) {
            Box(
                Modifier.align(Alignment.BottomEnd).offset(x = (-2).dp, y = (-2).dp).size(12.dp)
                    .background(serviceDot, CircleShape).border(2.dp, p.surface, CircleShape),
            )
        }
    }
}

// L'écran de passage et le mot d'arrivée

@Composable
fun ProfilePassScreen(item: ProfileSpaceItem) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val haptics = LocalHapticFeedback.current
    val pop = remember { Animatable(0.6f) }
    val ring = remember { Animatable(0f) }
    LaunchedEffect(item) {
        haptics.performHapticFeedback(HapticFeedbackType.LongPress)
        pop.animateTo(1f, spring(dampingRatio = 0.55f, stiffness = Spring.StiffnessLow))
    }
    LaunchedEffect(item) { ring.animateTo(1f, tween(900)) }
    Column(
        Modifier.fillMaxSize().background(p.surface).pointerInput(Unit) { detectTapGestures { } }
            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(20.dp, Alignment.CenterVertically),
    ) {
        Box(Modifier.size(170.dp), contentAlignment = Alignment.Center) {
            Box(
                Modifier.size(132.dp)
                    .graphicsLayer {
                        val s = 0.8f + 0.45f * ring.value
                        scaleX = s
                        scaleY = s
                        alpha = 0.9f * (1f - ring.value)
                    }
                    .border(4.dp, item.space.tint(), RoundedCornerShape(40.dp)),
            )
            Box(Modifier.graphicsLayer { scaleX = pop.value; scaleY = pop.value }) {
                ProfileSpaceAvatar(item, 96.dp)
            }
        }
        Column(
            Modifier.padding(horizontal = 32.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Text(
                app.t("profilePassing", "kind" to app.t(item.space.kindKey)),
                style = body(17, FontWeight.SemiBold, p.ink), textAlign = TextAlign.Center,
            )
            Text(app.t("oneMoment"), style = body(14, color = p.muted))
        }
    }
}

@Composable
fun ProfileToast(text: String, tint: Color) {
    val haptics = LocalHapticFeedback.current
    LaunchedEffect(text) { haptics.performHapticFeedback(HapticFeedbackType.Confirm) }
    Row(
        Modifier.statusBarsPadding().padding(top = 6.dp, start = 20.dp, end = 20.dp)
            .background(Nexis.navy, RoundedCornerShape(16.dp))
            .padding(start = 10.dp, end = 16.dp, top = 10.dp, bottom = 10.dp)
            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(Modifier.size(24.dp).background(tint, CircleShape), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.Check, contentDescription = null, tint = Color.White, modifier = Modifier.size(15.dp))
        }
        Text(text, style = body(14, FontWeight.SemiBold, Color.White), maxLines = 2)
    }
}
