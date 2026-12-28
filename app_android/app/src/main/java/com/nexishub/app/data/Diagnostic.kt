package com.nexishub.app.data

import java.time.Instant

// Diagnostic offert ou payant (backend/app/diagnostic.py). Le serveur fixe
// tout : la règle du travail, le prix en francs, qui peut annuler, et où va
// l'argent. L'app montre et demande, elle ne calcule jamais un prix.

/** Ce que le travail demandé impose avant un devis. */
enum class DiagnosticPolicy {
    /** Devis direct. */
    NONE,

    /** Le prestataire choisit : diagnostic ou devis direct. */
    OPTIONAL,

    /** Pas de devis sans diagnostic. */
    REQUIRED,
}

/** Le réglage du prestataire, pour tous ses diagnostics. */
sealed interface DiagnosticChoice {
    data object Offered : DiagnosticChoice

    /** Prix en dollars ; le serveur donne l'équivalent en francs. */
    data class Paid(val fee: Money) : DiagnosticChoice
}

/** Les limites du diagnostic, les mêmes que le serveur (qui les revérifie). */
object DiagnosticRules {
    val MIN_FEE = Money(500, Currency.USD)
    val MAX_FEE = Money(1_000_000, Currency.USD)
    val FINDINGS_LENGTH = 10..2_000

    /** Le constat tel que le serveur le compte : espaces réduits. */
    fun findings(text: String): String? =
        text.trim().split(Regex("\\s+")).joinToString(" ").takeIf { it.length in FINDINGS_LENGTH }

    /** Le prix d'un diagnostic payant est-il dans les limites ? */
    fun allows(fee: Money): Boolean =
        fee.currency == Currency.USD && fee.minorUnits in MIN_FEE.minorUnits..MAX_FEE.minorUnits
}

/** La proposition d'un prestataire : offert, ou un prix figé par le serveur. */
data class DiagnosticOffer(
    val id: Int,
    val providerName: String,
    val initials: String,
    val avatarColor: Long,
    val rating: Double,
    val reviews: Int,
    /** `null` : offert. */
    val fee: Money?,
    val validUntil: Instant,
) {
    val firstName: String get() = providerName.split(" ").first()
}

/** Où est l'argent d'un diagnostic payant. */
enum class DiagnosticMoney { HELD_UNTIL_DONE, PAID_OUT }

/** Le diagnostic choisi par le client. */
data class DiagnosticBooking(
    val offer: DiagnosticOffer,
    val chosenAt: Instant,
    /** Arrivée confirmée : le diagnostic a commencé. */
    val doneAt: Instant? = null,
    /** Envoyé avec le premier devis. */
    val findings: String? = null,
    val reportedAt: Instant? = null,
    /** `null` pour un diagnostic offert. */
    val money: DiagnosticMoney? = null,
) {
    /** Ce que le client peut encore faire, d'après l'état du serveur. */
    val possibleEnd: DiagnosticEnd get() = if (doneAt == null) DiagnosticEnd.CANCEL else DiagnosticEnd.STOP
}

/** Annuler avant le diagnostic (remboursé), ou ne pas poursuivre après (le
 * prix reste au prestataire). Le serveur refuse si l'état a changé
 * (`diagnostic_state_changed`) : jamais l'un à la place de l'autre. */
enum class DiagnosticEnd(val server: String) { CANCEL("cancel"), STOP("stop") }

/** Le diagnostic d'une demande, vu par le prestataire. */
data class RequestDiagnostic(
    val policy: DiagnosticPolicy,
    /** Le client compare déjà sa proposition. */
    val proposed: Boolean = false,
    /** Diagnostic fait : le premier devis porte le constat. */
    val needsFindings: Boolean = false,
)

/** Une mission qui est un diagnostic à faire, vue par le prestataire. */
data class JobDiagnostic(
    /** `null` : offert. */
    val fee: Money?,
    val paidOut: Boolean = false,
)

/** Tout ce qui touche au diagnostic. Refusé tant que ces écrans ne sont pas
 * branchés au serveur (ils y sont masqués avec les missions). */
interface DiagnosticRepository {
    /** `null` : le prestataire n'a pas encore choisi. */
    suspend fun diagnosticChoice(): DiagnosticChoice? = throw NexisRefusal("not_available")
    suspend fun setDiagnosticChoice(choice: DiagnosticChoice): Unit = throw NexisRefusal("not_available")

    /** Propose son diagnostic pour une demande, au prix de son réglage. */
    suspend fun offerDiagnostic(missionId: Int): Unit = throw NexisRefusal("not_available")

    /** Ce que le client paierait pour cette demande (`null` : offert). */
    suspend fun diagnosticFee(missionId: Int): Money? = throw NexisRefusal("not_available")

    suspend fun diagnosticOffers(missionId: Int): List<DiagnosticOffer> = throw NexisRefusal("not_available")
    suspend fun diagnosticBooking(missionId: Int): DiagnosticBooking? = throw NexisRefusal("not_available")

    /** Choisit une proposition. `operator` : seulement si elle est payante ;
     * le montant est celui du serveur. */
    suspend fun chooseDiagnostic(missionId: Int, offerId: Int, operator: MobileOperator?): Mission =
        throw NexisRefusal("not_available")

    suspend fun endDiagnostic(missionId: Int, end: DiagnosticEnd): Mission = throw NexisRefusal("not_available")
}

/** Taux de l'aperçu (fictif). Sur le vrai serveur : backend/app/taux.py. */
internal object DemoDiagnosticMath {
    private const val FRANCS_PER_DOLLAR = 2_850L

    /** Dollars × taux, arrondi à la centaine de francs au-dessus. */
    fun inFrancs(fee: Money): Money {
        val francs = fee.minorUnits * FRANCS_PER_DOLLAR
        return Money((francs + 9_999) / 10_000 * 100, Currency.CDF)
    }
}
