package com.nexishub.app

import android.app.Application
import com.nexishub.app.data.ApiClient
import com.nexishub.app.data.KeystoreDeviceSigner
import com.nexishub.app.data.KeystoreSessionVault
import com.nexishub.app.data.PushSync
import com.nexishub.app.data.PushTokens
import com.nexishub.app.data.ServerConfig
import com.nexishub.app.data.Texts
import com.nexishub.app.push.PushSetup
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob

/** Ce qui vit autant que l'app : le client du serveur (UN seul, partagé par
 * l'écran et le service des notifications, pour qu'un seul renouvellement de
 * session ait lieu à la fois) et le jeton de push. */
class NexisApplication : Application() {
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

    /** Le serveur (NEXIS_API_BASE_URL à la construction), sinon `null` : démonstration. */
    val api: ApiClient? by lazy {
        ServerConfig.baseUrl(BuildConfig.NEXIS_API_BASE_URL)?.let {
            ApiClient(it, KeystoreSessionVault(this), KeystoreDeviceSigner(), appVersion = BuildConfig.NEXIS_APP_VERSION)
        }
    }

    /** Le push, seulement avec un serveur ET Firebase configuré. */
    val push: PushSync? by lazy {
        val client = api
        if (client == null || !PushSetup.configured) null else PushSync(
            PushTokens(client, BuildConfig.NEXIS_PUSH_ENVIRONMENT),
            signedIn = { client.session != null },
            allowed = { PushSetup.allowed(this) },
            currentToken = { PushSetup.token() },
        )
    }

    override fun onCreate() {
        super.onCreate()
        val texts = Texts(assets.open("textes.json").bufferedReader().use { it.readText() })
        PushSetup.start(this, texts, AppModel.defaultLanguage())
    }
}
