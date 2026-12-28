package com.nexishub.app.data

import java.time.Instant
import java.time.LocalDate

/** Les neuf services de Nexis (mêmes clés que le serveur et le bot). */
enum class Service(private val fr: String, private val ln: String, private val en: String, val color: Long) {
    PLOMBERIE("Plomberie", "Plomberie", "Plumbing", 0xFF0350E6),
    ELECTRICITE("Électricité", "Kokotisa mwinda", "Electrical", 0xFFC98200),
    CLIMATISATION("Climatisation", "Climatisation", "Air conditioning", 0xFF0A84D6),
    INFORMATIQUE("Informatique", "Informatique", "IT", 0xFF021937),
    GRAPHISME("Graphisme", "Graphisme", "Graphic design", 0xFF494C95),
    COIFFURE("Coiffure", "Kosala nsuki", "Hairdressing", 0xFFC2416B),
    NETTOYAGE("Nettoyage", "Kopetola", "Cleaning", 0xFF1E8A4C),
    JARDINAGE("Jardinage", "Jardin", "Gardening", 0xFF4F8A10),
    AUTRE("Autre service", "Mosala mosusu", "Other service", 0xFF5B667A);

    /** Noms des services : les mêmes que dans le bot (FR / LN / EN). */
    fun label(language: String): String = when (language) {
        "ln" -> ln
        "en" -> en
        else -> fr
    }
}

/** États d'une mission vus par le client (mêmes valeurs que le serveur). */
enum class MissionStatus {
    PENDING, QUOTED, CONFIRMED, IN_PROGRESS, AWAITING_CONFIRMATION, COMPLETED, CANCELLED, DISPUTED,

    /** Diagnostic choisi, pas encore fait. */
    DIAGNOSTIC_BOOKED,

    /** Diagnostic commencé : constat et devis attendus. */
    DIAGNOSING,
}

/** Les six états de l'argent de la charte. */
enum class PaymentState { NONE, SECURED, RELEASED, REFUNDED, BLOCKED, AVAILABLE }

data class Mission(
    val id: Int,
    val service: Service,
    val catalogService: CatalogService? = null,
    val commune: String,
    val status: MissionStatus,
    val payment: PaymentState,
    val amount: Money? = null,
    val providerName: String? = null,
    val quotesCount: Int = 0,
    /** Propositions de diagnostic reçues ; `null` si ce travail n'en demande pas. */
    val diagnosticOffers: Int? = null,
    val at: Instant? = null,
    val rated: Boolean = false,
    val detail: String? = null,
    /** Le moment souhaité par le client, tel qu'il l'a écrit (« Samedi matin »). */
    val wanted: String? = null,
    /** Le devis choisi et payé (prestataire, prix, créneau). */
    val chosen: Quote? = null,
    /** Distance du prestataire en route, seulement s'il partage sa position. */
    val distanceKm: Double? = null,
    /** Heure de chaque étape franchie du suivi. */
    val steps: Map<TrackStep, Instant> = emptyMap(),
    /** Note et nombre d'avis du prestataire, tels que le serveur les donne. */
    val providerRating: Double? = null,
    val providerReviews: Int? = null,
) {
    val rating: Double? get() = chosen?.rating ?: providerRating
    val reviews: Int? get() = chosen?.reviews ?: providerReviews

    /** Prénom du prestataire, pour « Vous confirmez, Jean reçoit l'argent ». */
    val providerFirstName: String get() = chosen?.firstName ?: providerName?.split(" ")?.first().orEmpty()

    val isActive: Boolean
        get() = status !in setOf(MissionStatus.COMPLETED, MissionStatus.CANCELLED)

    val reference: String get() = "NXH-" + id.toString().padStart(4, '0')

    fun serviceName(language: String): String = catalogService?.label(language) ?: service.label(language)
}

data class Wallet(
    /** Solde disponible, par devise. */
    val available: Map<Currency, Money>,
    /** Argent payé pour des missions en cours, protégé par Nexis. */
    val secured: Map<Currency, Money>,
) {
    companion object {
        val EMPTY = Wallet(emptyMap(), emptyMap())
    }
}

enum class MovementKind { PAYMENT, REFUND, RELEASE, DEPOSIT, WITHDRAWAL }

/** Une notification de la cloche : devis reçu, prestataire en route, argent
 * libéré… Titre et phrase courts, rédigés par le serveur dans la langue du
 * compte, sans montant ni numéro : l'écran de la mission relit l'état exact.
 * La démonstration n'en a aucune. */
data class AppNotification(
    val id: Int,
    /** Type de texte du serveur (`quote_received`, `payment_released_client`…). */
    val kind: String,
    val title: String,
    val message: String,
    /** La mission dont elle parle, quand il y en a une. */
    val missionId: Int?,
    val at: Instant,
    val read: Boolean,
)

/** Une page de la cloche, les plus récentes d'abord. */
data class NotificationPage(
    val items: List<AppNotification>,
    /** Toutes les non lues du compte, pas seulement celles de la page : c'est
     * lui qui allume le point rouge. */
    val unreadCount: Int,
    /** À passer pour la page suivante ; null quand il n'y a plus rien. */
    val nextBefore: Int?,
) {
    /** La page suivante ajoutée à la suite (une ligne déjà là n'est pas
     * répétée), avec le compte de non lues le plus récent. */
    fun appending(next: NotificationPage): NotificationPage {
        val known = items.map { it.id }.toSet()
        return NotificationPage(items + next.items.filter { it.id !in known }, next.unreadCount, next.nextBefore)
    }

    /** La même page, avec une notification devenue lue. */
    fun marking(updated: AppNotification): NotificationPage {
        val index = items.indexOfFirst { it.id == updated.id }
        if (index < 0) return this
        val wasUnread = !items[index].read
        val unread = if (wasUnread && updated.read) maxOf(0, unreadCount - 1) else unreadCount
        return copy(items = items.toMutableList().also { it[index] = updated }, unreadCount = unread)
    }

    companion object {
        val EMPTY = NotificationPage(emptyList(), 0, null)
    }
}

data class Movement(
    val kind: MovementKind,
    val label: String,
    val amount: Money,
    val at: Instant,
    val state: PaymentState,
)

data class Profile(
    val firstName: String,
    val lastName: String,
    val phone: String,
    val commune: String,
    /** Profil prestataire : nul pour un client seulement. */
    val providerStatus: ProviderStatus? = null,
    val termsVersion: LocalDate?,
    /** Identité déjà vérifiée (pièce et vidéo) : la personne n'est jamais revérifiée. */
    val identityVerified: Boolean = false,
) {
    /** Un prestataire vérifié, ou une personne vérifiée pour une entreprise : jamais revérifiée. */
    val isIdentityVerified: Boolean get() = providerStatus == ProviderStatus.VERIFIED || identityVerified

    val initials: String get() = (firstName.take(1) + lastName.take(1)).uppercase()

    /** Prestataire vérifié : il ouvre l'espace prestataire. */
    val isProvider: Boolean get() = providerStatus == ProviderStatus.VERIFIED
}

/** État de la photo de profil de la personne, donné par le serveur (le
 * fichier se lit à part). Celle d'un prestataire est comparée à sa pièce
 * d'identité par l'équipe avant d'être montrée à ses clients. */
data class ProfilePhotoState(
    /** La photo que la personne voit d'elle-même (la plus récente) ; nul sans photo. */
    val status: Status? = null,
    /** Dernière photo refusée, si elle est plus récente que celle-ci. */
    val refusal: Refusal? = null,
) {
    enum class Status(val wire: String) {
        /** Photo d'une personne qui n'est pas prestataire : montrée tout de suite. */
        UNCHECKED("unchecked"),
        /** Photo de prestataire en attente de l'équipe. */
        PENDING("pending"),
        /** Photo de prestataire acceptée par l'équipe. */
        APPROVED("approved"),
        ;

        companion object {
            fun of(wire: String?): Status? = entries.firstOrNull { it.wire == wire }
        }
    }

    /** Raison d'un refus par l'équipe, telle que le serveur la nomme. */
    enum class Refusal(val wire: String) {
        FACE_MISMATCH("face_mismatch"),
        NOT_A_FACE("not_a_face"),
        UNCLEAR("unclear"),
        OTHER("other"),
        ;

        companion object {
            fun of(wire: String): Refusal = entries.firstOrNull { it.wire == wire } ?: OTHER
        }
    }

    /** Un prestataire ne supprime pas sa photo : il la remplace (le serveur
     * le refuse aussi). Seule une photo de prestataire passe par l'équipe. */
    val canDelete: Boolean get() = status == Status.UNCHECKED
}

/** Un service du catalogue tel que le serveur le publie. L'app ne décide
 * ni de la liste, ni de qui est « nouveau », ni de l'ordre. */
data class CatalogService(
    val id: String,
    /** Nom d'origine du catalogue (français). */
    val baseName: String,
    /** Couleur du carré du service (série B), donnée par le serveur. */
    val color: Long,
    val translations: Map<String, String> = emptyMap(),
    /** Service connu de l'app (pictogramme de la police Nexis). */
    val service: Service? = null,
    val isNew: Boolean = false,
    val lastRequested: Instant? = null,
    val recommended: Boolean = false,
    /** Clé du service chez le serveur (`service_plomberie`) ; absente dans l'aperçu. */
    val serverKey: String? = null,
    /** Spécialités publiées par le serveur, dans son ordre. Vide : le service
     * se demande sans spécialité. */
    val specialties: List<CatalogSpecialty> = emptyList(),
    /** Famille du service, telle que le serveur la publie (`Maison`,
     * `Digital`, `Beauté`…) : la page « Tous les services » les range ainsi. */
    val category: String? = null,
) {
    fun label(language: String): String =
        translations[language]?.takeIf { it.isNotBlank() } ?: service?.label(language) ?: baseName
}

/** Façon d'intervenir, proposée par la spécialité (le serveur la vérifie). */
enum class InterventionMode(val wire: String) {
    ON_SITE("sur_place"), REMOTE("a_distance");

    companion object {
        fun fromWire(value: String): InterventionMode? = entries.firstOrNull { it.wire == value }
    }
}

/** Type de lieu d'une intervention sur place. */
enum class PlaceKind(val wire: String) {
    HOUSE("house"), APARTMENT("apartment"), OFFICE("office"), SHOP("shop"), INDUSTRIAL_SITE("industrial_site");

    companion object {
        /** Bâtiments proposés aux clients : tous. Le site industriel n'est pris
         * que par une entreprise vérifiée ; le serveur ne prévient qu'elles. */
        val requestable = entries.toList()
    }
}

/** Spécialité d'un service, telle que le serveur la publie. */
data class CatalogSpecialty(
    val code: String,
    val names: Map<String, String>,
    val modes: List<InterventionMode>,
    /** Fiche « i » publiée par le serveur ; sa version part avec la demande. */
    val sheet: SpecialtySheet? = null,
) {
    fun label(language: String): String =
        names[language]?.takeIf { it.isNotBlank() } ?: names["fr"] ?: code
}

/** Ce que comprend une spécialité, dans une langue. */
data class SheetText(val description: String, val included: List<String>, val excluded: List<String>)

/** Fiche d'une spécialité. Une version publiée ne change jamais : la demande
 * garde celle que le client a lue. */
data class SpecialtySheet(val version: String, val texts: Map<String, SheetText>) {
    /** Le français est toujours là ; il sert quand la langue manque. */
    fun text(language: String): SheetText = texts[language] ?: texts.getValue("fr")
}

/** Lieu exact d'une intervention sur place : position du téléphone et repère écrit. */
data class RequestLocation(val latitude: Double, val longitude: Double, val landmark: String)

/** Demande prête à partir. `creationKey` est tirée une fois par demande : un
 * nouvel essai après une coupure rend la même mission, jamais deux. */
data class ServiceRequestDraft(
    val service: CatalogService,
    val commune: String,
    val specialty: CatalogSpecialty? = null,
    val mode: InterventionMode? = null,
    val place: PlaceKind? = null,
    val location: RequestLocation? = null,
    val description: String = "",
    val creationKey: String = java.util.UUID.randomUUID().toString(),
) {
    /** Sans spécialité (service qui n'en a pas), l'intervention est sur place. */
    val effectiveMode: InterventionMode get() = mode ?: InterventionMode.ON_SITE

    /** Les mêmes règles que le serveur (crud.add_mission) : l'app n'envoie pas
     * une demande qu'il refuserait. */
    val isComplete: Boolean
        get() {
            if (service.specialties.isEmpty()) {
                if (specialty != null || mode != null) return false
            } else {
                if (specialty == null || mode == null || mode !in specialty.modes) return false
            }
            return when (effectiveMode) {
                InterventionMode.REMOTE -> place == null && location == null
                InterventionMode.ON_SITE -> place != null && location != null
            }
        }
}

/** Canal par lequel le serveur envoie le code de vérification. */
enum class CodeChannel { WHATSAPP, TELEGRAM, SMS }
