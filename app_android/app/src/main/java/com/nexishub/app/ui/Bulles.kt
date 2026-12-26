package com.nexishub.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.State
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay

/** Icônes « Bulle de verre » (choix de Ben du 2026-12-23, maquette
 * « Icônes animées NexisHub ») : les formes de toujours (cloche, plus,
 * services, retrait, historique, plus d'actions), pleines, en dégradé bleu
 * Nexis. Au toucher, la bulle qui les porte rebondit comme de la gelée, un
 * reflet la traverse et l'icône fait son propre geste. La cloche sonne
 * seule tant qu'une notification n'est pas lue. Avec « Supprimer les
 * animations », rien ne bouge. Mêmes tracés et mêmes gestes que
 * app_ios/NexisHub/Design/Bulles.swift (grille 24 × 24, tracés absolus :
 * 0 = départ, 1 = ligne, 2 = courbe, 3 = fermeture). */
enum class Bulle(val plein: FloatArray, val trait: FloatArray) {
    CLOCHE(
        floatArrayOf(0f, 12f, 2.5f, 2f, 10.329f, 2.5f, 8.727f, 3.164f, 7.545f, 4.345f, 2f, 6.364f, 5.527f, 5.7f, 7.129f, 5.7f, 8.8f, 1f, 5.7f, 12.4f, 1f, 4.1f, 15.3f, 2f, 3.7f, 16f, 4.2f, 16.8f, 5f, 16.8f, 1f, 19f, 16.8f, 2f, 19.8f, 16.8f, 20.3f, 16f, 19.9f, 15.3f, 1f, 18.3f, 12.4f, 1f, 18.3f, 8.8f, 2f, 18.3f, 5.321f, 15.479f, 2.5f, 12f, 2.5f, 3f, 0f, 9.2f, 18.3f, 2f, 9.541f, 19.566f, 10.689f, 20.445f, 12f, 20.445f, 2f, 13.311f, 20.445f, 14.459f, 19.566f, 14.8f, 18.3f, 3f),
        floatArrayOf(),
    ),
    PLUS(
        floatArrayOf(),
        floatArrayOf(0f, 12f, 4.5f, 1f, 12f, 19.5f, 0f, 4.5f, 12f, 1f, 19.5f, 12f),
    ),
    SERVICES(
        floatArrayOf(0f, 4f, 5.5f, 2f, 4f, 4.672f, 4.672f, 4f, 5.5f, 4f, 1f, 8.5f, 4f, 2f, 9.328f, 4f, 10f, 4.672f, 10f, 5.5f, 1f, 10f, 8.5f, 2f, 10f, 9.328f, 9.328f, 10f, 8.5f, 10f, 1f, 5.5f, 10f, 2f, 4.672f, 10f, 4f, 9.328f, 4f, 8.5f, 3f, 0f, 14f, 5.5f, 2f, 14f, 4.672f, 14.672f, 4f, 15.5f, 4f, 1f, 18.5f, 4f, 2f, 19.328f, 4f, 20f, 4.672f, 20f, 5.5f, 1f, 20f, 8.5f, 2f, 20f, 9.328f, 19.328f, 10f, 18.5f, 10f, 1f, 15.5f, 10f, 2f, 14.672f, 10f, 14f, 9.328f, 14f, 8.5f, 3f, 0f, 4f, 15.5f, 2f, 4f, 14.672f, 4.672f, 14f, 5.5f, 14f, 1f, 8.5f, 14f, 2f, 9.328f, 14f, 10f, 14.672f, 10f, 15.5f, 1f, 10f, 18.5f, 2f, 10f, 19.328f, 9.328f, 20f, 8.5f, 20f, 1f, 5.5f, 20f, 2f, 4.672f, 20f, 4f, 19.328f, 4f, 18.5f, 3f, 0f, 14f, 15.5f, 2f, 14f, 14.672f, 14.672f, 14f, 15.5f, 14f, 1f, 18.5f, 14f, 2f, 19.328f, 14f, 20f, 14.672f, 20f, 15.5f, 1f, 20f, 18.5f, 2f, 20f, 19.328f, 19.328f, 20f, 18.5f, 20f, 1f, 15.5f, 20f, 2f, 14.672f, 20f, 14f, 19.328f, 14f, 18.5f, 3f),
        floatArrayOf(),
    ),
    RETRAIT(
        floatArrayOf(),
        floatArrayOf(0f, 5f, 4.5f, 1f, 19f, 4.5f, 0f, 12f, 20f, 1f, 12f, 9.5f, 0f, 7f, 14f, 1f, 12f, 9f, 1f, 17f, 14f),
    ),
    HISTORIQUE(
        floatArrayOf(0f, 12f, 2.5f, 2f, 6.753f, 2.5f, 2.5f, 6.753f, 2.5f, 12f, 2f, 2.5f, 17.247f, 6.753f, 21.5f, 12f, 21.5f, 2f, 17.247f, 21.5f, 21.5f, 17.247f, 21.5f, 12f, 2f, 21.5f, 6.753f, 17.247f, 2.5f, 12f, 2.5f, 3f, 0f, 11f, 6.5f, 1f, 13f, 6.5f, 1f, 13f, 11.6f, 1f, 16.3f, 13.6f, 1f, 15.3f, 15.3f, 1f, 11f, 12.7f, 3f),
        floatArrayOf(),
    ),
    PLUS_ACTIONS(
        floatArrayOf(0f, 3f, 12f, 2f, 3f, 13.215f, 3.985f, 14.2f, 5.2f, 14.2f, 2f, 6.415f, 14.2f, 7.4f, 13.215f, 7.4f, 12f, 2f, 7.4f, 10.785f, 6.415f, 9.8f, 5.2f, 9.8f, 2f, 3.985f, 9.8f, 3f, 10.785f, 3f, 12f, 3f, 0f, 9.8f, 12f, 2f, 9.8f, 13.215f, 10.785f, 14.2f, 12f, 14.2f, 2f, 13.215f, 14.2f, 14.2f, 13.215f, 14.2f, 12f, 2f, 14.2f, 10.785f, 13.215f, 9.8f, 12f, 9.8f, 2f, 10.785f, 9.8f, 9.8f, 10.785f, 9.8f, 12f, 3f, 0f, 16.6f, 12f, 2f, 16.6f, 12.786f, 17.019f, 13.512f, 17.7f, 13.905f, 2f, 18.381f, 14.298f, 19.219f, 14.298f, 19.9f, 13.905f, 2f, 20.581f, 13.512f, 21f, 12.786f, 21f, 12f, 2f, 21f, 11.214f, 20.581f, 10.488f, 19.9f, 10.095f, 2f, 19.219f, 9.702f, 18.381f, 9.702f, 17.7f, 10.095f, 2f, 17.019f, 10.488f, 16.6f, 11.214f, 16.6f, 12f, 3f),
        floatArrayOf(),
    );

    /** Le geste de l'icône à l'instant t (0 → 1, repos aux deux bouts). */
    internal fun geste(t: Float): Geste = when (this) {
        CLOCHE -> Geste(rotation = kf(t, 0f, 0f, .18f, 20f, .36f, -15f, .54f, 9f, .72f, -4f, .9f, 0f), pivotY = 3f)
        PLUS -> Geste(rotation = kf(t, 0f, 0f, .8f, 180f, 1f, 180f))
        SERVICES -> Geste(
            rotation = kf(t, 0f, 0f, .4f, 45f, .8f, 90f, 1f, 90f),
            scaleX = kf(t, 0f, 1f, .4f, .8f, .8f, 1.06f, 1f, 1f),
            scaleY = kf(t, 0f, 1f, .4f, .8f, .8f, 1.06f, 1f, 1f),
        )
        RETRAIT -> Geste(dy = kf(t, 0f, 0f, .3f, -5f, .55f, 1.5f, .75f, 0f, 1f, 0f))
        HISTORIQUE -> Geste(rotation = kf(t, 0f, 0f, .85f, -360f, 1f, -360f))
        PLUS_ACTIONS -> Geste(
            scaleX = kf(t, 0f, 1f, .25f, 1.25f, .5f, .9f, .75f, 1f, 1f, 1f),
            scaleY = kf(t, 0f, 1f, .25f, .8f, .5f, 1.12f, .75f, 1f, 1f, 1f),
        )
    }

    internal val formePleine: Path? by lazy { if (plein.isEmpty()) null else trace(plein) }
    internal val formeTrait: Path? by lazy { if (trait.isEmpty()) null else trace(trait) }
}

internal data class Geste(
    val rotation: Float = 0f,
    val scaleX: Float = 1f,
    val scaleY: Float = 1f,
    val dy: Float = 0f,
    val pivotX: Float = 12f,
    val pivotY: Float = 12f,
)

/** Images clés : t0, v0, t1, v1… avec un adoucissement entre deux. */
internal fun kf(t: Float, vararg points: Float): Float {
    if (t <= points[0]) return points[1]
    var i = 0
    while (i + 3 < points.size) {
        val t0 = points[i]; val v0 = points[i + 1]; val t1 = points[i + 2]; val v1 = points[i + 3]
        if (t <= t1) {
            val u = ((t - t0) / (t1 - t0)).coerceIn(0f, 1f)
            val s = u * u * (3 - 2 * u)
            return v0 + (v1 - v0) * s
        }
        i += 2
    }
    return points[points.size - 1]
}

internal fun trace(data: FloatArray): Path {
    val path = Path()
    var i = 0
    while (i < data.size) {
        when (data[i].toInt()) {
            0 -> { path.moveTo(data[i + 1], data[i + 2]); i += 3 }
            1 -> { path.lineTo(data[i + 1], data[i + 2]); i += 3 }
            2 -> { path.cubicTo(data[i + 1], data[i + 2], data[i + 3], data[i + 4], data[i + 5], data[i + 6]); i += 7 }
            else -> { path.close(); i += 1 }
        }
    }
    path.fillType = PathFillType.EvenOdd
    return path
}

/** Durée d'un geste, et pause entre deux sonneries de la cloche. */
private const val GESTE_MS = 1100
private const val PAUSE_SONNERIE_MS = 2300L

/** Le dégradé des icônes : bleu clair vers bleu Nexis (plus clair la nuit). */
@Composable
fun bulleDegrade(): Brush {
    val p = LocalPalette.current
    return if (p == NexisPalette.Dark) {
        Brush.linearGradient(listOf(Color(0xFFB4CDFF), Color(0xFF6E9BFF)))
    } else {
        Brush.linearGradient(listOf(Color(0xFF3B9BFF), Nexis.gradientEnd))
    }
}

/** Avancement du geste : rejoué à chaque changement de [joue] ; avec
 * [sonne], la cloche recommence seule après une courte pause. */
@Composable
fun rememberGeste(joue: Int, sonne: Boolean = false): State<Float> {
    val reduceMotion = rememberReduceMotion()
    val t = remember { Animatable(0f) }
    // Un toucher léger à chaque toucher de la bulle, même avec la réduction
    // des animations (la vibration n'est pas un mouvement).
    TapFeel(joue)
    LaunchedEffect(joue, sonne, reduceMotion) {
        if (reduceMotion) { t.snapTo(0f); return@LaunchedEffect }
        if (joue > 0) {
            t.snapTo(0f)
            t.animateTo(1f, tween(GESTE_MS, easing = LinearEasing))
        }
        while (sonne) {
            delay(PAUSE_SONNERIE_MS)
            t.snapTo(0f)
            t.animateTo(1f, tween(GESTE_MS, easing = LinearEasing))
        }
    }
    return t.asState()
}

/** L'icône seule, dessinée dans sa grille 24 × 24 à l'instant [t]. */
@Composable
fun BulleIcone(bulle: Bulle, t: Float, modifier: Modifier = Modifier, size: Dp = 22.dp, brush: Brush = bulleDegrade()) {
    Canvas(modifier.size(size)) {
        val k = this.size.width / 24f
        val g = bulle.geste(t)
        scale(k, k, pivot = Offset.Zero) {
            translate(top = g.dy) {
                rotate(g.rotation, pivot = Offset(g.pivotX, g.pivotY)) {
                    scale(g.scaleX, g.scaleY, pivot = Offset(g.pivotX, g.pivotY)) {
                        bulle.formePleine?.let { drawPath(it, brush) }
                        bulle.formeTrait?.let {
                            drawPath(it, brush, style = Stroke(width = 2.7f, cap = StrokeCap.Round, join = StrokeJoin.Round))
                        }
                    }
                }
            }
        }
    }
}

/** La bulle qui porte l'icône : rebond de gelée et reflet qui passe.
 * À poser après la forme (clip) et le fond de la bulle. */
fun Modifier.bulleGelee(t: Float): Modifier = this.graphicsLayer {
    scaleX = kf(t, 0f, 1f, .2f, 1.16f, .4f, .9f, .6f, 1.05f, .8f, 1f, 1f, 1f)
    scaleY = kf(t, 0f, 1f, .2f, .86f, .4f, 1.1f, .6f, .96f, .8f, 1f, 1f, 1f)
}

fun Modifier.bulleReflet(t: Float): Modifier = this.drawWithContent {
    drawContent()
    if (t <= 0f || t >= 1f) return@drawWithContent
    val w = size.width
    val x = -0.6f * w + (2.2f * w) * (t / 0.9f).coerceAtMost(1f)
    val band = 0.34f * w
    drawRect(
        brush = Brush.linearGradient(
            listOf(Color.White.copy(alpha = 0f), Color.White.copy(alpha = 0.8f), Color.White.copy(alpha = 0f)),
            start = Offset(x, 0f), end = Offset(x + band, size.height * 0.35f),
        ),
    )
}
