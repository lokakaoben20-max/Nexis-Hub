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
 * - une bande de N est posée derrière toutes les pages, comme une seule
 *   grande image qui glisse exactement avec elles : chaque page montre la
 *   suite d'un N commencé sur la page d'avant ;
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

/** Place du grand N de la bienvenue : 720 de haut, 110 sous le haut de
 * l'écran, qui dépasse de 210 à droite (comme GhostN). */
private val GhostHeight = 720.dp
private val GhostTop = 110.dp
private val GhostOverflow = 210.dp

/** La bande de N (demande de Ben du 2026-12-30) : le N de la bienvenue, puis un
 * N tous les trois pages. Chaque N de la suite couvre trois bords de page, avec
 * au moins `BandMargin` de chaque côté : chaque page montre donc la suite d'un N
 * commencé sur la page d'avant. Sur un téléphone large, ces N grandissent un peu. */
private const val BAND = 5
private val BandMargin = 80.dp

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

/** Un N de la bande : son bord gauche (la bienvenue à sa place) et son échelle. */
private class BandItem(val left: Float, val scale: Float)

/** Les N de la bande pour un écran de largeur `width`, en pixels. */
private fun band(width: Float, height: Float, overflow: Float, margin: Float): List<BandItem> {
    val s0 = height / LogoN.HEIGHT
    val w0 = LogoN.WIDTH * s0
    val first = BandItem(width + overflow - w0, s0)
    val w = maxOf(w0, 2 * width + 2 * margin)
    val gap = (w - 2 * width) / 2
    return listOf(first) + (1 until BAND).map { k -> BandItem((3 * k - 1) * width - gap, w / LogoN.WIDTH) }
}

/** Le décor de tout le parcours d'entrée : le fond, la bande de N en filigrane
 * et son courant. `depth` est le nombre de pages passées depuis la bienvenue. */
@Composable
fun EntryBackdrop(depth: Int, line: Color, light: Color, glow: Color, modifier: Modifier = Modifier) {
    val reduceMotion = rememberReduceMotion()
    val lowPower = rememberLowPower()
    val density = LocalDensity.current
    val shift by animateFloatAsState(
        depth.coerceAtLeast(0).toFloat(),
        if (reduceMotion) tween(0) else tween(PAGE_MS, easing = PageEasing),
        label = "décor",
    )
    val outlines = remember { listOf(Outline(LogoN.stem), Outline(LogoN.check)) }
    // Taille de l'écran et bande, notées au dessin (pas un état : rien ne doit se redessiner pour elles).
    val area = remember { floatArrayOf(0f, 0f) }
    val items = remember { arrayOfNulls<List<BandItem>>(1) }
    // La lumière : le N de la bande, son contour (0 la barre, 1 la coche) et la fraction atteinte.
    var item by remember { mutableIntStateOf(0) }
    var part by remember { mutableIntStateOf(0) }
    var at by remember { mutableFloatStateOf(0.10f) }
    val flowing = !reduceMotion && !lowPower

    fun point(n: Int, outline: Outline, fraction: Float): Offset {
        val it = items[0]!![n]
        val p = outline.position(fraction)
        val top = with(density) { GhostTop.toPx() }
        return Offset(it.left - shift * area[0] + p.x * it.scale, top + (p.y + LogoN.SHIFT) * it.scale)
    }

    fun onScreen(n: Int, outline: Outline, fraction: Float, margin: Float): Boolean {
        val p = point(n, outline, fraction)
        return p.x > -margin && p.x < area[0] + margin && p.y > -margin && p.y < area[1] + margin
    }

    /** Les N qui touchent la page montrée, de gauche à droite. */
    fun near(): List<Int> {
        val list = items[0]!!
        val found = list.indices.filter { n ->
            val l = list[n].left - shift * area[0]
            l < area[0] && l + LogoN.WIDTH * list[n].scale > 0f
        }
        return found.ifEmpty { listOf(0) }
    }

    LaunchedEffect(flowing) {
        if (!flowing) return@LaunchedEffect
        var last = -1L
        val pxPerDp = density.density
        while (true) {
            withFrameNanos { now ->
                val dt = if (last < 0) 0f else ((now - last) / 1e9f).coerceAtMost(0.05f)
                last = now
                if (items[0] == null) return@withFrameNanos
                val o = outlines[part]
                val s = items[0]!![item].scale
                val tail = Comet[0].first * pxPerDp / (o.length * s)
                val seen = onScreen(item, o, at, 4 * pxPerDp) || onScreen(item, o, at - tail, 4 * pxPerDp)
                at += (if (seen) SLOW else FAST) * pxPerDp * dt / (o.length * s)
                if (at > 1f + tail) {
                    // La barre puis la coche du même N, puis le N suivant de la page.
                    val ns = near()
                    if (part == 0 && item in ns) {
                        part = 1
                    } else {
                        val i = ns.indexOf(item)
                        item = ns[if (i < 0) 0 else (i + 1) % ns.size]
                        part = 0
                    }
                    at = 0f
                }
            }
        }
    }

    Canvas(modifier.fillMaxSize().clearAndSetSemantics { }) {
        if (area[0] != size.width || items[0] == null) {
            items[0] = band(size.width, GhostHeight.toPx(), GhostOverflow.toPx(), BandMargin.toPx())
        }
        area[0] = size.width
        area[1] = size.height
        val list = items[0]!!
        list.forEachIndexed { n, it ->
            val x = it.left - shift * size.width
            if (x > size.width || x + LogoN.WIDTH * it.scale < 0f) return@forEachIndexed
            logoSpace(x, GhostTop.toPx(), it.scale) {
                val thin = Stroke(width = 1.4.dp.toPx() / it.scale, join = StrokeJoin.Round)
                drawPath(LogoN.stem, line, style = thin)
                drawPath(LogoN.check, line, style = thin)
                if (flowing && n == item) {
                    val o = outlines[part]
                    val unit = o.length * it.scale
                    val mid = Comet[1].first.dp.toPx() / unit
                    drawPath(o.piece(at, mid), glow, alpha = 0.3f, style = Stroke(width = 7.dp.toPx() / it.scale, cap = StrokeCap.Round, join = StrokeJoin.Round))
                    for ((length, alpha) in Comet) {
                        drawPath(
                            o.piece(at, length.dp.toPx() / unit), light, alpha = alpha,
                            style = Stroke(width = 2.2.dp.toPx() / it.scale, cap = StrokeCap.Round, join = StrokeJoin.Round),
                        )
                    }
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
