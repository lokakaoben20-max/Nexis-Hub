package com.nexishub.app.data

import android.content.Context
import androidx.core.content.edit

/** Ce que la personne a dit d'elle à l'inscription : son pseudo et les services
 * dont elle a souvent besoin. Le serveur les garde avec son profil ; ce
 * téléphone en garde une copie, dans les réglages privés de l'app, relue à
 * chaque connexion (parcours d'entrée, choix de Ben du 2026-12-28). */
object EntryChoices {
    private const val PREFS = "nexis"
    private const val PSEUDO = "pseudo"
    private const val SERVICES = "servicesChoisis"

    fun pseudo(context: Context): String? =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(PSEUDO, null)?.takeIf { it.isNotBlank() }

    /** Les services choisis, dans l'ordre où ils ont été touchés. */
    fun services(context: Context): List<String> =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(SERVICES, null)
            ?.split(',')?.filter { it.isNotBlank() }.orEmpty()

    fun save(context: Context, pseudo: String, services: List<String>) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit {
            val name = pseudo.trim()
            if (name.isEmpty()) remove(PSEUDO) else putString(PSEUDO, name)
            if (services.isEmpty()) remove(SERVICES) else putString(SERVICES, services.joinToString(","))
        }
    }
}
