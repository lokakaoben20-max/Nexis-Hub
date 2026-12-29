package com.nexishub.app.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathMeasure
import androidx.compose.ui.graphics.asAndroidPath
import androidx.compose.ui.graphics.asComposePath
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay

/** Le N validé du logo (kit du 28 décembre, docs/marque/NexisHub-logo) : la
 * barre et la coche, dans les unités du kit (le N fait 1331 × 1125, décalé de
 * 937,5 vers le bas). Mêmes tracés que l'app iOS (LogoN.swift). */
object LogoN {
    const val WIDTH = 1331f
    const val HEIGHT = 1125f
    const val SHIFT = 937.5f
    const val STEM = "M0.00 -909.37C0.00 -924.91 12.59 -937.50 28.12 -937.50H315.70C325.72 -937.51 334.98 -932.19 340.02 -923.54L551.45 -560.54C559.27 -547.12 554.73 -529.90 541.31 -522.08L331.78 -400.03C323.13 -394.99 317.81 -385.74 317.81 -375.73V159.37C317.81 174.91 305.22 187.50 289.69 187.50H28.12C12.59 187.50 0.00 174.91 0.00 159.37V-909.37Z"
    const val CHECK = "M580.95 -454.03C594.37 -461.84 611.58 -457.30 619.40 -443.89L759.56 -203.27C765.22 -193.53 776.16 -188.11 787.34 -189.50C798.52 -190.89 807.79 -198.82 810.90 -209.65L1014.30 -917.15C1017.77 -929.20 1028.79 -937.50 1041.33 -937.50H1301.40C1310.23 -937.50 1318.56 -933.35 1323.87 -926.29C1329.18 -919.23 1330.87 -910.09 1328.43 -901.60L1021.16 167.15C1017.70 179.20 1006.67 187.50 994.13 187.50H671.48C661.47 187.51 652.21 182.19 647.17 173.54L371.60 -299.55C363.79 -312.98 368.34 -330.19 381.75 -338.00L580.95 -454.03Z"

    val stem: Path by lazy { PathParser().parsePathString(STEM).toPath() }
    val check: Path by lazy { PathParser().parsePathString(CHECK).toPath() }

    /** Le trait que suit la coche quand elle s'écrit : descente, puis remontée. */
    val tick: Path by lazy {
        Path().apply {
            moveTo(360f, -520f)
            lineTo(834f, 160f)
            lineTo(1210f, -1080f)
        }
    }
}

/** Une part d'un tracé, de son début à `fraction` de sa longueur. */
/** Le trait de la coche, en contour plein (épaisseur 600, qui couvre toute la coche, bouts droits). */
private val tickPen = android.graphics.Paint().apply {
    style = android.graphics.Paint.Style.STROKE
    strokeWidth = 600f
    strokeCap = android.graphics.Paint.Cap.BUTT
    strokeJoin = android.graphics.Paint.Join.ROUND
}

/** La part de la coche du logo que le trait a déjà couverte. */
private fun revealedCheck(fraction: Float): Path {
    val outline = android.graphics.Path()
    @Suppress("DEPRECATION")
    tickPen.getFillPath(LogoN.tick.part(fraction).asAndroidPath(), outline)
    val out = android.graphics.Path(LogoN.check.asAndroidPath())
    out.op(outline, android.graphics.Path.Op.INTERSECT)
    return out.asComposePath()
}

private fun Path.part(fraction: Float): Path {
    val measure = PathMeasure()
    measure.setPath(this, false)
    val out = Path()
    if (fraction > 0f) measure.getSegment(0f, measure.length * fraction.coerceAtMost(1f), out, true)
    return out
}

private fun seg(t: Float, a: Float, b: Float) = ((t - a) / (b - a)).coerceIn(0f, 1f)
private fun easeIn(x: Float) = x * x * x
private fun easeOut(x: Float) = 1 - (1 - x) * (1 - x) * (1 - x)
private fun easeInOut(x: Float) = if (x < 0.5f) 4 * x * x * x else 1 - (-2 * x + 2).let { it * it * it } / 2
private fun lerp(a: Float, b: Float, k: Float) = a + (b - a) * k

/** Dessine le N à la hauteur `h` (en pixels), coin haut gauche en (x, y). */
private fun DrawScope.inLogo(x: Float, y: Float, h: Float, block: DrawScope.(Float) -> Unit) {
    val s = h / LogoN.HEIGHT
    withTransform({
        translate(x, y)
        scale(s, s, pivot = Offset.Zero)
        translate(0f, LogoN.SHIFT)
    }) { block(s) }
}

/** Ouverture de l'app (maquette « NexisHub, parcours d'entrée », choix de Ben
 * du 2026-12-28) : le N se dessine d'un trait bleu, se remplit, puis on entre
 * dans le vide au-dessus de sa barre et la bienvenue apparaît. 1,9 s. Avec
 * « Supprimer les animations », rien ne s'affiche. */
@Composable
fun OpeningN(background: Color, ink: Color, accent: Color, onDone: () -> Unit) {
    val reduceMotion = rememberReduceMotion()
    val time = remember { Animatable(0f) }
    LaunchedEffect(Unit) {
        if (!reduceMotion) time.animateTo(1.9f, tween(1_900, easing = LinearEasing))
        onDone()
    }
    if (reduceMotion) return
    Canvas(Modifier.fillMaxSize().clearAndSetSemantics { }) {
        val t = time.value
        val draw = easeInOut(seg(t, 0.05f, 0.85f))
        val fill = easeOut(seg(t, 0.75f, 1.05f))
        val zoom = easeIn(seg(t, 1.2f, 1.75f))
        val fade = seg(t, 1.6f, 1.9f)
        val pan = easeInOut(seg(t, 1.05f, 1.35f))
        val h0 = 130.dp.toPx()
        val h = h0 * lerp(1f, 45f, zoom)
        val s = h / LogoN.HEIGHT
        val cx = size.width / 2
        val cy = size.height * 0.445f
        val px = lerp(0.5f, 0.353f, pan)
        val py = lerp(0.5f, 0.051f, pan)
        val x = cx - LogoN.WIDTH * px * s
        val y = cy - LogoN.HEIGHT * py * s
        val alpha = 1f - fade
        drawRect(background, alpha = alpha)
        inLogo(x, y, h) { scale ->
            val line = Stroke(width = 2.2.dp.toPx() / scale, join = StrokeJoin.Round)
            drawPath(LogoN.stem.part(draw), accent, alpha = alpha, style = line)
            drawPath(LogoN.check.part(draw), accent, alpha = alpha, style = line)
            drawPath(LogoN.stem, ink, alpha = fill * alpha)
            drawPath(LogoN.check, accent, alpha = fill * alpha)
        }
    }
}

/** Le grand N en filigrane de la bienvenue : seulement son contour fin, haut
 * de `height`, qui dépasse du bord droit de `overflow` (« le logo va en
 * arrière-plan », choix de Ben du 2026-12-28). Le cadre prend tout l'écran. */
@Composable
fun GhostN(color: Color, modifier: Modifier = Modifier, height: Dp = 720.dp, top: Dp = 110.dp, overflow: Dp = 210.dp) {
    Canvas(modifier.fillMaxSize().clearAndSetSemantics { }) {
        val h = height.toPx()
        val w = h * LogoN.WIDTH / LogoN.HEIGHT
        inLogo(size.width + overflow.toPx() - w, top.toPx(), h) { scale ->
            val line = Stroke(width = 1.4.dp.toPx() / scale, join = StrokeJoin.Round)
            drawPath(LogoN.stem, color, style = line)
            drawPath(LogoN.check, color, style = line)
        }
    }
}

/** Le N et son signe de validation, après le code (choix de Ben du
 * 2026-12-28) : la barre apparaît, puis la coche s'écrit d'un seul trait,
 * comme au stylo, avec le son de validation calé dessus. Ni nom ni numéro.
 * `onDone` part 1,8 s plus tard. */
@Composable
fun ValidationN(ink: Color, accent: Color, label: String, height: Dp = 132.dp, onDone: () -> Unit) {
    val reduceMotion = rememberReduceMotion()
    val time = remember { Animatable(if (reduceMotion) 0.75f else 0f) }
    var played by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        if (reduceMotion) {
            NexisSound.validated()
            delay(1_200)
        } else {
            time.animateTo(0.75f, tween(750, easing = LinearEasing)) {
                if (!played && value >= 0.43f) {
                    played = true
                    NexisSound.validated()
                }
            }
            delay(1_050)
        }
        onDone()
    }
    Box(Modifier.clearAndSetSemantics { contentDescription = label }) {
        Canvas(Modifier.size(height * (LogoN.WIDTH / LogoN.HEIGHT), height)) {
            val t = time.value
            val stemAlpha = easeOut(seg(t, 0f, 0.22f))
            // Part écrite de la coche : descente de 0,25 à 0,43 s, petit arrêt,
            // remontée jusqu'à 0,75 s.
            val written = when {
                t < 0.25f -> 0f
                t < 0.43f -> 0.39f * seg(t, 0.25f, 0.43f)
                t < 0.49f -> 0.39f
                else -> 0.39f + 0.61f * easeInOut(seg(t, 0.49f, 0.75f))
            }
            inLogo(0f, 0f, size.height) {
                drawPath(LogoN.stem, ink, alpha = stemAlpha)
                // La coche est découpée par le trait déjà écrit : seule la
                // forme du logo est peinte, jamais le trait lui-même (un masque
                // blanc dépassait de la coche en mode sombre, 29/12/2026).
                // La dernière image est la forme du logo, sans aucune découpe.
                when {
                    written >= 0.999f -> drawPath(LogoN.check, accent)
                    written > 0f -> drawPath(revealedCheck(written), accent)
                }
            }
        }
    }
}
