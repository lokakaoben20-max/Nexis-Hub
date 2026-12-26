package com.nexishub.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Schedule
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathMeasure
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.PI
import kotlin.math.sin

// Mouvement NexisHub (planche validée par Ben le 2026-12-24).
// Jetons : rapide 160 ms, standard 280 ms, accent 420 ms.
// Courbes : entrée cubic-bezier(0.05, 0.7, 0.1, 1) ; ressort léger
// spring(dampingRatio = 0.6, stiffness = StiffnessMedium).
// Règle : aucune animation de réussite avant la réponse du serveur.
object NexisMotion {
    val enter = CubicBezierEasing(0.05f, 0.7f, 0.1f, 1f)
    val standard = CubicBezierEasing(0.2f, 0f, 0f, 1f)
    fun <T> lightSpring() = spring<T>(dampingRatio = 0.6f, stiffness = Spring.StiffnessMedium)
}

enum class SealPhase { WAITING, SECURED, FAILED }

private const val WAITING_ARC = 0.18f

/** Sceau du paiement : l'anneau ambre tourne tant que l'opérateur n'a pas
 * répondu, se referme en bouclier bleu quand le serveur a confirmé, et
 * s'arrête en rouge avec une courte secousse en cas d'échec. */
@Composable
fun PaymentSeal(phase: SealPhase, modifier: Modifier = Modifier, size: Dp = 120.dp) {
    val reduceMotion = rememberReduceMotion()
    val p = LocalPalette.current
    val rotation = remember { Animatable(0f) }
    val arc = remember { Animatable(if (phase == SealPhase.SECURED) 1f else WAITING_ARC) }
    val shield = remember { Animatable(if (phase == SealPhase.SECURED) 1f else 0f) }
    val check = remember { Animatable(if (phase == SealPhase.SECURED) 1f else 0f) }
    val shake = remember { Animatable(0f) }

    LaunchedEffect(phase, reduceMotion) {
        when (phase) {
            SealPhase.WAITING -> {
                arc.snapTo(WAITING_ARC); shield.snapTo(0f); check.snapTo(0f)
                if (reduceMotion) return@LaunchedEffect
                // Un tour par seconde, sans fin : l'attente ne fait pas semblant de finir.
                while (true) {
                    rotation.animateTo(rotation.value + 360f, tween(1_000, easing = LinearEasing))
                }
            }
            SealPhase.SECURED -> {
                // L'anneau s'arrête là où il était (l'Animatable garde sa valeur) puis se referme.
                if (reduceMotion) {
                    arc.snapTo(1f); shield.snapTo(1f); check.snapTo(1f)
                    return@LaunchedEffect
                }
                coroutineScope {
                    launch { arc.animateTo(1f, tween(420, easing = NexisMotion.enter)) }
                    launch { delay(200); shield.animateTo(1f, NexisMotion.lightSpring()) }
                    launch { delay(330); check.animateTo(1f, NexisMotion.lightSpring()) }
                }
            }
            SealPhase.FAILED -> {
                if (reduceMotion) return@LaunchedEffect
                shake.snapTo(0f)
                shake.animateTo(1f, tween(320, easing = NexisMotion.standard))
            }
        }
    }

    val ringColor = when (phase) {
        SealPhase.WAITING -> Nexis.wait
        SealPhase.SECURED -> Nexis.brand
        SealPhase.FAILED -> Nexis.danger
    }
    Box(
        modifier.size(size).clearAndSetSemantics { }.graphicsLayer {
            val t = shake.value
            translationX = if (t > 0f && t < 1f) (sin(t * PI * 4) * 8.0 * (1 - t)).toFloat() * density else 0f
        },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(size)) {
            val line = this.size.minDimension * 0.045f
            val inset = line / 2
            val ring = Size(this.size.width - line, this.size.height - line)
            drawArc(p.line, 0f, 360f, false, Offset(inset, inset), ring, style = Stroke(line))
            rotate(rotation.value % 360f) {
                drawArc(
                    ringColor, -90f, 360f * arc.value, false, Offset(inset, inset), ring,
                    style = Stroke(line, cap = StrokeCap.Round),
                )
            }
            if (phase == SealPhase.SECURED && shield.value > 0f) drawShield(shield.value, check.value)
        }
        when (phase) {
            SealPhase.WAITING -> Icon(Icons.Rounded.Schedule, null, tint = Nexis.wait, modifier = Modifier.size(size * 0.3f))
            SealPhase.FAILED -> Box(
                Modifier.size(size * 0.45f).background(Nexis.danger.copy(alpha = 0.12f), CircleShape),
                contentAlignment = Alignment.Center,
            ) { Icon(Icons.Rounded.Close, null, tint = Nexis.danger, modifier = Modifier.size(size * 0.26f)) }
            SealPhase.SECURED -> Unit
        }
    }
}

/** Bouclier de l'état « Sécurisé par NexisHub » et sa coche, dessinés au centre. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.drawShield(appear: Float, checked: Float) {
    val side = size.minDimension * 0.54f
    val scale = 0.4f + 0.6f * appear
    val w = side * scale
    val left = (size.width - w) / 2
    val top = (size.height - w) / 2
    fun pt(x: Float, y: Float) = Offset(left + x * w, top + y * w)
    val shield = Path().apply {
        pt(0.5f, 0f).let { moveTo(it.x, it.y) }
        pt(1f, 0.15f).let { lineTo(it.x, it.y) }
        pt(1f, 0.47f).let { lineTo(it.x, it.y) }
        val a = pt(1f, 0.74f); val b = pt(0.79f, 0.9f); val c = pt(0.5f, 1f)
        cubicTo(a.x, a.y, b.x, b.y, c.x, c.y)
        val d = pt(0.21f, 0.9f); val e = pt(0f, 0.74f); val f = pt(0f, 0.47f)
        cubicTo(d.x, d.y, e.x, e.y, f.x, f.y)
        pt(0f, 0.15f).let { lineTo(it.x, it.y) }
        close()
    }
    drawPath(shield, Nexis.brand.copy(alpha = appear.coerceIn(0f, 1f)))
    if (checked <= 0f) return
    val tick = Path().apply {
        pt(0.27f, 0.5f).let { moveTo(it.x, it.y) }
        pt(0.44f, 0.65f).let { lineTo(it.x, it.y) }
        pt(0.75f, 0.36f).let { lineTo(it.x, it.y) }
    }
    val measure = PathMeasure().apply { setPath(tick, false) }
    val drawn = Path()
    measure.getSegment(0f, measure.length * checked.coerceIn(0f, 1f), drawn, true)
    drawPath(drawn, Color.White, style = Stroke(size.minDimension * 0.05f, cap = StrokeCap.Round, join = StrokeJoin.Round))
}

// Vibrations des pièces Nexis : un petit tic quand un choix change (onglet,
// choix à deux, choix rond, étoile), le choc de l'interrupteur, un toucher
// léger sur les bulles. Comme sur iPhone, elles suivent le changement de
// valeur, pas le premier affichage, et le réglage « vibrations au toucher »
// du téléphone les coupe toutes.

@Composable
private fun HapticOnChange(value: Any?, type: (Any?) -> HapticFeedbackType?) {
    val haptics = LocalHapticFeedback.current
    val seen = remember { arrayOf(value) }
    LaunchedEffect(value) {
        if (seen[0] == value) return@LaunchedEffect
        seen[0] = value
        type(value)?.let { haptics.performHapticFeedback(it) }
    }
}

/** Un tic quand [value] change (onglet, choix à deux, étoiles). */
@Composable
fun TickOnChange(value: Any?) = HapticOnChange(value) { HapticFeedbackType.SegmentTick }

/** Un tic quand ce choix rond devient le choix retenu. */
@Composable
fun TickWhenSelected(selected: Boolean) = HapticOnChange(selected) { if (it == true) HapticFeedbackType.SegmentTick else null }

/** Le choc de l'interrupteur, à l'ouverture et à la fermeture. */
@Composable
fun ToggleFeel(checked: Boolean) = HapticOnChange(checked) {
    if (it == true) HapticFeedbackType.ToggleOn else HapticFeedbackType.ToggleOff
}

/** Un toucher léger sur une bulle, à chaque changement de [taps]. */
@Composable
fun TapFeel(taps: Int) = HapticOnChange(taps) { HapticFeedbackType.VirtualKey }
