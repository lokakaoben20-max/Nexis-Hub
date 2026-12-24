package com.nexishub.app

import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.LegalBlock
import com.nexishub.app.data.LegalDocumentKey
import com.nexishub.app.data.legalBlocks
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class LegalBlocksTest {
    @Test
    fun recognisesTitlePartsArticlesParagraphsAndLists() {
        val text = """
            CONDITIONS GÉNÉRALES

            Préambule

            NexisHub met en relation
            des clients et des prestataires.

            TITRE I. DISPOSITIONS GÉNÉRALES

            Article 1. Objet

            Il est notamment interdit de
            - mentir ;
            - tricher.
        """.trimIndent()
        assertEquals(
            listOf(
                LegalBlock.Title("CONDITIONS GÉNÉRALES"),
                LegalBlock.Heading("Préambule"),
                LegalBlock.Paragraph("NexisHub met en relation des clients et des prestataires."),
                LegalBlock.Part("TITRE I. DISPOSITIONS GÉNÉRALES"),
                LegalBlock.Heading("Article 1. Objet"),
                LegalBlock.Paragraph("Il est notamment interdit de"),
                LegalBlock.Item("mentir ;"),
                LegalBlock.Item("tricher."),
            ),
            legalBlocks(text),
        )
    }

    @Test
    fun aShortSentenceStaysAParagraphAndNothingIsLost() {
        val text = "Texte.\r\n\r\nUne phrase courte.\n\n\n- seul"
        assertEquals(
            listOf(LegalBlock.Paragraph("Texte."), LegalBlock.Paragraph("Une phrase courte."), LegalBlock.Item("seul")),
            legalBlocks(text),
        )
        assertEquals(emptyList<LegalBlock>(), legalBlocks("  \n\n "))
    }

    /** Les projets joints à l'aperçu (docs/juridique) : CGU, conditions des
     * prestataires et politique de confidentialité. */
    @Test
    fun theDraftTextsHaveTheirArticlesInOrder() {
        for (file in listOf("cgu.txt", "conditions_prestataires.txt", "politique_confidentialite.txt")) {
            val blocks = legalBlocks(File("../../docs/juridique/$file").readText())
            assertTrue(file, blocks.first() is LegalBlock.Title)
            val articles = blocks.filterIsInstance<LegalBlock.Heading>().map { it.text }.filter { it.startsWith("Article ") }
            assertEquals(file, (1..articles.size).map { "Article $it" }, articles.map { it.substringBefore('.') })
            assertTrue(file, articles.size >= 10)
            assertTrue(file, blocks.none { '—' in it.text })
        }
    }

    @Test
    fun demoShowsTheDraftOnlyWhenOneIsJoined() = runBlocking {
        assertNull(DemoRepository().legalText(LegalDocumentKey.CGU).text)
        val demo = DemoRepository(legalDrafts = mapOf(LegalDocumentKey.CGU to "Projet"))
        assertEquals("Projet", demo.legalText(LegalDocumentKey.CGU).text)
        assertNull(demo.legalText(LegalDocumentKey.PROVIDER_TERMS).text)
    }
}
