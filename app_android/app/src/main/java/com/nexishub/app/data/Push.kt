package com.nexishub.app.data

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONObject

/** Le jeton de push de ce téléphone auprès du serveur (`PUT` et `DELETE
 * /me/push-token`, demandes signées par la clé du téléphone). Le serveur
 * n'accepte que le service de la plateforme (FCM pour Android) et
 * l'environnement de ses propres jetons (`test` ou `production`). */
class PushTokens(private val api: ApiClient, private val environment: String) {
    suspend fun save(token: String) {
        api.signed(
            "PUT", "/me/push-token",
            JSONObject().put("service", "fcm").put("environment", environment).put("token", token),
        )
    }

    suspend fun forget() {
        api.signed("DELETE", "/me/push-token")
    }
}

/** Garde le serveur d'accord avec le téléphone : un jeton seulement quand la
 * personne est connectée ET que le téléphone peut vraiment afficher les
 * notifications de NexisHub. Sinon le serveur n'a aucun jeton, et il prévient
 * la personne par son bot (« l'app d'abord, le bot en secours ») : jamais un
 * push envoyé vers un téléphone qui le cache.
 *
 * Appelée à l'ouverture de l'app, à chaque retour dans l'app (la personne a
 * pu changer l'autorisation dans les réglages) et quand Firebase change le
 * jeton. Un échec (réseau) ne change rien ici : le prochain appel réessaie. */
class PushSync(
    private val tokens: PushTokens,
    private val signedIn: () -> Boolean,
    private val allowed: () -> Boolean,
    private val currentToken: suspend () -> String,
) {
    private val lock = Mutex()

    /** Ce que le serveur a confirmé : le jeton posé, ou `token = null`
     * (aucun). `null` : rien de confirmé depuis le lancement. */
    private var confirmed: Confirmed? = null

    private data class Confirmed(val token: String?)

    /** `force` : renvoyer même si rien n'a changé de ce côté (nouvelle
     * connexion : le serveur a effacé le jeton à la déconnexion).
     * `newToken` : le jeton que Firebase vient de donner. */
    suspend fun sync(force: Boolean = false, newToken: String? = null) {
        lock.withLock {
            if (!signedIn()) {
                confirmed = null
                return
            }
            val wanted = if (allowed()) newToken ?: currentToken() else null
            if (!force && confirmed == Confirmed(wanted)) return
            if (wanted == null) tokens.forget() else tokens.save(wanted)
            confirmed = Confirmed(wanted)
        }
    }
}
