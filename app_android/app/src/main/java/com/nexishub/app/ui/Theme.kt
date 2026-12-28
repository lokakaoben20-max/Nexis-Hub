package com.nexishub.app.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.nexishub.app.R

/** Identité Nexis (AGENTS.md, choix de Ben du 2026-11-23) : bleu vif
 * #0A63F0, marine #021937, monogramme blanc, Unbounded pour les titres et
 * les montants, Inter pour tout le texte. Mêmes valeurs que
 * app_mobile/lib/ui/theme.dart. */
object Nexis {
    val brand = Color(0xFF0A63F0)
    val navy = Color(0xFF021937)
    val halo = Color(0xFF0A8CFF)
    val gradientStart = Color(0xFF0870EE)
    val gradientEnd = Color(0xFF0350E6)
    val ok = Color(0xFF1E8A4C)
    val danger = Color(0xFFC62828)
    val wait = Color(0xFFB26A00)
    /** Pastille « Nouveau » de la maquette. */
    val newBadge = Color(0xFFE5484D)

    /** Carte du portefeuille de l'espace entreprise : marine, pour qu'on
     * sente qu'on n'est plus dans son compte personnel. */
    val orgGradient = Brush.linearGradient(listOf(Color(0xFF0E3A78), navy))

    val brandGradient = Brush.linearGradient(listOf(gradientStart, gradientEnd))
    val heroGradient = Brush.verticalGradient(listOf(halo, gradientEnd))
}

/** Couleurs qui suivent le thème clair ou sombre (NexisPalette de Flutter). */
@Immutable
data class NexisPalette(
    val bg: Color,
    val surface: Color,
    val ink: Color,
    val muted: Color,
    val line: Color,
    val soft: Color,
    val softInk: Color,
    /** Bleu lisible sur le fond du thème. */
    val accent: Color,
    /** Bord des carrés de pictogrammes. */
    val tileLine: Color,
) {
    /** Gris des boutons secondaires et des tuiles (style Winix). */
    val grey: Color get() = if (bg == Color(0xFF0B1220)) Color(0xFF1C273C) else Color(0xFFF0F1F4)

    /** Contour fin mais visible des cartes et des boutons blancs, et le
     * rebord un peu plus foncé dessous (choix de Ben du 2026-12-25,
     * maquette « Nouvel aspect NexisHub »). */
    val edge: Color get() = if (bg == Color(0xFF0B1220)) Color(0xFF3A4C6B) else Color(0xFFB8C2D1)
    val edgeRim: Color get() = if (bg == Color(0xFF0B1220)) Color(0xFF2C3B57) else Color(0xFFA3AFC2)

    companion object {
        val Light = NexisPalette(
            bg = Color(0xFFFAFAFD), surface = Color.White, ink = Nexis.navy,
            muted = Color(0xFF6F7584), line = Color(0xFFD5DBE5), soft = Color(0xFFE8F0FE),
            softInk = Nexis.brand, accent = Nexis.brand, tileLine = Color(0xFFDCE4F2),
        )
        val Dark = NexisPalette(
            bg = Color(0xFF0B1220), surface = Color(0xFF121E33), ink = Color(0xFFEAF0FA),
            muted = Color(0xFF8F9BB0), line = Color(0xFF2A3A57), soft = Color(0xFF1A2B4D),
            softInk = Color(0xFF8DB4FF), accent = Color(0xFF5B8CFF), tileLine = Color(0xFF22314B),
        )
    }
}

val LocalPalette = staticCompositionLocalOf { NexisPalette.Light }

/** Vrai dans l'espace entreprise : barres, carrés d'action, boutons et icônes
 * prennent le marine du portefeuille de l'entreprise (choix de Ben du
 * 2026-12-23, maquette « Changements NexisHub »). */
val LocalOrgSpace = androidx.compose.runtime.compositionLocalOf { false }

/** Unbounded et Inter sont des polices variables : chaque graisse pose la
 * valeur de son axe « wght », comme l'app Flutter (fontVariations). */
@OptIn(ExperimentalTextApi::class)
private fun variable(res: Int, vararg weights: Int): FontFamily = FontFamily(
    weights.map { w ->
        Font(res, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w)))
    },
)

val Unbounded = variable(R.font.unbounded, 400, 500, 600, 700)
// Le style Winix garde les polices de la charte (choix de Ben du 2026-12-25).
val Inter = variable(R.font.inter, 400, 500, 600, 700, 800)

/** Raccourcis de la charte : `title` en Unbounded, `body` en Inter. */
fun title(size: Int, weight: FontWeight = FontWeight.SemiBold, color: Color = Color.Unspecified) =
    TextStyle(fontFamily = Nunito, fontWeight = titleWeight(weight), fontSize = size.sp, lineHeight = (size * 1.2).sp, color = color)

fun body(size: Int, weight: FontWeight = FontWeight.Normal, color: Color = Color.Unspecified) =
    TextStyle(fontFamily = Inter, fontWeight = weight, fontSize = size.sp, lineHeight = (size * 1.4).sp, color = color)

private val typography = Typography().let { base ->
    base.copy(
        displayLarge = base.displayLarge.copy(fontFamily = Nunito, fontWeight = FontWeight.ExtraBold),
        displayMedium = base.displayMedium.copy(fontFamily = Nunito, fontWeight = FontWeight.ExtraBold),
        displaySmall = base.displaySmall.copy(fontFamily = Nunito, fontWeight = FontWeight.ExtraBold),
        headlineLarge = base.headlineLarge.copy(fontFamily = Nunito, fontWeight = FontWeight.ExtraBold),
        headlineMedium = base.headlineMedium.copy(fontFamily = Nunito, fontWeight = FontWeight.ExtraBold),
        headlineSmall = base.headlineSmall.copy(fontFamily = Nunito, fontWeight = FontWeight.ExtraBold),
        titleLarge = base.titleLarge.copy(fontFamily = Nunito, fontWeight = FontWeight.ExtraBold),
        titleMedium = base.titleMedium.copy(fontFamily = Inter, fontWeight = FontWeight.SemiBold),
        titleSmall = base.titleSmall.copy(fontFamily = Inter, fontWeight = FontWeight.SemiBold),
        bodyLarge = base.bodyLarge.copy(fontFamily = Inter),
        bodyMedium = base.bodyMedium.copy(fontFamily = Inter),
        bodySmall = base.bodySmall.copy(fontFamily = Inter),
        labelLarge = base.labelLarge.copy(fontFamily = Inter, fontWeight = FontWeight.SemiBold),
        labelMedium = base.labelMedium.copy(fontFamily = Inter, fontWeight = FontWeight.Medium),
        labelSmall = base.labelSmall.copy(fontFamily = Inter, fontWeight = FontWeight.Medium),
    )
}

private val shapes = Shapes(
    // Champs de saisie aux coins de 14, comme les maquettes Nexis.
    extraSmall = RoundedCornerShape(14.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(22.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

@Composable
fun NexisTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val palette = if (dark) NexisPalette.Dark else NexisPalette.Light
    val colors = if (dark) {
        darkColorScheme(
            primary = palette.accent, onPrimary = Color.White,
            primaryContainer = palette.soft, onPrimaryContainer = palette.softInk,
            secondaryContainer = palette.soft, onSecondaryContainer = palette.softInk,
            background = palette.bg, onBackground = palette.ink,
            surface = palette.bg, onSurface = palette.ink,
            surfaceContainerLowest = palette.surface, surfaceContainerLow = palette.surface,
            surfaceContainer = palette.surface, surfaceContainerHigh = palette.surface,
            onSurfaceVariant = palette.muted, outline = palette.line, outlineVariant = palette.line,
            error = Color(0xFFFF8A80),
        )
    } else {
        lightColorScheme(
            primary = Nexis.brand, onPrimary = Color.White,
            primaryContainer = palette.soft, onPrimaryContainer = palette.softInk,
            secondaryContainer = palette.soft, onSecondaryContainer = palette.softInk,
            background = palette.bg, onBackground = palette.ink,
            surface = palette.bg, onSurface = palette.ink,
            surfaceContainerLowest = palette.surface, surfaceContainerLow = palette.surface,
            surfaceContainer = palette.surface, surfaceContainerHigh = palette.surface,
            onSurfaceVariant = palette.muted, outline = palette.line, outlineVariant = palette.line,
            error = Nexis.danger,
        )
    }
    androidx.compose.runtime.CompositionLocalProvider(LocalPalette provides palette) {
        MaterialTheme(colorScheme = colors, typography = typography, shapes = shapes, content = content)
    }
}

/** Les icônes de la barre d'état (l'heure, le réseau, la batterie) en blanc
 * (`light` vrai) ou en marine, tant que cet écran est montré ; l'écran
 * suivant reprend le réglage d'avant. L'espace entreprise est marine jusqu'en
 * haut de l'écran (plainte de Ben du 2026-12-24 : la barre paraissait coupée
 * en deux couleurs). */
@androidx.compose.runtime.Composable
fun StatusBarIcons(light: Boolean) {
    val view = androidx.compose.ui.platform.LocalView.current
    if (view.isInEditMode) return
    androidx.compose.runtime.DisposableEffect(light) {
        var context = view.context
        while (context is android.content.ContextWrapper && context !is android.app.Activity) context = context.baseContext
        val window = (context as? android.app.Activity)?.window
        if (window == null) {
            onDispose { }
        } else {
            val controller = androidx.core.view.WindowCompat.getInsetsController(window, view)
            val before = controller.isAppearanceLightStatusBars
            controller.isAppearanceLightStatusBars = !light
            onDispose { controller.isAppearanceLightStatusBars = before }
        }
    }
}

/** Les icônes de la barre de navigation du téléphone (tout en bas) en blanc
 * (`light` vrai) tant que cet écran est montré, sur la barre d'onglets marine
 * de l'espace entreprise. */
@androidx.compose.runtime.Composable
fun NavigationBarIcons(light: Boolean) {
    val view = androidx.compose.ui.platform.LocalView.current
    if (view.isInEditMode) return
    androidx.compose.runtime.DisposableEffect(light) {
        var context = view.context
        while (context is android.content.ContextWrapper && context !is android.app.Activity) context = context.baseContext
        val window = (context as? android.app.Activity)?.window
        if (window == null) {
            onDispose { }
        } else {
            val controller = androidx.core.view.WindowCompat.getInsetsController(window, view)
            val before = controller.isAppearanceLightNavigationBars
            controller.isAppearanceLightNavigationBars = !light
            onDispose { controller.isAppearanceLightNavigationBars = before }
        }
    }
}
