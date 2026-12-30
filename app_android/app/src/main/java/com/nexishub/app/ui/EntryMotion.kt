package com.nexishub.app.ui

import android.content.Context
import android.os.PowerManager
import androidx.compose.animation.ContentTransform
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathMeasure
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.unit.dp

/* Mouvement du parcours d'entrée (maquette « NexisHub, parcours d'entrée »,
 * choix de Ben du 2026-12-29) :
 * - les pages glissent de côté : la suivante entre par la droite, « Retour »
 *   fait l'inverse ; sur Android, les deux pages se poussent d'un seul bloc ;
 * - le grand N est posé derrière toutes les pages, comme une seule grande
 *   image qui glisse exactement avec elles : la partie coupée à droite de la
 *   bienvenue arrive collée à la page suivante ;
 * - un courant continu coule dans ses lignes : une seule lumière avec sa
 *   traîne, lente à l'écran, rapide hors de l'écran, qui suit le N quand les
 *   pages glissent.
 * Avec « Supprimer les animations », les pages changent par un fondu et le
 * courant ne coule pas ; en économie d'énergie, le courant s'arrête aussi. */

/** Courbe et durée du glissement des pages sur Android (Material, emphasized). */
private val PageEasing = CubicBezierEasing(0.2f, 0f, 0f, 1f)
private const val PAGE_MS = 300

/** Le glissement d'une page à l'autre. `forward` : la nouvelle page arrive par la droite. */
fun entryTransform(forward: Boolean, reduceMotion: Boolean): ContentTransform {
    if (reduceMotion) return fadeIn(tween(160)) togetherWith fadeOut(tween(160))
    val spec = tween<androidx.compose.ui.unit.IntOffset>(PAGE_MS, easing = PageEasing)
    return if (forward) {
        slideInHorizontally(spec) { it } togetherWith slideOutHorizontally(spec) { -it }
    } else {
        slideInHorizontally(spec) { -it } togetherWith slideOutHorizontally(spec) { it }
    }
}

/** Le téléphone est en économie d'énergie : le courant ne coule pas. */
@Composable
fun rememberLowPower(): Boolean {
    val context = LocalContext.current
    return remember { (context.getSystemService(Context.POWER_SERVICE) as? PowerManager)?.isPowerSaveMode == true }
}

/** Place du grand N : 720 de haut, 110 sous le haut de l'écran, qui dépasse
 * de 210 à droite sur la bienvenue (comme GhostN). */
private val GhostHeight = 720.dp
private val GhostTop = 110.dp
private val GhostOverflow = 210.dp

/** Le N ne glisse plus après deux pages : il est sorti de l'écran. */
private const val MAX_DEPTH = 2

/** Trajet de la lumière, en fractions de chaque contour : la pointe de la
 * barre, puis toute la coche (au-delà de 1, on repasse le début du contour). */
private val Route = listOf(Leg(stem = true, from = 0.10f, to = 0.40f), Leg(stem = false, from = 0.90f, to = 1.70f))

private data class Leg(val stem: Boolean, val from: Float, val to: Float)

/** Vitesses de la lumière, en points par seconde : lente à l'écran, rapide dehors. */
private const val SLOW = 190f
private const val FAST = 3200f

/** La lumière, sa traîne et sa queue : longueur en points et opacité. */
private val Comet = listOf(140f to 0.16f, 64f to 0.45f, 22f to 1f)

private class Outline(val path: Path) {
    val measure = PathMeasure().apply { setPath(path, false) }
    val length = measure.length
    private val piece = Path()

    fun position(fraction: Float): Offset = measure.getPosition(wrap(fraction) * length)

    /** Le bout de contour qui finit à `fraction` et fait `part` du contour. */
    fun piece(fraction: Float, part: Float): Path {
        piece.reset()
        val end = wrap(fraction) * length
        val start = end - part * length
        if (start >= 0f) {
            measure.getSegment(start, end, piece, true)
        } else {
            measure.getSegment(length + start, length, piece, true)
            measure.getSegment(0f, end, piece, true)
        }
        return piece
    }

    private fun wrap(f: Float): Float = ((f % 1f) + 1f) % 1f
}

/** Le décor de tout le parcours d'entrée : le fond, le grand N en filigrane et
 * son courant. `depth` est le nombre de pages au-dessus de la bienvenue. */
@Composable
fun EntryBackdrop(depth: Int, line: Color, light: Color, glow: Color, modifier: Modifier = Modifier) {
    val reduceMotion = rememberReduceMotion()
    val lowPower = rememberLowPower()
    val density = LocalDensity.current
    val shift by animateFloatAsState(
        depth.coerceIn(0, MAX_DEPTH).toFloat(),
        if (reduceMotion) tween(0) else tween(PAGE_MS, easing = PageEasing),
        label = "décor",
    )
    val outlines = remember { listOf(Outline(LogoN.stem), Outline(LogoN.check)) }
    // Taille de l'écran, notée au dessin (pas un état : rien ne doit se redessiner pour elle).
    val area = remember { floatArrayOf(0f, 0f) }
    var leg by remember { mutableIntStateOf(0) }
    var at by remember { mutableFloatStateOf(Route[0].from) }
    val flowing = !reduceMotion && !lowPower

    /** Où tombe ce point du contour à l'écran, avec le décor glissé de `shift` pages. */
    fun onScreen(outline: Outline, fraction: Float, margin: Float): Boolean {
        if (area[0] == 0f) return false
        val h = with(density) { GhostHeight.toPx() }
        val s = h / LogoN.HEIGHT
        val x0 = area[0] + with(density) { GhostOverflow.toPx() } - LogoN.WIDTH * s - shift * area[0]
        val p = outline.position(fraction)
        val x = x0 + p.x * s
        val y = with(density) { GhostTop.toPx() } + (p.y + LogoN.SHIFT) * s
        return x > -margin && x < area[0] + margin && y > -margin && y < area[1] + margin
    }

    LaunchedEffect(flowing) {
        if (!flowing) return@LaunchedEffect
        var last = -1L
        val s = with(density) { GhostHeight.toPx() } / LogoN.HEIGHT
        val pxPerDp = density.density
        while (true) {
            withFrameNanos { now ->
                val dt = if (last < 0) 0f else ((now - last) / 1e9f).coerceAtMost(0.05f)
                last = now
                val l = Route[leg]
                val o = outlines[if (l.stem) 0 else 1]
                val tail = Comet[0].first * pxPerDp / (o.length * s)
                val seen = onScreen(o, at, 4 * pxPerDp) || onScreen(o, at - tail, 4 * pxPerDp)
                at += (if (seen) SLOW else FAST) * pxPerDp * dt / (o.length * s)
                if (at > l.to) {
                    leg = (leg + 1) % Route.size
                    at = Route[leg].from
                }
            }
        }
    }

    Canvas(modifier.fillMaxSize().clearAndSetSemantics { }) {
        area[0] = size.width
        area[1] = size.height
        val h = GhostHeight.toPx()
        val s = h / LogoN.HEIGHT
        val x0 = size.width + GhostOverflow.toPx() - LogoN.WIDTH * s - shift * size.width
        logoSpace(x0, GhostTop.toPx(), s) {
            val thin = Stroke(width = 1.4.dp.toPx() / s, join = StrokeJoin.Round)
            drawPath(LogoN.stem, line, style = thin)
            drawPath(LogoN.check, line, style = thin)
            if (flowing) {
                val l = Route[leg]
                val o = outlines[if (l.stem) 0 else 1]
                val unit = o.length * s
                val mid = Comet[1].first.dp.toPx() / unit
                drawPath(o.piece(at, mid), glow, alpha = 0.3f, style = Stroke(width = 7.dp.toPx() / s, cap = StrokeCap.Round, join = StrokeJoin.Round))
                for ((length, alpha) in Comet) {
                    drawPath(
                        o.piece(at, length.dp.toPx() / unit), light, alpha = alpha,
                        style = Stroke(width = 2.2.dp.toPx() / s, cap = StrokeCap.Round, join = StrokeJoin.Round),
                    )
                }
            }
        }
    }
}

/** Dessine dans le repère du logo (le N fait 1331 × 1125, décalé de 937,5 vers le bas). */
private fun DrawScope.logoSpace(x: Float, y: Float, s: Float, block: DrawScope.() -> Unit) {
    withTransform({
        translate(x, y)
        scale(s, s, pivot = Offset.Zero)
        translate(0f, LogoN.SHIFT)
    }) { block() }
}
