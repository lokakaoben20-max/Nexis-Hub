package com.nexishub.app.ui

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.SoundPool
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.nexishub.app.R

/** Le son de l'argent sécurisé (« Clochette », choisi par Ben le 2026-12-26) :
 * deux notes de cloche, do puis sol, un peu plus d'une demi-seconde. Il ne
 * joue que quand le serveur a confirmé que l'argent est sécurisé ou versé,
 * jamais pour une erreur, et reste muet quand le téléphone est en silencieux
 * ou en vibreur. Le réglage du Profil le coupe ; il est gardé sur ce téléphone. */
object NexisSound {
    private const val PREFS = "nexis_reglages"
    private const val KEY = "moneySound"

    private var context: Context? = null
    private var pool: SoundPool? = null
    private var soundId = 0
    private var loaded = false

    /** Le réglage du Profil (ouvert par défaut). */
    var enabled by mutableStateOf(true)
        private set

    /** Au lancement de l'app. Sans appel (captures, tests), aucun son ne joue. */
    fun init(appContext: Context) {
        if (context != null) return
        context = appContext
        enabled = appContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY, true)
        val attributes = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build()
        pool = SoundPool.Builder().setMaxStreams(1).setAudioAttributes(attributes).build().also { sp ->
            sp.setOnLoadCompleteListener { _, _, status -> loaded = status == 0 }
            soundId = sp.load(appContext, R.raw.son_securise, 1)
        }
    }

    fun setEnabled(value: Boolean) {
        enabled = value
        context?.getSharedPreferences(PREFS, Context.MODE_PRIVATE)?.edit()?.putBoolean(KEY, value)?.apply()
        if (value) play()
    }

    /** L'argent est sécurisé ou versé : à n'appeler qu'après la confirmation du serveur. */
    fun moneySecured() {
        if (enabled) play()
    }

    private fun play() {
        val ctx = context ?: return
        val audio = ctx.getSystemService(Context.AUDIO_SERVICE) as? AudioManager ?: return
        if (audio.ringerMode != AudioManager.RINGER_MODE_NORMAL) return
        if (loaded) pool?.play(soundId, 0.8f, 0.8f, 1, 0, 1f)
    }
}
