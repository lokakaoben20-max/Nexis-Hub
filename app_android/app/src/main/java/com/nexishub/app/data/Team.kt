package com.nexishub.app.data

import java.math.BigDecimal
import java.time.Instant

// Espace équipe (admins NexisHub) : la console d'équipe s'ouvre sur un
// ordinateur, et chaque décision d'argent qu'elle prépare se confirme sur ce
// téléphone (backend/app/console.py). Le téléphone ne prend jamais seul une
// décision : il confirme celle que l'admin voit sur l'ordinateur.

/** Le code scanné sur l'écran de connexion de la console. */
data class ConsoleCode(val loginId: String, val code: String) {
    companion object {
        private const val PREFIX = "nexishub://console?"
        private val ID = Regex("[A-Za-z0-9_-]{8,64}")
        private val CODE = Regex("[A-Za-z0-9_-]{4,32}")

        /** Rien d'autre qu'un code de la console NexisHub n'est accepté. */
        fun parse(text: String?): ConsoleCode? {
            val value = text?.trim() ?: return null
            if (!value.startsWith(PREFIX)) return null
            val params = value.removePrefix(PREFIX).split('&').mapNotNull { part ->
                val index = part.indexOf('=')
                if (index <= 0) null else part.substring(0, index) to part.substring(index + 1)
            }.toMap()
            val id = params["l"] ?: return null
            val code = params["c"] ?: return null
            if (!ID.matches(id) || !CODE.matches(code)) return null
            return ConsoleCode(id, code)
        }
    }
}

/** L'ordinateur qui demande à ouvrir la console. */
data class ConsoleLoginRequest(val code: ConsoleCode, val browser: String, val sessionHours: Int)

/** Un ordinateur où la console est ouverte. */
data class ConsoleComputer(
    val id: Int,
    val browser: String,
    val since: Instant,
    val closesAt: Instant,
    /** Ses décisions se confirment sur ce téléphone-ci. */
    val confirmsHere: Boolean,
)

/** Interrupteur rouvert depuis la console (backend/app/interrupteurs.py). */
enum class SwitchName(val server: String) {
    COLLECTIONS("collections"),
    PAYOUTS("payouts"),

    /** Mode maintenance : rouvrir remet NexisHub en service. */
    SERVICE("service");

    companion object {
        fun fromServer(value: String?): SwitchName? = entries.firstOrNull { it.server == value }
    }
}

/** Ce que l'admin confirme, lu au serveur au moment de confirmer. */
sealed interface TeamDecision {
    data class Payout(
        val approve: Boolean,
        val name: String,
        val net: Money?,
        val operator: String,
        val phone: String,
        val reason: String?,
    ) : TeamDecision

    data class Dispute(
        val missionId: Int,
        val decision: String,
        val client: String,
        val provider: String,
        val paid: Money?,
        val providerShare: Money?,
        val percentage: Int?,
    ) : TeamDecision

    data class Mismatch(
        val toWallet: Boolean,
        val client: String,
        val missionId: Int?,
        val asked: Money?,
        val received: Money?,
        val from: String,
    ) : TeamDecision

    data class SwitchOpen(val name: SwitchName, val reason: String) : TeamDecision

    /** Taux du dollar en francs, pour les diagnostics payants. */
    data class Rate(val new: DollarRate, val current: DollarRate?, val reason: String) : TeamDecision

    /** Diagnostic payé, arrêté par « Ce n'est pas lui » : rembourser le client
     * ou payer le prestataire. */
    data class HeldDiagnostic(
        val refund: Boolean,
        val missionId: Int,
        val client: String,
        val provider: String,
        val amount: Money,
    ) : TeamDecision

    /** L'élément a changé depuis l'ordinateur : seul le refus reste. */
    data object Unavailable : TeamDecision
}

data class TeamConfirmation(
    val id: String,
    val decision: TeamDecision,
    /** Trois nombres : l'admin choisit celui que montre l'ordinateur. */
    val choices: List<Int>,
    val browser: String?,
    val expiresAt: Instant,
)

/** Fin d'une confirmation. `Failed` : la règle métier a refusé (code du serveur). */
sealed interface TeamOutcome {
    data object Done : TeamOutcome
    data class Failed(val code: String) : TeamOutcome
}

/** Taux « 1 $ = 2 850,50 FC », fixé par le serveur (backend/app/taux.py).
 * Gardé en centièmes de franc : l'app l'affiche, elle ne calcule rien avec. */
data class DollarRate(val hundredths: Long) {
    fun formatted(language: String): String {
        val francs = Money(hundredths / 100, Currency.CDF).formatted(language)
        val cents = hundredths % 100
        if (cents == 0L) return "1 $ = $francs"
        val point = if (language == "en") "." else ","
        return "1 $ = ${francs.removeSuffix(" FC")}$point${cents.toString().padStart(2, '0')} FC"
    }

    companion object {
        /** « 2850.00 » du serveur ; null si ce n'est pas un taux lisible. */
        fun fromServer(text: String?): DollarRate? {
            val value = text?.toBigDecimalOrNull() ?: return null
            if (value.signum() <= 0 || value >= BigDecimal(10_000_000)) return null
            return runCatching {
                DollarRate(value.movePointRight(2).setScale(0, java.math.RoundingMode.UNNECESSARY).longValueExact())
            }.getOrNull()
        }
    }
}

/** Montant écrit par le serveur (« 44100.00 ») dans l'unité de l'app. */
internal fun serverMoney(amount: String?, currency: String?): Money? {
    val value = amount?.toBigDecimalOrNull() ?: return null
    val unit = when (currency) {
        "CDF" -> Currency.CDF
        "USD" -> Currency.USD
        else -> return null
    }
    val minor = if (unit == Currency.USD) value.movePointRight(2) else value
    return runCatching { Money(minor.setScale(0, java.math.RoundingMode.UNNECESSARY).longValueExact(), unit) }.getOrNull()
}

private fun String.toBigDecimalOrNull(): BigDecimal? = runCatching { BigDecimal(this) }.getOrNull()
