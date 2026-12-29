package com.nexishub.app.data

import android.content.Context
import androidx.core.content.edit
import java.net.URI

/** Le lien reçu du bot, touché dans WhatsApp ou Telegram.
 *
 * Deux formes, le même jeton : `https://…/entrer?l=fr#JETON` quand Android
 * ouvre l'app directement, `nexishub://entrer?t=JETON` depuis le bouton de la
 * page. Le jeton seul n'ouvre rien : le serveur demande aussi la signature du
 * téléphone qui a fait la demande. */
object EntryLink {
    private val TOKEN = Regex("[A-Za-z0-9_-]{20,64}")

    /** Le jeton du lien, ou `null` si ce n'est pas un lien d'entrée. */
    fun token(link: String?): String? {
        val uri = runCatching { URI(link ?: return null) }.getOrNull() ?: return null
        val raw = when (uri.scheme?.lowercase()) {
            "nexishub" -> if (uri.host == "entrer") {
                uri.rawQuery?.split('&')?.firstOrNull { it.startsWith("t=") }?.removePrefix("t=")
            } else {
                null
            }
            "https" -> if (uri.path?.trimEnd('/') == "/entrer") uri.rawFragment else null
            else -> null
        }
        return raw?.takeIf { TOKEN.matches(it) }
    }
}

/** La demande de lien en cours : ce qu'il faut pour finir l'entrée quand la
 * personne revient de sa messagerie. Rien de secret : sans le lien du bot ni
 * la clé de ce téléphone, elle n'ouvre rien. */
data class PendingLink(val challengeId: String, val channel: CodeChannel, val login: Boolean)

/** Où la demande attend : Android peut fermer l'app pendant que la personne
 * est dans WhatsApp ou Telegram. */
interface PendingLinkStore {
    fun load(): PendingLink?
    fun save(pending: PendingLink?)
}

class MemoryPendingLinkStore : PendingLinkStore {
    private var pending: PendingLink? = null
    override fun load() = pending
    override fun save(pending: PendingLink?) { this.pending = pending }
}

class PrefsPendingLinkStore(context: Context) : PendingLinkStore {
    private val prefs = context.getSharedPreferences("nexis", Context.MODE_PRIVATE)

    override fun load(): PendingLink? {
        val parts = prefs.getString(KEY, null)?.split('|') ?: return null
        val channel = CodeChannel.entries.firstOrNull { it.name == parts.getOrNull(1) } ?: return null
        return PendingLink(parts[0], channel, parts.getOrNull(2) == "login")
    }

    override fun save(pending: PendingLink?) = prefs.edit {
        if (pending == null) {
            remove(KEY)
        } else {
            putString(KEY, listOf(pending.challengeId, pending.channel.name, if (pending.login) "login" else "start").joinToString("|"))
        }
    }

    private companion object {
        const val KEY = "lienEnCours"
    }
}

/** Ce que rend la demande de lien : l'adresse qui ouvre la messagerie. En
 * démonstration, rien à ouvrir : le jeton revient tout de suite. */
data class LinkRequest(val url: String?, val demoToken: String? = null)

/** L'entrée par lien : le numéro que la messagerie a prouvé, et si le compte
 * a déjà son profil. */
data class LinkEntry(val phone: String, val hasProfile: Boolean)

/** Pseudo et besoins gardés par le serveur, dans l'ordre choisi. */
data class SavedChoices(val pseudo: String?, val services: List<String>)
