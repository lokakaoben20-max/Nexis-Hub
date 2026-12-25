package com.nexishub.app

import com.nexishub.app.data.Currency
import com.nexishub.app.data.DemoDiagnosticMath
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.DiagnosticChoice
import com.nexishub.app.data.DiagnosticEnd
import com.nexishub.app.data.DiagnosticMoney
import com.nexishub.app.data.DiagnosticPolicy
import com.nexishub.app.data.DiagnosticRules
import com.nexishub.app.data.MissionStatus
import com.nexishub.app.data.MobileOperator
import com.nexishub.app.data.Money
import com.nexishub.app.data.MovementKind
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.PaymentState
import com.nexishub.app.data.PresenceResult
import com.nexishub.app.data.ProviderRequest
import com.nexishub.app.data.ProviderStep
import com.nexishub.app.data.QuoteDraft
import com.nexishub.app.data.QuoteDraftLine
import com.nexishub.app.data.RequestDiagnostic
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class DiagnosticTest {
    private var now: Instant = Instant.now()
    private fun repo() = DemoRepository(clock = { now })

    private suspend fun refusal(block: suspend () -> Unit): String? = try {
        block()
        null
    } catch (refused: NexisRefusal) {
        refused.code
    }

    private fun draft(findings: String? = null) = QuoteDraft(
        Currency.CDF, listOf(QuoteDraftLine("Travail", null, Money(20_000, Currency.CDF))),
        Instant.now().plusSeconds(86_400), findings,
    )

    @Test
    fun feeStaysWithinTheServerLimits() {
        assertFalse(DiagnosticRules.allows(Money(499, Currency.USD)))
        assertTrue(DiagnosticRules.allows(Money(500, Currency.USD)))
        assertTrue(DiagnosticRules.allows(Money(1_000_000, Currency.USD)))
        assertFalse(DiagnosticRules.allows(Money(1_000_001, Currency.USD)))
        assertFalse(DiagnosticRules.allows(Money(14_300, Currency.CDF)))
    }

    @Test
    fun francsRoundUpToTheNextHundred() {
        assertEquals(Money(14_300, Currency.CDF), DemoDiagnosticMath.inFrancs(Money(500, Currency.USD)))
        assertEquals(Money(28_500, Currency.CDF), DemoDiagnosticMath.inFrancs(Money(1_000, Currency.USD)))
    }

    @Test
    fun findingsAreCountedLikeTheServer() {
        assertNull(DiagnosticRules.findings("   trop   court  "))
        assertEquals("Le tuyau est percé", DiagnosticRules.findings("  Le tuyau \n est   percé "))
        assertNull(DiagnosticRules.findings("a".repeat(2_001)))
    }

    @Test
    fun aRequiredDiagnosticClosesTheQuote() {
        fun request(diagnostic: RequestDiagnostic?) = ProviderRequest(
            1, com.nexishub.app.data.Service.PLOMBERIE, "Gombe", "Fuite", "Fuite", wanted = "Aujourd'hui",
            photos = 0, receivedAt = now, slotChoices = emptyList(), diagnostic = diagnostic,
        )
        assertTrue(request(null).quoteOpen)
        assertFalse(request(RequestDiagnostic(DiagnosticPolicy.REQUIRED)).quoteOpen)
        assertTrue(request(RequestDiagnostic(DiagnosticPolicy.REQUIRED, needsFindings = true)).quoteOpen)
        assertTrue(request(RequestDiagnostic(DiagnosticPolicy.OPTIONAL)).quoteOpen)
        assertFalse(request(RequestDiagnostic(DiagnosticPolicy.OPTIONAL, proposed = true)).quoteOpen)
    }

    @Test
    fun aFreeDiagnosticNeverMovesMoney() = runBlocking {
        val repo = repo()
        val before = repo.wallet()
        val movements = repo.movements().size
        assertEquals(MissionStatus.DIAGNOSTIC_BOOKED, repo.chooseDiagnostic(54, 542, null).status)
        assertNull(repo.diagnosticBooking(54)?.money)
        assertEquals(before, repo.wallet())
        repo.endDiagnostic(54, DiagnosticEnd.CANCEL)
        assertEquals(movements, repo.movements().size)
        assertEquals(PaymentState.NONE, repo.mission(54).payment)
    }

    @Test
    fun aPaidDiagnosticNeedsAPayment() = runBlocking {
        val repo = repo()
        assertEquals("payment_refused", refusal { repo.chooseDiagnostic(54, 541, null) })
        assertEquals("diagnostic_offer_closed", refusal { repo.chooseDiagnostic(54, 999, MobileOperator.MPESA) })
        assertEquals(MissionStatus.PENDING, repo.mission(54).status)
    }

    @Test
    fun cancellingBeforeTheDiagnosticRefunds() = runBlocking {
        val repo = repo()
        val before = repo.wallet()
        val operator = repo.payAccounts().first { it.maskedNumber != null }.operator
        repo.chooseDiagnostic(54, 541, operator)
        assertEquals(DiagnosticMoney.HELD_UNTIL_DONE, repo.diagnosticBooking(54)?.money)
        assertEquals("diagnostic_offer_closed", refusal { repo.chooseDiagnostic(54, 541, operator) })
        assertEquals("diagnostic_state_changed", refusal { repo.endDiagnostic(54, DiagnosticEnd.STOP) })
        val ended = repo.endDiagnostic(54, DiagnosticEnd.CANCEL)
        assertEquals(MissionStatus.CANCELLED, ended.status)
        assertEquals(PaymentState.REFUNDED, ended.payment)
        assertEquals(MovementKind.REFUND, repo.movements().first().kind)
        assertEquals(before, repo.wallet())
        assertEquals("diagnostic_not_cancellable", refusal { repo.endDiagnostic(54, DiagnosticEnd.CANCEL) })
        assertEquals(PaymentState.REFUNDED, repo.mission(54).payment)
    }

    @Test
    fun stoppingAfterTheDiagnosticKeepsItsPrice() = runBlocking {
        val repo = repo()
        val operator = repo.payAccounts().first { it.maskedNumber != null }.operator
        repo.chooseDiagnostic(54, 541, operator)
        now = now.plusSeconds(25)
        assertEquals(MissionStatus.DIAGNOSING, repo.mission(54).status)
        assertEquals(DiagnosticMoney.PAID_OUT, repo.diagnosticBooking(54)?.money)
        // Annuler n'est plus possible : jamais transformé en « ne pas poursuivre ».
        assertEquals("diagnostic_state_changed", refusal { repo.endDiagnostic(54, DiagnosticEnd.CANCEL) })
        assertEquals(MissionStatus.DIAGNOSING, repo.mission(54).status)
        assertEquals(PaymentState.RELEASED, repo.endDiagnostic(54, DiagnosticEnd.STOP).payment)
        assertTrue(repo.movements().none { it.kind == MovementKind.REFUND && it.label.startsWith("Diagnostic") })
    }

    @Test
    fun findingsArriveWithTheQuote() = runBlocking {
        val repo = repo()
        repo.chooseDiagnostic(54, 542, null)
        assertTrue(repo.storyInMotion())
        now = now.plusSeconds(25)
        assertNull(repo.diagnosticBooking(54)?.findings)
        assertTrue(repo.quotes(54).isEmpty())
        now = now.plusSeconds(20)
        assertEquals(MissionStatus.QUOTED, repo.mission(54).status)
        assertTrue(repo.diagnosticBooking(54)?.findings != null)
        assertEquals("Blaise N.", repo.quotes(54).single().providerName)
        assertFalse(repo.storyInMotion())
    }

    @Test
    fun aRequiredDiagnosticIsProposedOnce() = runBlocking {
        val repo = repo()
        assertEquals("diagnostic_required", refusal { repo.sendQuote(73, draft()) })
        assertEquals(Money(14_300, Currency.CDF), repo.diagnosticFee(73))
        repo.offerDiagnostic(73)
        assertTrue(repo.providerRequest(73).waitsForClient)
        assertEquals("diagnostic_already_offered", refusal { repo.offerDiagnostic(73) })
        assertEquals("diagnostic_required", refusal { repo.sendQuote(73, draft()) })
        assertEquals("diagnostic_not_expected", refusal { repo.offerDiagnostic(71) })
    }

    @Test
    fun theSettingRefusesAPriceTooLow() = runBlocking {
        val repo = repo()
        assertEquals(
            "diagnostic_fee_invalid",
            refusal { repo.setDiagnosticChoice(DiagnosticChoice.Paid(Money(499, Currency.USD))) },
        )
        repo.setDiagnosticChoice(DiagnosticChoice.Offered)
        assertEquals(DiagnosticChoice.Offered, repo.diagnosticChoice())
        assertNull(repo.diagnosticFee(73))
    }

    @Test
    fun arrivalPaysTheDiagnosticThenTheQuoteCarriesTheFindings() = runBlocking {
        val repo = repo()
        val secured = repo.providerHome().secured.minorUnits
        repo.leaveForJob(62)
        repo.signalArrival(62)
        assertFalse(repo.providerJob(62).diagnostic!!.paidOut)
        assertEquals(PresenceResult.CONFIRMED, repo.enterPresenceCode(62, repo.demoPresenceCode))
        assertTrue(repo.providerJob(62).diagnostic!!.paidOut)
        assertEquals(secured - 14_300, repo.providerHome().secured.minorUnits)
        // Un diagnostic ne se termine pas comme un travail : il finit par un devis.
        assertEquals("diagnostic_not_a_job", refusal { repo.finishJob(62) })
        assertEquals("diagnostic_findings_invalid", refusal { repo.sendQuote(62, draft()) })
        assertEquals("diagnostic_findings_invalid", refusal { repo.previewQuote(62, draft("court")) })
        repo.sendQuote(62, draft("Le disjoncteur du salon est grillé."))
        assertTrue(ProviderStep.FINISHED in repo.providerJob(62).steps)
        // Une correction ne redonne pas le constat.
        assertEquals("diagnostic_findings_not_expected", refusal { repo.reviseQuote(62, draft("Un autre constat ici.")) })
        repo.reviseQuote(62, draft())
        assertEquals(2, repo.providerRequest(62).sentQuote?.version)
        assertEquals("diagnostic_findings_not_expected", refusal { repo.previewQuote(71, draft("Un constat de trop ici.")) })
    }
}
