package com.nexishub.app.data

/**
 * Un morceau d'un texte juridique (CGU, conditions des prestataires), pour
 * l'afficher lisiblement dans l'app. Le texte publié reste du texte brut,
 * le même pour tous les canaux (Telegram, WhatsApp, Mini App) : l'app ne fait
 * que reconnaître sa forme, sans rien y changer.
 *
 * - le premier paragraphe écrit tout en majuscules est le titre du document ;
 * - « TITRE I. … » ouvre une partie ;
 * - une ligne seule, courte et sans ponctuation finale (« Article 1. Objet »,
 *   « Préambule ») est un intitulé ;
 * - une ligne qui commence par « - » est un élément de liste ;
 * - le reste est du texte courant, en paragraphes séparés par une ligne vide.
 */
sealed interface LegalBlock {
    val text: String

    data class Title(override val text: String) : LegalBlock
    data class Part(override val text: String) : LegalBlock
    data class Heading(override val text: String) : LegalBlock
    data class Paragraph(override val text: String) : LegalBlock
    data class Item(override val text: String) : LegalBlock
}

private val PART = Regex("""^TITRE\s+[IVXLC]+\b.*""")
private const val HEADING_MAX = 80

fun legalBlocks(text: String): List<LegalBlock> {
    val blocks = mutableListOf<LegalBlock>()
    val chunks = text.replace("\r\n", "\n").split(Regex("""\n[ \t]*\n"""))
    for (chunk in chunks) {
        val lines = chunk.lines().map { it.trim() }.filter { it.isNotEmpty() }
        if (lines.isEmpty()) continue
        if (lines.size == 1) {
            val line = lines.single()
            when {
                blocks.isEmpty() && line.any(Char::isLetter) && line == line.uppercase() -> {
                    blocks += LegalBlock.Title(line); continue
                }
                PART.matches(line) -> { blocks += LegalBlock.Part(line); continue }
                !line.startsWith("- ") && line.length <= HEADING_MAX && line.last() !in ".;:,!?»)" -> {
                    blocks += LegalBlock.Heading(line); continue
                }
            }
        }
        // Texte courant et listes, ligne par ligne : les lignes qui se suivent
        // sans « - » forment un seul paragraphe.
        val paragraph = StringBuilder()
        fun flush() {
            if (paragraph.isNotEmpty()) blocks += LegalBlock.Paragraph(paragraph.toString())
            paragraph.clear()
        }
        for (line in lines) {
            if (line.startsWith("- ")) {
                flush()
                blocks += LegalBlock.Item(line.removePrefix("- ").trim())
            } else {
                if (paragraph.isNotEmpty()) paragraph.append(' ')
                paragraph.append(line)
            }
        }
        flush()
    }
    return blocks
}
