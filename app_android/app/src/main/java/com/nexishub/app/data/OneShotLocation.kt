package com.nexishub.app.data

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.CancellationSignal
import android.os.Looper
import androidx.core.content.ContextCompat
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

/**
 * Une seule position du téléphone, demandée quand la personne appuie sur
 * « Utiliser ma position actuelle » (demande sur place) ou « Utiliser ma
 * position » (commune à l'inscription, qui reste sur le téléphone). Rien n'est suivi en continu, rien n'est
 * gardé ici : la position part seulement avec la demande, et le serveur ne la
 * montre au prestataire qu'après le paiement.
 */
object OneShotLocation {
    /** Au-delà de 100 m, le prestataire chercherait au mauvais endroit. */
    private const val MAX_ACCURACY_METERS = 100f

    fun allowed(context: Context): Boolean =
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) ==
            PackageManager.PERMISSION_GRANTED

    /** La position approximative suffit (la commune à l'inscription). */
    fun allowedApproximate(context: Context): Boolean = allowed(context) ||
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) ==
        PackageManager.PERMISSION_GRANTED

    /** Position actuelle, ou `null` (refus, localisation coupée, aucune
     * position assez précise). */
    @SuppressLint("MissingPermission")
    suspend fun current(context: Context, maxAccuracyMeters: Float = MAX_ACCURACY_METERS): Location? {
        val approximate = maxAccuracyMeters > MAX_ACCURACY_METERS
        if (!(if (approximate) allowedApproximate(context) else allowed(context))) return null
        val manager = context.getSystemService(LocationManager::class.java) ?: return null
        val provider = when {
            allowed(context) && manager.isProviderEnabled(LocationManager.GPS_PROVIDER) -> LocationManager.GPS_PROVIDER
            manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER) -> LocationManager.NETWORK_PROVIDER
            else -> return null
        }
        val found = suspendCancellableCoroutine<Location?> { continuation ->
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                val cancel = CancellationSignal()
                continuation.invokeOnCancellation { cancel.cancel() }
                manager.getCurrentLocation(provider, cancel, ContextCompat.getMainExecutor(context)) { location ->
                    if (continuation.isActive) continuation.resume(location)
                }
            } else {
                // Avant Android 11, toutes les méthodes de l'écouteur sont
                // abstraites dans le système : elles sont toutes écrites ici.
                val listener = object : LocationListener {
                    override fun onLocationChanged(location: Location) {
                        if (continuation.isActive) continuation.resume(location)
                    }

                    override fun onProviderDisabled(provider: String) {
                        if (continuation.isActive) continuation.resume(null)
                    }

                    override fun onProviderEnabled(provider: String) = Unit

                    @Deprecated("Appelée seulement avant Android 10")
                    @Suppress("OVERRIDE_DEPRECATION")
                    override fun onStatusChanged(provider: String?, status: Int, extras: android.os.Bundle?) = Unit
                }
                continuation.invokeOnCancellation { manager.removeUpdates(listener) }
                @Suppress("DEPRECATION")
                manager.requestSingleUpdate(provider, listener, Looper.getMainLooper())
            }
        }
        return found?.takeIf { it.hasAccuracy() && it.accuracy <= maxAccuracyMeters }
    }
}
