import CryptoKit
import Foundation
import Security

/// Adresse du serveur, écrite au moment de construire l'app
/// (`NEXIS_API_BASE_URL`, clé `NexisApiBaseURL` d'Info.plist). Vide : l'app
/// tourne en démonstration, sans aucun appel réseau.
enum ServerConfig {
    static var baseURL: URL? {
        guard let raw = Bundle.main.object(forInfoDictionaryKey: "NexisApiBaseURL") as? String else { return nil }
        let value = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        // Toujours en HTTPS : un jeton ou un code ne passe jamais en clair.
        guard !value.isEmpty, let url = URL(string: value), url.scheme == "https" else { return nil }
        return url
    }

    static var appVersion: String {
        Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "1.0.0"
    }
}

/// Préfixes des messages signés : les mêmes que le serveur
/// (`backend/app/app_sessions.py`).
enum SignedMessage {
    static func login(_ challengeId: String) -> String { "nexis-app-login-v1\n\(challengeId)" }

    static func refresh(_ refreshToken: String) -> String { "nexis-app-refresh-v1\n\(sha256Hex(refreshToken))" }

    static func request(method: String, path: String, body: Data, timestamp: String, nonce: String,
                        accessToken: String) -> String {
        ["nexis-app-request-v1", method.uppercased(), path, sha256Hex(body), timestamp, nonce,
         sha256Hex(accessToken)].joined(separator: "\n")
    }

    static func sha256Hex(_ text: String) -> String { sha256Hex(Data(text.utf8)) }

    static func sha256Hex(_ data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }
}

/// Ce qui signe pour ce téléphone : la clé de la Secure Enclave dans l'app,
/// une clé en mémoire dans les tests (le simulateur sans signature n'a pas de
/// trousseau).
protocol DeviceSigner {
    /// Clé publique au format SubjectPublicKeyInfo (DER), en base64.
    func publicKeyBase64() throws -> String
    /// Signature ECDSA P-256 / SHA-256 au format DER, en base64.
    func sign(_ message: String) throws -> String
}

/// La clé P-256 de ce téléphone, créée dans la Secure Enclave et jamais
/// exportée. Le serveur n'en connaît que la clé publique ; chaque connexion,
/// renouvellement ou demande sensible est signé par elle.
struct DeviceKey: DeviceSigner {
    private static let tag = Data("com.nexishub.app.device-key".utf8)

    let privateKey: SecKey

    /// La clé existante, ou une nouvelle. Sur le simulateur (sans Secure
    /// Enclave), la clé reste dans le trousseau.
    static func loadOrCreate() throws -> DeviceKey {
        if let existing = load() { return existing }
        var error: Unmanaged<CFError>?
        var attributes: [String: Any] = [
            kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
            kSecAttrKeySizeInBits as String: 256,
        ]
        var privateAttributes: [String: Any] = [
            kSecAttrIsPermanent as String: true,
            kSecAttrApplicationTag as String: tag,
        ]
        #if !targetEnvironment(simulator)
        attributes[kSecAttrTokenID as String] = kSecAttrTokenIDSecureEnclave
        guard let access = SecAccessControlCreateWithFlags(
            nil, kSecAttrAccessibleWhenUnlockedThisDeviceOnly, .privateKeyUsage, &error) else {
            throw NexisRefusal(code: "device_key_unavailable")
        }
        privateAttributes[kSecAttrAccessControl as String] = access
        #else
        privateAttributes[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        #endif
        attributes[kSecPrivateKeyAttrs as String] = privateAttributes
        guard let key = SecKeyCreateRandomKey(attributes as CFDictionary, &error) else {
            throw NexisRefusal(code: "device_key_unavailable")
        }
        return DeviceKey(privateKey: key)
    }

    private static func load() -> DeviceKey? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassKey,
            kSecAttrApplicationTag as String: tag,
            kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
            kSecReturnRef as String: true,
        ]
        var item: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess, let item else { return nil }
        return DeviceKey(privateKey: item as! SecKey) // swiftlint:disable:this force_cast
    }

    /// Clé publique au format SubjectPublicKeyInfo (DER), en base64 : ce que
    /// le serveur attend.
    func publicKeyBase64() throws -> String {
        guard let publicKey = SecKeyCopyPublicKey(privateKey),
              let raw = SecKeyCopyExternalRepresentation(publicKey, nil) as Data?, raw.count == 65 else {
            throw NexisRefusal(code: "device_key_unavailable")
        }
        return Self.subjectPublicKeyInfo(raw).base64EncodedString()
    }

    /// En-tête DER fixe d'une clé publique P-256 non compressée (65 octets, X9.63).
    static func subjectPublicKeyInfo(_ raw: Data) -> Data {
        let header = Data([0x30, 0x59, 0x30, 0x13, 0x06, 0x07, 0x2A, 0x86, 0x48, 0xCE, 0x3D, 0x02, 0x01,
                           0x06, 0x08, 0x2A, 0x86, 0x48, 0xCE, 0x3D, 0x03, 0x01, 0x07, 0x03, 0x42, 0x00])
        return header + raw
    }

    /// Signature ECDSA P-256 / SHA-256 au format DER, en base64.
    func sign(_ message: String) throws -> String {
        var error: Unmanaged<CFError>?
        guard let signature = SecKeyCreateSignature(
            privateKey, .ecdsaSignatureMessageX962SHA256, Data(message.utf8) as CFData, &error) as Data? else {
            throw NexisRefusal(code: "device_key_unavailable")
        }
        return signature.base64EncodedString()
    }
}

/// Les jetons de la session, gardés dans le trousseau de ce téléphone
/// seulement (jamais sauvegardés ailleurs).
struct StoredSession: Codable, Equatable {
    var accessToken: String
    var accessExpiresAt: Date
    var refreshToken: String
    var refreshExpiresAt: Date
    var deviceId: Int
    /// Le numéro tapé à la connexion (le serveur ne le renvoie que masqué).
    var phone: String? = nil
}

protocol SessionVault {
    func load() -> StoredSession?
    func save(_ session: StoredSession)
    func erase()
}

struct KeychainSessionVault: SessionVault {
    private let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.nexishub.app.session",
        kSecAttrAccount as String: "nexis",
    ]

    func load() -> StoredSession? {
        var search = query
        search[kSecReturnData as String] = true
        search[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        guard SecItemCopyMatching(search as CFDictionary, &item) == errSecSuccess, let data = item as? Data else { return nil }
        return try? JSONDecoder.nexis.decode(StoredSession.self, from: data)
    }

    func save(_ session: StoredSession) {
        guard let data = try? JSONEncoder.nexis.encode(session) else { return }
        let update: [String: Any] = [kSecValueData as String: data]
        if SecItemUpdate(query as CFDictionary, update as CFDictionary) == errSecItemNotFound {
            var add = query
            add[kSecValueData as String] = data
            add[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
            SecItemAdd(add as CFDictionary, nil)
        }
    }

    func erase() { SecItemDelete(query as CFDictionary) }
}

final class MemorySessionVault: SessionVault {
    private var session: StoredSession?
    func load() -> StoredSession? { session }
    func save(_ session: StoredSession) { self.session = session }
    func erase() { session = nil }
}

extension JSONDecoder {
    /// Dates ISO 8601 du serveur, avec ou sans fractions de seconde.
    static let nexis: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .custom { decoder in
            let text = try decoder.singleValueContainer().decode(String.self)
            if let date = ServerDate.parse(text) { return date }
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: text))
        }
        return decoder
    }()
}

extension JSONEncoder {
    static let nexis: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        return encoder
    }()
}

/// Le serveur écrit ses dates en UTC, sans fuseau (`2026-12-04T08:30:00`
/// ou avec fractions de seconde).
enum ServerDate {
    /// Python écrit jusqu'à six chiffres après la seconde : on garde la
    /// seconde entière, la précision suffit pour l'écran.
    static func parse(_ text: String) -> Date? {
        var value = text
        if value.hasSuffix("Z") { value.removeLast() }
        if let plus = value.range(of: "+00:00", options: .backwards) { value.removeSubrange(plus) }
        if let dot = value.firstIndex(of: ".") { value = String(value[..<dot]) }
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        return formatter.date(from: value + "Z")
    }
}

/// Appels à `/api/app/v1`. Les refus du serveur (`{"detail": {"code": …}}`)
/// deviennent `NexisRefusal(code:)` ; un réseau absent devient `offline`.
/// Un jeton d'accès expiré est renouvelé une seule fois, par la clé du
/// téléphone ; si le renouvellement échoue, la session est fermée.
/// Réponse lue telle quelle (un fichier), sans la décoder en JSON.
struct RawBody: Decodable {
    let data: Data

    init(data: Data) { self.data = data }

    init(from decoder: Decoder) throws {
        throw DecodingError.dataCorrupted(.init(codingPath: [], debugDescription: "lue telle quelle"))
    }
}

@MainActor
final class ApiClient {
    let baseURL: URL
    private let vault: SessionVault
    private let urlSession: URLSession
    private var refreshing: Task<StoredSession, Error>?
    /// Appelé quand le serveur ne reconnaît plus la session : l'app revient
    /// à l'écran de bienvenue.
    var onSessionLost: (() -> Void)?
    /// Le serveur répond « NexisHub est en maintenance » (503 `maintenance`).
    var onMaintenance: (() -> Void)?

    private let loadSigner: () throws -> DeviceSigner

    init(baseURL: URL, vault: SessionVault = KeychainSessionVault(), urlSession: URLSession = .shared,
         signer: @escaping () throws -> DeviceSigner = { try DeviceKey.loadOrCreate() }) {
        self.baseURL = baseURL
        self.vault = vault
        self.urlSession = urlSession
        self.loadSigner = signer
    }

    /// La clé de ce téléphone (créée au premier besoin).
    func deviceKey() throws -> DeviceSigner { try loadSigner() }

    var session: StoredSession? { vault.load() }

    func store(_ session: StoredSession) { vault.save(session) }

    /// Ferme la session : effacée d'abord de ce téléphone (une nouvelle
    /// connexion qui suivrait n'est jamais touchée), puis coupée sur le
    /// serveur avec les jetons gardés de côté. Sans réseau, le serveur la
    /// laisse expirer seule.
    func signOut() async {
        refreshing?.cancel()
        refreshing = nil
        guard let current = vault.load() else { return }
        vault.erase()
        do {
            var token = current.accessToken
            if current.accessExpiresAt <= .now.addingTimeInterval(30) {
                guard current.refreshExpiresAt > .now else { return }
                let key = try deviceKey()
                let body = RefreshBody(refreshToken: current.refreshToken,
                                       signature: try key.sign(SignedMessage.refresh(current.refreshToken)))
                let tokens: TokensBody = try await call("POST", "/auth/refresh",
                                                        body: try JSONEncoder().encode(body), authorized: false)
                token = tokens.accessToken
            }
            var request = URLRequest(url: baseURL.appending(path: "api/app/v1/auth/logout"), timeoutInterval: 20)
            request.httpMethod = "POST"
            request.httpBody = Data("{}".utf8)
            request.setValue(ServerConfig.appVersion, forHTTPHeaderField: "X-App-Version")
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
            _ = try await urlSession.data(for: request)
        } catch {
            // Déjà fermée, refusée ou sans réseau : elle expire seule sur le serveur.
        }
    }

    // MARK: Appels

    func get<T: Decodable>(_ path: String, authorized: Bool = false) async throws -> T {
        try await call("GET", path, body: nil, authorized: authorized)
    }

    /// `idempotencyKey` : la même à chaque nouvel essai de la même demande
    /// (en-tête `Idempotency-Key`) ; le serveur rend alors la même réponse.
    func send<T: Decodable>(_ method: String, _ path: String, body: some Encodable,
                            authorized: Bool = false, idempotencyKey: String? = nil) async throws -> T {
        try await call(method, path, body: try JSONEncoder.nexis.encode(body), authorized: authorized,
                       idempotencyKey: idempotencyKey)
    }

    /// Adresse d'un appel : `path` peut porter une requête (`/me/notifications?limit=30`),
    /// gardée telle quelle et jamais encodée comme une partie du chemin.
    static func url(_ base: URL, _ path: String) -> URL {
        let parts = path.split(separator: "?", maxSplits: 1, omittingEmptySubsequences: false)
        let url = base.appending(path: "api/app/v1" + parts[0])
        guard parts.count == 2, !parts[1].isEmpty,
              var components = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return url }
        components.percentEncodedQuery = String(parts[1])
        return components.url ?? url
    }

    /// Demande signée par la clé du téléphone (couper un téléphone, argent).
    /// `contentType` : celui du corps (une photo part en `image/jpeg`).
    func signed<T: Decodable>(_ method: String, _ path: String, body: Data = Data(),
                              contentType: String = "application/json") async throws -> T {
        let key = try deviceKey()
        return try await call(method, path, body: method == "GET" || method == "DELETE" ? nil : body,
                       authorized: true, signingKey: key, signedBody: body, contentType: contentType)
    }

    /// Un fichier (une photo) lu avec la session : ses octets tels quels.
    func file(_ path: String) async throws -> Data {
        let raw: RawBody = try await call("GET", path, body: nil, authorized: true)
        return raw.data
    }

    private func call<T: Decodable>(_ method: String, _ path: String, body: Data?, authorized: Bool,
                                    signingKey: DeviceSigner? = nil, signedBody: Data = Data(),
                                    contentType: String = "application/json",
                                    idempotencyKey: String? = nil, retried: Bool = false) async throws -> T {
        var token: String?
        if authorized {
            guard let current = vault.load() else { throw NexisRefusal(code: "unauthorized") }
            if current.accessExpiresAt > .now.addingTimeInterval(30) {
                token = current.accessToken
            } else {
                token = try await refreshed().accessToken
            }
        }
        let url = Self.url(baseURL, path)
        var request = URLRequest(url: url, timeoutInterval: 20)
        request.httpMethod = method
        request.setValue(ServerConfig.appVersion, forHTTPHeaderField: "X-App-Version")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if let token { request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        if let idempotencyKey { request.setValue(idempotencyKey, forHTTPHeaderField: "Idempotency-Key") }
        if let body {
            request.httpBody = body
            request.setValue(contentType, forHTTPHeaderField: "Content-Type")
        }
        if let signingKey, let token {
            let timestamp = String(Int(Date.now.timeIntervalSince1970))
            let nonce = UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased()
            // Le serveur signe le chemin et, s'il y en a une, la requête
            // (`?limit=…`), telle qu'elle part.
            let signedPath = url.path() + (url.query(percentEncoded: true).map { "?" + $0 } ?? "")
            let message = SignedMessage.request(method: method, path: signedPath, body: signedBody,
                                                timestamp: timestamp, nonce: nonce, accessToken: token)
            request.setValue(timestamp, forHTTPHeaderField: "X-Request-Timestamp")
            request.setValue(nonce, forHTTPHeaderField: "X-Request-Nonce")
            request.setValue(try signingKey.sign(message), forHTTPHeaderField: "X-Request-Signature")
        }

        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await urlSession.data(for: request)
        } catch {
            throw NexisRefusal(code: "offline")
        }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        if (200..<300).contains(status) {
            if T.self == RawBody.self, let raw = RawBody(data: data) as? T { return raw }
            do {
                return try JSONDecoder.nexis.decode(T.self, from: data)
            } catch {
                throw NexisRefusal(code: "unreadable_response")
            }
        }
        let code = (try? JSONDecoder().decode(ErrorBody.self, from: data))?.detail.code ?? "http_\(status)"
        if authorized, status == 401, !retried, code == "unauthorized" {
            // Jeton refusé avant son heure (coupé ailleurs ?) : un seul
            // renouvellement, puis on abandonne.
            _ = try await refreshed(force: true)
            return try await call(method, path, body: body, authorized: authorized, signingKey: signingKey,
                                  signedBody: signedBody, contentType: contentType,
                                  idempotencyKey: idempotencyKey, retried: true)
        }
        if status == 401, authorized {
            sessionLost()
        }
        if status == 503, code == "maintenance" {
            onMaintenance?()
        }
        throw NexisRefusal(code: code)
    }

    // MARK: Renouvellement

    /// Un seul renouvellement à la fois : le serveur coupe toute la famille
    /// de sessions si un ancien jeton de renouvellement revient.
    private func refreshed(force: Bool = false) async throws -> StoredSession {
        if let refreshing { return try await refreshing.value }
        guard let current = vault.load() else { throw NexisRefusal(code: "unauthorized") }
        if !force, current.accessExpiresAt > .now.addingTimeInterval(30) { return current }
        let task = Task<StoredSession, Error> { [weak self] in
            guard let self else { throw NexisRefusal(code: "unauthorized") }
            guard current.refreshExpiresAt > .now else { throw NexisRefusal(code: "unauthorized") }
            let key = try deviceKey()
            let body = RefreshBody(refreshToken: current.refreshToken,
                                   signature: try key.sign(SignedMessage.refresh(current.refreshToken)))
            let tokens: TokensBody = try await self.call("POST", "/auth/refresh",
                                                         body: try JSONEncoder().encode(body), authorized: false)
            var next = tokens.session
            // Le numéro tapé à la connexion reste : le serveur ne le renvoie pas.
            next.phone = current.phone
            self.vault.save(next)
            return next
        }
        refreshing = task
        defer { refreshing = nil }
        do {
            return try await task.value
        } catch let refusal as NexisRefusal where refusal.code != "offline" {
            sessionLost()
            throw refusal
        }
    }

    private func sessionLost() {
        vault.erase()
        onSessionLost?()
    }
}

struct ErrorBody: Decodable {
    struct Detail: Decodable { let code: String }
    let detail: Detail
}

struct RefreshBody: Encodable {
    let refreshToken: String
    let signature: String

    enum CodingKeys: String, CodingKey {
        case refreshToken = "refresh_token"
        case signature
    }
}

struct TokensBody: Decodable {
    let accessToken: String
    let accessExpiresAt: Date
    let refreshToken: String
    let refreshExpiresAt: Date
    let deviceId: Int
    /// Le numéro prouvé, rendu seulement à la connexion.
    let phone: String?

    enum CodingKeys: String, CodingKey {
        case phone
        case accessToken = "access_token"
        case accessExpiresAt = "access_expires_at"
        case refreshToken = "refresh_token"
        case refreshExpiresAt = "refresh_expires_at"
        case deviceId = "device_id"
    }

    var session: StoredSession {
        StoredSession(accessToken: accessToken, accessExpiresAt: accessExpiresAt, refreshToken: refreshToken,
                      refreshExpiresAt: refreshExpiresAt, deviceId: deviceId)
    }
}
