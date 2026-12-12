"""Vérification des téléphones par Apple (App Attest) et Google (Play
Integrity) : backend/app/attestation.py et les deux routes de l'API de l'app.

Les attestations d'Apple sont fabriquées ici avec une racine de test (la vraie
racine d'Apple n'est vérifiée que par son empreinte) ; les verdicts de Google
viennent d'un faux `decodeIntegrityToken`."""

import base64
import hashlib
import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from backend.app import app_sessions, attestation, models
from backend.app.app_auth import AuthError
from backend.tests.test_app_public_api import (  # noqa: F401 (fixtures)
    API,
    Phone,
    alerts,
    bearer,
    client,
    env,
    login,
    signed_post,
)

NOW = datetime(2026, 12, 12, 9, 0, 0)
APP_ID = "ABCDE12345.com.nexishub.app"
PACKAGE = "com.nexishub.app"
PLAY_CERT = hashlib.sha256(b"certificat de signature de Google Play").digest()
_nonces = iter(range(10**6))


def nonce():
    return f"nonce-attest-{next(_nonces):020d}"


# --- CBOR -------------------------------------------------------------------------


def cbor(value) -> bytes:
    """Encodeur CBOR minimal, pour fabriquer les attestations de test."""

    def head(major, argument):
        if argument < 24:
            return bytes([major << 5 | argument])
        for info, size in ((24, 1), (25, 2), (26, 4), (27, 8)):
            if argument < 1 << (8 * size):
                return bytes([major << 5 | info]) + argument.to_bytes(size, "big")
        raise ValueError(argument)

    if isinstance(value, bool) or value is None:
        raise TypeError(value)
    if isinstance(value, int):
        return head(0, value) if value >= 0 else head(1, -1 - value)
    if isinstance(value, bytes):
        return head(2, len(value)) + value
    if isinstance(value, str):
        data = value.encode()
        return head(3, len(data)) + data
    if isinstance(value, list):
        return head(4, len(value)) + b"".join(cbor(item) for item in value)
    if isinstance(value, dict):
        return head(5, len(value)) + b"".join(cbor(k) + cbor(v) for k, v in value.items())
    raise TypeError(value)


@pytest.mark.parametrize("value", [0, 23, 24, 500, 70000, -1, -300, b"", b"\x00" * 300, "fmt", [1, [2, b"x"]], {"a": {1: b"y"}}])
def test_the_cbor_reader_reads_what_an_attestation_holds(value):
    assert attestation.cbor_loads(cbor(value)) == value


@pytest.mark.parametrize(
    "data",
    [
        b"",  # rien
        b"\x5f\x41a\xff",  # longueur indéfinie
        b"\x45abc",  # plus court qu'annoncé
        b"\x01\x02",  # octets en trop
        b"\xa2\x61a\x01\x61a\x02",  # clé en double
        b"\xf5",  # « vrai » : jamais dans une attestation
        b"\x81" * 20 + b"\x00",  # trop profond
    ],
)
def test_the_cbor_reader_refuses_anything_else(data):
    with pytest.raises(ValueError):
        attestation.cbor_loads(data)


# --- Apple ------------------------------------------------------------------------


def test_the_embedded_apple_root_is_the_one_apple_publishes():
    root = attestation.apple_root()
    assert root.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value == "Apple App Attestation Root CA"
    assert root.fingerprint(hashes.SHA256()).hex() == attestation.APPLE_ROOT_SHA256


def _name(text):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, text)])


def _cert(subject_key, issuer_key, subject, issuer, *, ca, extensions=(), not_after=None):
    builder = (
        x509.CertificateBuilder()
        .subject_name(_name(subject))
        .issuer_name(_name(issuer))
        .public_key(subject_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime(2026, 1, 1, tzinfo=timezone.utc))
        .not_valid_after(not_after or datetime(2027, 1, 1, tzinfo=timezone.utc))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
    )
    for extension in extensions:
        builder = builder.add_extension(extension, critical=False)
    return builder.sign(issuer_key, hashes.SHA256())


class AppleDevice:
    """Ce que ferait la Secure Enclave et le serveur d'Apple, avec une racine
    de test."""

    def __init__(self):
        self.root_key = ec.generate_private_key(ec.SECP384R1())
        self.root = _cert(self.root_key, self.root_key, "Racine de test", "Racine de test", ca=True)
        self.intermediate_key = ec.generate_private_key(ec.SECP384R1())
        self.intermediate = _cert(self.intermediate_key, self.root_key, "Intermédiaire", "Racine de test", ca=True)
        self.key = ec.generate_private_key(ec.SECP256R1())
        point = self.key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        self.key_id = hashlib.sha256(point).digest()

    def attest(self, client_data_hash, *, app_id=APP_ID, counter=0, aaguid=attestation.AAGUID_PRODUCTION,
               credential_id=None, nonce_override=None, not_after=None, chain=None):
        auth_data = (
            hashlib.sha256(app_id.encode()).digest()
            + b"\x40"
            + counter.to_bytes(4, "big")
            + aaguid
            + len(credential_id or self.key_id).to_bytes(2, "big")
            + (credential_id or self.key_id)
            + b"\xa0"  # clé publique COSE (non lue)
        )
        nonce = nonce_override or hashlib.sha256(auth_data + client_data_hash).digest()
        extension_value = b"\x30\x24\xa1\x22\x04\x20" + nonce
        credential = _cert(
            self.key, self.intermediate_key, "Clé App Attest", "Intermédiaire", ca=False,
            extensions=[x509.UnrecognizedExtension(attestation.APPLE_NONCE_OID, extension_value)],
            not_after=not_after,
        )
        der = [c.public_bytes(serialization.Encoding.DER) for c in (chain or [credential, self.intermediate])]
        document = {"fmt": "apple-appattest", "attStmt": {"x5c": der, "receipt": b"recu"}, "authData": auth_data}
        return base64.b64encode(cbor(document)).decode(), base64.b64encode(self.key_id).decode()


HASH = hashlib.sha256(b"donnees du client").digest()


def verify_apple(device, evidence, key_id, *, client_hash=HASH, development_allowed=False, now=NOW):
    attestation.verify_apple(
        attestation_b64=evidence, key_id_b64=key_id, client_data_hash=client_hash, now=now,
        root=device.root, app_ids=[APP_ID], development_allowed=development_allowed,
    )


def apple_refused(reason, device, evidence, key_id, **kwargs):
    with pytest.raises(attestation.AttestationRefused) as error:
        verify_apple(device, evidence, key_id, **kwargs)
    assert error.value.reason == reason


def test_a_real_app_attest_key_of_our_app_passes():
    device = AppleDevice()
    verify_apple(device, *device.attest(HASH))


def test_an_attestation_made_for_other_client_data_is_refused():
    device = AppleDevice()
    apple_refused("apple_nonce_mismatch", device, *device.attest(HASH), client_hash=hashlib.sha256(b"autre").digest())


def test_an_attestation_of_another_app_is_refused():
    device = AppleDevice()
    apple_refused("apple_app_id_mismatch", device, *device.attest(HASH, app_id="ABCDE12345.com.autre.app"))


def test_a_key_already_used_is_refused():
    device = AppleDevice()
    apple_refused("apple_counter", device, *device.attest(HASH, counter=3))


def test_a_development_key_is_refused_unless_allowed():
    device = AppleDevice()
    evidence = device.attest(HASH, aaguid=attestation.AAGUID_DEVELOPMENT)
    apple_refused("apple_environment", device, *evidence)
    verify_apple(device, *evidence, development_allowed=True)


def test_a_key_id_that_is_not_the_certificate_key_is_refused():
    device = AppleDevice()
    evidence, _ = device.attest(HASH)
    apple_refused("apple_key_id_mismatch", device, evidence, base64.b64encode(b"\x01" * 32).decode())


def test_a_credential_id_that_is_not_the_key_is_refused():
    device = AppleDevice()
    apple_refused("apple_credential_id_mismatch", device, *device.attest(HASH, credential_id=b"\x02" * 32))


def test_a_chain_from_another_root_is_refused():
    device, impostor = AppleDevice(), AppleDevice()
    apple_refused("apple_chain_invalid", device, *impostor.attest(HASH))


def test_a_chain_without_the_intermediate_is_refused():
    device = AppleDevice()
    evidence, key_id = device.attest(HASH)
    document = attestation.cbor_loads(base64.b64decode(evidence))
    document["attStmt"]["x5c"] = document["attStmt"]["x5c"][:1]
    apple_refused("apple_chain_invalid", device, base64.b64encode(cbor(document)).decode(), key_id)


def test_an_expired_certificate_is_refused():
    device = AppleDevice()
    evidence = device.attest(HASH, not_after=datetime(2026, 6, 1, tzinfo=timezone.utc))
    apple_refused("apple_certificate_expired", device, *evidence)


def test_garbage_is_refused_as_unreadable():
    device = AppleDevice()
    apple_refused("apple_cbor_invalid", device, base64.b64encode(b"\xff\xfe").decode(), base64.b64encode(device.key_id).decode())
    apple_refused("apple_evidence_unreadable", device, "pas du base64 !", "AAAA")


def test_without_an_app_id_nothing_is_verified():
    device = AppleDevice()
    evidence, key_id = device.attest(HASH)
    with pytest.raises(attestation.AttestationUnavailable):
        attestation.verify_apple(attestation_b64=evidence, key_id_b64=key_id, client_data_hash=HASH, now=NOW,
                                 root=device.root, app_ids=[])


# --- Google -----------------------------------------------------------------------


def verdict(client_hash=HASH, *, package=PACKAGE, app="PLAY_RECOGNIZED", certs=(PLAY_CERT,),
            device=("MEETS_DEVICE_INTEGRITY",), issued=NOW, nonce=None):
    millis = int((issued - datetime(1970, 1, 1)).total_seconds() * 1000)
    return {
        "tokenPayloadExternal": {
            "requestDetails": {
                "requestPackageName": package,
                "nonce": nonce or attestation.play_integrity_nonce(client_hash),
                "timestampMillis": str(millis),
            },
            "appIntegrity": {
                "appRecognitionVerdict": app,
                "packageName": package,
                "certificateSha256Digest": [base64.urlsafe_b64encode(c).rstrip(b"=").decode() for c in certs],
                "versionCode": "12",
            },
            "deviceIntegrity": {"deviceRecognitionVerdict": list(device)},
            "accountDetails": {"appLicensingVerdict": "LICENSED"},
        }
    }


def verify_google(answer, *, unrecognized_allowed=False, cert_digests=None, client_hash=HASH):
    attestation.verify_google(
        token="jeton", client_data_hash=client_hash, now=NOW, decoder=lambda package, token: answer,
        package=PACKAGE, cert_digests={PLAY_CERT} if cert_digests is None else cert_digests,
        unrecognized_allowed=unrecognized_allowed,
    )


def google_refused(reason, answer, **kwargs):
    with pytest.raises(attestation.AttestationRefused) as error:
        verify_google(answer, **kwargs)
    assert error.value.reason == reason


def test_our_app_from_google_play_on_a_real_phone_passes():
    verify_google(verdict())


def test_a_verdict_for_another_request_is_refused():
    google_refused("google_nonce_mismatch", verdict(hashlib.sha256(b"autre").digest()))


def test_a_verdict_for_another_app_is_refused():
    google_refused("google_package_mismatch", verdict(package="com.autre.app"))


def test_an_old_verdict_is_refused():
    google_refused("google_timestamp", verdict(issued=NOW - timedelta(minutes=30)))


def test_a_phone_that_fails_device_integrity_is_refused():
    google_refused("google_device_integrity", verdict(device=("MEETS_VIRTUAL_INTEGRITY",)))
    google_refused("google_device_integrity", verdict(device=()))


def test_an_app_signed_by_someone_else_is_refused():
    google_refused("google_certificate_mismatch", verdict(certs=(hashlib.sha256(b"autre").digest(),)))


def test_an_app_installed_outside_google_play_is_refused_unless_allowed_for_testers():
    answer = verdict(app="UNRECOGNIZED_VERSION")
    google_refused("google_app_unrecognized_version", answer)
    verify_google(answer, unrecognized_allowed=True)
    google_refused("google_app_unevaluated", verdict(app="UNEVALUATED"), unrecognized_allowed=True)


def test_without_configuration_google_verdicts_are_not_trusted():
    with pytest.raises(attestation.AttestationUnavailable):
        verify_google(verdict(), cert_digests=set())


def test_testers_are_never_accepted_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv(attestation.GOOGLE_ALLOW_UNRECOGNIZED_ENV, "1")
    monkeypatch.setenv(attestation.APPLE_DEVELOPMENT_ENV, "1")
    assert attestation.google_unrecognized_allowed() is False
    assert attestation.apple_development_allowed() is False
    monkeypatch.setenv("APP_ENV", "test")
    assert attestation.google_unrecognized_allowed() is True
    assert attestation.apple_development_allowed() is True


def test_certificate_digests_are_read_in_hex_or_base64(monkeypatch):
    monkeypatch.setenv(attestation.GOOGLE_CERTS_ENV, f"{PLAY_CERT.hex().upper()}, {base64.b64encode(b'x' * 32).decode()}, court")
    assert attestation.google_cert_digests() == {PLAY_CERT, b"x" * 32}


# --- Parcours complet par l'API ---------------------------------------------------

CHALLENGE = f"{API}/me/device/attestation/challenge"
ATTEST = f"{API}/me/device/attestation"


@pytest.fixture
def google(monkeypatch):
    """Google renvoie le verdict de `answers[0]` ; sans réponse, il est
    injoignable."""
    monkeypatch.setenv(attestation.GOOGLE_CERTS_ENV, PLAY_CERT.hex())
    answers = []

    def decode(package, token):
        if not answers:
            raise attestation.AttestationUnavailable("google_decode_503")
        return answers[0](package, token)

    monkeypatch.setattr(attestation.GOOGLE_DECODER, "decode", decode)
    return answers


def _device(database, tokens):
    with database.SessionLocal() as session:
        row = session.get(models.Device, tokens["device_id"])
        session.expunge(row)
        return row


def challenge(client, tokens, phone):
    response = signed_post(client, tokens, phone, CHALLENGE, nonce=nonce())
    assert response.status_code == 200, response.text
    return response.json()


def send_token(client, tokens, phone, value, token="jeton"):
    body = json.dumps({"challenge": value, "google": {"token": token}}).encode()
    return signed_post(client, tokens, phone, ATTEST, body, nonce=nonce())


def genuine(database, tokens, value):
    """Le verdict de Google pour ce téléphone et ce défi, émis à l'instant."""
    expected = attestation.client_data_hash(value, _device(database, tokens))
    return lambda package, token: verdict(expected, issued=datetime.utcnow())


def test_a_phone_verified_by_google_can_move_money_for_30_days(client, env, alerts, google):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    value = challenge(client, tokens, phone)["challenge"]
    google.append(genuine(database, tokens, value))

    response = send_token(client, tokens, phone, value)

    assert response.status_code == 200, response.text
    assert response.json()["attestation"] == "verified"
    row = _device(database, tokens)
    assert (row.attestation, row.attestation_source) == ("verified", "google_play_integrity")
    assert app_sessions.money_allowed(row, row.attested_at + timedelta(days=29)) is None
    assert app_sessions.money_allowed(row, row.attested_at + timedelta(days=30)) == "device_not_attested"
    listed = client.get(f"{API}/me/devices", headers=bearer(tokens)).json()["devices"][0]
    assert listed["attestation"] == "verified" and listed["attestation_expires_at"]


def test_a_challenge_serves_once_even_when_the_verdict_is_refused(client, env, alerts, google):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    value = challenge(client, tokens, phone)["challenge"]
    google.append(lambda package, token: verdict(b"\x00" * 32, issued=datetime.utcnow()))

    assert send_token(client, tokens, phone, value).json()["detail"]["code"] == "device_attestation_refused"
    google[0] = genuine(database, tokens, value)
    assert send_token(client, tokens, phone, value).json()["detail"]["code"] == "attestation_challenge_invalid"
    assert _device(database, tokens).attestation == "unverified"


def test_a_new_challenge_cancels_the_previous_one(client, env, alerts, google):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    first = challenge(client, tokens, phone)["challenge"]
    challenge(client, tokens, phone)
    google.append(genuine(database, tokens, first))

    assert send_token(client, tokens, phone, first).json()["detail"]["code"] == "attestation_challenge_invalid"


def test_another_phone_cannot_use_a_verdict_made_for_this_one(client, env, alerts, google):
    database, _ = env
    phone, thief = Phone(), Phone()
    tokens = login(client, database, phone, telegram_id=601)
    thief_tokens = login(client, database, thief, telegram_id=602, number="+243990000002")
    value = challenge(client, tokens, phone)["challenge"]
    google.append(genuine(database, tokens, value))

    # Le défi est à l'autre téléphone : refusé avant même Google.
    assert send_token(client, thief_tokens, thief, value).json()["detail"]["code"] == "attestation_challenge_invalid"
    # Son propre défi, avec le verdict volé : l'empreinte ne correspond pas.
    own = challenge(client, thief_tokens, thief)["challenge"]
    assert send_token(client, thief_tokens, thief, own).json()["detail"]["code"] == "device_attestation_refused"
    assert _device(database, thief_tokens).attestation == "unverified"


def test_an_iphone_must_answer_with_apple_and_an_android_with_google(client, env, alerts, google):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    value = challenge(client, tokens, phone)["challenge"]
    body = json.dumps({"challenge": value, "apple": {"key_id": "AAAA", "attestation": "AAAA"}}).encode()

    response = signed_post(client, tokens, phone, ATTEST, body, nonce=nonce())

    assert response.json()["detail"]["code"] == "device_attestation_refused"


def test_google_unreachable_leaves_the_phone_unverified(client, env, alerts, google):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    value = challenge(client, tokens, phone)["challenge"]

    response = send_token(client, tokens, phone, value)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "attestation_unavailable"
    assert _device(database, tokens).attestation == "unverified"


def test_an_unsigned_attestation_request_is_refused(client, env, alerts, google):
    database, _ = env
    tokens = login(client, database, Phone())

    response = client.post(CHALLENGE, headers=bearer(tokens))

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_timestamp"
    with database.SessionLocal() as session:
        assert session.query(models.DeviceAttestationChallenge).count() == 0


def test_an_expired_challenge_is_refused(env):
    database, _ = env
    with database.SessionLocal() as session:
        account = models.NexisAccount(language="fr")
        session.add(account)
        session.flush()
        phone = Phone()
        device = models.Device(
            account_id=account.id, platform="android", public_key=phone.public_key, key_thumbprint=phone.thumbprint,
            attestation="unverified", app_version="1.0.0", created_at=NOW, money_unlocked_at=NOW,
        )
        session.add(device)
        session.commit()
        value = attestation.new_challenge(session, device.id, now=NOW).value
        with pytest.raises(AuthError) as error:
            attestation.attest(session, device.id, challenge=value, google_token="jeton",
                               now=NOW + attestation.CHALLENGE_TTL + timedelta(seconds=1))
        assert error.value.code == "attestation_challenge_invalid"


def test_an_iphone_verified_by_apple(env, monkeypatch):
    database, _ = env
    monkeypatch.setenv(attestation.APPLE_APP_ID_ENV, APP_ID)
    apple = AppleDevice()
    with database.SessionLocal() as session:
        account = models.NexisAccount(language="fr")
        session.add(account)
        session.flush()
        phone = Phone()
        device = models.Device(
            account_id=account.id, platform="ios", public_key=phone.public_key, key_thumbprint=phone.thumbprint,
            attestation="unverified", app_version="1.0.0", created_at=NOW, money_unlocked_at=NOW,
        )
        session.add(device)
        session.commit()
        value = attestation.new_challenge(session, device.id, now=NOW).value
        evidence, key_id = apple.attest(attestation.client_data_hash(value, device))

        verified = attestation.attest(session, device.id, challenge=value, apple_key_id=key_id,
                                      apple_attestation=evidence, now=NOW, apple_root=apple.root)

        assert (verified.attestation, verified.attestation_source, verified.attested_at) == ("verified", "apple_app_attest", NOW)


def test_the_google_access_token_is_signed_by_the_service_account(monkeypatch, tmp_path):
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    path = tmp_path / "compte.json"
    path.write_text(json.dumps({"client_email": "integrite@projet.iam.gserviceaccount.com", "private_key": pem}))
    monkeypatch.setenv(attestation.GOOGLE_CREDENTIALS_ENV, str(path))
    calls = []

    class Answer:
        def __init__(self, status, body):
            self.status_code, self._body = status, body

        def json(self):
            return self._body

    def post(url, **kwargs):
        calls.append((url, kwargs))
        if url == attestation.GOOGLE_TOKEN_URI:
            return Answer(200, {"access_token": "acces", "expires_in": 3600})
        return Answer(200, {"tokenPayloadExternal": {}})

    monkeypatch.setattr(attestation.httpx, "post", post)
    decoder = attestation._GoogleDecoder()

    assert decoder.decode(PACKAGE, "jeton") == {"tokenPayloadExternal": {}}
    assert decoder.decode(PACKAGE, "jeton2") == {"tokenPayloadExternal": {}}

    (token_url, token_call), (decode_url, decode_call), (_, second_call) = calls
    header, claims, signature = token_call["data"]["assertion"].split(".")
    pad = lambda text: text + "=" * (-len(text) % 4)  # noqa: E731
    decoded = json.loads(base64.urlsafe_b64decode(pad(claims)))
    assert decoded["scope"] == attestation.PLAY_INTEGRITY_SCOPE
    assert decoded["exp"] - decoded["iat"] == 3600 and abs(decoded["iat"] - time.time()) < 60
    key.public_key().verify(base64.urlsafe_b64decode(pad(signature)), f"{header}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256())
    assert decode_url == f"{attestation.PLAY_INTEGRITY_API}/v1/{PACKAGE}:decodeIntegrityToken"
    assert decode_call["json"] == {"integrity_token": "jeton"}
    assert decode_call["headers"]["Authorization"] == second_call["headers"]["Authorization"] == "Bearer acces"


def test_the_apps_compute_the_same_nonce_as_the_server():
    """Même valeur dans DeviceVerificationTest (Android) et
    DeviceVerificationTests (iPhone) : défi « defi-42 », clé « cle-de-test »."""

    class Key:
        key_thumbprint = hashlib.sha256(b"cle-de-test").hexdigest()

    digest = attestation.client_data_hash("defi-42", Key())
    assert attestation.play_integrity_nonce(digest) == "43Jk_8yjwfpHxOF1X_a_guwFNxWv2RdcR9kpcsBPHo4"
    assert base64.b64encode(digest).decode() == "43Jk/8yjwfpHxOF1X/a/guwFNxWv2RdcR9kpcsBPHo4="
