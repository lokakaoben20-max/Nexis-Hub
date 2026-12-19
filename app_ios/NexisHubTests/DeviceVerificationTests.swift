import CryptoKit
import XCTest
@testable import NexisHub

/// Vérification de l'iPhone par Apple, contre un faux serveur et un faux
/// App Attest.
@MainActor
final class DeviceVerificationTests: XCTestCase {
    private var api: ApiClient!
    private var signer: MemoryDeviceSigner!
    private var attest: FakeAppAttest!
    private let now = ISO8601DateFormatter().date(from: "2026-12-12T09:00:00Z")!

    override func setUp() async throws {
        FakeServer.reset()
        let vault = MemorySessionVault()
        vault.save(FakeServer.session)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [FakeServer.self]
        signer = MemoryDeviceSigner()
        let key: MemoryDeviceSigner = signer
        api = ApiClient(baseURL: URL(string: "https://nexis.test/")!, vault: vault,
                        urlSession: URLSession(configuration: configuration), signer: { key })
        attest = FakeAppAttest()
    }

    private func verification() -> DeviceVerification {
        let now = self.now
        return DeviceVerification(api: api, attest: attest, now: { now })
    }

    private func devices(_ attestation: String, expires: String?) {
        FakeServer.on("GET", "/api/app/v1/me/devices", status: 200, json: """
            {"devices": [{"id": 7, "platform": "ios", "current": true, "attestation": "\(attestation)",
              "attestation_expires_at": \(expires.map { "\"\($0)\"" } ?? "null"),
              "created_at": "2026-12-01T08:00:00", "money_unlocked_at": "2026-12-01T08:00:00"}]}
            """)
    }

    /// Même valeur que test_the_apps_compute_the_same_nonce_as_the_server.
    func testTheClientDataHashIsTheOneTheServerExpects() throws {
        let key = Data("cle-de-test".utf8).base64EncodedString()
        XCTAssertEqual(try DeviceVerification.clientDataHash(challenge: "defi-42", publicKeyBase64: key).base64EncodedString(),
                       "43Jk/8yjwfpHxOF1X/a/guwFNxWv2RdcR9kpcsBPHo4=")
    }

    func testAnUnverifiedIPhoneSendsAppleAttestationOnTheChallenge() async throws {
        devices("unverified", expires: nil)
        FakeServer.on("POST", "/api/app/v1/me/device/attestation/challenge", status: 200, json: #"{"challenge": "defi-1"}"#)
        FakeServer.on("POST", "/api/app/v1/me/device/attestation", status: 200, json: #"{"attestation": "verified"}"#)

        let verified = await verification().ensureVerified()

        XCTAssertTrue(verified)
        let expected = try DeviceVerification.clientDataHash(challenge: "defi-1", publicKeyBase64: try signer.publicKeyBase64())
        XCTAssertEqual(attest.hashes, [expected])
        let sent = try XCTUnwrap(FakeServer.body(of: "/api/app/v1/me/device/attestation"))
        XCTAssertEqual(sent["challenge"] as? String, "defi-1")
        let apple = try XCTUnwrap(sent["apple"] as? [String: String])
        XCTAssertEqual(apple["key_id"], "Y2xlLWFwcGxl")
        XCTAssertEqual(apple["attestation"], Data("attestation".utf8).base64EncodedString())
        XCTAssertNotNil(FakeServer.header("X-Request-Signature", of: "/api/app/v1/me/device/attestation"))
    }

    func testARecentVerificationIsNotRedone() async {
        devices("verified", expires: "2027-01-05T09:00:00")

        let verified = await verification().ensureVerified()

        XCTAssertTrue(verified)
        XCTAssertTrue(attest.hashes.isEmpty)
    }

    func testWithoutAppAttestNothingIsSentAndThePhoneStaysUnverified() async {
        devices("unverified", expires: nil)
        attest.isSupported = false

        let verified = await verification().ensureVerified()

        XCTAssertFalse(verified)
        XCTAssertNil(FakeServer.header("X-Request-Signature", of: "/api/app/v1/me/device/attestation/challenge"))
    }

    func testARefusalLeavesThePhoneUnverifiedWithoutError() async {
        devices("unverified", expires: nil)
        FakeServer.on("POST", "/api/app/v1/me/device/attestation/challenge", status: 200, json: #"{"challenge": "defi-2"}"#)
        FakeServer.on("POST", "/api/app/v1/me/device/attestation", status: 403,
                      json: #"{"detail": {"code": "device_attestation_refused"}}"#)

        let verified = await verification().ensureVerified()

        XCTAssertFalse(verified)
    }
}

final class FakeAppAttest: AppAttestProvider {
    var isSupported = true
    private(set) var hashes: [Data] = []

    func generateKey() async throws -> String { Data("cle-apple".utf8).base64EncodedString() }

    func attestKey(_ keyId: String, clientDataHash: Data) async throws -> Data {
        hashes.append(clientDataHash)
        return Data("attestation".utf8)
    }
}
