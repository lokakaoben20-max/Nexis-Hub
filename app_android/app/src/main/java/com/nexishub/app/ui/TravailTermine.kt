package com.nexishub.app.ui

import android.os.Build
import android.view.HapticFeedbackConstants
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.AnimationVector1D
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathMeasure
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

// « Travail terminé » (planche mouvement validée par Ben le 2026-12-24).

/** Durée de l'appui qui déclare le travail terminé. */
const val HOLD_TO_CONFIRM_MS = 800

private val HoldRest = Color(0xFF0A3D9E)

@Composable
private fun okColors(): Pair<Color, Color> {
    val dark = LocalPalette.current == NexisPalette.Dark
    val (background, foreground) = if (dark) PillTone.OK.dark else PillTone.OK.light
    return Color(background) to Color(foreground)
}

/** Bouton à maintenir : l'action ne part qu'après 800 ms d'appui continu,
 * un geste voulu qu'une poche ou un effleurement ne déclenche pas. Le doigt
 * levé trop tôt fait reculer le remplissage et n'envoie rien.
 * TalkBack, Switch Access et clavier : l'action d'accessibilité ouvre à la
 * place une confirmation en deux temps. */
@Composable
fun HoldToConfirmButton(
    text: String,
    hint: String,
    confirmTitle: String,
    confirmYes: String,
    cancel: String,
    busy: Boolean,
    onConfirm: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val view = LocalView.current
    val reduceMotion = rememberReduceMotion()
    val scope = rememberCoroutineScope()
    val confirm by rememberUpdatedState(onConfirm)
    val progress = remember { Animatable(0f) }
    var pressing by remember { mutableStateOf(false) }
    var asking by remember { mutableStateOf(false) }
    val scale by animateFloatAsState(
        if (pressing && !reduceMotion) 0.97f else 1f,
        tween(100, easing = NexisMotion.standard),
        label = "appui",
    )
    // Réponse du serveur reçue sans changer d'écran (refus, réseau) : le
    // bouton revient au repos.
    LaunchedEffect(busy) {
        if (!busy) progress.animateTo(0f, tween(160, easing = NexisMotion.standard))
    }
    Column(modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(56.dp)
                .graphicsLayer { scaleX = scale; scaleY = scale }
                .clip(CircleShape)
                .background(HoldRest)
                .clearAndSetSemantics {
                    role = Role.Button
                    contentDescription = text
                    onClick(label = text) {
                        if (!busy) asking = true
                        true
                    }
                }
                .pointerInput(busy) {
                    if (busy) return@pointerInput
                    detectTapGestures(onPress = {
                        pressing = true
                        view.performHapticFeedback(
                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) HapticFeedbackConstants.GESTURE_START
                            else HapticFeedbackConstants.VIRTUAL_KEY,
                        )
                        var completed = false
                        val fill = scope.launch {
                            progress.animateTo(1f, tween(HOLD_TO_CONFIRM_MS, easing = LinearEasing))
                            completed = true
                            confirm()
                        }
                        tryAwaitRelease()
                        pressing = false
                        if (!completed) {
                            fill.cancel()
                            scope.launch { progress.animateTo(0f, tween(160, easing = NexisMotion.standard)) }
                        }
                    })
                },
            contentAlignment = Alignment.Center,
        ) {
            Box(Modifier.align(Alignment.CenterStart).fillMaxHeight().fillMaxWidth(progress.value).background(Nexis.brand))
            if (busy) {
                PictoLoader(label = text, size = 24.dp, color = Color.White)
            } else {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.Check, contentDescription = null, tint = Color.White, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(text, style = body(16, FontWeight.SemiBold, Color.White))
                }
            }
        }
        Text(
            hint,
            style = body(13, color = LocalPalette.current.muted),
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 6.dp).clearAndSetSemantics {},
        )
    }
    if (asking) {
        AlertDialog(
            onDismissRequest = { asking = false },
            title = { Text(confirmTitle) },
            confirmButton = { TextButton(onClick = { asking = false; confirm() }) { Text(confirmYes) } },
            dismissButton = { TextButton(onClick = { asking = false }) { Text(cancel) } },
        )
    }
}

/** Barre verte qui remplace le bouton une fois le travail déclaré terminé :
 * la coche se dessine, puis l'état reste affiché. */
@Composable
fun DoneBar(text: String, modifier: Modifier = Modifier) {
    val (background, foreground) = okColors()
    val check = rememberCheckDraw(delayMs = 100)
    Row(
        modifier.fillMaxWidth().height(56.dp).background(background, CircleShape),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Canvas(Modifier.size(30.dp)) { drawCheck(check.value, foreground, 2.6.dp.toPx()) }
        Spacer(Modifier.width(6.dp))
        Text(text, style = body(16, FontWeight.SemiBold, foreground))
    }
}

/** Pastille ronde de « Mission confirmée » : le cercle vert s'ouvre, la
 * coche se dessine. */
@Composable
fun ConfirmedBadge(modifier: Modifier = Modifier, diameter: Dp = 88.dp) {
    val (background, foreground) = okColors()
    val reduceMotion = rememberReduceMotion()
    val pop = remember { Animatable(if (reduceMotion) 1f else 0f) }
    LaunchedEffect(Unit) { if (!reduceMotion) pop.animateTo(1f, NexisMotion.lightSpring()) }
    val check = rememberCheckDraw(delayMs = 120)
    Box(
        modifier.size(diameter).graphicsLayer {
            val s = 0.4f + 0.6f * pop.value
            scaleX = s; scaleY = s; alpha = pop.value.coerceIn(0f, 1f)
        }.background(background, CircleShape).clearAndSetSemantics {},
    ) {
        Canvas(Modifier.size(diameter).padding(diameter * 0.08f)) {
            drawCheck(check.value, foreground, diameter.toPx() * 0.065f)
        }
    }
}

@Composable
private fun rememberCheckDraw(delayMs: Long): Animatable<Float, AnimationVector1D> {
    val reduceMotion = rememberReduceMotion()
    val check = remember { Animatable(if (reduceMotion) 1f else 0f) }
    LaunchedEffect(Unit) {
        if (reduceMotion) return@LaunchedEffect
        delay(delayMs)
        check.animateTo(1f, NexisMotion.lightSpring())
    }
    return check
}

/** La coche du sceau, aux mêmes proportions que sur iPhone. */
private fun DrawScope.drawCheck(drawn: Float, color: Color, width: Float) {
    if (drawn <= 0f) return
    val w = size.width
    val h = size.height
    val tick = Path().apply {
        moveTo(0.27f * w, 0.5f * h)
        lineTo(0.44f * w, 0.65f * h)
        lineTo(0.75f * w, 0.36f * h)
    }
    val measure = PathMeasure().apply { setPath(tick, false) }
    val part = Path()
    measure.getSegment(0f, measure.length * drawn.coerceIn(0f, 1f), part, true)
    drawPath(part, color, style = Stroke(width = width, cap = StrokeCap.Round, join = StrokeJoin.Round))
}
