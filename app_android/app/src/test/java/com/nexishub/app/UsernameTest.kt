package com.nexishub.app

import com.nexishub.app.data.Username
import org.junit.Assert.assertEquals
import org.junit.Test

class UsernameTest {
    @Test
    fun ideasFollowFirstAndLastName() {
        assertEquals(
            listOf("benedicte.lokakao", "benedictelokakao", "benedicte_lokakao", "benedicte.l40", "benedictel", "lokakao.benedicte"),
            Username.ideas("Bénédicte", "Lokakao"),
        )
        assertEquals(listOf("grace", "grace67", "grace.67", "grace_kin"), Username.ideas("Grâce", ""))
        assertEquals(emptyList<String>(), Username.ideas("  ", "Mbuyi"))
        assertEquals("jeanpierre.nselembuy", Username.ideas("Jean-Pierre", "N'Sele Mbuyi").first())
    }

    @Test
    fun ownTextIsCleaned() {
        assertEquals("monnome", Username.clean("Mon Nom!É"))
        assertEquals("a.b_c", Username.clean("A.B_C"))
        assertEquals(20, Username.clean("x".repeat(30)).length)
    }
}
