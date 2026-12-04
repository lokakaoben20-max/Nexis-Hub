package com.nexishub.app

import com.nexishub.app.data.Currency
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.MissionStatus
import com.nexishub.app.data.MobileOperator
import com.nexishub.app.data.PaymentState
import java.time.Duration
import java.time.Instant
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FestivalStoryTest {
    private var at = Instant.parse("2026-12-21T08:00:00Z")
    private val repo = DemoRepository(now = at, clock = { at })

    private fun pass(seconds: Long) { at = at.plus(Duration.ofSeconds(seconds)) }

    @Test
    fun requestReceivesQuotesThenProviderAdvancesAndMoneyIsReleasedOnConfirmation() = runBlocking {
        repo.requestService("plomberie", "Gombe", "Fuite sous l'évier de la cuisine")
        val id = repo.missions().first().id
        assertEquals(MissionStatus.PENDING, repo.mission(id).status)
        assertTrue(repo.quotes(id).isEmpty())

        pass(9)
        assertEquals(MissionStatus.QUOTED, repo.mission(id).status)
        val quote = repo.quotes(id).first()
        assertEquals(3, repo.quotes(id).size)

        val before = repo.wallet()
        val paid = repo.pay(id, quote.id, MobileOperator.MPESA)
        assertEquals(PaymentState.SECURED, paid.payment)
        assertEquals(MissionStatus.CONFIRMED, paid.status)
        val during = repo.wallet()
        assertEquals(before.secured.getValue(Currency.CDF).minorUnits + quote.price.minorUnits,
            during.secured.getValue(Currency.CDF).minorUnits)

        pass(10)
        assertEquals(MissionStatus.IN_PROGRESS, repo.mission(id).status)
        pass(30)
        assertEquals(MissionStatus.AWAITING_CONFIRMATION, repo.mission(id).status)

        val done = repo.confirmDone(id)
        assertEquals(MissionStatus.COMPLETED, done.status)
        assertEquals(PaymentState.RELEASED, done.payment)
        val after = repo.wallet()
        assertEquals(before.secured.getValue(Currency.CDF).minorUnits, after.secured.getValue(Currency.CDF).minorUnits)
        assertEquals(before.available.getValue(Currency.CDF).minorUnits - quote.price.minorUnits,
            after.available.getValue(Currency.CDF).minorUnits)
    }

    @Test
    fun resetBringsTheDemoBackToTheStart() = runBlocking {
        repo.requestService("plomberie", "Gombe", "Fuite sous l'évier de la cuisine")
        repo.resetDemo()
        assertTrue(repo.missions().none { it.id >= 1000 })
    }
}
