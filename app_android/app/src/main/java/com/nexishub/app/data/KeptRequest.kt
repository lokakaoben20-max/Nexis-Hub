package com.nexishub.app.data

import org.json.JSONObject

/** Demande commencée puis laissée en route (feuille baissée, retour à la
 * liste des services, demande annulée) : gardée sur ce téléphone pour la
 * reprendre là où elle s'était arrêtée. Le lieu exact n'est jamais gardé :
 * il se redemande au moment de reprendre. */
data class KeptRequest(
    /** Même clé de création que la demande laissée : un envoi repris ne crée
     * jamais deux missions. */
    val creationKey: String,
    val serviceId: String,
    val serviceKey: String?,
    /** Nom du service dans chaque langue, pour « Reprendre ma demande de… »
     * sans relire le catalogue. */
    val serviceNames: Map<String, String>,
    val specialty: String?,
    val mode: String?,
    val place: String?,
    val commune: String,
    val description: String,
) {
    fun serviceName(language: String): String = serviceNames[language] ?: serviceNames["fr"] ?: serviceId

    /** La demande refaite sur le catalogue du jour : une spécialité retirée
     * ou un mode qu'elle ne propose plus se choisissent de nouveau. `null`
     * quand le service n'est plus au catalogue. */
    fun draft(catalog: List<CatalogService>): ServiceRequestDraft? {
        val item = catalog.firstOrNull { it.id == serviceId }
            ?: catalog.firstOrNull { serviceKey != null && it.serverKey == serviceKey }
            ?: return null
        val chosen = specialty?.let { code -> item.specialties.firstOrNull { it.code == code } }
        val keptMode = mode?.let(InterventionMode::fromWire)?.takeIf { chosen != null && it in chosen.modes }
        val draft = ServiceRequestDraft(
            service = item, commune = commune, specialty = chosen, mode = keptMode,
            description = description, creationKey = creationKey,
        )
        val keptPlace = place?.let { wire -> PlaceKind.entries.firstOrNull { it.wire == wire } }
        return if (draft.effectiveMode == InterventionMode.ON_SITE) draft.copy(place = keptPlace) else draft
    }

    fun toJson(): String = JSONObject().apply {
        put("creationKey", creationKey)
        put("serviceId", serviceId)
        put("serviceKey", serviceKey ?: JSONObject.NULL)
        put("serviceNames", JSONObject(serviceNames))
        put("specialty", specialty ?: JSONObject.NULL)
        put("mode", mode ?: JSONObject.NULL)
        put("place", place ?: JSONObject.NULL)
        put("commune", commune)
        put("description", description)
    }.toString()

    companion object {
        fun of(draft: ServiceRequestDraft): KeptRequest = KeptRequest(
            creationKey = draft.creationKey,
            serviceId = draft.service.id,
            serviceKey = draft.service.serverKey,
            serviceNames = listOf("fr", "ln", "en").associateWith { draft.service.label(it) },
            specialty = draft.specialty?.code,
            mode = draft.mode?.wire,
            place = draft.place?.wire,
            commune = draft.commune,
            description = draft.description,
        )

        fun fromJson(text: String): KeptRequest? = runCatching {
            val json = JSONObject(text)
            fun optional(name: String): String? = if (json.isNull(name)) null else json.getString(name)
            val names = json.getJSONObject("serviceNames")
            KeptRequest(
                creationKey = json.getString("creationKey"),
                serviceId = json.getString("serviceId"),
                serviceKey = optional("serviceKey"),
                serviceNames = names.keys().asSequence().associateWith { names.getString(it) },
                specialty = optional("specialty"),
                mode = optional("mode"),
                place = optional("place"),
                commune = json.getString("commune"),
                description = json.getString("description"),
            )
        }.getOrNull()

        /** Une demande où rien n'a encore été choisi ni écrit ne se garde pas. */
        fun worthKeeping(draft: ServiceRequestDraft): Boolean =
            draft.specialty != null || draft.mode != null || draft.place != null || draft.description.isNotBlank()
    }
}

/** Où la demande gardée attend sur ce téléphone. Elle part avec la session. */
interface KeptRequestStore {
    fun load(): String?
    fun save(value: String?)
}

/** Pour les tests et les captures : rien ne reste après l'app. */
class MemoryKeptRequestStore : KeptRequestStore {
    private var value: String? = null
    override fun load(): String? = value
    override fun save(value: String?) { this.value = value }
}

/** Demande envoyée depuis le récapitulatif : elle attend quelques secondes
 * sur le téléphone, le temps d'un « Annuler », puis part au serveur. */
data class OutgoingRequest(val draft: ServiceRequestDraft, val stage: Stage) {
    sealed interface Stage {
        /** « Annuler » reste possible jusqu'à `untilMs` (horloge du téléphone). */
        data class Waiting(val untilMs: Long) : Stage
        data object Sending : Stage
        /** Refus du serveur (son code), ou `network` quand rien n'a répondu. */
        data class Failed(val refusal: String) : Stage
    }
}

/** Ce que « Reprendre » rouvre dans la feuille des services. */
sealed interface RequestResumption {
    /** La demande gardée sur ce téléphone. */
    data class Kept(val request: KeptRequest) : RequestResumption
    /** La demande qui n'a pas pu partir, avec le refus à expliquer. */
    data class Failed(val draft: ServiceRequestDraft, val refusal: String) : RequestResumption
    /** Un service touché dans l'éventail du bouton : sa demande s'ouvre directement. */
    data class Service(val id: String) : RequestResumption
    /** « Décrire mon besoin », quand la recherche de l'éventail ne trouve rien. */
    data object Describe : RequestResumption
}
