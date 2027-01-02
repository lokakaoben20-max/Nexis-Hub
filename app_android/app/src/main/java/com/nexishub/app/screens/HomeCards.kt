package com.nexishub.app.screens

import androidx.annotation.DrawableRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.snapping.SnapPosition
import androidx.compose.foundation.gestures.snapping.rememberSnapFlingBehavior
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathOperation
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.nexishub.app.LocalApp
import com.nexishub.app.R
import com.nexishub.app.data.AppFeature
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.Nexis
import com.nexishub.app.ui.NexisPalette
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.body
import com.nexishub.app.ui.title

// Les cartes qui défilent sous le solde (maquette « Associer WhatsApp ou
// Telegram », choix de Ben du 2026-12-30). Elles passent au doigt, jamais
// toutes seules. Sans annonce à montrer, la place disparaît. Pour l'instant,
// seulement les annonces de NexisHub : la carte « associer » et les annonces
// des partenaires attendent le serveur.

enum class HomeCard(
    val titleKey: String,
    val textKey: String,
    val actionKey: String,
    @param:DrawableRes val image: Int,
    val light: Color,
    val dark: Color,
    /** Le texte s'arrête avant l'image. */
    val textWidth: Int,
    /** La boîte à outils laisse la place à « Devenir prestataire ». */
    val imageSize: Int,
) {
    /** Comment l'argent est gardé jusqu'à la fin du travail. */
    SAFE_PAYMENT("cardPayTitle", "cardPayText", "cardPayAction", R.drawable.carte_cadenas, Color(0xFFFFCB52), Color(0xFFE3B045), 142, 140),

    /** Proposer son métier, pour qui n'est pas encore prestataire. */
    TRADE("cardTradeTitle", "cardTradeText", "becomeProvider", R.drawable.carte_outils, Color(0xFFA8E6C4), Color(0xFF82CBA4), 160, 120);

    companion object {
        /** Une annonce ne promet que ce qui marche déjà dans cette app. */
        fun visible(features: Set<AppFeature>, canBecomeProvider: Boolean): List<HomeCard> = buildList {
            if (AppFeature.MONEY in features) add(SAFE_PAYMENT)
            if (AppFeature.PROVIDER in features && canBecomeProvider) add(TRADE)
        }
    }
}

private val CARDS_BLEED = 18.dp
private val CARD_WIDTH = 284.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeCards(cards: List<HomeCard>) {
    val app = LocalApp.current
    val p = LocalPalette.current
    var explaining by remember { mutableStateOf(false) }
    fun open(card: HomeCard) = when (card) {
        HomeCard.SAFE_PAYMENT -> explaining = true
        HomeCard.TRADE -> app.providerCreateRequested = true
    }
    if (cards.size == 1) {
        HomeCardView(cards[0], Modifier.fillMaxWidth()) { open(cards[0]) }
    } else {
        val state = rememberLazyListState(if (app.capture == "home-cards") cards.lastIndex else 0)
        // Au bout de la rangée, la dernière carte ne peut pas revenir au bord
        // gauche : elle compte quand même comme la carte ouverte.
        val current by remember(cards) {
            derivedStateOf {
                val step = state.layoutInfo.visibleItemsInfo.firstOrNull()?.size ?: 0
                when {
                    !state.canScrollForward && state.canScrollBackward -> cards.lastIndex
                    step > 0 && state.firstVisibleItemScrollOffset > step / 2 -> state.firstVisibleItemIndex + 1
                    else -> state.firstVisibleItemIndex
                }
            }
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
            // La rangée va jusqu'aux bords de l'écran, comme les pastilles de services.
            LazyRow(
                modifier = Modifier
                    .layout { measurable, constraints ->
                        val bleed = CARDS_BLEED.roundToPx()
                        val width = constraints.maxWidth + bleed * 2
                        val placeable = measurable.measure(constraints.copy(minWidth = width, maxWidth = width))
                        layout(constraints.maxWidth, placeable.height) { placeable.place(-bleed, 0) }
                    }
                    .semantics { contentDescription = app.t("homeCards") },
                state = state,
                flingBehavior = rememberSnapFlingBehavior(state, SnapPosition.Start),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                contentPadding = PaddingValues(horizontal = CARDS_BLEED),
            ) {
                items(cards, key = { it.name }) { card ->
                    HomeCardView(card, Modifier.width(CARD_WIDTH)) { open(card) }
                }
            }
            // Repère pour l'œil seulement : TalkBack lit les cartes une à une.
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                cards.indices.forEach { index ->
                    Box(
                        Modifier.size(width = if (index == current) 26.dp else 7.dp, height = 7.dp)
                            .background(if (index == current) p.accent else p.line, CircleShape),
                    )
                }
            }
        }
    }
    if (explaining) {
        ModalBottomSheet(onDismissRequest = { explaining = false }, containerColor = p.surface) {
            Column(Modifier.padding(horizontal = 24.dp).padding(bottom = 32.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(app.t("cardPayTitle"), style = title(18, color = p.ink))
                Text(app.t("cardPayDetail"), style = body(16, color = p.ink))
                Text(app.t("cardPayProblem"), style = body(14, color = p.muted))
                PrimaryButton(app.t("ok"), { explaining = false }, Modifier.padding(top = 8.dp))
            }
        }
    }
}

/** Une carte : toute sa surface s'ouvre, le bouton dit ce qui va se passer. */
@Composable
private fun HomeCardView(card: HomeCard, modifier: Modifier, onOpen: () -> Unit) {
    val app = LocalApp.current
    val ground = if (LocalPalette.current == NexisPalette.Dark) card.dark else card.light
    // Textes agrandis par la personne : la carte grandit, et l'image laisse
    // la place aux mots.
    val scale = LocalDensity.current.fontScale
    val large = scale > 1.3f
    Box(
        modifier
            .height(166.dp * scale.coerceAtLeast(1f))
            .clip(RoundedCornerShape(20.dp))
            .drawWithCache {
                val radius = CornerRadius(20.dp.toPx())
                fun rounded(dy: Float) = Path().apply { addRoundRect(RoundRect(Rect(0f, dy, size.width, size.height + dy), radius)) }
                val rim = Path().apply { op(rounded(0f), rounded(-4.dp.toPx()), PathOperation.Difference) }
                onDrawBehind {
                    drawRect(ground, size = Size(size.width, size.height))
                    drawPath(rim, Nexis.navy.copy(alpha = 0.17f))
                }
            }
            .clickable(role = Role.Button, onClick = onOpen),
    ) {
        if (!large) {
            Image(
                painterResource(card.image),
                contentDescription = null,
                modifier = Modifier.align(Alignment.BottomEnd).offset(x = 4.dp).padding(bottom = 4.dp).size(card.imageSize.dp),
            )
        }
        val words = if (large) Modifier.fillMaxWidth() else Modifier.widthIn(max = 172.dp)
        Column(
            Modifier.padding(start = 15.dp, top = 13.dp, end = 15.dp),
            verticalArrangement = Arrangement.spacedBy(3.dp),
        ) {
            Text("NexisHub", style = body(12, FontWeight.SemiBold, Nexis.navy.copy(alpha = 0.78f)), maxLines = 1)
            Text(app.t(card.titleKey), style = title(17, color = Nexis.navy), modifier = words)
            Text(
                app.t(card.textKey),
                style = body(13, FontWeight.Medium, Nexis.navy),
                modifier = if (large) Modifier.fillMaxWidth() else Modifier.widthIn(max = card.textWidth.dp),
            )
        }
        Box(
            Modifier.align(Alignment.BottomStart).padding(start = 14.dp, bottom = 15.dp)
                .heightIn(min = 36.dp).background(Nexis.navy, CircleShape).padding(horizontal = 15.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(app.t(card.actionKey), style = body(14, FontWeight.Bold, Color.White), maxLines = 1)
        }
    }
}
