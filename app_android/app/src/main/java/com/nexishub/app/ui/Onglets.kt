package com.nexishub.app.ui

import android.os.SystemClock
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
import androidx.compose.foundation.indication
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.material3.ripple
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.drawscope.scale
import kotlin.math.sin
import kotlin.math.PI
import kotlinx.coroutines.launch
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/** Barre d'onglets de Nexis (choix de Ben du 2026-12-23, maquette
 * « Barre plate NexisHub ») : une barre plate tout en bas, la même que sur
 * iPhone, avec des icônes pleines dessinées pour Nexis (la maison avec sa
 * porte, la mallette, le portefeuille, la personne). Marine au repos, dans la
 * teinte de l'espace quand l'onglet est ouvert, sur une pastille claire qui
 * glisse et gonfle un instant comme du verre quand on touche. Avec
 * « Supprimer les animations », rien ne bouge. Même barre sur iPhone
 * (app_ios/NexisHub/Design/Onglets.swift).
 *
 * Chaque icône a trois calques de la grille 24 × 24 : la forme pleine, les
 * parties évidées (qui laissent voir la pastille), puis les petits points
 * remis par-dessus. */
enum class Onglet(dPlein: FloatArray, dCreux: FloatArray, dPoints: FloatArray, internal val geste: GesteOnglet) {
    ACCUEIL(
        floatArrayOf(0f, 12f, 3.4f, 2f, 12.5f, 3.4f, 13f, 3.6f, 13.4f, 3.9f, 1f, 19.5f, 8.9f, 2f, 20.1f, 9.4f, 20.5f, 10.2f, 20.5f, 11f, 1f, 20.5f, 19f, 2f, 20.5f, 20.325f, 19.425f, 21.4f, 18.1f, 21.4f, 1f, 14.5f, 21.4f, 1f, 14.5f, 16.3f, 2f, 14.5f, 14.919f, 13.381f, 13.8f, 12f, 13.8f, 2f, 10.619f, 13.8f, 9.5f, 14.919f, 9.5f, 16.3f, 1f, 9.5f, 21.4f, 1f, 5.9f, 21.4f, 2f, 4.575f, 21.4f, 3.5f, 20.325f, 3.5f, 19f, 1f, 3.5f, 11f, 2f, 3.5f, 10.2f, 3.9f, 9.4f, 4.5f, 8.9f, 1f, 10.6f, 3.9f, 2f, 11f, 3.6f, 11.5f, 3.4f, 12f, 3.4f, 3f),
        floatArrayOf(),
        floatArrayOf(),
        GesteOnglet(porte = true),
    ),
    MISSIONS(
        floatArrayOf(0f, 10.1f, 2.6f, 1f, 13.9f, 2.6f, 2f, 14.404f, 2.6f, 14.887f, 2.8f, 15.244f, 3.156f, 2f, 15.6f, 3.513f, 15.8f, 3.996f, 15.8f, 4.5f, 1f, 15.8f, 5.9f, 2f, 15.8f, 6.404f, 15.6f, 6.887f, 15.244f, 7.244f, 2f, 14.887f, 7.6f, 14.404f, 7.8f, 13.9f, 7.8f, 1f, 10.1f, 7.8f, 2f, 9.596f, 7.8f, 9.113f, 7.6f, 8.756f, 7.244f, 2f, 8.4f, 6.887f, 8.2f, 6.404f, 8.2f, 5.9f, 1f, 8.2f, 4.5f, 2f, 8.2f, 3.996f, 8.4f, 3.513f, 8.756f, 3.156f, 2f, 9.113f, 2.8f, 9.596f, 2.6f, 10.1f, 2.6f, 3f, 0f, 5.6f, 6.6f, 1f, 18.4f, 6.6f, 2f, 19.946f, 6.6f, 21.2f, 7.854f, 21.2f, 9.4f, 1f, 21.2f, 17.8f, 2f, 21.2f, 18.543f, 20.905f, 19.255f, 20.38f, 19.78f, 2f, 19.855f, 20.305f, 19.143f, 20.6f, 18.4f, 20.6f, 1f, 5.6f, 20.6f, 2f, 4.857f, 20.6f, 4.145f, 20.305f, 3.62f, 19.78f, 2f, 3.095f, 19.255f, 2.8f, 18.543f, 2.8f, 17.8f, 1f, 2.8f, 9.4f, 2f, 2.8f, 7.854f, 4.054f, 6.6f, 5.6f, 6.6f, 3f),
        floatArrayOf(0f, 10.8f, 4.4f, 1f, 13.2f, 4.4f, 2f, 13.412f, 4.4f, 13.616f, 4.484f, 13.766f, 4.634f, 2f, 13.916f, 4.784f, 14f, 4.988f, 14f, 5.2f, 1f, 14f, 5.8f, 2f, 14f, 6.012f, 13.916f, 6.216f, 13.766f, 6.366f, 2f, 13.616f, 6.516f, 13.412f, 6.6f, 13.2f, 6.6f, 1f, 10.8f, 6.6f, 2f, 10.588f, 6.6f, 10.384f, 6.516f, 10.234f, 6.366f, 2f, 10.084f, 6.216f, 10f, 6.012f, 10f, 5.8f, 1f, 10f, 5.2f, 2f, 10f, 4.988f, 10.084f, 4.784f, 10.234f, 4.634f, 2f, 10.384f, 4.484f, 10.588f, 4.4f, 10.8f, 4.4f, 3f, 0f, 2.8f, 11.9f, 1f, 10f, 11.9f, 1f, 10f, 13.3f, 1f, 2.8f, 13.3f, 3f, 0f, 14f, 11.9f, 1f, 21.2f, 11.9f, 1f, 21.2f, 13.3f, 1f, 14f, 13.3f, 3f, 0f, 11f, 11f, 1f, 13f, 11f, 2f, 13.552f, 11f, 14f, 11.448f, 14f, 12f, 1f, 14f, 13.2f, 2f, 14f, 13.752f, 13.552f, 14.2f, 13f, 14.2f, 1f, 11f, 14.2f, 2f, 10.448f, 14.2f, 10f, 13.752f, 10f, 13.2f, 1f, 10f, 12f, 2f, 10f, 11.448f, 10.448f, 11f, 11f, 11f, 3f),
        floatArrayOf(0f, 11.2f, 11.7f, 1f, 12.8f, 11.7f, 2f, 13.076f, 11.7f, 13.3f, 11.924f, 13.3f, 12.2f, 1f, 13.3f, 13f, 2f, 13.3f, 13.276f, 13.076f, 13.5f, 12.8f, 13.5f, 1f, 11.2f, 13.5f, 2f, 10.924f, 13.5f, 10.7f, 13.276f, 10.7f, 13f, 1f, 10.7f, 12.2f, 2f, 10.7f, 11.924f, 10.924f, 11.7f, 11.2f, 11.7f, 3f),
        GesteOnglet(pleinMobile = setOf(0), creuxMobile = setOf(0), montee = 2.2f),
    ),
    PORTEFEUILLE(
        floatArrayOf(0f, 5f, 6.9f, 1f, 15.3f, 3.8f, 2f, 15.778f, 3.647f, 16.297f, 3.701f, 16.734f, 3.947f, 2f, 17.171f, 4.194f, 17.485f, 4.612f, 17.6f, 5.1f, 1f, 18.1f, 6.9f, 3f, 0f, 5.8f, 6.8f, 1f, 18.2f, 6.8f, 2f, 18.996f, 6.8f, 19.759f, 7.116f, 20.321f, 7.679f, 2f, 20.884f, 8.241f, 21.2f, 9.004f, 21.2f, 9.8f, 1f, 21.2f, 18f, 2f, 21.2f, 19.657f, 19.857f, 21f, 18.2f, 21f, 1f, 5.8f, 21f, 2f, 4.143f, 21f, 2.8f, 19.657f, 2.8f, 18f, 1f, 2.8f, 9.8f, 2f, 2.8f, 9.004f, 3.116f, 8.241f, 3.679f, 7.679f, 2f, 4.241f, 7.116f, 5.004f, 6.8f, 5.8f, 6.8f, 3f),
        floatArrayOf(0f, 16.7f, 11.4f, 1f, 19.3f, 11.4f, 2f, 20.681f, 11.4f, 21.8f, 12.519f, 21.8f, 13.9f, 1f, 21.8f, 13.9f, 2f, 21.8f, 15.281f, 20.681f, 16.4f, 19.3f, 16.4f, 1f, 16.7f, 16.4f, 2f, 15.319f, 16.4f, 14.2f, 15.281f, 14.2f, 13.9f, 1f, 14.2f, 13.9f, 2f, 14.2f, 12.519f, 15.319f, 11.4f, 16.7f, 11.4f, 3f),
        floatArrayOf(0f, 16.7f, 12.8f, 2f, 16.992f, 12.8f, 17.272f, 12.916f, 17.478f, 13.122f, 2f, 17.684f, 13.328f, 17.8f, 13.608f, 17.8f, 13.9f, 2f, 17.8f, 14.192f, 17.684f, 14.472f, 17.478f, 14.678f, 2f, 17.272f, 14.884f, 16.992f, 15f, 16.7f, 15f, 2f, 16.092f, 15f, 15.6f, 14.508f, 15.6f, 13.9f, 2f, 15.6f, 13.292f, 16.092f, 12.8f, 16.7f, 12.8f, 3f),
        GesteOnglet(pleinMobile = setOf(0), montee = 3f, angle = -8f, pivot = Offset(5f, 6.9f)),
    ),
    PROFIL(
        floatArrayOf(0f, 12f, 2.6f, 2f, 17.191f, 2.6f, 21.4f, 6.809f, 21.4f, 12f, 2f, 21.4f, 17.191f, 17.191f, 21.4f, 12f, 21.4f, 2f, 6.809f, 21.4f, 2.6f, 17.191f, 2.6f, 12f, 2f, 2.6f, 6.809f, 6.809f, 2.6f, 12f, 2.6f, 3f),
        floatArrayOf(0f, 12f, 6.3f, 2f, 13.712f, 6.3f, 15.1f, 7.688f, 15.1f, 9.4f, 2f, 15.1f, 11.112f, 13.712f, 12.5f, 12f, 12.5f, 2f, 10.288f, 12.5f, 8.9f, 11.112f, 8.9f, 9.4f, 2f, 8.9f, 7.688f, 10.288f, 6.3f, 12f, 6.3f, 3f, 0f, 6.6f, 17.9f, 2f, 7.7f, 15.7f, 9.6f, 14.5f, 12f, 14.5f, 2f, 14.4f, 14.5f, 16.3f, 15.7f, 17.4f, 17.9f, 2f, 14.362f, 20.745f, 9.638f, 20.745f, 6.6f, 17.9f, 3f),
        floatArrayOf(),
        GesteOnglet(creuxMobile = setOf(0), montee = 1.7f),
    );

    internal val points: Path = calque(dPoints)

    /** Le geste de l'icône (choix de Ben du 2026-12-23, maquette
     * « Changements NexisHub ») : la porte de la maison s'ouvre, la poignée
     * de la mallette se lève, un billet sort du portefeuille, la tête fait
     * oui. Les parties qui bougent sont des sous-tracés repérés par leur rang. */

    internal val pleinFixe: Path = calque(choisir(dPlein, geste.pleinMobile, mobile = false))
    internal val pleinMobile: Path = calque(choisir(dPlein, geste.pleinMobile, mobile = true))
    internal val creuxFixe: Path = calque(choisir(dCreux, geste.creuxMobile, mobile = false))
    internal val creuxMobile: Path = calque(choisir(dCreux, geste.creuxMobile, mobile = true))
}

internal data class GesteOnglet(
    val pleinMobile: Set<Int> = emptySet(),
    val creuxMobile: Set<Int> = emptySet(),
    /** Montée de la partie mobile, en unités de la grille 24 × 24. */
    val montee: Float = 0f,
    /** Rotation de la partie mobile, en degrés, autour de `pivot`. */
    val angle: Float = 0f,
    val pivot: Offset = Offset(12f, 12f),
    /** La maison : une porte qui apparaît puis s'ouvre. */
    val porte: Boolean = false,
)

/** La porte de la maison, dans l'ouverture du calque. */
private val PORTE: Path = calque(
    floatArrayOf(0f, 9.5f, 21.4f, 1f, 9.5f, 16.3f, 2f, 9.5f, 14.919f, 10.619f, 13.8f, 12f, 13.8f, 2f, 13.381f, 13.8f, 14.5f, 14.919f, 14.5f, 16.3f, 1f, 14.5f, 21.4f, 3f),
)

/** Découpe un tracé en sous-tracés (chacun finit par une fermeture). */
internal fun sousTraces(data: FloatArray): List<FloatArray> {
    val parts = mutableListOf<FloatArray>()
    var start = 0
    var i = 0
    while (i < data.size) {
        val op = data[i].toInt()
        i += when (op) { 2 -> 7; 3 -> 1; else -> 3 }
        if (op == 3) { parts += data.copyOfRange(start, minOf(i, data.size)); start = i }
    }
    if (start < data.size) parts += data.copyOfRange(start, data.size)
    return parts
}

private fun choisir(data: FloatArray, rangs: Set<Int>, mobile: Boolean): FloatArray =
    sousTraces(data).filterIndexed { index, _ -> rangs.contains(index) == mobile }
        .fold(FloatArray(0)) { acc, part -> acc + part }

private fun calque(data: FloatArray): Path = trace(data).apply { fillType = PathFillType.NonZero }

/** Un onglet montré : sa place dans la navigation, son nom, son icône. */
data class OngletItem(val index: Int, val label: String, val onglet: Onglet)

@Composable
fun NexisBarreOnglets(
    items: List<OngletItem>,
    selected: Int,
    tint: Color,
    /** Espace entreprise : la barre prend le marine de la barre du haut, les
     * icônes en blanc et l'onglet ouvert en blanc léger avec un petit trait
     * dessous (choix de Ben du 2026-12-24, maquette « Barre du bas marine NexisHub »). */
    navy: Boolean = false,
    /** Deux touchers rapides sur un onglet (le Profil ouvre « Changer de profil »). */
    onDoubleTap: (Int) -> Unit = {},
    onSelect: (Int) -> Unit,
) {
    val p = LocalPalette.current
    val onColor = if (navy) Color.White else tint
    // Les onglets fermés en gris, comme Winix (choix de Ben du 2026-12-25).
    val offColor = if (navy) Color.White.copy(alpha = 0.62f) else p.muted
    if (navy) NavigationBarIcons(light = true)
    val reduceMotion = rememberReduceMotion()
    var lastTap by remember { mutableStateOf(-1 to 0L) }
    Column(Modifier.fillMaxWidth().then(if (navy) Modifier.background(Nexis.orgGradient) else Modifier.background(p.surface))) {
        if (!navy) HorizontalDivider(thickness = 0.5.dp, color = p.line)
        BoxWithConstraints(
            Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 8.dp, vertical = 6.dp).height(66.dp),
        ) {
            val count = items.size.coerceAtLeast(1)
            val w = maxWidth.value / count
            val pos = items.indexOfFirst { it.index == selected }.coerceAtLeast(0)
            var previous by remember { mutableIntStateOf(pos) }
            val movingRight = pos >= previous
            // Pastille douce (choix de Ben du 2026-12-24, maquette « Concordance
            // NexisHub », version A) : elle glisse d'un bloc, sans s'étirer ni rebondir.
            val douce = spring<Float>(dampingRatio = 1f, stiffness = 420f)
            val left by animateFloatAsState(
                w * pos + 6f, if (reduceMotion) snap<Float>() else douce, label = "bulle-gauche",
            )
            val right by animateFloatAsState(
                w * (pos + 1) - 6f, if (reduceMotion) snap<Float>() else douce, label = "bulle-droite",
            )
            // La pastille gonfle un instant comme du verre, puis se pose.
            val gonfle = remember { Animatable(0f) }
            LaunchedEffect(pos) {
                val from = previous
                previous = pos
                // Sur Android, pas d'effet de verre : la pastille glisse seulement.

            }
            val dark = p == NexisPalette.Dark
            val shape = RoundedCornerShape(24.dp)
            Box(
                Modifier.offset(x = left.dp, y = 3.dp).width((right - left).coerceAtLeast(0f).dp).height(60.dp)
                    .graphicsLayer {
                        scaleX = 1f + 0.12f * gonfle.value
                        scaleY = 1f + 0.2f * gonfle.value
                    }
                    .background(if (navy) Color.White.copy(alpha = 0.14f + 0.06f * gonfle.value) else tint.copy(alpha = (if (dark) 0.18f else 0.10f) + 0.06f * gonfle.value), shape)
                    .border(1.dp, Color.White.copy(alpha = if (dark) 0f else 0.9f * gonfle.value), shape),
            )
            Row(Modifier.fillMaxSize()) {
                items.forEach { item ->
                    val on = item.index == selected
                    // L'effet du toucher prend la forme de la pastille, au lieu du
                    // carré gris de l'onglet entier (retour de Ben du 2026-12-25).
                    val press = remember { MutableInteractionSource() }
                    Box(
                        Modifier.weight(1f).fillMaxHeight()
                            .selectable(selected = on, role = Role.Tab, interactionSource = press, indication = null) {
                                val now = SystemClock.uptimeMillis()
                                if (lastTap.first == item.index && now - lastTap.second < 400) {
                                    lastTap = -1 to 0L
                                    onDoubleTap(item.index)
                                } else {
                                    lastTap = item.index to now
                                }
                                onSelect(item.index)
                            },
                    ) {
                    Box(
                        Modifier.matchParentSize().padding(horizontal = 6.dp, vertical = 3.dp)
                            .clip(shape).indication(press, ripple()),
                    )
                    Column(
                        Modifier.fillMaxSize(),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.CenterVertically),
                    ) {
                        OngletIcone(item.onglet, on, onColor, offColor)
                        Text(
                            item.label,
                            style = body(12, FontWeight.SemiBold, if (on) onColor else offColor),
                            maxLines = 1,
                        )
                        if (navy) {
                            // Le petit trait blanc sous l'onglet ouvert.
                            Box(
                                Modifier.size(width = 18.dp, height = 3.dp)
                                    .background(if (on) Color.White else Color.Transparent, RoundedCornerShape(2.dp)),
                            )
                        }
                    }
                    }
                }
            }
        }
    }
}

/** L'icône d'un onglet : pleine quand il est ouvert, au trait sinon, avec un
 * petit rebond quand on l'ouvre. */
@Composable
fun OngletIcone(onglet: Onglet, on: Boolean, tint: Color, off: Color = LocalPalette.current.ink) {
    val p = LocalPalette.current
    val reduceMotion = rememberReduceMotion()
    val pop = remember { Animatable(1f) }
    // L'avancée du geste, de 0 à 1 ; au repos, 1.
    val phase = remember { Animatable(1f) }
    // Onglets sobres (version A) : l'icône change seulement de couleur, sans geste ni rebond.
    val couleur by androidx.compose.animation.animateColorAsState(
        if (on) tint else off, if (reduceMotion) snap() else tween(200), label = "onglet-couleur",
    )
    val g = onglet.geste
    Canvas(
        Modifier.size(27.dp).graphicsLayer {
            scaleX = pop.value
            scaleY = pop.value
            compositingStrategy = CompositingStrategy.Offscreen
        },
    ) {
        val k = size.width / 24f
        val t = phase.value
        val lift = sin(PI.toFloat() * t)
        scale(k, k, pivot = Offset.Zero) {
            drawPath(onglet.pleinFixe, couleur)
            withTransform({
                translate(top = -g.montee * lift)
                rotate(g.angle * lift, pivot = g.pivot)
            }) { drawPath(onglet.pleinMobile, couleur) }
            drawPath(onglet.creuxFixe, Color.Black, blendMode = BlendMode.Clear)
            translate(top = -g.montee * lift) {
                drawPath(onglet.creuxMobile, Color.Black, blendMode = BlendMode.Clear)
            }
            drawPath(onglet.points, couleur)
            if (g.porte) {
                // La porte apparaît, pivote sur son bord gauche, puis s'efface.
                val vue = when {
                    t < 0.25f -> t / 0.25f
                    t > 0.85f -> ((1f - t) / 0.15f).coerceAtLeast(0f)
                    else -> 1f
                }
                val largeur = if (t < 0.25f) 1f else (1f - (t - 0.25f) / 0.55f * 0.9f).coerceAtLeast(0.1f)
                scale(largeur, 1f, pivot = Offset(9.5f, 17f)) {
                    drawPath(PORTE, couleur.copy(alpha = couleur.alpha * vue))
                }
            }
        }
    }
}
