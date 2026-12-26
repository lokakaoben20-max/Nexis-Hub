package com.nexishub.app.ui

import android.os.SystemClock
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.spring
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.indication
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.material3.ripple
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Barre d'onglets de Nexis (choix de Ben du 2026-12-26, maquette
 * « Onglets NexisHub animés ») : une barre plate tout en bas, la même que sur
 * iPhone, sans pastille. Un onglet fermé est un contour gris épais et arrondi ;
 * l'onglet ouvert prend la même forme, pleine, en marine (blanc la nuit), avec
 * un détail qui n'apparaît qu'à ce moment : l'ouverture ronde de la maison, la
 * coche sur les cartes de mission, le rabat plein du portefeuille, la cravate
 * du profil. L'icône fait un petit rebond quand on l'ouvre ; avec « Supprimer
 * les animations », rien ne bouge. Même barre sur iPhone
 * (app_ios/NexisHub/Design/Onglets.swift), mêmes tracés. */
enum class Onglet(internal val ferme: List<Couche>, internal val ouvert: List<Couche>) {
    ACCUEIL(ACCUEIL_OFF, ACCUEIL_ON),
    MISSIONS(MISSIONS_OFF, MISSIONS_ON),
    PORTEFEUILLE(PORTEFEUILLE_OFF, PORTEFEUILLE_ON),
    PROFIL(PROFIL_OFF, PROFIL_ON),
}

/** Un calque d'icône d'onglet, sur la grille 24 × 24 (0 = départ, 1 = ligne,
 * 2 = courbe, 3 = fermeture). `largeur` : épaisseur du trait, en unités de la grille. */
internal class Couche(val genre: Genre, val largeur: Float, data: FloatArray) {
    val path: Path = trace(data).apply { fillType = PathFillType.NonZero }
}

internal enum class Genre {
    /** Rempli de la couleur de l'onglet. */
    PLEIN,
    /** Rempli d'un ton clair de la couleur (la carte de derrière). */
    PALE,
    /** Un trait arrondi de la couleur. */
    TRAIT,
    /** Évidé : laisse voir la barre derrière. */
    CREUX,
    /** Un trait évidé, qui sépare deux parties. */
    CREUX_TRAIT,
}

// Tracés repris de la maquette validée, fermés (OFF) puis ouverts (ON).
private val ACCUEIL_OFF = listOf(
    Couche(Genre.TRAIT, 2.6f, floatArrayOf(0f, 4.2f, 11.6f, 2f, 4.2f, 10.4f, 4.7f, 9.5f, 5.6f, 8.8f, 1f, 10.2f, 5.2f, 2f, 11.3f, 4.3f, 12.7f, 4.3f, 13.8f, 5.2f, 1f, 18.4f, 8.8f, 2f, 19.3f, 9.5f, 19.8f, 10.4f, 19.8f, 11.6f, 1f, 19.8f, 16.6f, 2f, 19.8f, 18.9f, 18.6f, 20.2f, 16.4f, 20.2f, 1f, 7.6f, 20.2f, 2f, 5.4f, 20.2f, 4.2f, 18.9f, 4.2f, 16.6f, 3f)),
)
private val ACCUEIL_ON = listOf(
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 4.2f, 11.6f, 2f, 4.2f, 10.4f, 4.7f, 9.5f, 5.6f, 8.8f, 1f, 10.2f, 5.2f, 2f, 11.3f, 4.3f, 12.7f, 4.3f, 13.8f, 5.2f, 1f, 18.4f, 8.8f, 2f, 19.3f, 9.5f, 19.8f, 10.4f, 19.8f, 11.6f, 1f, 19.8f, 16.6f, 2f, 19.8f, 18.9f, 18.6f, 20.2f, 16.4f, 20.2f, 1f, 7.6f, 20.2f, 2f, 5.4f, 20.2f, 4.2f, 18.9f, 4.2f, 16.6f, 3f)),
    Couche(Genre.CREUX, 0f, floatArrayOf(0f, 9.7f, 16.9f, 1f, 9.7f, 15.2f, 2f, 9.7f, 13.9f, 10.7f, 12.9f, 12f, 12.9f, 2f, 13.3f, 12.9f, 14.3f, 13.9f, 14.3f, 15.2f, 1f, 14.3f, 16.9f, 2f, 14.3f, 17.4f, 13.9f, 17.8f, 13.4f, 17.8f, 1f, 10.6f, 17.8f, 2f, 10.1f, 17.8f, 9.7f, 17.4f, 9.7f, 16.9f, 3f)),
)
private val MISSIONS_OFF = listOf(
    Couche(Genre.TRAIT, 2.6f, floatArrayOf(0f, 4.899f, 5.827f, 1f, 8.797f, 4.927f, 2f, 10.615f, 4.507f, 11.735f, 5.206f, 12.155f, 7.025f, 1f, 13.999f, 15.015f, 2f, 14.419f, 16.834f, 13.72f, 17.953f, 11.901f, 18.373f, 1f, 8.003f, 19.273f, 2f, 6.185f, 19.693f, 5.065f, 18.994f, 4.645f, 17.175f, 1f, 2.801f, 9.185f, 2f, 2.381f, 7.366f, 3.08f, 6.247f, 4.899f, 5.827f, 3f)),
    Couche(Genre.CREUX, 0f, floatArrayOf(0f, 14.596f, 4.115f, 1f, 18.688f, 5.059f, 2f, 20.572f, 5.494f, 21.297f, 6.654f, 20.862f, 8.538f, 1f, 18.882f, 17.112f, 2f, 18.447f, 18.996f, 17.288f, 19.72f, 15.404f, 19.285f, 1f, 11.312f, 18.341f, 2f, 9.428f, 17.906f, 8.703f, 16.746f, 9.138f, 14.862f, 1f, 11.118f, 6.288f, 2f, 11.553f, 4.404f, 12.712f, 3.68f, 14.596f, 4.115f, 3f)),
    Couche(Genre.TRAIT, 2.6f, floatArrayOf(0f, 14.596f, 4.115f, 1f, 18.688f, 5.059f, 2f, 20.572f, 5.494f, 21.297f, 6.654f, 20.862f, 8.538f, 1f, 18.882f, 17.112f, 2f, 18.447f, 18.996f, 17.288f, 19.72f, 15.404f, 19.285f, 1f, 11.312f, 18.341f, 2f, 9.428f, 17.906f, 8.703f, 16.746f, 9.138f, 14.862f, 1f, 11.118f, 6.288f, 2f, 11.553f, 4.404f, 12.712f, 3.68f, 14.596f, 4.115f, 3f)),
)
private val MISSIONS_ON = listOf(
    Couche(Genre.PALE, 0f, floatArrayOf(0f, 4.189f, 5.209f, 1f, 8.476f, 4.22f, 2f, 10.477f, 3.758f, 11.708f, 4.527f, 12.17f, 6.528f, 1f, 14.199f, 15.317f, 2f, 14.661f, 17.317f, 13.892f, 18.549f, 11.891f, 19.011f, 1f, 7.604f, 20f, 2f, 5.603f, 20.462f, 4.372f, 19.693f, 3.91f, 17.692f, 1f, 1.881f, 8.903f, 2f, 1.419f, 6.903f, 2.188f, 5.671f, 4.189f, 5.209f, 3f)),
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 14.856f, 3.326f, 1f, 19.357f, 4.365f, 2f, 21.429f, 4.844f, 22.226f, 6.119f, 21.748f, 8.191f, 1f, 19.57f, 17.623f, 2f, 19.092f, 19.695f, 17.817f, 20.492f, 15.744f, 20.014f, 1f, 11.243f, 18.975f, 2f, 9.171f, 18.496f, 8.374f, 17.221f, 8.852f, 15.149f, 1f, 11.03f, 5.717f, 2f, 11.508f, 3.645f, 12.783f, 2.848f, 14.856f, 3.326f, 3f)),
    Couche(Genre.CREUX_TRAIT, 1.76f, floatArrayOf(0f, 14.856f, 3.326f, 1f, 19.357f, 4.365f, 2f, 21.429f, 4.844f, 22.226f, 6.119f, 21.748f, 8.191f, 1f, 19.57f, 17.623f, 2f, 19.092f, 19.695f, 17.817f, 20.492f, 15.744f, 20.014f, 1f, 11.243f, 18.975f, 2f, 9.171f, 18.496f, 8.374f, 17.221f, 8.852f, 15.149f, 1f, 11.03f, 5.717f, 2f, 11.508f, 3.645f, 12.783f, 2.848f, 14.856f, 3.326f, 3f)),
    Couche(Genre.CREUX_TRAIT, 2.64f, floatArrayOf(0f, 12.39f, 11.563f, 1f, 14.038f, 14.201f, 1f, 18.887f, 10.805f)),
)
private val PORTEFEUILLE_OFF = listOf(
    Couche(Genre.TRAIT, 2.2f, floatArrayOf(0f, 6.4f, 7.6f, 1f, 6.4f, 7.4f, 2f, 6.4f, 5.667f, 7.267f, 4.8f, 9f, 4.8f, 1f, 18.6f, 4.8f, 2f, 20.333f, 4.8f, 21.2f, 5.667f, 21.2f, 7.4f, 1f, 21.2f, 10.4f)),
    Couche(Genre.CREUX_TRAIT, 5f, floatArrayOf(0f, 5.6f, 8.4f, 1f, 14.8f, 8.4f, 2f, 16.8f, 8.4f, 17.8f, 9.4f, 17.8f, 11.4f, 1f, 17.8f, 17.4f, 2f, 17.8f, 19.4f, 16.8f, 20.4f, 14.8f, 20.4f, 1f, 5.6f, 20.4f, 2f, 3.6f, 20.4f, 2.6f, 19.4f, 2.6f, 17.4f, 1f, 2.6f, 11.4f, 2f, 2.6f, 9.4f, 3.6f, 8.4f, 5.6f, 8.4f, 3f)),
    Couche(Genre.CREUX, 0f, floatArrayOf(0f, 5.6f, 8.4f, 1f, 14.8f, 8.4f, 2f, 16.8f, 8.4f, 17.8f, 9.4f, 17.8f, 11.4f, 1f, 17.8f, 17.4f, 2f, 17.8f, 19.4f, 16.8f, 20.4f, 14.8f, 20.4f, 1f, 5.6f, 20.4f, 2f, 3.6f, 20.4f, 2.6f, 19.4f, 2.6f, 17.4f, 1f, 2.6f, 11.4f, 2f, 2.6f, 9.4f, 3.6f, 8.4f, 5.6f, 8.4f, 3f)),
    Couche(Genre.TRAIT, 2.2f, floatArrayOf(0f, 5.6f, 8.4f, 1f, 14.8f, 8.4f, 2f, 16.8f, 8.4f, 17.8f, 9.4f, 17.8f, 11.4f, 1f, 17.8f, 17.4f, 2f, 17.8f, 19.4f, 16.8f, 20.4f, 14.8f, 20.4f, 1f, 5.6f, 20.4f, 2f, 3.6f, 20.4f, 2.6f, 19.4f, 2.6f, 17.4f, 1f, 2.6f, 11.4f, 2f, 2.6f, 9.4f, 3.6f, 8.4f, 5.6f, 8.4f, 3f)),
    Couche(Genre.CREUX_TRAIT, 4.6f, floatArrayOf(0f, 15.4f, 11.4f, 1f, 19.6f, 11.4f, 2f, 20.667f, 11.4f, 21.2f, 11.933f, 21.2f, 13f, 1f, 21.2f, 15f, 2f, 21.2f, 16.067f, 20.667f, 16.6f, 19.6f, 16.6f, 1f, 15.4f, 16.6f, 2f, 13.667f, 16.6f, 12.8f, 15.733f, 12.8f, 14f, 2f, 12.8f, 12.267f, 13.667f, 11.4f, 15.4f, 11.4f, 3f)),
    Couche(Genre.CREUX, 0f, floatArrayOf(0f, 15.4f, 11.4f, 1f, 19.6f, 11.4f, 2f, 20.667f, 11.4f, 21.2f, 11.933f, 21.2f, 13f, 1f, 21.2f, 15f, 2f, 21.2f, 16.067f, 20.667f, 16.6f, 19.6f, 16.6f, 1f, 15.4f, 16.6f, 2f, 13.667f, 16.6f, 12.8f, 15.733f, 12.8f, 14f, 2f, 12.8f, 12.267f, 13.667f, 11.4f, 15.4f, 11.4f, 3f)),
    Couche(Genre.TRAIT, 2.2f, floatArrayOf(0f, 15.4f, 11.4f, 1f, 19.6f, 11.4f, 2f, 20.667f, 11.4f, 21.2f, 11.933f, 21.2f, 13f, 1f, 21.2f, 15f, 2f, 21.2f, 16.067f, 20.667f, 16.6f, 19.6f, 16.6f, 1f, 15.4f, 16.6f, 2f, 13.667f, 16.6f, 12.8f, 15.733f, 12.8f, 14f, 2f, 12.8f, 12.267f, 13.667f, 11.4f, 15.4f, 11.4f, 3f)),
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 15.6f, 12.9f, 2f, 16.208f, 12.9f, 16.7f, 13.392f, 16.7f, 14f, 2f, 16.7f, 14.608f, 16.208f, 15.1f, 15.6f, 15.1f, 2f, 14.992f, 15.1f, 14.5f, 14.608f, 14.5f, 14f, 2f, 14.5f, 13.392f, 14.992f, 12.9f, 15.6f, 12.9f, 3f)),
)
private val PORTEFEUILLE_ON = listOf(
    Couche(Genre.TRAIT, 2.2f, floatArrayOf(0f, 6.4f, 7.6f, 1f, 6.4f, 7.4f, 2f, 6.4f, 5.667f, 7.267f, 4.8f, 9f, 4.8f, 1f, 18.6f, 4.8f, 2f, 20.333f, 4.8f, 21.2f, 5.667f, 21.2f, 7.4f, 1f, 21.2f, 10.4f)),
    Couche(Genre.CREUX_TRAIT, 3f, floatArrayOf(0f, 5.6f, 8.4f, 1f, 14.8f, 8.4f, 2f, 16.8f, 8.4f, 17.8f, 9.4f, 17.8f, 11.4f, 1f, 17.8f, 17.4f, 2f, 17.8f, 19.4f, 16.8f, 20.4f, 14.8f, 20.4f, 1f, 5.6f, 20.4f, 2f, 3.6f, 20.4f, 2.6f, 19.4f, 2.6f, 17.4f, 1f, 2.6f, 11.4f, 2f, 2.6f, 9.4f, 3.6f, 8.4f, 5.6f, 8.4f, 3f)),
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 5.6f, 8.4f, 1f, 14.8f, 8.4f, 2f, 16.8f, 8.4f, 17.8f, 9.4f, 17.8f, 11.4f, 1f, 17.8f, 17.4f, 2f, 17.8f, 19.4f, 16.8f, 20.4f, 14.8f, 20.4f, 1f, 5.6f, 20.4f, 2f, 3.6f, 20.4f, 2.6f, 19.4f, 2.6f, 17.4f, 1f, 2.6f, 11.4f, 2f, 2.6f, 9.4f, 3.6f, 8.4f, 5.6f, 8.4f, 3f)),
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 15.4f, 11.4f, 1f, 19.6f, 11.4f, 2f, 20.667f, 11.4f, 21.2f, 11.933f, 21.2f, 13f, 1f, 21.2f, 15f, 2f, 21.2f, 16.067f, 20.667f, 16.6f, 19.6f, 16.6f, 1f, 15.4f, 16.6f, 2f, 13.667f, 16.6f, 12.8f, 15.733f, 12.8f, 14f, 2f, 12.8f, 12.267f, 13.667f, 11.4f, 15.4f, 11.4f, 3f)),
    Couche(Genre.CREUX_TRAIT, 1.6f, floatArrayOf(0f, 15.4f, 11.4f, 1f, 19.6f, 11.4f, 2f, 20.667f, 11.4f, 21.2f, 11.933f, 21.2f, 13f, 1f, 21.2f, 15f, 2f, 21.2f, 16.067f, 20.667f, 16.6f, 19.6f, 16.6f, 1f, 15.4f, 16.6f, 2f, 13.667f, 16.6f, 12.8f, 15.733f, 12.8f, 14f, 2f, 12.8f, 12.267f, 13.667f, 11.4f, 15.4f, 11.4f, 3f)),
    Couche(Genre.CREUX, 0f, floatArrayOf(0f, 15.6f, 12.9f, 2f, 16.208f, 12.9f, 16.7f, 13.392f, 16.7f, 14f, 2f, 16.7f, 14.608f, 16.208f, 15.1f, 15.6f, 15.1f, 2f, 14.992f, 15.1f, 14.5f, 14.608f, 14.5f, 14f, 2f, 14.5f, 13.392f, 14.992f, 12.9f, 15.6f, 12.9f, 3f)),
)
private val PROFIL_OFF = listOf(
    Couche(Genre.TRAIT, 2.6f, floatArrayOf(0f, 12f, 3.3f, 2f, 14.154f, 3.3f, 15.9f, 5.046f, 15.9f, 7.2f, 2f, 15.9f, 9.354f, 14.154f, 11.1f, 12f, 11.1f, 2f, 9.846f, 11.1f, 8.1f, 9.354f, 8.1f, 7.2f, 2f, 8.1f, 5.046f, 9.846f, 3.3f, 12f, 3.3f, 3f)),
    Couche(Genre.TRAIT, 2.6f, floatArrayOf(0f, 4f, 19.4f, 2f, 4.133f, 15.4f, 5.933f, 13.4f, 9.4f, 13.4f, 1f, 14.6f, 13.4f, 2f, 18.067f, 13.4f, 19.867f, 15.4f, 20f, 19.4f, 2f, 20f, 19.933f, 19.733f, 20.2f, 19.2f, 20.2f, 1f, 4.8f, 20.2f, 2f, 4.267f, 20.2f, 4f, 19.933f, 4f, 19.4f, 3f)),
)
private val PROFIL_ON = listOf(
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 12f, 2.6f, 2f, 14.43f, 2.6f, 16.4f, 4.57f, 16.4f, 7f, 2f, 16.4f, 9.43f, 14.43f, 11.4f, 12f, 11.4f, 2f, 9.57f, 11.4f, 7.6f, 9.43f, 7.6f, 7f, 2f, 7.6f, 4.57f, 9.57f, 2.6f, 12f, 2.6f, 3f)),
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 3.2f, 19.4f, 2f, 3.333f, 15.533f, 5.2f, 13.2f, 8.8f, 12.4f, 1f, 15.2f, 12.4f, 2f, 18.8f, 13.2f, 20.667f, 15.533f, 20.8f, 19.4f, 2f, 20.8f, 20.333f, 20.333f, 20.8f, 19.4f, 20.8f, 1f, 4.6f, 20.8f, 2f, 3.667f, 20.8f, 3.2f, 20.333f, 3.2f, 19.4f, 3f)),
    Couche(Genre.CREUX, 0f, floatArrayOf(0f, 9f, 12.4f, 1f, 12f, 20.4f, 1f, 15f, 12.4f, 3f)),
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 11f, 12.9f, 1f, 13f, 12.9f, 1f, 12.7f, 14.3f, 1f, 11.3f, 14.3f, 3f)),
    Couche(Genre.PLEIN, 0f, floatArrayOf(0f, 11.3f, 14.8f, 1f, 12.7f, 14.8f, 1f, 13.2f, 18.4f, 1f, 12f, 19.8f, 1f, 10.8f, 18.4f, 3f)),
)

/** Un onglet montré : sa place dans la navigation, son nom, son icône. */
data class OngletItem(val index: Int, val label: String, val onglet: Onglet)

@Composable
fun NexisBarreOnglets(
    items: List<OngletItem>,
    selected: Int,
    /** Espace entreprise : la barre prend le marine de la barre du haut, les
     * icônes en blanc et l'onglet ouvert en blanc avec un petit trait dessous
     * (choix de Ben du 2026-12-24, maquette « Barre du bas marine NexisHub »). */
    navy: Boolean = false,
    /** Le trait fin en haut. Faux quand la barre est posée dans un bloc qui a
     * déjà son trait (le bloc « Demander un service » et onglets). */
    topLine: Boolean = true,
    /** Deux touchers rapides sur un onglet (le Profil ouvre « Changer de profil »). */
    onDoubleTap: (Int) -> Unit = {},
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    val p = LocalPalette.current
    // L'onglet ouvert en marine plein (blanc la nuit et sur la barre marine).
    val onColor = if (navy) Color.White else p.ink
    val offColor = if (navy) Color.White.copy(alpha = 0.62f) else p.muted
    if (navy) NavigationBarIcons(light = true)
    var lastTap by remember { mutableStateOf(-1 to 0L) }
    // Un petit tic quand on change d'onglet (pas quand on retouche l'onglet ouvert).
    TickOnChange(selected)
    Column(modifier.fillMaxWidth().then(if (navy) Modifier.background(Nexis.orgGradient) else Modifier.background(p.surface))) {
        if (!navy && topLine) HorizontalDivider(thickness = 0.5.dp, color = p.line)
        Row(
            Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 16.dp, vertical = 6.dp).height(66.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            items.forEach { item ->
                val on = item.index == selected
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
                        Modifier.matchParentSize().padding(vertical = 3.dp)
                            .clip(RoundedCornerShape(16.dp)).indication(press, ripple()),
                    )
                    Column(
                        Modifier.fillMaxSize(),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(7.dp, Alignment.CenterVertically),
                    ) {
                        val couleur = if (on) onColor else offColor
                        OngletIcone(item.onglet, on, couleur)
                        Text(
                            item.label,
                            style = body(12, if (on) FontWeight.SemiBold else FontWeight.Medium, couleur).copy(fontSize = 11.5.sp),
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

/** L'icône d'un onglet, fermée ou ouverte, avec un petit rebond à l'ouverture. */
@Composable
fun OngletIcone(onglet: Onglet, on: Boolean, couleur: Color) {
    val reduceMotion = rememberReduceMotion()
    val pop = remember { Animatable(1f) }
    LaunchedEffect(on) {
        if (on && !reduceMotion) {
            pop.snapTo(0.78f)
            pop.animateTo(1.12f, spring(stiffness = Spring.StiffnessMedium))
            pop.animateTo(1f, spring(dampingRatio = Spring.DampingRatioMediumBouncy))
        } else {
            pop.snapTo(1f)
        }
    }
    val couches = if (on) onglet.ouvert else onglet.ferme
    Canvas(
        Modifier.size(28.dp).graphicsLayer {
            scaleX = pop.value
            scaleY = pop.value
            compositingStrategy = CompositingStrategy.Offscreen
        },
    ) {
        val k = size.width / 24f
        scale(k, k, pivot = Offset.Zero) {
            couches.forEach { c ->
                val trait = Stroke(width = c.largeur, cap = StrokeCap.Round, join = StrokeJoin.Round)
                when (c.genre) {
                    Genre.PLEIN -> drawPath(c.path, couleur)
                    Genre.PALE -> drawPath(c.path, couleur.copy(alpha = couleur.alpha * 0.38f))
                    Genre.TRAIT -> drawPath(c.path, couleur, style = trait)
                    Genre.CREUX -> drawPath(c.path, Color.Black, blendMode = BlendMode.Clear)
                    Genre.CREUX_TRAIT -> drawPath(c.path, Color.Black, style = trait, blendMode = BlendMode.Clear)
                }
            }
        }
    }
}
