package com.nexishub.app

import com.nexishub.app.data.ApiClient
import com.nexishub.app.data.ConsoleCode
import com.nexishub.app.data.Currency
import com.nexishub.app.data.DollarRate
import com.nexishub.app.data.MemorySessionVault
import com.nexishub.app.data.Money
import com.nexishub.app.data.NexisRefusal
import com.nexishub.app.data.ServerRepository
import com.nexishub.app.data.StoredSession
import com.nexishub.app.data.TeamDecision
import com.nexishub.app.data.TeamOutcome
import java.time.Instant
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** Espace équipe : code de la console, décisions lues au serveur, confirmation. */
class TeamTest {
    private val now = Instant.parse("2026-12-12T10:00:00Z")
    private lateinit var server: FakeServer
    private lateinit var vault: MemorySessionVault
    private lateinit var repo: ServerRepository

    @Before
    fun setUp() {
        server = FakeServer()
        vault = MemorySessionVault()
        val api = ApiClient("https://nexis.test/", vault, MemoryDeviceSigner(), server, appVersion = "1.0.0", clock = { now })
        repo = ServerRepository(api, deviceLabel = "Samsung SM-A145F", language = { "fr" })
        vault.save(
            StoredSession(
                accessToken = "acc", accessExpiresAt = now.plusSeconds(600),
                refreshToken = "ref", refreshExpiresAt = now.plusSeconds(86_400), deviceId = 7, phone = "+243812345678",
            ),
        )
    }

    @Test
    fun onlyTheConsoleCodeIsAccepted() {
        val code = ConsoleCode.parse("nexishub://console?l=AbCdEfGhIjKlMnOpQrStUv&c=zyXwVuTsRqPoNmLkJiHgFe")
        assertEquals(ConsoleCode("AbCdEfGhIjKlMnOpQrStUv", "zyXwVuTsRqPoNmLkJiHgFe"), code)
        assertNull(ConsoleCode.parse("https://exemple.com/?l=AbCdEfGhIjKl&c=zyXwVuTs"))
        assertNull(ConsoleCode.parse("nexishub://console?l=AbCdEfGhIjKl"))
        assertNull(ConsoleCode.parse("nexishub://console?l=<script>&c=zyXwVuTs"))
        assertNull(ConsoleCode.parse(null))
    }

    @Test
    fun theTeamSpaceIsShownToAdminsOnly() = runBlocking {
        server.on("GET", "/api/app/v1/me", 200, """{"profile": {}, "admin": true}""")
        assertTrue(repo.isTeamMember())
        server.on("GET", "/api/app/v1/me", 200, """{"profile": {}}""")
        assertFalse(repo.isTeamMember())
    }

    @Test
    fun aDecisionIsReadAsTheServerDescribesIt() = runBlocking {
        server.on("GET", "/api/app/v1/admin/confirmations", 200, """{"confirmations": [
            {"id": "c1", "action": "payout_approve", "choices": [12, 47, 83], "browser": "Chrome · Windows",
             "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
             "details": {"payout": {"requested_by_name": "Grâce Mbuyi", "net": "44100.00", "currency": "CDF",
                                    "operator": "mpesa", "phone": "+243812345678"}, "reason": null}},
            {"id": "c2", "action": "dispute_decide", "choices": [20, 31, 64], "browser": null,
             "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
             "details": {"dispute": {"mission_id": 42, "decision": "split", "client_name": "Ana", "provider_name": "Paul",
                                     "total_client": "50.00", "net_provider": "40.00", "currency": "USD",
                                     "provider_percentage": 60}}},
            {"id": "c3", "action": "payout_reject", "choices": [11, 22, 33], "browser": null,
             "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
             "details": {"unavailable": "payout_not_found"}}
        ]}""")
        val (payout, dispute, gone) = repo.teamConfirmations()
        assertEquals(listOf(12, 47, 83), payout.choices)
        val shown = payout.decision as TeamDecision.Payout
        assertTrue(shown.approve)
        assertEquals(Money(44_100, Currency.CDF), shown.net)
        assertEquals("Grâce Mbuyi", shown.name)
        val split = dispute.decision as TeamDecision.Dispute
        assertEquals(Money(5_000, Currency.USD), split.paid)
        assertEquals(60, split.percentage)
        assertEquals(TeamDecision.Unavailable, gone.decision)
        // Lecture signée par la clé du téléphone.
        assertTrue(server.header("/api/app/v1/admin/confirmations", "X-Request-Signature") != null)
    }

    @Test
    fun theRateAndAHeldDiagnosticAreConfirmedOnThePhone() = runBlocking {
        server.on("GET", "/api/app/v1/admin/confirmations", 200, """{"confirmations": [
              {"id": "r1", "action": "rate_set", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"rate": {"currency": "CDF", "new_rate": "2850.50", "current_rate": "2800.00", "reason": "Marché"}}},
              {"id": "r2", "action": "rate_set", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"rate": {"currency": "CDF", "new_rate": "2850.00", "current_rate": null, "reason": "Premier taux"}}},
              {"id": "r3", "action": "rate_set", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"rate": {"currency": "CDF", "new_rate": "beaucoup", "current_rate": null, "reason": "?"}}},
              {"id": "d1", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": "22800", "currency": "CDF", "decision": "refund"}}},
              {"id": "d2", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": "22800.00", "currency": "CDF", "decision": "release"}}},
              {"id": "d3", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": null, "currency": "CDF", "decision": "release"}}},
              {"id": "d4", "action": "diagnostic_held_decide", "choices": [12, 47, 83], "browser": null,
               "created_at": "2026-12-12T09:59:50", "expires_at": "2026-12-12T10:01:50",
               "details": {"diagnostic": {"mission_id": 42, "service": "plomberie", "client_name": "Ana", "provider_name": "Paul",
                                          "amount": "22800", "currency": "CDF", "decision": "split"}}}
        ]}""")
        val rate = DollarRate(285_050)
        assertEquals(
            listOf(
                TeamDecision.Rate(rate, DollarRate(280_000), "Marché"),
                TeamDecision.Rate(DollarRate(285_000), null, "Premier taux"),
                TeamDecision.Unavailable,
                TeamDecision.HeldDiagnostic(true, 42, "Ana", "Paul", Money(22_800, Currency.CDF)),
                TeamDecision.HeldDiagnostic(false, 42, "Ana", "Paul", Money(22_800, Currency.CDF)),
                TeamDecision.Unavailable,
                TeamDecision.Unavailable,
            ),
            repo.teamConfirmations().map { it.decision },
        )
        assertEquals("1 $ = 2\u202F850,50 FC", rate.formatted("fr"))
        assertEquals("1 $ = 2,850 FC", DollarRate(285_000).formatted("en"))
        assertNull(DollarRate.fromServer("0"))
        assertNull(DollarRate.fromServer("2850.505"))
    }

    @Test
    fun confirmingSendsTheChosenNumberSigned() = runBlocking {
        server.on("POST", "/api/app/v1/admin/confirmations/c1/confirm", 200, """{"status": "done", "result_code": null}""")
        assertEquals(TeamOutcome.Done, repo.confirmTeamDecision("c1", 47))
        assertEquals(47, server.body("/api/app/v1/admin/confirmations/c1/confirm").getInt("number"))
        assertTrue(server.header("/api/app/v1/admin/confirmations/c1/confirm", "X-Request-Signature") != null)

        server.on("POST", "/api/app/v1/admin/confirmations/c1/confirm", 200, """{"status": "failed", "result_code": "own_payout"}""")
        assertEquals(TeamOutcome.Failed("own_payout"), repo.confirmTeamDecision("c1", 47))

        server.on("POST", "/api/app/v1/admin/confirmations/c1/confirm", 403, """{"detail": {"code": "wrong_number"}}""")
        val code = try {
            repo.confirmTeamDecision("c1", 12)
            "accepted"
        } catch (refusal: NexisRefusal) {
            refusal.code
        }
        assertEquals("wrong_number", code)
    }

    @Test
    fun connectingAComputerSendsTheScannedCode() = runBlocking {
        server.on("POST", "/api/app/v1/admin/console-logins/look", 200,
            """{"login": {"browser": "Chrome · Windows", "created_at": "2026-12-12T09:59:00", "expires_at": "2026-12-12T10:01:00", "session_hours": 8}}""")
        server.on("POST", "/api/app/v1/admin/console-logins/approve", 200, """{"login": null}""")
        val code = ConsoleCode("AbCdEfGhIjKlMnOpQrStUv", "zyXwVuTsRqPoNmLkJiHgFe")
        val request = repo.lookConsoleLogin(code)
        assertEquals("Chrome · Windows", request.browser)
        assertEquals(8, request.sessionHours)
        repo.approveConsoleLogin(code)
        val sent = server.body("/api/app/v1/admin/console-logins/approve")
        assertEquals("AbCdEfGhIjKlMnOpQrStUv", sent.getString("login_id"))
        assertEquals("zyXwVuTsRqPoNmLkJiHgFe", sent.getString("code"))
    }
}
