package com.nexishub.app.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.nexishub.app.LocalApp
import com.nexishub.app.data.Money
import com.nexishub.app.data.Quote
import com.nexishub.app.data.QuoteLine
import com.nexishub.app.ui.LocalPalette
import com.nexishub.app.ui.PersonHeader
import com.nexishub.app.ui.body
import com.nexishub.app.ui.nexisCard
import com.nexishub.app.ui.slot
import com.nexishub.app.ui.title

// Devis détaillé : pièces communes

/** Lit la quantité tapée pour une ligne : vide = une seule unité, sinon un
 * nombre positif avec au plus deux décimales (« 2,5 » mètres). Le serveur
 * revérifie. */
object QuantityInput {
    /** Une quantité lisible, en centièmes (250 = 2,5) ; null = champ vide,
     * une unité. */
    data class Parsed(val hundredths: Long?)

    /** null : rien de lisible. */
    fun parse(text: String): Parsed? {
        val clean = text.filterNot { it.isWhitespace() }.replace(',', '.')
        if (clean.isEmpty()) return Parsed(null)
        val parts = clean.split('.')
        if (parts.size !in 1..2 || parts[0].length !in 1..6 || !parts[0].all { it in '0'..'9' }) return null
        var hundredths = parts[0].toLong() * 100
        if (parts.size == 2) {
            val decimals = parts[1]
            if (decimals.length !in 1..2 || !decimals.all { it in '0'..'9' }) return null
            hundredths += decimals.padEnd(2, '0').toLong()
        }
        return if (hundredths > 0) Parsed(hundredths) else null
    }

    fun typed(text: String): String = text.filter { it in '0'..'9' || it == '.' || it == ',' }.take(9)

    /** « 2,5 » en français et en lingala, « 2.5 » en anglais ; sans zéros
     * inutiles. */
    fun text(hundredths: Long, language: String): String {
        val whole = hundredths / 100
        val rest = hundredths % 100
        if (rest == 0L) return whole.toString()
        val decimals = rest.toString().padStart(2, '0').trimEnd('0')
        return "$whole${if (language == "en") "." else ","}$decimals"
    }

    /** Ce que le champ montre pour une quantité déjà envoyée. */
    fun field(hundredths: Long?, language: String): String = hundredths?.let { text(it, language) } ?: ""
}

/** Les lignes d'un devis telles que le serveur les a calculées, puis le
 * total. Rien n'est additionné ici. */
@Composable
fun QuoteLinesList(lines: List<QuoteLine>, total: Money, totalLabel: String? = null, limit: Int? = null) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val shown = limit?.let { lines.take(it) } ?: lines
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        shown.forEach { line ->
            val quantity = line.quantityHundredths?.let { "${QuantityInput.text(it, app.language)} × ${app.money(line.unitPrice)}" }
            Row(
                Modifier.fillMaxWidth().semantics(mergeDescendants = true) {},
                verticalAlignment = Alignment.Top,
            ) {
                Column(Modifier.weight(1f).padding(end = 10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(line.description, style = body(14, color = p.ink))
                    if (quantity != null) Text(quantity, style = body(12, color = p.muted))
                }
                Text(app.money(line.total), style = body(14, FontWeight.SemiBold, p.ink))
            }
        }
        if (shown.size < lines.size) {
            Text(app.plural("quoteMoreLines", lines.size - shown.size), style = body(12, color = p.muted))
        }
        HorizontalDivider(color = p.line)
        val label = totalLabel ?: app.t("quoteTotal")
        Row(
            Modifier.fillMaxWidth().semantics(mergeDescendants = true) { contentDescription = "$label ${app.money(total)}" },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(label, style = body(14, FontWeight.Bold, p.ink), modifier = Modifier.weight(1f))
            Text(app.money(total), style = title(16, color = p.accent))
        }
    }
}

/** Le détail d'un devis reçu : numéro, version, validité, toutes les lignes. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun QuoteDetailSheet(quote: Quote, missionId: Int, onDismiss: () -> Unit) {
    val app = LocalApp.current
    val p = LocalPalette.current
    val state = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = state, containerColor = p.bg) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(app.t("quoteDetailTitle"), style = title(19, color = p.ink), modifier = Modifier.weight(1f))
                TextButton(onClick = onDismiss) { Text(app.t("close"), style = body(15, FontWeight.SemiBold, p.accent)) }
            }
            PersonHeader(quote.initials, quote.avatarColor, quote.providerName, quote.rating, quote.reviews) {}
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                val reference = quote.reference(missionId)
                Text(
                    if (quote.version > 1) app.t("quoteReferenceVersion", "reference" to reference, "version" to quote.version.toString())
                    else app.t("quoteReference", "reference" to reference),
                    style = body(13, FontWeight.SemiBold, p.ink),
                )
                Text(app.slot(quote.slot, capital = true), style = body(13, color = p.muted))
                quote.validUntil?.let { Text(app.t("quoteValidUntil", "when" to app.slot(it)), style = body(13, color = p.muted)) }
            }
            Column(Modifier.fillMaxWidth().nexisCard(p).padding(16.dp)) {
                QuoteLinesList(quote.lines, quote.price)
            }
        }
    }
}
