import CryptoKit
import DeviceCheck
import Foundation

/// Ce qui demande à Apple de garantir l'app et l'iPhone : App Attest dans
/// l'app, une réponse fabriquée dans les tests.
protocol AppAttestProvider {
    var isSupported: Bool { get }
    /// Nouvelle clé App Attest ; son identifiant, en base64.
    func generateKey() async throws -> String
    /// Attestation d'Apple pour cette clé et cette empreinte (CBOR).
    func attestKey(_ keyId: String, clientDataHash: Data) async throws -> Data
}

struct AppleAppAttest: AppAttestProvider {
    var isSupported: Bool { DCAppAttestService.shared.isSupported }

    func generateKey() async throws -> String {
        try await DCAppAttestService.shared.generateKey()
    }

    func attestKey(_ keyId: String, clientDataHash: Data) async throws -> Data {
        try await DCAppAttestService.shared.attestKey(keyId, clientDataHash: clientDataHash)
    }
}

/// Vérification de cet iPhone par Apple, comme le serveur l'attend
/// (`backend/app/attestation.py`) : un défi, puis l'attestation d'Apple sur
/// l'empreinte de « nexis-app-attest-v1, défi, empreinte de la clé du
/// téléphone ». Sans elle, aucune sortie d'argent ni décision d'argent d'un
/// admin ne part de cet iPhone. Une vérification vaut 30 jours ; elle est
/// refaite quand il en reste moins de 3, avec une nouvelle clé App Attest.
@MainActor
final class DeviceVerification {
    static let context = "nexis-app-attest-v1"
    private static let renewBefore: TimeInterval = 3 * 24 * 3600

    private let api: ApiClient
    private let attest: AppAttestProvider
    private let now: () -> Date

    init(api: ApiClient, attest: AppAttestProvider = AppleAppAttest(), now: @escaping () -> Date = { .now }) {
        self.api = api
        self.attest = attest
        self.now = now
    }

    /// Vrai si l'iPhone est vérifié (déjà, ou à l'instant). Ne lève jamais :
    /// sans réseau, sans App Attest (simulateur) ou refusé, on réessaiera au
    /// prochain lancement.
    @discardableResult
    func ensureVerified() async -> Bool {
        do {
            if try await stillVerified() { return true }
            return try await verify()
        } catch {
            return false
        }
    }

    private func stillVerified() async throws -> Bool {
        let body: VerificationDevicesBody = try await api.get("/me/devices", authorized: true)
        guard let current = body.devices.first(where: \.current), current.attestation == "verified",
              let expires = current.attestationExpiresAt else { return false }
        return expires > now().addingTimeInterval(Self.renewBefore)
    }

    private func verify() async throws -> Bool {
        guard attest.isSupported else { return false }
        let challenge: AttestationChallengeBody = try await api.signed("POST", "/me/device/attestation/challenge")
        let hash = try Self.clientDataHash(challenge: challenge.challenge,
                                           publicKeyBase64: try api.deviceKey().publicKeyBase64())
        let keyId = try await attest.generateKey()
        let attestation = try await attest.attestKey(keyId, clientDataHash: hash)
        let body = try JSONEncoder().encode(AttestationRequest(
            challenge: challenge.challenge,
            apple: .init(keyId: keyId, attestation: attestation.base64EncodedString())))
        let answer: AttestationAnswer = try await api.signed("POST", "/me/device/attestation", body: body)
        return answer.attestation == "verified"
    }

    /// SHA-256 de « contexte, défi, empreinte de la clé publique du
    /// téléphone », séparés par des retours à la ligne.
    static func clientDataHash(challenge: String, publicKeyBase64: String) throws -> Data {
        guard let der = Data(base64Encoded: publicKeyBase64) else { throw NexisRefusal(code: "device_key_unavailable") }
        let thumbprint = SignedMessage.sha256Hex(der)
        return Data(SHA256.hash(data: Data("\(context)\n\(challenge)\n\(thumbprint)".utf8)))
    }
}

private struct VerificationDevicesBody: Decodable {
    struct Item: Decodable {
        let current: Bool
        let attestation: String
        let attestationExpiresAt: Date?

        enum CodingKeys: String, CodingKey {
            case current, attestation
            case attestationExpiresAt = "attestation_expires_at"
        }
    }

    let devices: [Item]
}

private struct AttestationChallengeBody: Decodable {
    let challenge: String
}

private struct AttestationRequest: Encodable {
    struct Apple: Encodable {
        let keyId: String
        let attestation: String

        enum CodingKeys: String, CodingKey {
            case keyId = "key_id"
            case attestation
        }
    }

    let challenge: String
    let apple: Apple
}

private struct AttestationAnswer: Decodable {
    let attestation: String
}
