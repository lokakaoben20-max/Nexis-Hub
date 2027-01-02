package com.nexishub.app

import com.nexishub.app.ui.PictogrammesSpecialites
import org.junit.Assert.assertEquals
import org.junit.Test

class PictogrammesSpecialitesTest {
    @Test
    fun ressourcesDistinctes() {
        assertEquals(118, PictogrammesSpecialites.ressources.size)
        assertEquals(118, PictogrammesSpecialites.ressources.values.toSet().size)
    }

    @Test
    fun rechercheEtRepli() {
        assertEquals(R.drawable.specialite_3d_electricite_luminaires,
            PictogrammesSpecialites.ressource("service_electricite", "luminaires"))
        assertEquals(R.drawable.service_3d_plomberie,
            PictogrammesSpecialites.ressource("plomberie", "luminaires"))
        assertEquals(R.drawable.service_3d_autre,
            PictogrammesSpecialites.ressource("inconnu", null))
    }
}
