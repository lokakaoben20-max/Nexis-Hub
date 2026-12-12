package com.nexishub.app

import com.nexishub.app.ui.PictogrammesSpecialites
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PictogrammesSpecialitesTest {
    @Test
    fun ressourcesDistinctes() {
        assertEquals(68, PictogrammesSpecialites.ressources.size)
        assertEquals(68, PictogrammesSpecialites.ressources.values.toSet().size)
    }

    @Test
    fun rechercheEtRepli() {
        assertEquals(R.drawable.specialite_2d_electricite_luminaires,
            PictogrammesSpecialites.ressource("service_electricite", "luminaires"))
        assertEquals(R.drawable.service_2d_plomberie_tuyau,
            PictogrammesSpecialites.ressource("plomberie", "luminaires"))
        assertEquals(R.drawable.service_2d_autre_grille,
            PictogrammesSpecialites.ressource("inconnu", null))
    }

    @Test
    fun chaqueSpecialiteASonPictogrammeDeFiche() {
        assertEquals(PictogrammesSpecialites.ressources.keys, PictogrammesSpecialites.fiches.keys)
        assertEquals(68, PictogrammesSpecialites.fiches.values.toSet().size)
        assertEquals(R.drawable.fiche_2d_climatisation_entretien,
            PictogrammesSpecialites.ressourceFiche("service_climatisation", "entretien"))
        assertNull(PictogrammesSpecialites.ressourceFiche("plomberie", "luminaires"))
    }
}
