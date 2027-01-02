package com.nexishub.app.data

import java.text.Normalizer

/** Nom d'utilisateur proposé à partir du prénom (choix de Ben du 2026-12-29,
 * maquette « NexisHub, parcours d'entrée ») : minuscules, sans accents,
 * lettres, chiffres, point et tiret bas, 20 au plus. Mêmes idées que l'app
 * iOS (Username.swift) et que la maquette. */
object Username {
    const val MAX = 20

    private fun plain(text: String): String =
        Normalizer.normalize(text.lowercase(), Normalizer.Form.NFD).replace(Regex("\\p{Mn}+"), "")

    /** Ce que la personne écrit elle-même, nettoyé. */
    fun clean(text: String): String = plain(text).replace(Regex("[^a-z0-9._]"), "").take(MAX)

    /** Les idées, dans l'ordre : la première est proposée d'office, la flèche
     * ronde passe à la suivante. Vide tant que le prénom est vide. */
    fun ideas(firstName: String, lastName: String): List<String> {
        val a = plain(firstName).replace(Regex("[^a-z0-9]"), "").take(14)
        val b = plain(lastName).replace(Regex("[^a-z0-9]"), "").take(14)
        if (a.isEmpty()) return emptyList()
        var h = 0
        for (ch in a + b) h = (h * 31 + ch.code) % 997
        val d = (10 + h % 90).toString()
        val list = if (b.isNotEmpty()) {
            listOf("$a.$b", "$a$b", "${a}_$b", "$a.${b[0]}$d", "$a${b[0]}", "$b.$a")
        } else {
            listOf(a, "$a$d", "$a.$d", "${a}_kin")
        }
        return list.map { it.take(MAX) }.distinct()
    }
}
