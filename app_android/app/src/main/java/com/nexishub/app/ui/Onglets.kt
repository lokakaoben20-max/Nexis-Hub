package com.nexishub.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ListAlt
import androidx.compose.material.icons.automirrored.rounded.ListAlt
import androidx.compose.material.icons.outlined.AccountBalanceWallet
import androidx.compose.material.icons.outlined.AccountCircle
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.rounded.AccountBalanceWallet
import androidx.compose.material.icons.rounded.AccountCircle
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/** Barre d'onglets de Nexis (choix de Ben du 2026-12-23, maquette
 * « Barre d'onglets NexisHub, version 2 ») : une barre blanche simple avec
 * les icônes de l'app d'avant (Material), pleines dans la teinte de l'espace
 * quand l'onglet est ouvert, au trait gris sinon. Une bulle de verre glisse
 * d'un onglet à l'autre en s'étirant : le bord qui part devant arrive le
 * premier, l'autre suit. Avec « Supprimer les animations », la bulle saute
 * directement sur l'onglet choisi. Même barre sur iPhone
 * (app_ios/NexisHub/Design/Onglets.swift). */
enum class Onglet(val plein: ImageVector, val trait: ImageVector) {
    ACCUEIL(Icons.Rounded.Home, Icons.Outlined.Home),
    MISSIONS(Icons.AutoMirrored.Rounded.ListAlt, Icons.AutoMirrored.Outlined.ListAlt),
    PORTEFEUILLE(Icons.Rounded.AccountBalanceWallet, Icons.Outlined.AccountBalanceWallet),
    PROFIL(Icons.Rounded.AccountCircle, Icons.Outlined.AccountCircle),
}

/** Un onglet montré : sa place dans la navigation, son nom, son icône. */
data class OngletItem(val index: Int, val label: String, val onglet: Onglet)

@Composable
fun NexisBarreOnglets(items: List<OngletItem>, selected: Int, tint: Color, onSelect: (Int) -> Unit) {
    val p = LocalPalette.current
    val reduceMotion = rememberReduceMotion()
    Column(Modifier.fillMaxWidth().background(p.surface)) {
        HorizontalDivider(thickness = 0.5.dp, color = p.line)
        BoxWithConstraints(
            Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 8.dp, vertical = 6.dp).height(66.dp),
        ) {
            val count = items.size.coerceAtLeast(1)
            val w = maxWidth.value / count
            val pos = items.indexOfFirst { it.index == selected }.coerceAtLeast(0)
            var previous by remember { mutableIntStateOf(pos) }
            val movingRight = pos >= previous
            val fast = spring<Float>(dampingRatio = 0.72f, stiffness = 700f)
            val slow = spring<Float>(dampingRatio = 0.6f, stiffness = 260f)
            val left by animateFloatAsState(
                w * pos + 4f, if (reduceMotion) snap<Float>() else if (movingRight) slow else fast, label = "bulle-gauche",
            )
            val right by animateFloatAsState(
                w * (pos + 1) - 4f, if (reduceMotion) snap<Float>() else if (movingRight) fast else slow, label = "bulle-droite",
            )
            LaunchedEffect(pos) { previous = pos }
            val shape = RoundedCornerShape(percent = 50)
            Box(
                Modifier.offset(x = left.dp, y = 4.dp).width((right - left).coerceAtLeast(0f).dp).height(58.dp)
                    .shadow(8.dp, shape, ambientColor = tint, spotColor = tint.copy(alpha = 0.45f))
                    .background(p.surface, shape)
                    .background(tint.copy(alpha = 0.10f), shape)
                    .border(1.dp, Color.White.copy(alpha = if (p == NexisPalette.Dark) 0.14f else 0.9f), shape),
            )
            Row(Modifier.fillMaxSize()) {
                items.forEach { item ->
                    val on = item.index == selected
                    Column(
                        Modifier.weight(1f).fillMaxHeight()
                            .selectable(selected = on, role = Role.Tab) { onSelect(item.index) },
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.CenterVertically),
                    ) {
                        OngletIcone(item.onglet, on, tint)
                        Text(
                            item.label,
                            style = body(12, if (on) FontWeight.Bold else FontWeight.Medium, if (on) tint else p.muted),
                            maxLines = 1,
                        )
                    }
                }
            }
        }
    }
}

/** L'icône d'un onglet : pleine quand il est ouvert, au trait sinon, avec un
 * petit rebond quand on l'ouvre. */
@Composable
fun OngletIcone(onglet: Onglet, on: Boolean, tint: Color) {
    val p = LocalPalette.current
    val reduceMotion = rememberReduceMotion()
    val pop = remember { Animatable(1f) }
    LaunchedEffect(on) {
        if (on && !reduceMotion) {
            pop.snapTo(0.75f)
            pop.animateTo(1f, spring(dampingRatio = 0.42f, stiffness = 520f))
        }
    }
    Icon(
        if (on) onglet.plein else onglet.trait,
        contentDescription = null,
        tint = if (on) tint else p.muted,
        modifier = Modifier.size(26.dp).graphicsLayer { scaleX = pop.value; scaleY = pop.value },
    )
}
