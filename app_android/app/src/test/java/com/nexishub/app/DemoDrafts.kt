package com.nexishub.app

import com.nexishub.app.data.DemoRepository
import com.nexishub.app.data.InterventionMode
import com.nexishub.app.data.PlaceKind
import com.nexishub.app.data.RequestLocation
import com.nexishub.app.data.ServiceRequestDraft

/** Demande complète dans l'aperçu : première spécialité (sur place) quand le
 * service en a, maison, position et repère. */
suspend fun DemoRepository.ask(serviceId: String, commune: String, description: String) {
    val item = serviceCatalog().first { it.id == serviceId }
    val specialty = item.specialties.firstOrNull()
    requestService(
        ServiceRequestDraft(
            service = item, commune = commune, specialty = specialty,
            mode = specialty?.let { InterventionMode.ON_SITE }, place = PlaceKind.HOUSE,
            location = RequestLocation(-4.33, 15.32, "Près du marché"), description = description,
        ),
    )
}
