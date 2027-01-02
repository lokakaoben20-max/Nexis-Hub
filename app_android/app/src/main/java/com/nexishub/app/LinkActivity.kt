package com.nexishub.app

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import com.nexishub.app.data.EntryLink

/** Reçoit le lien du bot touché dans WhatsApp, Telegram ou la page web, et le
 * passe à l'app déjà ouverte (ou l'ouvre). Sans écran : sans ce relais, le
 * lien ouvrirait une deuxième fois l'app dans la messagerie. */
class LinkActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val open = Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        EntryLink.token(intent.dataString)?.let { open.putExtra(MainActivity.ENTRY_TOKEN, it) }
        startActivity(open)
        finish()
    }
}
