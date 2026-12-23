package com.nexishub.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.foundation.Canvas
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
import androidx.compose.material3.HorizontalDivider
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
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/** Barre d'onglets de Nexis (choix de Ben du 2026-12-23, maquette
 * « Icônes animées NexisHub ») : une barre blanche simple, des icônes
 * épaisses et arrondies, pleines quand l'onglet est ouvert, au trait gris
 * sinon. Une bulle de verre glisse d'un onglet à l'autre en s'étirant : le
 * bord qui part devant arrive le premier, l'autre suit. Avec « Supprimer
 * les animations », la bulle saute directement sur l'onglet choisi. Même
 * barre sur iPhone (app_ios/NexisHub/Design/Onglets.swift). */
enum class Onglet(val donnees: FloatArray) {
    ACCUEIL(floatArrayOf(0f, 12.7f, 2.9f, 2f, 12.294f, 2.565f, 11.706f, 2.565f, 11.3f, 2.9f, 1f, 3.4f, 9.4f, 2f, 3.1f, 9.6f, 3f, 10f, 3f, 10.3f, 1f, 3f, 19f, 2f, 3f, 20.105f, 3.895f, 21f, 5f, 21f, 1f, 9f, 21f, 1f, 9f, 15.5f, 2f, 9f, 14.948f, 9.448f, 14.5f, 10f, 14.5f, 1f, 14f, 14.5f, 2f, 14.552f, 14.5f, 15f, 14.948f, 15f, 15.5f, 1f, 15f, 21f, 1f, 19f, 21f, 2f, 20.105f, 21f, 21f, 20.105f, 21f, 19f, 1f, 21f, 10.3f, 2f, 21f, 10f, 20.9f, 9.6f, 20.6f, 9.4f, 3f)),
    MISSIONS(floatArrayOf(0f, 9f, 2.5f, 1f, 15f, 2.5f, 2f, 15.552f, 2.5f, 16f, 2.948f, 16f, 3.5f, 1f, 16f, 5f, 1f, 17.5f, 5f, 2f, 18.881f, 5f, 20f, 6.119f, 20f, 7.5f, 1f, 20f, 18.5f, 2f, 20f, 19.881f, 18.881f, 21f, 17.5f, 21f, 1f, 6.5f, 21f, 2f, 5.119f, 21f, 4f, 19.881f, 4f, 18.5f, 1f, 4f, 7.5f, 2f, 4f, 6.119f, 5.119f, 5f, 6.5f, 5f, 1f, 8f, 5f, 1f, 8f, 3.5f, 2f, 8f, 2.948f, 8.448f, 2.5f, 9f, 2.5f, 3f, 0f, 8f, 10.2f, 1f, 16f, 10.2f, 1f, 16f, 12f, 1f, 8f, 12f, 3f, 0f, 8f, 14.2f, 1f, 13.5f, 14.2f, 1f, 13.5f, 16f, 1f, 8f, 16f, 3f)),
    PORTEFEUILLE(floatArrayOf(0f, 5.5f, 4f, 1f, 16f, 4f, 2f, 16.552f, 4f, 17f, 4.448f, 17f, 5f, 1f, 17f, 7f, 1f, 18.5f, 7f, 2f, 19.881f, 7f, 21f, 8.119f, 21f, 9.5f, 1f, 21f, 18.5f, 2f, 21f, 19.881f, 19.881f, 21f, 18.5f, 21f, 1f, 5.5f, 21f, 2f, 4.119f, 21f, 3f, 19.881f, 3f, 18.5f, 1f, 3f, 6.5f, 2f, 3f, 5.119f, 4.119f, 4f, 5.5f, 4f, 3f, 0f, 14.5f, 14f, 2f, 14.5f, 14.607f, 14.824f, 15.169f, 15.35f, 15.472f, 2f, 15.876f, 15.776f, 16.524f, 15.776f, 17.05f, 15.472f, 2f, 17.576f, 15.169f, 17.9f, 14.607f, 17.9f, 14f, 2f, 17.9f, 13.061f, 17.139f, 12.3f, 16.2f, 12.3f, 2f, 15.261f, 12.3f, 14.5f, 13.061f, 14.5f, 14f, 3f)),
    PROFIL(floatArrayOf(0f, 12f, 2.8f, 2f, 9.57f, 2.8f, 7.6f, 4.77f, 7.6f, 7.2f, 2f, 7.6f, 9.63f, 9.57f, 11.6f, 12f, 11.6f, 2f, 14.43f, 11.6f, 16.4f, 9.63f, 16.4f, 7.2f, 2f, 16.4f, 4.77f, 14.43f, 2.8f, 12f, 2.8f, 3f, 0f, 3.6f, 19.6f, 2f, 3.6f, 15.7f, 7.3f, 13.2f, 12f, 13.2f, 2f, 16.7f, 13.2f, 20.4f, 15.7f, 20.4f, 19.6f, 2f, 20.4f, 20.5f, 19.7f, 21.2f, 18.8f, 21.2f, 1f, 5.2f, 21.2f, 2f, 4.3f, 21.2f, 3.6f, 20.5f, 3.6f, 19.6f, 3f));

    internal val forme: Path by lazy { trace(donnees) }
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
                    .border(1.dp, Color.White.copy(alpha = 0.9f), shape),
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
                            style = body(12, if (on) FontWeight.Bold else FontWeight.Medium, if (on) p.ink else p.muted),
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
    Canvas(Modifier.size(26.dp).graphicsLayer { scaleX = pop.value; scaleY = pop.value }) {
        val k = size.width / 24f
        scale(k, k, pivot = Offset.Zero) {
            if (on) {
                drawPath(onglet.forme, tint)
            } else {
                drawPath(
                    onglet.forme, p.muted,
                    style = Stroke(width = 2.dp.toPx() / k, cap = StrokeCap.Round, join = StrokeJoin.Round),
                )
            }
        }
    }
}
