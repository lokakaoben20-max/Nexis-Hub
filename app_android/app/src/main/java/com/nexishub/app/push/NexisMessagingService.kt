package com.nexishub.app.push

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import com.nexishub.app.NexisApplication
import kotlinx.coroutines.launch

/** Reçoit de Firebase les nouveaux jetons et les messages arrivés pendant
 * que l'app est ouverte (l'app fermée, Android les affiche lui-même sur le
 * canal « missions »). */
class NexisMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        val app = application as NexisApplication
        app.scope.launch { syncPush(app, newToken = token) }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        val notification = message.notification ?: return
        PushSetup.show(this, message.data["notification_id"], notification.title, notification.body)
    }
}
