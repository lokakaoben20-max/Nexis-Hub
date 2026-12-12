package com.nexishub.app

import androidx.fragment.app.FragmentActivity
import com.nexishub.app.data.AppSecurity
import com.nexishub.app.data.BiometricResult
import com.nexishub.app.data.Biometrics
import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.InterventionMode
import com.nexishub.app.data.KeptRequest
import com.nexishub.app.data.MemoryCodeVault
import com.nexishub.app.data.MemoryKeptRequestStore
import com.nexishub.app.data.OutgoingRequest
import com.nexishub.app.data.PlaceKind
import com.nexishub.app.data.RequestLocation
import com.nexishub.app.data.RequestResumption
import com.nexishub.app.data.ServiceRequestDraft
import com.nexishub.app.data.Texts
import java.io.File
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

private class NoFingerprint : Biometrics {
    override val available = false
    override fun prepare() = Unit
    override suspend fun authenticate(activity: FragmentActivity, title: String, negative: String) = BiometricResult.FAILED
    override fun forget() = Unit
}

/** La demande part après quelques secondes sur le téléphone : « Annuler » la
 * rend en brouillon, un échec se reprend au récapitulatif. */
class OutgoingRequestTest {
    private val store = MemoryKeptRequestStore()

    private fun app(): AppModel = AppModel(
        DemoRepository(), Texts(File("src/main/assets/textes.json").readText()),
        AppSecurity(MemoryCodeVault(), NoFingerprint()), "fr",
        keptStore = store,
        // L'envoi différé ne part jamais pendant un test : il est déclenché à la main.
        requests = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined),
        undoMillis = 60_000L,
    )

    private suspend fun plumbing(app: AppModel, description: String = "Fuite sous l’évier de la cuisine"): ServiceRequestDraft {
        val item = app.repository.serviceCatalog().first { it.id == "plomberie" }
        return ServiceRequestDraft(
            service = item, commune = "Limete", specialty = item.specialties.first(), mode = InterventionMode.ON_SITE,
            place = PlaceKind.HOUSE, location = RequestLocation(-4.33, 15.32, "Près du marché"), description = description,
        )
    }

    @Test
    fun cancelSendsNothingAndKeepsTheDraft() = runBlocking {
        val app = app()
        val draft = plumbing(app)
        val before = app.repository.missions().size
        app.submit(draft)
        assertNotNull(app.outgoing)
        app.cancelOutgoing()
        assertNull(app.outgoing)
        assertEquals(draft.creationKey, app.keptRequest?.creationKey)
        app.deliver()
        assertEquals(before, app.repository.missions().size)
        assertEquals(0, app.deliveries)
    }

    @Test
    fun deliverSendsOnceAndForgetsTheDraft() = runBlocking {
        val app = app()
        val draft = plumbing(app)
        app.keep(draft)
        assertNotNull(store.load())
        val before = app.repository.missions().size
        app.submit(draft)
        assertNull(app.keptRequest)
        assertNull(store.load())
        app.deliver()
        app.deliver()
        assertNull(app.outgoing)
        assertEquals(1, app.deliveries)
        assertEquals(before + 1, app.repository.missions().size)
    }

    @Test
    fun failedRequestIsTakenBackToTheReview() = runBlocking {
        val app = app()
        val draft = plumbing(app, description = "court")
        app.submit(draft)
        app.deliver()
        assertEquals(OutgoingRequest.Stage.Failed("network"), app.outgoing?.stage)
        app.resumeFailed()
        assertNull(app.outgoing)
        assertTrue(app.pickingService)
        assertEquals(RequestResumption.Failed(draft, "network"), app.resumption)
    }

    @Test
    fun remoteRequestLeavesWithTheProfileCommune() = runBlocking {
        val app = app()
        val item = app.repository.serviceCatalog().first { service ->
            service.specialties.any { InterventionMode.REMOTE in it.modes }
        }
        val specialty = item.specialties.first { InterventionMode.REMOTE in it.modes }
        // À distance, la commune n'est jamais demandée dans le parcours.
        val draft = ServiceRequestDraft(
            service = item, commune = "", specialty = specialty, mode = InterventionMode.REMOTE,
            description = "Mon ordinateur ne démarre plus Windows",
        )
        app.submit(draft)
        app.deliver()
        assertNull(app.outgoing)
        assertEquals(1, app.deliveries)
        val sent = app.repository.missions().first { it.detail == draft.description }
        assertEquals(app.repository.profile().commune, sent.commune)
    }

    @Test
    fun keptRequestComesBackOnTodaysCatalogWithoutTheExactPlace() = runBlocking {
        val app = app()
        val draft = plumbing(app)
        val kept = KeptRequest.fromJson(KeptRequest.of(draft).toJson())!!
        val catalog = app.repository.serviceCatalog()
        val rebuilt = kept.draft(catalog)!!
        assertEquals(draft.creationKey, rebuilt.creationKey)
        assertEquals(draft.specialty?.code, rebuilt.specialty?.code)
        assertEquals(InterventionMode.ON_SITE, rebuilt.mode)
        assertEquals(PlaceKind.HOUSE, rebuilt.place)
        assertEquals(draft.description, rebuilt.description)
        assertNull(rebuilt.location)
        assertEquals("Plomberie", kept.serviceName("fr"))
        // Spécialité retirée du catalogue : elle se choisit de nouveau.
        val changed = catalog.map { if (it.id == "plomberie") it.copy(specialties = emptyList()) else it }
        assertNull(kept.draft(changed)!!.specialty)
        assertNull(kept.draft(catalog.filter { it.id != "plomberie" }))
    }

    @Test
    fun emptyRequestIsNotKeptAndSignOutForgetsIt() = runBlocking {
        val app = app()
        val item = app.repository.serviceCatalog().first()
        app.keep(ServiceRequestDraft(service = item, commune = "Limete"))
        assertNull(app.keptRequest)
        app.keep(plumbing(app))
        assertNotNull(app.keptRequest)
        // Une demande vide ouverte ensuite ne remplace pas celle gardée.
        app.keep(ServiceRequestDraft(service = item, commune = "Limete"))
        assertNotNull(app.keptRequest)
        app.signOut()
        assertNull(app.keptRequest)
        assertNull(store.load())
    }
}
