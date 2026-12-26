package com.nexishub.app.data

import java.time.Instant

/** Les étapes du suivi d'une mission payée. */
enum class TrackStep { PAID, ON_THE_WAY, ON_SITE, WORK_DONE, CONFIRMED }

/** Un devis reçu : lignes, total et créneau viennent du serveur tels quels.
 * L'app n'additionne jamais les lignes : `price` est le total du serveur. */
data class Quote(
    val id: Int,
    val providerName: String,
    val initials: String,
    /** Couleur de l'avatar, donnée par le serveur. */
    val avatarColor: Long,
    val rating: Double,
    val reviews: Int,
    /** Le total du devis, seul montant que le client paie. */
    val price: Money,
    val slot: Instant,
    /** Les lignes du devis, dans l'ordre du prestataire. */
    val lines: List<QuoteLine> = emptyList(),
    /** Numéro du devis dans la mission, le même pour toutes ses versions. */
    val number: Int = 1,
    val version: Int = 1,
    /** Fin de validité : 72 h après l'envoi. */
    val validUntil: Instant? = null,
) {
    /** Prénom seul, pour « Choisir Prisca ». */
    val firstName: String get() = providerName.split(" ").first()

    /** « NXH-0052-D1 » : la mission et le numéro du devis. */
    fun reference(missionId: Int): String = "NXH-${missionId.toString().padStart(4, '0')}-D$number"
}

/** Une ligne de devis calculée par le serveur. */
data class QuoteLine(
    val description: String,
    /** Quantité en centièmes (250 = 2,5) ; null quand le prestataire n'en a
     * pas donné (une seule unité). */
    val quantityHundredths: Long?,
    val unitPrice: Money,
    /** Quantité × prix unitaire, arrondi au centime par le serveur. */
    val total: Money,
)

/** Ce que le prestataire tape pour une ligne : jamais de total. */
data class QuoteDraftLine(val description: String, val quantityHundredths: Long?, val unitPrice: Money)

/** Un devis prêt à vérifier ou à envoyer. */
data class QuoteDraft(
    val currency: Currency,
    val lines: List<QuoteDraftLine>,
    val slot: Instant,
    /** Le constat, avec le premier devis qui suit un diagnostic seulement. */
    val findings: String? = null,
)

/** Le devis calculé par le serveur avant l'envoi (« Vérifier le devis ») :
 * total payé par le client, commission NexisHub et net du prestataire. */
data class QuotePreview(val lines: List<QuoteLine>, val total: Money, val commission: Money, val net: Money)

/** Le devis déjà envoyé pour une demande, que le prestataire peut corriger
 * tant que le client ne l'a pas accepté. */
data class SentQuote(val number: Int, val version: Int, val draft: QuoteDraft)

/** Les limites du devis, les mêmes que le serveur (qui les revérifie). */
object QuoteRules {
    const val MAX_LINES = 30
    val DESCRIPTION_LENGTH = 3..120
}

/** Les opérateurs Mobile Money. */
enum class MobileOperator(val displayName: String) {
    MPESA("M-Pesa"), ORANGE("Orange Money"), AIRTEL("Airtel Money"), AFRICELL("Africell Money")
}

/** Un numéro Mobile Money du client (masqué), ou rien d'enregistré. */
data class PayAccount(val operator: MobileOperator, val maskedNumber: String?)

/** Ce qui s'est mal passé, choisi par le client. */
enum class DisputeReason { NOT_FINISHED, BAD_WORK, NO_SHOW, OTHER }

/** Les trois fins possibles d'un litige, décidées par NexisHub. */
enum class DisputeOutcome { RELEASE, REFUND, SPLIT }

/** Un litige : l'argent de la mission reste bloqué jusqu'à la décision,
 * puis encore 3 jours (le temps de contester). Les montants de la décision
 * sont calculés par le serveur ; l'app ne fait que les montrer. */
data class Dispute(
    val missionId: Int,
    val reason: DisputeReason,
    val text: String,
    val photos: Int,
    val openedAt: Instant,
    val providerReply: String? = null,
    val providerRepliedAt: Instant? = null,
    val outcome: DisputeOutcome? = null,
    val decidedAt: Instant? = null,
    val clientAmount: Money? = null,
    val providerAmount: Money? = null,
    val contestUntil: Instant? = null,
) {
    val decided: Boolean get() = outcome != null
}

/** Une demande de client reçue par le prestataire. */
data class ProviderRequest(
    val missionId: Int,
    val service: Service,
    val commune: String,
    /** « Samedi matin · 3 pièces ». */
    val summary: String,
    val description: String,
    /** Le moment souhaité par le client, en mots. */
    val wanted: String,
    val photos: Int,
    val receivedAt: Instant,
    /** Créneaux proposés d'après le souhait du client ; « Autre » en plus. */
    val slotChoices: List<Instant>,
    /** Le devis est déjà parti : le client le compare aux autres. */
    val quoted: Boolean = false,
    /** Le devis envoyé, tant que le client ne l'a pas accepté. */
    val sentQuote: SentQuote? = null,
    /** Le diagnostic que ce travail demande, ou `null` (devis direct). */
    val diagnostic: RequestDiagnostic? = null,
) {
    /** Diagnostic proposé : au client de choisir. */
    val waitsForClient: Boolean
        get() = diagnostic != null && diagnostic.proposed && !diagnostic.needsFindings && sentQuote == null

    /** Pas de devis tant que le diagnostic obligatoire n'est pas fait. */
    val quoteOpen: Boolean
        get() = diagnostic == null || diagnostic.needsFindings || sentQuote != null ||
            (diagnostic.policy != DiagnosticPolicy.REQUIRED && !diagnostic.proposed)
}

/** Les étapes d'une mission vue par le prestataire. */
enum class ProviderStep { CLIENT_PAID, LEFT_HOME, ARRIVED, FINISHED }

/** Une mission payée, du côté du prestataire. */
data class ProviderJob(
    val missionId: Int,
    val service: Service,
    val commune: String,
    val clientName: String,
    val clientInitials: String,
    val clientColor: Long,
    /** Le lieu exact, donné seulement une fois la mission payée. */
    val place: String,
    /** L'argent sécurisé du client pour cette mission. */
    val amount: Money,
    val steps: Map<ProviderStep, Instant>,
    val sharing: Boolean = false,
    /** « Je suis arrivé » envoyé ; l'arrivée attend la preuve du client. */
    val arrivalSignaled: Boolean = false,
    val codeAttemptsLeft: Int = 5,
    /** L'argent versé au prestataire : le client a confirmé, ou les 48 h
     * sont passées sans signalement. Jusque-là il reste sécurisé. */
    val releasedAt: Instant? = null,
    /** Diagnostic à faire (et non un travail) : son prix, versé à l'arrivée. */
    val diagnostic: JobDiagnostic? = null,
) {
    val clientFirstName: String get() = clientName.split(" ").first()
}

/** L'accueil prestataire : en service ou non, l'argent, les demandes. */
data class ProviderHome(
    val inService: Boolean,
    val communes: List<String>,
    val available: Money,
    val secured: Money,
    val requests: List<ProviderRequest>,
    val jobs: List<ProviderJob>,
)

/** Réponse au code de présence tapé par le prestataire. */
enum class PresenceResult { CONFIRMED, WRONG_CODE, LOCKED }

/** Ce que le serveur refuse, avec son code (le même que celui du serveur). */
class NexisRefusal(val code: String) : Exception(code)
