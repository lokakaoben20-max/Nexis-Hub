"""Fixtures communes aux tests du bot.

- Par défaut, tout appel httpx.AsyncClient non simulé par le test échoue
  immédiatement (ConnectError) : le comportement « backend injoignable »,
  sans attendre un timeout. Les tests qui patchent eux-mêmes
  httpx.AsyncClient passent après cette fixture et gardent la main.
- `live_backend` branche à la place le vrai backend V5 (FastAPI + registre
  d'argent) en mémoire, sur une base SQLite jetable : les tests d'argent du
  bot passent par les mêmes règles qu'en production, pas par une imitation.
"""

import importlib

import httpx
import pytest


_RealAsyncClient = httpx.AsyncClient
TEST_BACKEND_API_KEY = "test-backend-api-key-not-a-secret"


def _refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("backend désactivé pendant les tests", request=request)


class _OfflineAsyncClient(_RealAsyncClient):
    def __init__(self, *args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(_refuse)
        super().__init__(*args, **kwargs)


@pytest.fixture(autouse=True)
def _backend_offline(monkeypatch):
    monkeypatch.setattr(httpx, "AsyncClient", _OfflineAsyncClient)


@pytest.fixture(autouse=True)
def _catalogue():
    """Le catalogue que le bot charge du backend au démarrage : ici celui de
    la migration (`catalogue_initial`), le même que le backend de test."""
    from backend.app import catalogue_initial
    from telegram_bot import catalogue

    catalogue.fill(
        {
            "services": [
                {"key": key, "icon": icon, "names": {"fr": fr, "ln": ln, "en": en}}
                for key, fr, ln, en, _category, icon, *_rest in catalogue_initial.SERVICES
            ],
            "communes": list(catalogue_initial.COMMUNES),
        }
    )


class _SentMessages(list):
    """Messages envoyés ; les vider vide aussi leurs boutons."""

    def __init__(self, markups: list):
        super().__init__()
        self._markups = markups

    def clear(self) -> None:
        super().clear()
        self._markups.clear()


class LiveBackend:
    """Le vrai backend en mémoire, et de quoi lire son registre."""

    def __init__(self, database_module):
        self.database = database_module
        # Notifications que le backend envoie lui-même par Telegram (lues
        # dans sa boîte d'envoi : `sent` envoie d'abord celles qui attendent).
        self._markups = []
        self._sent = _SentMessages(self._markups)

    def deliver(self) -> None:
        from backend.app import notifications

        notifications.send_due()

    @property
    def sent(self) -> list:
        self.deliver()
        return self._sent

    @property
    def markups(self) -> list:
        self.deliver()
        return self._markups

    def client(self, telegram_id: int, first_name: str = "Client", language: str = "fr", phone: str | None = None) -> int:
        """Profil client, comme après l'inscription dans le bot."""
        from backend.app import ledger, profils

        with self.database.SessionLocal() as session:
            account_id = ledger.account_id_for(session, ledger.TELEGRAM, telegram_id, create=True)
            profils.save_client_profile(session, account_id, first_name=first_name, phone_number=phone)
            profils.set_language(session, account_id, language)
            session.commit()
            return account_id

    def provider(
        self, telegram_id: int, full_name: str = "Prestataire", *, verified: bool = True, language: str = "fr", phone: str | None = None, **fields
    ):
        """Profil prestataire (vérifié par défaut, donc disponible)."""
        from backend.tests import profils_de_test

        with self.database.SessionLocal() as session:
            return profils_de_test.provider(session, telegram_id, full_name, verified=verified, language=language, phone_number=phone, **fields).account_id

    def identity_accepted(self, telegram_id: int) -> None:
        """Identité acceptée par un vérificateur (pièce + vidéo envoyées
        depuis l'app), comme après la revue dans la console."""
        from backend.app import ledger
        from backend.tests import profils_de_test

        with self.database.SessionLocal() as session:
            profils_de_test.identite_acceptee(session, ledger.account_id_for(session, ledger.TELEGRAM, telegram_id, create=True))
            session.commit()

    def reject_provider(self, telegram_id: int) -> None:
        """Refus de l'équipe Nexis (documents insuffisants)."""
        from backend.app import ledger, profils

        with self.database.SessionLocal() as session:
            profils.reject_provider(session, ledger.account_id_for(session, ledger.TELEGRAM, telegram_id))
            session.commit()

    def profile(self, telegram_id: int) -> dict:
        """Profil tel que le backend le rend à la personne (`/api/me/profile`)."""
        from fastapi.testclient import TestClient

        from backend.app import main

        with TestClient(main.app) as client:
            response = client.get(
                "/api/me/profile",
                headers={"X-API-Key": TEST_BACKEND_API_KEY, "X-Actor-Channel": "telegram", "X-Actor-Id": str(telegram_id)},
            )
        return response.json()

    def grant_admin(self, telegram_id: int) -> None:
        """Rôle admin en base, comme `python -m backend.app.admins ajouter`."""
        from backend.app import admins

        with self.database.SessionLocal() as session:
            admins.grant(session, telegram_id, "Admin de test")

    def revoke_admin(self, telegram_id: int) -> None:
        from backend.app import admins

        with self.database.SessionLocal() as session:
            admins.revoke(session, telegram_id, "Fin du test")

    def balance(self, telegram_id: int, currency: str = "USD") -> float:
        from backend.app import ledger

        with self.database.SessionLocal() as session:
            return float(ledger.wallet_balances(session, ledger.account_id_for(session, ledger.TELEGRAM, telegram_id))[currency])

    def credit_wallet(self, telegram_id: int, amount: float, currency: str = "USD") -> None:
        from backend.app import ledger

        with self.database.SessionLocal() as session:
            account_id = ledger.account_id_for(session, ledger.TELEGRAM, telegram_id, create=True)
            ledger.record_opening_balance(session, account_id, currency, amount)
            session.commit()

    def mission(self, mission_id: int):
        from backend.app import ledger

        with self.database.SessionLocal() as session:
            return session.get(ledger.BotMission, mission_id)

    def new_mission(
        self,
        client: int,
        alert=(),
        service: str = "service_nettoyage",
        commune: str = "Gombe",
        currency: str = "USD",
        urgent: bool = False,
        description: str = "Test",
    ) -> int:
        """Mission créée par le backend, comme le ferait le bot ; renvoie son
        numéro. Les personnes `alert` sont d'abord des prestataires vérifiés
        pour ce service dans cette commune : le backend les prévient."""
        import uuid

        from backend.app import crud, ledger
        from backend.tests import profils_de_test

        with self.database.SessionLocal() as session:
            profils_de_test.alerted(session, alert, service, commune)
            mission, _ = crud.create_mission(
                session,
                channel=ledger.TELEGRAM,
                client_external_id=str(client),
                creation_key=uuid.uuid4().hex,
                service=service,
                commune=commune,
                currency=currency,
                description=description,
                urgent=urgent,
                destination_latitude=-4.3076,
                destination_longitude=15.3125,
                destination_landmark="Portail bleu après la poste",
            )
            return mission.mission_id

    def alerted(self, mission_id: int) -> list[int]:
        """Telegram ids des prestataires que le backend a prévenus, dans l'ordre."""
        from backend.app import crud, ledger

        with self.database.SessionLocal() as session:
            return [ledger.telegram_id_of(session, account_id) for account_id in crud.alerted_provider_account_ids(session, mission_id)]

    def quote(self, mission_id: int, provider: int, amount: float = 100.0, currency: str = "USD", delay_hours: int = 2) -> int:
        """Devis envoyé par un prestataire prévenu ; renvoie son numéro."""
        from backend.app import crud, ledger

        with self.database.SessionLocal() as session:
            provider_account_id = ledger.account_id_for(session, ledger.TELEGRAM, provider)
            return crud.create_quote(
                session,
                mission_id,
                provider_account_id,
                lines=[{"description": "Travail complet", "unit_price": str(amount)}],
                currency=currency,
                delay_hours=delay_hours,
            ).id

    def accept(self, quote_id: int, client: int) -> None:
        from backend.app import crud, ledger

        with self.database.SessionLocal() as session:
            crud.accept_quote(session, quote_id, ledger.account_id_for(session, ledger.TELEGRAM, client, create=True))

    def quoted_mission(self, client: int, provider: int, amount: float = 100.0, currency: str = "USD", **mission) -> tuple[int, int]:
        """Mission avec un devis en attente : (numéro de mission, numéro de devis)."""
        mission_id = self.new_mission(client, alert=(provider,), currency=currency, **mission)
        return mission_id, self.quote(mission_id, provider, amount=amount, currency=currency)

    def accepted_quote(self, client: int, provider: int, amount: float = 100.0, currency: str = "USD", **mission) -> tuple[int, int]:
        """Mission dont le client a accepté le devis : prête à être payée."""
        mission_id, quote_id = self.quoted_mission(client, provider, amount=amount, currency=currency, **mission)
        self.accept(quote_id, client)
        return mission_id, quote_id

    def completed_mission(self, client: int, provider: int, amount: float = 100.0, **mission) -> int:
        """Mission payée par le wallet, faite et confirmée : le registre a réglé."""
        from backend.app import ledger

        mission_id, quote_id = self.accepted_quote(client, provider, amount=amount, **mission)
        self.credit_wallet(client, amount, mission.get("currency", "USD"))
        with self.database.SessionLocal() as session:
            client_account = ledger.account_id_for(session, ledger.TELEGRAM, client)
            provider_account = ledger.account_id_for(session, ledger.TELEGRAM, provider)
            ledger.fund_mission(session, mission_id, method="wallet", client_account_id=client_account, quote_id=quote_id)
            ledger.start_mission(session, mission_id, provider_account)
            ledger.finish_mission(session, mission_id, provider_account)
            ledger.confirm_completion(session, mission_id, client_account)
        return mission_id

    def get_quote(self, quote_id: int):
        from backend.app.models import BotQuote

        with self.database.SessionLocal() as session:
            return session.get(BotQuote, quote_id)

    def disputed_ids(self) -> list[int]:
        from backend.app import crud

        with self.database.SessionLocal() as session:
            return [mission.mission_id for mission in crud.admin_missions(session, status="disputed")]

    def age_status(self, mission_id: int, hours: int) -> None:
        """Fait comme si la mission était dans son statut depuis `hours` heures."""
        from datetime import timedelta

        from backend.app import ledger

        with self.database.SessionLocal() as session:
            mission = session.get(ledger.BotMission, mission_id)
            mission.status_changed_at = mission.status_changed_at - timedelta(hours=hours)
            if mission.release_after is not None:
                mission.release_after = mission.release_after - timedelta(hours=hours)
            session.commit()

    def auto_release(self, mission_id: int):
        from backend.app import ledger

        with self.database.SessionLocal() as session:
            return ledger.auto_release(session, mission_id)


@pytest.fixture
def live_backend(monkeypatch, backend_db_url):
    # Charge d'abord tout le backend : recharger un module importé pour la
    # première fois juste avant redéfinirait ses tables deux fois.
    importlib.import_module("backend.app.main")
    monkeypatch.setenv("DATABASE_URL", backend_db_url)
    monkeypatch.setenv("BACKEND_API_KEY_TELEGRAM", TEST_BACKEND_API_KEY)
    database_module = importlib.reload(importlib.import_module("backend.app.database"))
    importlib.reload(importlib.import_module("backend.app.models"))
    backend_main = importlib.reload(importlib.import_module("backend.app.main"))
    database_module.init_db()

    class _LiveAsyncClient(_RealAsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.ASGITransport(app=backend_main.app)
            super().__init__(*args, **kwargs)

    from telegram_bot import backend_client

    monkeypatch.setattr(httpx, "AsyncClient", _LiveAsyncClient)
    monkeypatch.setattr(backend_client, "BACKEND_AUTH_HEADERS", {"X-API-Key": TEST_BACKEND_API_KEY})
    # État du service (maintenance) gardé quelques secondes : neuf pour chaque backend.
    monkeypatch.setattr(backend_client, "_service_status", {"at": None, "maintenance": False})
    live = LiveBackend(database_module)
    tasks_module = importlib.import_module("backend.app.tasks")
    # Les tâches du planificateur ouvrent leur propre session : sur cette base.
    monkeypatch.setattr(tasks_module, "SessionLocal", database_module.SessionLocal)
    # Messages que le backend envoie lui-même (boîte d'envoi `notifications`) :
    # un expéditeur Telegram de test les garde, rédigés comme ils partiraient,
    # avec leurs boutons pour que les tests puissent les « appuyer ».
    from backend.tests import boite_envoi

    def _record(chat_id, text, markup):
        live._sent.append((chat_id, text))
        live._markups.append((chat_id, markup))

    live.telegram = boite_envoi.record_telegram(monkeypatch, _record)
    return live
