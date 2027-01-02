package com.nexishub.app

import com.nexishub.app.data.AppFeature
import com.nexishub.app.screens.HomeCard
import org.junit.Assert.assertEquals
import org.junit.Test

class HomeCardTest {
    @Test
    fun cardsOnlyPromiseWhatWorks() {
        val all = AppFeature.entries.toSet()
        assertEquals(listOf(HomeCard.SAFE_PAYMENT, HomeCard.TRADE), HomeCard.visible(all, canBecomeProvider = true))
        // Déjà prestataire, ou demande envoyée : plus d'annonce « métier ».
        assertEquals(listOf(HomeCard.SAFE_PAYMENT), HomeCard.visible(all, canBecomeProvider = false))
        // Argent pas encore branché : rien ne promet le paiement gardé.
        assertEquals(listOf(HomeCard.TRADE), HomeCard.visible(all - AppFeature.MONEY, canBecomeProvider = true))
        assertEquals(emptyList<HomeCard>(), HomeCard.visible(setOf(AppFeature.BELL), canBecomeProvider = true))
    }
}
