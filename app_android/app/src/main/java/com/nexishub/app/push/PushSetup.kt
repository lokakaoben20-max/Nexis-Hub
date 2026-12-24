package com.nexishub.app.push

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.google.firebase.FirebaseApp
import com.google.firebase.FirebaseOptions
import com.google.firebase.messaging.FirebaseMessaging
import com.nexishub.app.BuildConfig
import com.nexishub.app.NexisApplication
import com.nexishub.app.R
import com.nexishub.app.data.Texts
import kotlin.coroutines.cancellation.CancellationException
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.suspendCancellableCoroutine

/** Notifications push par Firebase Cloud Messaging.
 *
 * Firebase est configuré ici, depuis les valeurs données à la construction
 * (NEXIS_FIREBASE_*, secrets de la CI) : pas de fichier google-services.json
 * dans le dépôt. Sans ces valeurs, rien ne démarre et l'app n'a pas de push. */
object PushSetup {
    /** Le canal des messages sur les missions, l'argent et le compte : le
     * même nom que celui du serveur (backend/app/notify_push.py). */
    const val CHANNEL = "missions"

    val configured: Boolean get() = BuildConfig.NEXIS_FIREBASE_APP_ID.isNotEmpty()

    fun start(context: Context, texts: Texts, language: String) {
        if (!configured) return
        if (FirebaseApp.getApps(context).isEmpty()) {
            FirebaseApp.initializeApp(
                context,
                FirebaseOptions.Builder()
                    .setApplicationId(BuildConfig.NEXIS_FIREBASE_APP_ID)
                    .setApiKey(BuildConfig.NEXIS_FIREBASE_API_KEY)
                    .setProjectId(BuildConfig.NEXIS_FIREBASE_PROJECT_ID)
                    .setGcmSenderId(BuildConfig.NEXIS_FIREBASE_SENDER_ID)
                    .build(),
            )
        }
        // Créer un canal qui existe déjà ne change que son nom (la langue).
        val channel = NotificationChannel(CHANNEL, texts.text("notifChannelMissions", language), NotificationManager.IMPORTANCE_HIGH)
        context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    /** Le téléphone affiche-t-il vraiment les messages de NexisHub ? Non si
     * la personne a coupé les notifications de l'app ou ce canal. */
    fun allowed(context: Context): Boolean {
        val manager = NotificationManagerCompat.from(context)
        if (!manager.areNotificationsEnabled()) return false
        val channel = manager.getNotificationChannel(CHANNEL) ?: return false
        return channel.importance != NotificationManager.IMPORTANCE_NONE
    }

    suspend fun token(): String = suspendCancellableCoroutine { continuation ->
        FirebaseMessaging.getInstance().token.addOnCompleteListener { task ->
            if (task.isSuccessful && !task.result.isNullOrEmpty()) {
                continuation.resume(task.result)
            } else {
                continuation.resumeWithException(task.exception ?: IllegalStateException("push_token_unavailable"))
            }
        }
    }

    /** Un message arrivé pendant que l'app est ouverte : Android ne l'affiche
     * pas de lui-même, on le montre comme il l'aurait fait. Le toucher
     * ouvre l'app (la cloche a la notification). */
    fun show(context: Context, id: String?, title: String?, body: String?) {
        if (title.isNullOrBlank() && body.isNullOrBlank()) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) return
        val open = context.packageManager.getLaunchIntentForPackage(context.packageName)
            ?.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
            ?: return
        val notificationId = id?.toIntOrNull() ?: (title.orEmpty() + body.orEmpty()).hashCode()
        val notification = NotificationCompat.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_notification)
            .setColor(ContextCompat.getColor(context, R.color.nexis_brand))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setAutoCancel(true)
            .setContentIntent(PendingIntent.getActivity(context, notificationId, open, PendingIntent.FLAG_IMMUTABLE))
            .build()
        NotificationManagerCompat.from(context).notify(notificationId, notification)
    }
}

/** Met le serveur d'accord avec le téléphone (`PushSync`), sans jamais
 * interrompre l'app : un échec sera réessayé au prochain retour dans l'app. */
suspend fun syncPush(context: Context, force: Boolean = false, newToken: String? = null) {
    val push = (context.applicationContext as? NexisApplication)?.push ?: return
    try {
        push.sync(force = force, newToken = newToken)
    } catch (error: CancellationException) {
        throw error
    } catch (error: Exception) {
        // Hors ligne, services Google absents, refus du serveur : réessayé plus tard.
    }
}
