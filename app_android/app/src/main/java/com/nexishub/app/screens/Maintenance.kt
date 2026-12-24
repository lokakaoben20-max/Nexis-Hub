package com.nexishub.app.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.nexishub.app.LocalApp
import com.nexishub.app.ui.Illustration
import com.nexishub.app.ui.IllustrationImage
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.PrimaryButton
import com.nexishub.app.ui.body
import com.nexishub.app.ui.title
import kotlinx.coroutines.launch

/** « Maintenance en cours » : NexisHub est en maintenance (interrupteur
 * « service » de l'équipe). Couvre l'app tant que le serveur le dit ;
 * « Réessayer » relit l'état du service. */
@Composable
fun MaintenanceScreen() {
    val app = LocalApp.current
    val p = LocalPalette.current
    val scope = rememberCoroutineScope()
    var checking by remember { mutableStateOf(false) }
    Column(
        Modifier.fillMaxSize().background(p.bg).blockTouches().safeDrawingPadding().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Spacer(Modifier.weight(1f))
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
            IllustrationImage(Illustration.MAINTENANCE, 220.dp)
            Text(
                app.t("maintenanceTitle"), style = title(22, color = p.ink), textAlign = TextAlign.Center,
                modifier = Modifier.semantics { heading() },
            )
            Text(app.t("maintenanceText"), style = body(15, color = p.muted), textAlign = TextAlign.Center)
        }
        Spacer(Modifier.weight(1f))
        PrimaryButton(app.t("retry"), {
            scope.launch {
                checking = true
                try {
                    app.checkService()
                } finally {
                    checking = false
                }
            }
        }, loading = checking)
    }
}

/** Bandeau des écrans d'argent pendant la maintenance : du texte seul, sans
 * illustration, et l'écran reste lisible dessous. */
@Composable
fun MaintenanceBanner() {
    val app = LocalApp.current
    val p = LocalPalette.current
    Row(
        Modifier.fillMaxWidth().background(p.soft).statusBarsPadding().padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Rounded.Build, contentDescription = null, tint = p.softInk, modifier = Modifier.size(20.dp))
        Text(app.t("maintenanceBanner"), style = body(14, color = p.ink), modifier = Modifier.weight(1f))
    }
}

/** Écran d'argent (portefeuille, devis, paiement, litige, retrait) : pendant
 * la maintenance, il reste à sa place avec un bandeau, jamais sous l'écran
 * illustré « Maintenance en cours ». */
@Composable
fun MoneyScreen(content: @Composable () -> Unit) {
    val app = LocalApp.current
    DisposableEffect(Unit) {
        app.moneyScreenAppeared()
        onDispose { app.moneyScreenGone() }
    }
    Column(Modifier.fillMaxSize()) {
        if (app.maintenance) MaintenanceBanner()
        // Le bandeau prend déjà la barre d'état : l'écran ne la laisse pas une
        // seconde fois en haut.
        val insets = if (app.maintenance) Modifier.consumeWindowInsets(WindowInsets.statusBars) else Modifier
        Box(Modifier.weight(1f).then(insets)) { content() }
    }
}
