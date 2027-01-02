package com.nexishub.app.data

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject

/** Le dépôt branché au vrai serveur (`/api/app/v1`).
 *
 * Lot 1 : connexion par code (Telegram ou WhatsApp), inscription avec la
 * case des CGU, profil, catalogue, téléphones et textes juridiques ; puis la
 * cloche des notifications. Tout le reste refuse avec `not_available` et son
 * écran est masqué (`features`) : jamais une donnée fictive à côté d'une
 * vraie. */
class ServerRepository(
    private val api: ApiClient,
    /** Nom du téléphone montré dans « Mes téléphones » (« Samsung SM-A145F »). */
    private val deviceLabel: String,
    /** Langue du message déjà écrit dans WhatsApp : celle de l'app. */
    private val language: () -> String,
    /** Vérification de ce téléphone par Google (Play Integrity). */
    private val verification: DeviceVerification? = null,
    /** Firebase configuré dans cette version : le téléphone peut recevoir
     * des notifications push, leur écran de réglages s'affiche. */
    pushReady: Boolean = false,
) : NexisRepository {
    override var codeChannels: List<CodeChannel> = emptyList()
        private set
    override var communes: List<String> = emptyList()
        private set
    private var catalog: List<CatalogService> = emptyList()

    /** Les CGU en vigueur : leur date pour l'écran, leur nom de version pour
     * la case cochée envoyée au serveur. */
    private var cgu: Pair<String, LocalDate>? = null

    /** Demande de code en cours (une seule à la fois). */
    private var challengeId: String? = null

    /** La cloche est branchée, et les réglages des notifications quand le
     * push l'est ; le reste viendra lot par lot. */
    override val features: Set<AppFeature> =
        if (pushReady) setOf(AppFeature.BELL, AppFeature.NOTIFICATIONS) else setOf(AppFeature.BELL)
    override val codeComesFromChannelLink = true
    override val hasStoredSession: Boolean get() = api.session != null

    override val signupTermsVersion: LocalDate get() = cgu?.second ?: LocalDate.MIN

    /** Pas encore branché : l'écran « Devenir prestataire » est masqué. */
    override val providerTermsVersion: LocalDate = LocalDate.MIN
    override val orgTermsVersion: LocalDate = LocalDate.MIN

    // --- Avant la connexion ---

    override suspend fun serviceInMaintenance(): Boolean =
        api.get("/config").optBoolean("maintenance", false)

    override suspend fun prepare() {
        val config = api.get("/config")
        val channels = readStrings(config, "channels").mapNotNull { name ->
            CodeChannel.entries.firstOrNull { it.name.equals(name, ignoreCase = true) }
        }
        val body = api.get("/catalog")
        val excluded = readStrings(body, "client_excluded_services").toSet()
        val services = parse {
            val specialties = body.getJSONObject("specialties")
            val items = body.getJSONArray("services")
            (0 until items.length()).map { items.getJSONObject(it) }
                .filter { it.getString("key") !in excluded }
                .map { catalogService(it, specialties.optJSONArray(it.getString("key"))) }
        }
        val terms = api.get("/legal/documents/cgu")
        val version = parse { terms.getString("version") }
        val effective = date(terms, "effective_at")
        // Tout ou rien : une liste à moitié chargée ne s'affiche jamais.
        codeChannels = channels
        communes = readStrings(body, "communes")
        catalog = services
        cgu = version to effective
    }

    override suspend fun restoreSession(): Boolean {
        if (api.session == null) return false
        return try {
            val me = api.get("/me", authorized = true)
            if (me.isNull("profile")) {
                // Inscription laissée en route : on repart de l'accueil, par code.
                api.signOut()
                false
            } else {
                true
            }
        } catch (refusal: NexisRefusal) {
            // Sans réseau, la session reste : les écrans réessaieront. Un refus
            // du serveur l'a déjà effacée.
            refusal.code == "offline" || api.session != null
        }
    }

    override suspend fun verifyDevice() {
        verification?.ensureVerified()
    }

    override suspend fun sendCode(phone: String, channel: CodeChannel): String? {
        if (!DrcPhone.parse(phone).isValid || channel !in codeChannels) throw NexisRefusal("invalid_request")
        val body = api.send(
            "POST", "/auth/challenges",
            JSONObject()
                .put("phone", phone)
                .put("channel", channel.name.lowercase())
                .put("public_key", api.deviceKey.publicKeyBase64())
                .put("language", serverLanguage()),
        )
        challengeId = parse { body.getString("public_id") }
        return body.optStringOrNull("telegram_link") ?: body.optStringOrNull("whatsapp_link")
    }

    override suspend fun verifyCode(phone: String, code: String): Boolean {
        val id = challengeId ?: throw NexisRefusal("code_expired")
        val key = api.deviceKey
        val tokens = api.send(
            "POST", "/auth/challenges/$id/verify",
            JSONObject()
                .put("code", code)
                .put("public_key", key.publicKeyBase64())
                .put("signature", key.sign(SignedMessage.login(id)))
                .put("platform", "android")
                .put("label", deviceLabel),
        )
        challengeId = null
        api.store(StoredSession.fromTokens(tokens, phone = phone))
        val me = api.get("/me", authorized = true)
        return !me.isNull("profile")
    }

    override suspend fun registerClient(
        phone: String, firstName: String, lastName: String,
        commune: String, acceptedTermsVersion: LocalDate?,
    ) {
        // Seule la version en vigueur, montrée à la personne, est envoyée :
        // le serveur refuse toute autre (et tout profil sans case cochée).
        val current = cgu
        val terms = if (current != null && acceptedTermsVersion == current.second) {
            JSONArray().put(
                JSONObject().put("document_key", LegalDocumentKey.CGU.serverKey).put("version", current.first),
            )
        } else {
            null
        }
        api.send("PUT", "/me/profile", profileBody(firstName, lastName, commune, terms), authorized = true)
    }

    override suspend fun signOut() {
        challengeId = null
        api.signOut()
    }

    // --- Profil et compte ---

    override suspend fun profile(): Profile {
        val me = api.get("/me", authorized = true)
        val profile = me.optJSONObject("profile") ?: throw NexisRefusal("profile_missing")
        return parse {
            Profile(
                firstName = profile.getString("first_name"),
                lastName = profile.optStringOrNull("last_name") ?: "",
                phone = api.session?.phone ?: "",
                commune = profile.optStringOrNull("commune") ?: "",
                termsVersion = null,
            )
        }
    }

    // --- Photo de profil ---

    override suspend fun profilePhotoState(): ProfilePhotoState =
        photoState(api.get("/me", authorized = true).optJSONObject("profile_photo"))

    override suspend fun profilePhoto(): ByteArray? = try {
        api.file("/me/profile-photo")
    } catch (refusal: NexisRefusal) {
        if (refusal.code == "photo_not_found") null else throw refusal
    }

    override suspend fun setProfilePhoto(jpeg: ByteArray): ProfilePhotoState =
        photoState(api.signedFile("PUT", "/me/profile-photo", jpeg, "image/jpeg").optJSONObject("profile_photo"))

    override suspend fun removeProfilePhoto(): ProfilePhotoState =
        photoState(api.signed("DELETE", "/me/profile-photo").optJSONObject("profile_photo"))

    /** `profile_photo` du serveur : la photo de la personne et le dernier refus. */
    private fun photoState(body: JSONObject?): ProfilePhotoState {
        if (body == null) return ProfilePhotoState()
        return parse {
            ProfilePhotoState(
                status = ProfilePhotoState.Status.of(body.optJSONObject("photo")?.getString("status")),
                refusal = body.optJSONObject("rejected")?.let { ProfilePhotoState.Refusal.of(it.getString("reason_code")) },
            )
        }
    }

    override suspend fun updateProfile(firstName: String, lastName: String, commune: String): Profile {
        api.send("PUT", "/me/profile", profileBody(firstName, lastName, commune, null), authorized = true)
        return profile()
    }

    override suspend fun serviceCatalog(): List<CatalogService> {
        if (catalog.isEmpty()) prepare()
        return catalog
    }

    override suspend fun devices(): List<AppDevice> {
        val body = api.get("/me/devices", authorized = true)
        return parse {
            val items = body.getJSONArray("devices")
            (0 until items.length()).map { items.getJSONObject(it) }
                .filter { it.isNull("revoked_at") }
                .map { device ->
                    val platform = if (device.getString("platform") == "ios") DevicePlatform.IOS else DevicePlatform.ANDROID
                    AppDevice(
                        id = device.getInt("id"),
                        label = device.optStringOrNull("label") ?: if (platform == DevicePlatform.IOS) "iPhone" else "Android",
                        platform = platform,
                        addedAt = instant(device, "created_at"),
                        lastSeenAt = device.optStringOrNull("last_seen_at")?.let { ServerDate.parse(it) },
                        // Toujours donnée par le serveur : sans elle, la réponse est refusée.
                        moneyUnlockedAt = instant(device, "money_unlocked_at"),
                        isCurrent = device.optBoolean("current", false),
                    )
                }
                .sortedByDescending { it.isCurrent }
        }
    }

    override suspend fun notifications(before: Int?): NotificationPage {
        // La requête fait partie du chemin signé : nombres seulement, dans
        // l'ordre où le serveur les relit.
        val path = "/me/notifications?limit=$NOTIFICATION_PAGE_SIZE" + (before?.let { "&before=$it" } ?: "")
        val body = api.signed("GET", path)
        return parse {
            val items = body.getJSONArray("notifications")
            NotificationPage(
                items = (0 until items.length()).map { notification(items.getJSONObject(it)) },
                unreadCount = body.getInt("unread_count"),
                nextBefore = if (body.isNull("next_before")) null else body.getInt("next_before"),
            )
        }
    }

    override suspend fun markNotificationRead(id: Int): AppNotification {
        val body = api.signed("POST", "/me/notifications/$id/read")
        return parse { notification(body.getJSONObject("notification")) }
    }

    override suspend fun signOutDevice(id: Int) {
        api.signed("DELETE", "/me/devices/$id")
    }

    // --- Espace équipe ---

    override suspend fun isTeamMember(): Boolean =
        api.get("/me", authorized = true).optBoolean("admin", false)

    private fun loginBody(code: ConsoleCode) = JSONObject().put("login_id", code.loginId).put("code", code.code)

    override suspend fun lookConsoleLogin(code: ConsoleCode): ConsoleLoginRequest {
        val body = api.signed("POST", "/admin/console-logins/look", loginBody(code))
        return parse {
            val login = body.getJSONObject("login")
            ConsoleLoginRequest(code, login.getString("browser"), login.getInt("session_hours"))
        }
    }

    override suspend fun approveConsoleLogin(code: ConsoleCode) {
        api.signed("POST", "/admin/console-logins/approve", loginBody(code))
    }

    override suspend fun refuseConsoleLogin(code: ConsoleCode) {
        api.signed("POST", "/admin/console-logins/refuse", loginBody(code))
    }

    override suspend fun consoleComputers(): List<ConsoleComputer> {
        val body = api.signed("GET", "/admin/console-sessions")
        return parse {
            val items = body.getJSONArray("sessions")
            (0 until items.length()).map { items.getJSONObject(it) }.map { item ->
                ConsoleComputer(
                    id = item.getInt("id"),
                    browser = item.getString("browser"),
                    since = instant(item, "created_at"),
                    closesAt = instant(item, "expires_at"),
                    confirmsHere = item.optBoolean("confirms_here", false),
                )
            }
        }
    }

    override suspend fun closeConsole(id: Int) {
        api.signed("DELETE", "/admin/console-sessions/$id")
    }

    override suspend fun teamConfirmations(): List<TeamConfirmation> {
        val body = api.signed("GET", "/admin/confirmations")
        return parse {
            val items = body.getJSONArray("confirmations")
            (0 until items.length()).map { items.getJSONObject(it) }.map { item ->
                val choices = item.getJSONArray("choices")
                TeamConfirmation(
                    id = item.getString("id"),
                    decision = teamDecision(item.getString("action"), item.getJSONObject("details")),
                    choices = (0 until choices.length()).map { choices.getInt(it) },
                    browser = item.optStringOrNull("browser"),
                    expiresAt = instant(item, "expires_at"),
                )
            }
        }
    }

    override suspend fun confirmTeamDecision(id: String, number: Int): TeamOutcome {
        val body = api.signed("POST", "/admin/confirmations/$id/confirm", JSONObject().put("number", number))
        return parse {
            if (body.getString("status") == "done") TeamOutcome.Done
            else TeamOutcome.Failed(body.optStringOrNull("result_code") ?: "failed")
        }
    }

    override suspend fun refuseTeamDecision(id: String) {
        api.signed("POST", "/admin/confirmations/$id/refuse")
    }

    override suspend fun legalDocuments(): List<LegalDocument> {
        val body = api.get("/me/legal", authorized = true)
        return parse {
            val items = body.getJSONArray("documents")
            (0 until items.length()).map { items.getJSONObject(it) }.mapNotNull { item ->
                val key = LegalDocumentKey.entries.firstOrNull { it.serverKey == item.getString("document_key") }
                    ?: return@mapNotNull null
                LegalDocument(
                    key = key,
                    version = date(item, "effective_at"),
                    acceptedAt = item.optStringOrNull("accepted_at")?.let { ServerDate.parse(it) }?.atZone(ZoneOffset.UTC)?.toLocalDate(),
                )
            }
        }
    }

    override suspend fun legalText(key: LegalDocumentKey): LegalText {
        val body = api.get("/legal/documents/${key.serverKey}")
        return LegalText(key = key, version = date(body, "effective_at"), text = body.optStringOrNull("text"))
    }

    // --- Pas encore branché (écrans masqués) ---

    private fun notYet(): Nothing = throw NexisRefusal("not_available")

    override suspend fun wallet(): Wallet = notYet()
    override suspend fun missions(): List<Mission> = notYet()
    override suspend fun movements(): List<Movement> = notYet()
    override suspend fun requestService(draft: ServiceRequestDraft) {
        val key = draft.service.serverKey
        if (!draft.isComplete || key == null) throw IllegalArgumentException("Invalid service request")
        val body = JSONObject()
            .put("creation_key", draft.creationKey)
            .put("service", key)
            .put("commune", draft.commune)
            .put("description", draft.description.trim())
        draft.specialty?.let { specialty ->
            body.put("specialty_code", specialty.code)
            specialty.sheet?.let { body.put("sheet_version", it.version) }
        }
        draft.mode?.let { body.put("mode", it.wire) }
        draft.place?.let { body.put("place_type", it.wire) }
        draft.location?.let {
            body.put("destination", JSONObject()
                .put("latitude", it.latitude).put("longitude", it.longitude).put("landmark", it.landmark))
        }
        val created = api.send("POST", "/missions", body, authorized = true)
        parse { created.getJSONObject("mission").getInt("mission_id") }
    }

    override suspend fun sendFreeRequest(title: String, text: String, key: String) {
        // Sans service, le serveur ne garde qu'un texte : le type de besoin
        // tapé par la personne en est la première ligne.
        val heading = title.trim()
        val detail = text.trim()
        val body = JSONObject().put("description", if (heading.isEmpty()) detail else "$heading\n$detail")
        val sent = api.send("POST", "/me/service-requests", body, authorized = true, idempotencyKey = key)
        parse { sent.getJSONObject("service_request").getInt("id") }
    }

    override suspend fun reportMissingSpecialty(service: CatalogService, specialty: String, text: String, key: String) {
        val serviceKey = service.serverKey ?: throw IllegalArgumentException("Invalid service request")
        val body = JSONObject()
            .put("service_key", serviceKey)
            .put("requested_specialty", specialty.trim())
            .put("description", text.trim())
        val sent = api.send("POST", "/me/service-requests", body, authorized = true, idempotencyKey = key)
        parse { sent.getJSONObject("service_request").getInt("id") }
    }
    override suspend fun applyAsProvider(
        services: List<String>, communes: List<String>, identity: IdentityCapture,
        portfolio: Portfolio, acceptedTermsVersion: LocalDate?,
    ): Unit = notYet()
    override suspend fun providerServices(): List<String> = notYet()
    override suspend fun portfolio(): Portfolio = notYet()
    override suspend fun portfolioRequest(): PortfolioRequest? = notYet()
    override suspend fun sendPortfolio(portfolio: Portfolio): Unit = notYet()
    override suspend fun mission(id: Int): Mission = notYet()
    override suspend fun quotes(missionId: Int): List<Quote> = notYet()
    override suspend fun providerShowcase(quoteId: Int): ProviderShowcase? = notYet()
    override suspend fun payAccounts(): List<PayAccount> = notYet()
    override suspend fun pay(missionId: Int, quoteId: Int, operator: MobileOperator): Mission = notYet()
    override suspend fun confirmDone(missionId: Int): Mission = notYet()
    override suspend fun reviewMission(missionId: Int, rating: Int, comment: String): Mission = notYet()
    override suspend fun dispute(missionId: Int): Dispute? = notYet()
    override suspend fun reportProblem(missionId: Int, reason: DisputeReason, text: String): Dispute = notYet()
    override suspend fun providerHome(): ProviderHome = notYet()
    override suspend fun setInService(value: Boolean): Unit = notYet()
    override suspend fun providerRequest(missionId: Int): ProviderRequest = notYet()
    override suspend fun previewQuote(missionId: Int, draft: QuoteDraft): QuotePreview = notYet()
    override suspend fun sendQuote(missionId: Int, draft: QuoteDraft): Unit = notYet()
    override suspend fun reviseQuote(missionId: Int, draft: QuoteDraft): Unit = notYet()
    override suspend fun providerJob(missionId: Int): ProviderJob = notYet()
    override suspend fun setSharing(missionId: Int, value: Boolean): ProviderJob = notYet()
    override suspend fun leaveForJob(missionId: Int): ProviderJob = notYet()
    override suspend fun signalArrival(missionId: Int): ProviderJob = notYet()
    override suspend fun enterPresenceCode(missionId: Int, code: String): PresenceResult = notYet()
    override suspend fun finishJob(missionId: Int): ProviderJob = notYet()
    override suspend fun organizations(): List<Organization> = notYet()
    override suspend fun organization(id: Int): Organization = notYet()
    override suspend fun orgMissions(orgId: Int): List<Mission> = notYet()
    override suspend fun orgMovements(orgId: Int): List<Movement> = notYet()
    override suspend fun inviteMember(orgId: Int, phone: String, role: OrgRole): Unit = notYet()
    override suspend fun addWithdrawNumber(orgId: Int, operator: MobileOperator, number: String): Unit = notYet()
    override suspend fun requestOrgWithdrawal(orgId: Int, amount: Money, numberId: Int): Unit = notYet()
    override suspend fun setMemberRights(orgId: Int, memberId: Int, rights: Set<OrgRight>): Unit = notYet()
    override suspend fun assignMembers(orgId: Int, missionId: Int, memberIds: List<Int>): Unit = notYet()
    override suspend fun createOrganization(
        draft: OrgDraft, acceptedTermsVersion: LocalDate?, identity: IdentityCapture?,
    ): Organization = notYet()
    override suspend fun replaceDocument(orgId: Int, kind: OrgDocKind): Unit = notYet()

    // --- Conversion ---

    private fun serverLanguage(): String = language().takeIf { it in setOf("fr", "ln", "en") } ?: "fr"

    private fun profileBody(firstName: String, lastName: String, commune: String, terms: JSONArray?) = JSONObject()
        .put("first_name", firstName)
        .put("last_name", lastName)
        .put("commune", commune)
        .put("terms", terms ?: JSONObject.NULL)

    private companion object {
        /** Couleur du carré de chaque service : un choix de design de l'app,
         * pas une donnée du serveur. */
        const val NEUTRAL = 0xFF5B667AL

        /** Services du serveur qui n'ont pas d'entrée dans [Service] : mêmes
         * couleurs que la Mini App (SERVICE_ICONS de main.js). */
        val COLORS_BY_ID: Map<String, Long> = mapOf(
            "peinture" to 0xFFB4531AL,
            "demenagement" to 0xFF2B6CB0L,
            "electromenager" to 0xFF0E7C86L,
            "montage_et_petites_reparations" to 0xFF8A5A00L,
            "bureautique" to 0xFF3F51B5L,
            "redaction_et_correction" to 0xFF7A3E9DL,
            "creation_web" to 0xFF0B6E99L,
            "montage_et_sous_titrage" to 0xFFB83280L,
            "reseaux_sociaux" to 0xFFC2410CL,
            "assistance_virtuelle" to 0xFF1F7A5CL,
            "traduction" to 0xFF5B4BC4L,
            "comptabilite" to 0xFF2F6B3AL,
            "cours_en_ligne" to 0xFFA3366BL,
            "plans_et_dessin_technique" to 0xFF1D5F8CL,
            "solaire_et_groupes" to 0xFFB7791FL,
            "soudure_et_ferronnerie" to 0xFF9C3D10L,
            "desinsectisation" to 0xFF4D7C0FL,
            "tv_antennes_cameras" to 0xFF334E9EL,
            "vitrerie_et_aluminium" to 0xFF2C7A9BL,
            "reparation_telephones" to 0xFF4A5A8AL,
            "mecanique_auto_moto" to 0xFF5E4B3CL,
            "esthetique_et_ongles" to 0xFFB0417AL,
            "cuisine_a_domicile" to 0xFFA8551EL,
        )

        fun catalogService(item: JSONObject, specialties: JSONArray?): CatalogService {
            val key = item.getString("key")
            val id = key.removePrefix("service_")
            val names = strings(item.getJSONObject("names"))
            val service = Service.entries.firstOrNull { it.name.equals(id, ignoreCase = true) }
            return CatalogService(
                id = id, baseName = names["fr"] ?: id, color = service?.color ?: COLORS_BY_ID[id] ?: NEUTRAL,
                translations = names, service = service, serverKey = key,
                specialties = (0 until (specialties?.length() ?: 0)).mapNotNull { specialty(specialties!!.getJSONObject(it)) },
                category = if (item.isNull("category")) null else item.optString("category").takeIf { it.isNotBlank() },
            )
        }

        /** Une spécialité dont l'app ne connaît pas un mode, ou dont la fiche
         * est illisible, n'est pas proposée : elle ne pourrait pas être demandée
         * (le serveur attend la version de la fiche que le client a lue). */
        fun specialty(item: JSONObject): CatalogSpecialty? {
            val wire = item.getJSONArray("modes").let { array -> (0 until array.length()).map { array.getString(it) } }
            val modes = wire.mapNotNull { InterventionMode.fromWire(it) }
            if (modes.isEmpty() || modes.size != wire.size) return null
            val sheet = if (item.isNull("sheet")) null else sheet(item.getJSONObject("sheet")) ?: return null
            return CatalogSpecialty(item.getString("code"), strings(item.getJSONObject("names")), modes, sheet)
        }

        fun sheet(item: JSONObject): SpecialtySheet? = try {
            val version = item.getString("version")
            val content = item.getJSONObject("content")
            val texts = content.keys().asSequence().associateWith { language ->
                val text = content.getJSONObject(language)
                SheetText(text.getString("description"), lines(text, "included"), lines(text, "excluded"))
            }
            if (version.isBlank() || "fr" !in texts) null else SpecialtySheet(version, texts)
        } catch (error: JSONException) {
            null
        }

        private fun lines(json: JSONObject, key: String): List<String> =
            json.getJSONArray(key).let { array -> (0 until array.length()).map { array.getString(it) } }

        fun strings(json: JSONObject): Map<String, String> =
            json.keys().asSequence().associateWith { json.getString(it) }

        fun readStrings(json: JSONObject, key: String): List<String> = parse {
            val array = json.getJSONArray(key)
            (0 until array.length()).map { array.getString(it) }
        }

        /** Détails d'une décision de la console, tels que le serveur les relit. */
        fun teamDecision(action: String, details: JSONObject): TeamDecision {
            if (details.has("unavailable")) return TeamDecision.Unavailable
            return when (action) {
                "payout_approve", "payout_reject" -> {
                    val payout = details.getJSONObject("payout")
                    TeamDecision.Payout(
                        approve = action == "payout_approve",
                        name = payout.optStringOrNull("requested_by_name") ?: "",
                        net = serverMoney(payout.optStringOrNull("net"), payout.optStringOrNull("currency")),
                        operator = payout.optStringOrNull("operator") ?: "",
                        phone = payout.optStringOrNull("phone") ?: "",
                        reason = details.optStringOrNull("reason"),
                    )
                }
                "dispute_decide" -> {
                    val dispute = details.getJSONObject("dispute")
                    val currency = dispute.optStringOrNull("currency")
                    TeamDecision.Dispute(
                        missionId = dispute.getInt("mission_id"),
                        decision = dispute.getString("decision"),
                        client = dispute.optStringOrNull("client_name") ?: "",
                        provider = dispute.optStringOrNull("provider_name") ?: "",
                        paid = serverMoney(dispute.optStringOrNull("total_client"), currency),
                        providerShare = serverMoney(dispute.optStringOrNull("net_provider"), currency),
                        percentage = if (dispute.isNull("provider_percentage")) null else dispute.getDouble("provider_percentage").toInt(),
                    )
                }
                "mismatch_resolve" -> {
                    val intent = details.getJSONObject("intent")
                    TeamDecision.Mismatch(
                        toWallet = details.getString("decision") == "credit_wallet",
                        client = intent.optStringOrNull("client_name") ?: "",
                        missionId = if (intent.isNull("mission_id")) null else intent.getInt("mission_id"),
                        asked = serverMoney(intent.optStringOrNull("amount"), intent.optStringOrNull("currency")),
                        received = serverMoney(
                            intent.optStringOrNull("received_amount"),
                            intent.optStringOrNull("received_currency") ?: intent.optStringOrNull("currency"),
                        ),
                        from = listOfNotNull(intent.optStringOrNull("operator"), intent.optStringOrNull("phone")).joinToString(" "),
                    )
                }
                // Un interrupteur inconnu de cette version : rien à confirmer à l'aveugle.
                "switch_open" -> SwitchName.fromServer(details.optStringOrNull("switch"))
                    ?.let { TeamDecision.SwitchOpen(name = it, reason = details.optStringOrNull("reason") ?: "") }
                    ?: TeamDecision.Unavailable
                "rate_set" -> {
                    val rate = details.getJSONObject("rate")
                    val new = DollarRate.fromServer(rate.optStringOrNull("new_rate"))
                    val written = rate.optStringOrNull("current_rate")
                    val current = DollarRate.fromServer(written)
                    // Un taux illisible ne se confirme pas à l'aveugle.
                    if (new == null || (written != null && current == null)) TeamDecision.Unavailable
                    else TeamDecision.Rate(new, current, rate.optStringOrNull("reason") ?: "")
                }
                "diagnostic_held_decide" -> {
                    val held = details.getJSONObject("diagnostic")
                    val decision = held.optStringOrNull("decision")
                    val amount = serverMoney(held.optStringOrNull("amount"), held.optStringOrNull("currency"))
                    if (amount == null || decision !in setOf("refund", "release")) TeamDecision.Unavailable
                    else TeamDecision.HeldDiagnostic(
                        refund = decision == "refund",
                        missionId = held.getInt("mission_id"),
                        client = held.optStringOrNull("client_name") ?: "",
                        provider = held.optStringOrNull("provider_name") ?: "",
                        amount = amount,
                    )
                }
                else -> TeamDecision.Unavailable
            }
        }

        /** Lignes par page de la cloche (le serveur en accepte 50 au plus). */
        const val NOTIFICATION_PAGE_SIZE = 30

        fun notification(json: JSONObject): AppNotification = parse {
            AppNotification(
                id = json.getInt("id"),
                kind = json.getString("kind"),
                title = json.getString("title"),
                message = json.getString("body"),
                missionId = if (json.isNull("mission_id")) null else json.getInt("mission_id"),
                at = instant(json, "created_at"),
                read = json.getBoolean("read"),
            )
        }

        fun instant(json: JSONObject, key: String): Instant =
            parse { ServerDate.parse(json.getString(key)) } ?: throw NexisRefusal("unreadable_response")

        /** Les versions juridiques sont datées du jour UTC de leur entrée en vigueur. */
        fun date(json: JSONObject, key: String): LocalDate = instant(json, key).atZone(ZoneOffset.UTC).toLocalDate()

        /** Une réponse incomplète devient un refus lisible, jamais un plantage. */
        inline fun <T> parse(block: () -> T): T = try {
            block()
        } catch (error: JSONException) {
            throw NexisRefusal("unreadable_response")
        }
    }
}

internal fun JSONObject.optStringOrNull(key: String): String? =
    if (isNull(key)) null else optString(key).takeIf { it.isNotEmpty() }
