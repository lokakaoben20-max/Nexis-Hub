plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "com.nexishub.app"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.nexishub.app"
        minSdk = 26
        targetSdk = 36
        // Numéro de version : celui de la compilation (CI), pour que chaque
        // nouvelle version s'installe par-dessus la précédente.
        versionCode = System.getenv("NEXIS_VERSION_CODE")?.toIntOrNull() ?: 1
        val appVersion = "1.0.0"
        versionName = "$appVersion ($versionCode)"
        // Version envoyée au serveur (X-App-Version) : trois nombres seulement.
        buildConfigField("String", "NEXIS_APP_VERSION", "\"$appVersion\"")
        // Adresse HTTPS du serveur. Vide : l'app tourne en démonstration,
        // sans aucun appel réseau.
        val apiBaseUrl = (System.getenv("NEXIS_API_BASE_URL") ?: "").trim()
        require(apiBaseUrl.isEmpty() || apiBaseUrl.startsWith("https://")) { "NEXIS_API_BASE_URL doit commencer par https://" }
        require(!apiBaseUrl.contains('"') && !apiBaseUrl.contains('\\')) { "NEXIS_API_BASE_URL invalide" }
        buildConfigField("String", "NEXIS_API_BASE_URL", "\"$apiBaseUrl\"")
        // Le site des liens envoyés par les bots (NEXIS_APP_LINK_URL du
        // serveur) : celui du serveur s'il n'est pas donné. Sans serveur, une
        // adresse qui n'existe pas (démonstration).
        val entryLinkUrl = (System.getenv("NEXIS_APP_LINK_URL") ?: "").trim().ifEmpty { apiBaseUrl }
        require(entryLinkUrl.isEmpty() || entryLinkUrl.startsWith("https://")) { "NEXIS_APP_LINK_URL doit commencer par https://" }
        manifestPlaceholders["entryLinkHost"] =
            if (entryLinkUrl.isEmpty()) "demo.nexishub.invalid" else requireNotNull(uri(entryLinkUrl).host) { "NEXIS_APP_LINK_URL invalide" }
        // Numéro du projet Google Cloud relié à l'app dans la Play Console,
        // pour Play Integrity (vérification du téléphone par Google). 0 :
        // celui que Google Play connaît déjà pour l'app.
        val cloudProject = (System.getenv("NEXIS_CLOUD_PROJECT_NUMBER") ?: "").trim().ifEmpty { "0" }
        require(cloudProject.all(Char::isDigit)) { "NEXIS_CLOUD_PROJECT_NUMBER : des chiffres seulement" }
        buildConfigField("long", "NEXIS_CLOUD_PROJECT_NUMBER", "${cloudProject}L")
        // Notifications push (Firebase Cloud Messaging) : les valeurs du
        // fichier google-services.json du projet Firebase, données par la CI
        // (secrets GitHub), jamais écrites dans le dépôt. Toutes ou aucune :
        // sans elles, l'app se construit sans push et ses réglages de
        // notifications restent masqués en mode serveur.
        val firebase = listOf(
            "NEXIS_FIREBASE_APP_ID" to Regex("""1:\d+:android:[0-9a-f]+"""),
            "NEXIS_FIREBASE_API_KEY" to Regex("""[A-Za-z0-9_\-]{20,80}"""),
            "NEXIS_FIREBASE_PROJECT_ID" to Regex("""[a-z][a-z0-9\-]{3,40}"""),
            "NEXIS_FIREBASE_SENDER_ID" to Regex("""\d{6,20}"""),
        ).map { (name, pattern) ->
            val value = (System.getenv(name) ?: "").trim()
            require(value.isEmpty() || pattern.matches(value)) { "$name invalide" }
            name to value
        }
        require(firebase.all { it.second.isEmpty() } || firebase.none { it.second.isEmpty() }) {
            "NEXIS_FIREBASE_* : les quatre valeurs ou aucune"
        }
        firebase.forEach { (name, value) -> buildConfigField("String", name, "\"$value\"") }
        // Environnement des jetons, le même que celui du serveur visé : « test »
        // (serveurs de test) ou « production ». Le serveur refuse l'autre.
        val pushEnvironment = (System.getenv("NEXIS_PUSH_ENVIRONMENT") ?: "").trim().ifEmpty { "test" }
        require(pushEnvironment in setOf("test", "production")) { "NEXIS_PUSH_ENVIRONMENT : test ou production" }
        buildConfigField("String", "NEXIS_PUSH_ENVIRONMENT", "\"$pushEnvironment\"")
    }

    // Clé de signature fixe de Nexis Hub, fournie par la CI (secrets GitHub).
    // Sans elle (poste de développement), Android Studio signe avec sa clé de
    // débogage locale.
    val keystorePath = System.getenv("NEXIS_KEYSTORE_PATH")
    signingConfigs {
        if (keystorePath != null) {
            create("nexis") {
                storeFile = file(keystorePath)
                storeType = "pkcs12"
                storePassword = System.getenv("NEXIS_KEYSTORE_PASSWORD")
                keyAlias = "nexis"
                keyPassword = System.getenv("NEXIS_KEYSTORE_PASSWORD")
            }
        }
    }

    buildTypes {
        debug {
            if (keystorePath != null) signingConfig = signingConfigs.getByName("nexis")
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2025.06.01")
    implementation(composeBom)
    implementation("androidx.core:core-ktx:1.16.0")
    implementation("androidx.core:core-splashscreen:1.0.1")
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.fragment:fragment-ktx:1.8.8")
    implementation("androidx.biometric:biometric:1.1.0")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")

    // Étape « Pièce d'identité » : scanner de documents de ML Kit (galerie
    // désactivée), caméra avant et vidéo sans son (CameraX), visages et angle
    // de la tête (ML Kit, modèle dans l'app, rien n'est envoyé).
    implementation("com.google.android.gms:play-services-mlkit-document-scanner:16.0.0")
    implementation("com.google.mlkit:face-detection:16.1.7")
    // Page photo du passeport : lecture de la zone de lecture automatique, sur le téléphone.
    implementation("com.google.mlkit:text-recognition:16.0.1")
    val cameraX = "1.4.2"
    implementation("androidx.camera:camera-camera2:$cameraX")
    implementation("androidx.camera:camera-lifecycle:$cameraX")
    implementation("androidx.camera:camera-video:$cameraX")
    implementation("androidx.camera:camera-view:$cameraX")
    // Vérification du téléphone et de l'app par Google, exigée par le serveur
    // pour toute sortie d'argent (backend/app/attestation.py).
    implementation("com.google.android.play:integrity:1.4.0")
    // Espace équipe : lecture du code de la console d'équipe, par l'écran de
    // Google Play (aucune autorisation caméra demandée par l'app).
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    // Notifications push : Firebase Cloud Messaging seul (ni Analytics ni
    // autre service Firebase). Configuré dans le code (NexisApplication), sans
    // le module google-services.
    implementation(platform("com.google.firebase:firebase-bom:35.1.0"))
    implementation("com.google.firebase:firebase-messaging")
    debugImplementation("androidx.compose.ui:ui-tooling")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20250517")
}
