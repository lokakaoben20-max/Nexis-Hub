package com.nexishub.app.ui

import android.view.HapticFeedbackConstants
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlin.math.PI
import kotlin.math.sin

// Code de présence (planche mouvement validée par Ben le 2026-12-24).

const val PRESENCE_CODE_LENGTH = 4

enum class CodePhase { IDLE, CHECKING, CONFIRMED, WRONG }

/** Les quatre cases du code de présence. Chaque chiffre répond au doigt
 * (léger grossissement, vibration de touche). Le quatrième envoie le code ;
 * les cases pulsent jusqu'à la réponse du serveur, passent au vert une à
 * une si le code est bon, rougissent et secouent la rangée s'il est faux.
 * Le champ de saisie porte le clavier, le collage et TalkBack. */
@Composable
fun PresenceCodeBoxes(
    code: String,
    onCodeChange: (String) -> Unit,
    phase: CodePhase,
    label: String,
    onComplete: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val view = LocalView.current
    val haptics = LocalHapticFeedback.current
    val reduceMotion = rememberReduceMotion()
    val focus = remember { FocusRequester() }
    var focused by remember { mutableStateOf(false) }
    var retry by remember { mutableStateOf(false) }
    val shake = remember { Animatable(0f) }
    val dim = remember { Animatable(1f) }
    LaunchedEffect(phase) {
        when (phase) {
            CodePhase.CHECKING -> {
                focus.freeFocus()
                if (!reduceMotion) {
                    while (true) {
                        dim.animateTo(0.55f, tween(450, easing = NexisMotion.standard))
                        dim.animateTo(1f, tween(450, easing = NexisMotion.standard))
                    }
                }
            }
            CodePhase.WRONG -> {
                dim.snapTo(1f)
                haptics.performHapticFeedback(HapticFeedbackType.Reject)
                retry = true
                if (!reduceMotion) {
                    shake.snapTo(0f)
                    shake.animateTo(1f, tween(320, easing = NexisMotion.standard))
                }
            }
            CodePhase.CONFIRMED -> {
                dim.snapTo(1f)
                haptics.performHapticFeedback(HapticFeedbackType.Confirm)
            }
            CodePhase.IDLE -> {
                dim.snapTo(1f)
                // Après un code faux, le clavier revient pour le nouvel essai.
                if (retry) {
                    retry = false
                    focus.requestFocus()
                }
            }
        }
    }
    BasicTextField(
        value = code,
        onValueChange = { raw ->
            if (phase != CodePhase.IDLE) return@BasicTextField
            val digits = raw.filter { it in '0'..'9' }.take(PRESENCE_CODE_LENGTH)
            if (digits.length > code.length) view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
            onCodeChange(digits)
            if (digits.length == PRESENCE_CODE_LENGTH) onComplete(digits)
        },
        enabled = phase == CodePhase.IDLE,
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
        modifier = modifier
            .focusRequester(focus)
            .onFocusChanged { focused = it.isFocused }
            .semantics { contentDescription = label },
        decorationBox = { _ ->
            Row(
                Modifier.graphicsLayer {
                    translationX = 8.dp.toPx() * sin(shake.value * PI * 4).toFloat()
                    alpha = dim.value
                },
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                repeat(PRESENCE_CODE_LENGTH) { index ->
                    CodeBox(
                        digit = code.getOrNull(index)?.toString() ?: "",
                        caret = phase == CodePhase.IDLE && focused && index == code.length,
                        phase = phase,
                        index = index,
                        reduceMotion = reduceMotion,
                    )
                }
            }
        },
    )
}

@Composable
private fun CodeBox(digit: String, caret: Boolean, phase: CodePhase, index: Int, reduceMotion: Boolean) {
    val p = LocalPalette.current
    val dark = p == NexisPalette.Dark
    val (okBackground, okText) = (if (dark) PillTone.OK.dark else PillTone.OK.light).let { Color(it.first) to Color(it.second) }
    val (badBackground, badText) = (if (dark) PillTone.BAD.dark else PillTone.BAD.light).let { Color(it.first) to Color(it.second) }
    val filled = digit.isNotEmpty()
    // Le vert arrive case après case : 40 ms de décalage.
    val spec = tween<Color>(if (reduceMotion) 0 else 160, delayMillis = if (phase == CodePhase.CONFIRMED && !reduceMotion) index * 40 else 0)
    val border by animateColorAsState(
        when (phase) {
            CodePhase.CONFIRMED -> Nexis.ok
            CodePhase.WRONG -> Nexis.danger
            else -> if (caret) Nexis.brand else if (filled) p.ink else p.edge
        },
        spec, label = "bord",
    )
    val background by animateColorAsState(
        when (phase) {
            CodePhase.CONFIRMED -> okBackground
            CodePhase.WRONG -> badBackground
            else -> p.surface
        },
        spec, label = "fond",
    )
    val ink by animateColorAsState(
        when (phase) {
            CodePhase.CONFIRMED -> okText
            CodePhase.WRONG -> badText
            else -> p.ink
        },
        spec, label = "chiffre",
    )
    val pop = remember { Animatable(1f) }
    LaunchedEffect(digit) {
        if (digit.isNotEmpty() && !reduceMotion) {
            pop.snapTo(0.8f)
            pop.animateTo(1f, NexisMotion.lightSpring())
        }
    }
    val shape = RoundedCornerShape(14.dp)
    val coloured = phase == CodePhase.CONFIRMED || phase == CodePhase.WRONG
    Box(
        Modifier.size(width = 56.dp, height = 64.dp)
            // Contour visible et rebord de 2 dp dessous, comme les cartes et
            // les boutons Nexis (maquette « Nouvel aspect NexisHub »).
            .drawBehind {
                val r = 14.dp.toPx()
                drawRoundRect(
                    if (coloured) border else p.edgeRim, topLeft = Offset(0f, 2.dp.toPx()), size = size,
                    cornerRadius = CornerRadius(r, r),
                )
            }
            .background(background, shape)
            .border(if (caret) 2.dp else 1.5.dp, border, shape),
        contentAlignment = Alignment.Center,
    ) {
        if (filled) {
            Text(digit, style = title(24, color = ink), modifier = Modifier.graphicsLayer { scaleX = pop.value; scaleY = pop.value })
        }
    }
}
