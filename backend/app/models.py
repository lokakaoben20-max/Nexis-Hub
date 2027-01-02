from datetime import datetime

from decimal import Decimal
from enum import StrEnum

from sqlalchemy import JSON, BigInteger, Boolean, CheckConstraint, DateTime, Float, ForeignKey, ForeignKeyConstraint, Index, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class PlaceType(StrEnum):
    HOUSE = "house"
    APARTMENT = "apartment"
    OFFICE = "office"
    SHOP = "shop"
    INDUSTRIAL_SITE = "industrial_site"


# Façon d'intervenir sur une mission, choisie par le client parmi celles de la
# spécialité. Sur place : lieu exact et type de lieu. À distance : ni l'un ni
# l'autre, et la mission démarre au paiement (ledger.fund_mission).
ON_SITE_MODE = "sur_place"
REMOTE_MODE = "a_distance"
MISSION_MODES = (ON_SITE_MODE, REMOTE_MODE)


class BotMission(Base):
    __tablename__ = "bot_missions"
    __table_args__ = (
        CheckConstraint(
            _in("place_type", tuple(place.value for place in PlaceType)),
            name="ck_bot_missions_place_type",
        ),
        CheckConstraint(
            "commune IS NOT NULL OR (mode IS NOT NULL AND mode = 'a_distance')",
            name="ck_bot_missions_commune_required_on_site",
        ),
        # Une demande de création rejouée (réseau coupé, double clic) retrouve
        # la mission déjà créée au lieu d'en créer une seconde.
        UniqueConstraint("client_account_id", "creation_key", name="uq_bot_missions_client_creation_key"),
        # Lieu exact : les trois champs ensemble, ou aucun (missions créées
        # avant le lieu exact).
        CheckConstraint(
            "(destination_latitude IS NULL AND destination_longitude IS NULL AND destination_landmark IS NULL)"
            " OR (destination_latitude IS NOT NULL AND destination_longitude IS NOT NULL AND destination_landmark IS NOT NULL)",
            name="ck_bot_missions_destination_complete",
        ),
        # Un prestataire nommé par son Telegram (colonne d'affichage du bot)
        # a toujours son compte : c'est le compte que le règlement crédite.
        CheckConstraint(
            "provider_telegram_id IS NULL OR provider_account_id IS NOT NULL",
            name="ck_bot_missions_provider_account",
        ),
        # Spécialité et mode vont ensemble ; une demande sur place a son type
        # de lieu et son lieu exact, une demande à distance n'en a aucun.
        ForeignKeyConstraint(
            ("service", "specialty_code"), ("specialties.service_key", "specialties.code"),
            name="fk_bot_missions_specialty",
        ),
        CheckConstraint("(specialty_code IS NULL) = (mode IS NULL)", name="ck_bot_missions_specialty_mode"),
        CheckConstraint(
            "mode IS NULL"
            " OR (mode = 'sur_place' AND place_type IS NOT NULL AND destination_latitude IS NOT NULL)"
            " OR (mode = 'a_distance' AND place_type IS NULL AND destination_latitude IS NULL)",
            name="ck_bot_missions_mode",
        ),
    )

    # Numéro attribué par le backend, seule mémoire des missions : aucun canal
    # ne choisit le numéro d'une mission.
    mission_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Telegram du client, pour un client Telegram seulement : un client
    # WhatsApp n'en a pas. Le client est `client_account_id`.
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    # Telegram du prestataire, pour l'affichage du bot Telegram seulement : un
    # prestataire peut ne pas avoir de Telegram (entreprise, app). Le
    # prestataire est `provider_account_id`.
    provider_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    service: Mapped[str] = mapped_column(String(255))
    # Copie de la fiche « i » de la spécialité (version, description, Inclus,
    # Non inclus) que le client a vue au moment de la commande.
    # Sans fiche : NULL SQL (pas le JSON « null »), pour que « aucune copie » se lise en SQL.
    specialty_sheet: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    place_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    # Spécialité choisie dans le service (catalogue publié) et mode de
    # l'intervention : `sur_place` ou `a_distance`. Nuls pour un service sans
    # spécialités publiées et pour les demandes d'avant les spécialités.
    specialty_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    commune: Mapped[str | None] = mapped_column(String(255), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    description: Mapped[str] = mapped_column(Text, default="")
    # Lieu exact où le service est rendu, et repère écrit par le client. Jamais
    # renvoyé avec la mission : route à part, réservée au client, à l'admin et
    # au prestataire d'une mission payée (crud.destination_access).
    destination_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    destination_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    destination_landmark: Mapped[str | None] = mapped_column(String(300), nullable=True)
    urgent: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    payment_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    commission_amount: Mapped[float] = mapped_column(Float, default=0.0)
    tola_fee: Mapped[float] = mapped_column(Float, default=0.0)
    aggregator_fee: Mapped[float] = mapped_column(Float, default=0.0)
    total_client: Mapped[float] = mapped_column(Float, default=0.0)
    net_provider: Mapped[float] = mapped_column(Float, default=0.0)
    dispute_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    dispute_opened_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    dispute_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Dernière alerte admin « litige sans décision après le délai de réponse »
    # (tâche `litiges-en-retard`) : une alerte, puis une relance par jour.
    dispute_overdue_alerted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Échéance de la libération automatique, fixée quand le prestataire déclare
    # la mission terminée (`ledger.finish_mission`) : la règle annoncée au
    # client à ce moment-là ne change plus, même si le délai change ensuite.
    release_after: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    # Devis accepté (bot_quotes.id) sur lequel la mission a été payée.
    accepted_quote_ref: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Comptes Nexis (indépendants du canal) du client et du prestataire : le
    # client dès la création, le prestataire au choix du devis. Le règlement
    # crédite ces comptes, quel que soit le canal.
    client_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    provider_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Mise à jour à chaque changement de `status` (voir crud._touch_status) — sert
    # à mesurer "en attente de confirmation depuis quand" (auto-libération) et
    # "sans devis depuis quand" (relances), sans dupliquer un timestamp par statut.
    status_changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reminder_sent_10min: Mapped[bool] = mapped_column(Boolean, default=False)
    reminder_sent_20min: Mapped[bool] = mapped_column(Boolean, default=False)
    # Clé choisie par le canal pour une demande de création (idempotence).
    creation_key: Mapped[str | None] = mapped_column(String(64), nullable=True)


class MissionMedia(Base):
    """Photo ou note vocale jointe à une mission. L'identifiant n'a de sens que
    pour son canal (un identifiant de fichier Telegram ne sert qu'au bot
    Telegram) : il est toujours rangé avec ce canal."""

    __tablename__ = "mission_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True)
    channel: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(10))
    external_id: Mapped[str] = mapped_column(String(255))
    position: Mapped[int] = mapped_column(Integer)


class MissionAlert(Base):
    """Prestataire prévenu d'une mission. Seul un prestataire prévenu peut lire
    la mission et y répondre par un devis."""

    __tablename__ = "mission_alerts"
    __table_args__ = (UniqueConstraint("mission_id", "provider_account_id", name="uq_mission_alerts_mission_provider"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True)
    provider_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    alerted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # « Pas disponible » : posé une seule fois, le refus ne compte qu'une fois
    # par alerte (crud.decline_alert).
    declined_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class MissionPresence(Base):
    """Arrivée du prestataire chez le client (CONCEPTION_MISSIONS.md,
    « Arrivée confirmée »). La présence n'est confirmée que par l'appui du
    client (« Oui, il est là ») ou par le code de présence du client, tapé par
    le prestataire : le « je suis arrivé » du prestataire seul ne vaut rien.
    Le code n'est jamais enregistré (backend.app.presence.presence_code).
    Une ligne par mission, créée au premier événement."""

    __tablename__ = "mission_presence"
    __table_args__ = (
        CheckConstraint("confirmed_by IS NULL OR confirmed_by IN ('client', 'presence_code')", name="ck_mission_presence_confirmed_by"),
        CheckConstraint(
            "(confirmed_at IS NULL AND confirmed_by IS NULL) OR (confirmed_at IS NOT NULL AND confirmed_by IS NOT NULL)",
            name="ck_mission_presence_confirmation_complete",
        ),
        CheckConstraint("failed_code_attempts >= 0 AND failed_code_attempts <= 5", name="ck_mission_presence_attempts"),
        CheckConstraint(
            "(code_locked_at IS NULL AND failed_code_attempts < 5) OR (code_locked_at IS NOT NULL AND failed_code_attempts = 5)",
            name="ck_mission_presence_code_lock",
        ),
    )

    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), primary_key=True)
    # Premier « je suis arrivé » du prestataire.
    arrival_declared_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Dernière question « votre prestataire est-il arrivé ? » envoyée au client.
    client_asked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Dernier « pas encore » du client.
    not_yet_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    confirmed_by: Mapped[str | None] = mapped_column(String(20), nullable=True)
    failed_code_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Cinq mauvais codes : seul l'appui du client peut encore confirmer.
    code_locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # « Ce n'est pas lui » : litige ouvert, fonds gelés jusqu'à l'admin.
    wrong_person_reported_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


# Offres de diagnostic (backend/app/diagnostic.py) : réponse d'un prestataire
# prévenu à une demande qui demande un diagnostic. `fee` = 0 : offert.
DIAGNOSTIC_OFFER_STATUSES = ("pending", "accepted", "rejected", "expired")
# Fin d'une réservation de diagnostic avant qu'il soit fait.
DIAGNOSTIC_END_REASONS = ("client_cancelled", "client_stopped", "lapsed", "wrong_person")


class DiagnosticOffer(Base):
    """Réponse d'un prestataire prévenu : « je viens (ou j'étudie à distance)
    pour un diagnostic, offert ou à ce prix ». Le prix est celui de ses
    réglages au moment de la réponse, copié ici : un changement de réglage
    ensuite ne change pas une offre envoyée. Le client choisit une offre ;
    les autres sont refusées dans la même transaction."""

    __tablename__ = "diagnostic_offers"
    __table_args__ = (
        CheckConstraint(_in("status", DIAGNOSTIC_OFFER_STATUSES), name="ck_diagnostic_offers_status"),
        CheckConstraint("fee >= 0", name="ck_diagnostic_offers_fee"),
        CheckConstraint(
            "(fee = 0 AND fee_usd IS NULL AND rate IS NULL)"
            " OR (fee > 0 AND fee_usd >= 5.00 AND ((currency = 'USD' AND rate IS NULL AND fee = fee_usd)"
            " OR (currency = 'CDF' AND rate > 0)))",
            name="ck_diagnostic_offers_paid",
        ),
        CheckConstraint("currency IN ('USD', 'CDF')", name="ck_diagnostic_offers_currency"),
        # Un prestataire répond une fois à une demande.
        UniqueConstraint("mission_id", "provider_account_id", name="uq_diagnostic_offers_mission_provider"),
        # Une seule offre choisie par demande.
        Index(
            "uq_diagnostic_offers_one_accepted",
            "mission_id",
            unique=True,
            postgresql_where=text("status = 'accepted'"),
            sqlite_where=text("status = 'accepted'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True, nullable=False)
    provider_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True, nullable=False)
    fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    # Diagnostic payant : prix du prestataire en dollars, et, pour une demande
    # en francs, le taux de l'équipe appliqué (`fee` = prix x taux, arrondi
    # à 100 FC au-dessus). Vides pour un diagnostic offert.
    fee_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    # Au-delà, le client ne peut plus la choisir.
    valid_until: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MissionDiagnostic(Base):
    """Diagnostic réservé sur une mission : l'offre choisie par le client, et
    où il en est. Une ligne par mission, écrite au choix de l'offre.

    - sur place : fait quand la présence est confirmée (`started_at`) ;
    - à distance : fait quand le prestataire envoie son diagnostic écrit
      (`reported_at`) : constat (`findings`) et devis.
    Sans diagnostic fait avant `deadline_at`, la réservation prend fin
    (`lapsed`). Le client peut l'annuler sur place tant que le prestataire n'a
    pas dit « je suis arrivé » (`client_cancelled`). « Ce n'est pas lui » y
    met fin aussi (`wrong_person`)."""

    __tablename__ = "mission_diagnostics"
    __table_args__ = (
        UniqueConstraint("offer_id", name="uq_mission_diagnostics_offer"),
        CheckConstraint("fee >= 0", name="ck_mission_diagnostics_fee"),
        CheckConstraint("mode IN ('sur_place', 'a_distance')", name="ck_mission_diagnostics_mode"),
        CheckConstraint(
            "(ended_at IS NULL AND end_reason IS NULL) OR (ended_at IS NOT NULL AND end_reason IS NOT NULL)",
            name="ck_mission_diagnostics_end_complete",
        ),
        CheckConstraint(
            f"end_reason IS NULL OR {_in('end_reason', DIAGNOSTIC_END_REASONS)}", name="ck_mission_diagnostics_end_reason"
        ),
        # Un diagnostic fait ne prend fin que si le client ne poursuit pas
        # (`client_stopped`, seulement après lui) ; un diagnostic sur place n'a
        # pas de rapport sans présence, un diagnostic à distance pas de présence.
        CheckConstraint(
            "(ended_at IS NULL OR end_reason = 'client_stopped' OR (started_at IS NULL AND reported_at IS NULL))"
            " AND (end_reason IS NULL OR end_reason <> 'client_stopped' OR started_at IS NOT NULL OR reported_at IS NOT NULL)", name="ck_mission_diagnostics_end_before_done"
        ),
        CheckConstraint("mode = 'sur_place' OR started_at IS NULL", name="ck_mission_diagnostics_remote_no_presence"),
        CheckConstraint(
            "(reported_at IS NULL AND findings IS NULL) OR (reported_at IS NOT NULL AND findings IS NOT NULL)",
            name="ck_mission_diagnostics_report_complete",
        ),
    )

    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), primary_key=True, autoincrement=False)
    offer_id: Mapped[int] = mapped_column(ForeignKey("diagnostic_offers.id"), nullable=False)
    provider_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True, nullable=False)
    fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    booked_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    # Échéance fixée au choix de l'offre (24 h) : sans diagnostic fait d'ici
    # là, la réservation prend fin.
    deadline_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reported_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    findings: Mapped[str | None] = mapped_column(Text, nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)


# Statuts d'un devis (backend/app/devis.py) : `replaced` = version corrigée
# par une version plus récente, que le client ne peut plus accepter.
QUOTE_STATUSES = ("pending", "accepted", "rejected", "expired", "replaced")


class BotQuote(Base):
    """Un devis est une version : le prestataire corrige un devis non accepté
    en envoyant une version suivante (`replaces_quote_id`), et la précédente
    passe à `replaced`. Toutes les versions d'un devis portent le même numéro
    dans la mission (`quote_number`) : NXH-0042-D1 v2. Le total (`amount`) est
    la somme des lignes (`bot_quote_lines`), calculée par le serveur seul
    (backend/app/devis.py) ; le paiement relit ce total par l'identifiant du
    devis, jamais un montant envoyé par un canal."""

    __tablename__ = "bot_quotes"
    __table_args__ = (
        CheckConstraint(_in("status", QUOTE_STATUSES), name="ck_bot_quotes_status"),
        CheckConstraint("amount > 0", name="ck_bot_quotes_amount_positive"),
        CheckConstraint("version >= 1", name="ck_bot_quotes_version_positive"),
        CheckConstraint("quote_number >= 1", name="ck_bot_quotes_number_positive"),
        CheckConstraint(
            "(version = 1 AND replaces_quote_id IS NULL) OR (version > 1 AND replaces_quote_id IS NOT NULL)",
            name="ck_bot_quotes_version_chain",
        ),
        UniqueConstraint("mission_id", "quote_number", "version", name="uq_bot_quotes_mission_number_version"),
        # Une version n'est remplacée qu'une fois.
        UniqueConstraint("replaces_quote_id", name="uq_bot_quotes_replaces"),
        # Un prestataire n'a jamais deux devis ouverts sur la même mission.
        Index(
            "uq_bot_quotes_one_pending_per_provider",
            "mission_id",
            "provider_account_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True)
    # Le prestataire du devis est son compte. Son Telegram n'est gardé que
    # pour l'affichage du bot Telegram, quand il en a un.
    provider_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    provider_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    # Total du devis au centime, somme des lignes.
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    delay_hours: Mapped[int] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Numéro du devis dans sa mission (1, 2, 3...), le même pour toutes ses versions.
    quote_number: Mapped[int] = mapped_column(Integer, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    replaces_quote_id: Mapped[int | None] = mapped_column(ForeignKey("bot_quotes.id"), nullable=True)
    # Au-delà, le client ne peut plus accepter cette version.
    valid_until: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    # Figé à l'envoi (backend/app/devis_pdf.py : frozen_facts) : nom de qui
    # émet le devis, service, commune, date de validité promise, et versions des conditions que le
    # prestataire avait acceptées. Le PDF ne lit que cela, jamais le profil.
    document_facts: Mapped[dict] = mapped_column(JSON, nullable=False)


class BotQuoteLine(Base):
    """Une ligne d'un devis : ce que le client paie, écrit par le prestataire.
    `line_total` = quantité × prix unitaire arrondi au centime, calculé par le
    serveur (backend/app/devis.py), jamais reçu d'un canal."""

    __tablename__ = "bot_quote_lines"
    __table_args__ = (
        UniqueConstraint("quote_id", "position", name="uq_bot_quote_lines_position"),
        CheckConstraint("position >= 1", name="ck_bot_quote_lines_position"),
        CheckConstraint("quantity > 0", name="ck_bot_quote_lines_quantity"),
        CheckConstraint("unit_price > 0", name="ck_bot_quote_lines_unit_price"),
        CheckConstraint("line_total > 0", name="ck_bot_quote_lines_total"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("bot_quotes.id"), index=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class BotTransaction(Base):
    """Historique d'avant le registre (ledger) : conservé en lecture seule,
    plus jamais écrit. Voir CONCEPTION_ARGENT.md."""

    __tablename__ = "bot_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True)
    quote_id: Mapped[int | None] = mapped_column(ForeignKey("bot_quotes.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(20))
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    commission_amount: Mapped[float] = mapped_column(Float, default=0.0)
    tola_fee: Mapped[float] = mapped_column(Float, default=0.0)
    aggregator_fee: Mapped[float] = mapped_column(Float, default=0.0)
    net_provider: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    mobile_money_ref: Mapped[str | None] = mapped_column(String(50), nullable=True)
    operator: Mapped[str | None] = mapped_column(String(50), nullable=True)


class BotReview(Base):
    __tablename__ = "bot_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), unique=True, index=True)
    # L'auteur et le prestataire noté sont leurs comptes. Les colonnes
    # Telegram ne servent qu'à l'affichage du bot Telegram, quand il y en a un.
    client_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    provider_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    client_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    provider_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# Types de compte (comptes entreprises, conception du 27/11/2026).
PERSON_KIND = "person"
ORGANIZATION_KIND = "organization"
ACCOUNT_KINDS = (PERSON_KIND, ORGANIZATION_KIND)


def _person_only(table: str) -> tuple:
    """Colonne `account_kind` figée à `person` et clé composée vers
    accounts(id, kind) : la ligne ne peut désigner qu'une personne."""
    return (
        CheckConstraint("account_kind = 'person'", name=f"ck_{table}_person_only"),
        ForeignKeyConstraint(
            ["account_id", "account_kind"],
            ["accounts.id", "accounts.kind"],
            name=f"fk_{table}_person_account",
        ),
    )


def _person_kind_column() -> Mapped[str]:
    return mapped_column(String(12), default=PERSON_KIND, server_default=PERSON_KIND)


class NexisAccount(Base):
    """Une personne pour Nexis Hub, indépendamment du canal (architecture du
    canal WhatsApp : table `accounts`). Elle peut être cliente, prestataire,
    ou les deux, avec un seul wallet dans le registre, rattaché à cet
    identifiant et jamais à un identifiant Telegram ou WhatsApp. Les autres
    attributs du compte (rôles, numéro vérifié, langue) arrivent avec le
    chantier d'identité multicanal."""

    __tablename__ = "accounts"
    __table_args__ = (
        Index(
            "uq_accounts_verified_phone_e164",
            "phone_e164",
            unique=True,
            postgresql_where=text("phone_verified_at IS NOT NULL"),
            sqlite_where=text("phone_verified_at IS NOT NULL"),
        ),
        CheckConstraint(_in("kind", ACCOUNT_KINDS), name="ck_accounts_kind"),
        # Une entreprise n'a jamais de numéro de connexion : ce sont ses
        # membres, des personnes, qui se connectent et agissent pour elle.
        CheckConstraint(
            "kind = 'person' OR (phone_e164 IS NULL AND phone_verified_at IS NULL)",
            name="ck_accounts_organization_without_phone",
        ),
        # Cible des clés composées (id, kind) : une table qui n'accepte que des
        # personnes (connexion, appareils, admin) ou que des entreprises le
        # garantit par la base elle-même, pas seulement par le code.
        UniqueConstraint("id", "kind", name="uq_accounts_id_kind"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # `person` (toutes les lignes d'avant les comptes entreprises) ou
    # `organization` : une entreprise, compte à part avec son propre
    # portefeuille, qui ne se connecte jamais elle-même (backend/app/organisations.py).
    kind: Mapped[str] = mapped_column(String(12), default=PERSON_KIND, server_default=PERSON_KIND)
    roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Les numéros saisis avant la vérification multicanal restent sur les
    # profils legacy. Seul un numéro dont la preuve a été vérifiée remplit
    # ces colonnes et participe à l'unicité.
    phone_e164: Mapped[str | None] = mapped_column(String(32), nullable=True)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Seule langue de la personne, quel que soit son rôle ou son canal.
    language: Mapped[str] = mapped_column(String(5), default="fr")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AdminRole(Base):
    """Personne de Nexis Hub autorisée à agir comme admin (litiges, retraits,
    vérification des prestataires). Plusieurs personnes peuvent l'être : une
    décision de litige contestée doit être revue par une autre personne que
    celle qui l'a prise.

    Le rôle est donné et retiré par `python -m backend.app.admins`, jamais par
    l'API. Une ligne n'est jamais effacée : un retrait remplit `revoked_at`.
    Au plus un rôle actif par compte."""

    __tablename__ = "admin_roles"
    __table_args__ = (
        Index(
            "uq_admin_roles_active_account",
            "account_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
            sqlite_where=text("revoked_at IS NULL"),
        ),
        *_person_only("admin_roles"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    account_kind: Mapped[str] = _person_kind_column()
    granted_at: Mapped[datetime] = mapped_column(DateTime)
    granted_reason: Mapped[str] = mapped_column(Text)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class ChannelIdentity(Base):
    """Rattache un identifiant de canal (`telegram` + telegram_id,
    `whatsapp` + BSUID) à un compte Nexis. Un même canal + identifiant ne
    désigne qu'un seul compte."""

    __tablename__ = "channel_identities"
    __table_args__ = (
        UniqueConstraint("channel", "external_id", name="uq_channel_identities_channel_external_id"),
        Index(
            "uq_channel_identities_account_channel_active", "account_id", "channel", unique=True,
            postgresql_where=text("channel <> 'whatsapp' OR suspended_at IS NULL"),
            sqlite_where=text("channel <> 'whatsapp' OR suspended_at IS NULL"),
        ),
        *_person_only("channel_identities"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    account_kind: Mapped[str] = _person_kind_column()
    channel: Mapped[str] = mapped_column(String(20))
    # Telegram : l'identifiant numérique. WhatsApp : le BSUID de Meta (code
    # pays de 2 lettres, un point, puis jusqu'à 128 caractères).
    external_id: Mapped[str] = mapped_column(String(160))
    # Telegram et WhatsApp garantissent eux-mêmes l'identifiant de
    # l'expéditeur : une identité créée depuis un message reçu est vérifiée.
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # WhatsApp : heure (UTC) du dernier message reçu de la personne, d'après
    # Meta. Ouvre la fenêtre de 24 h où un message libre est permis ; en
    # dehors, seul un modèle validé par Meta part (backend/app/notify_whatsapp.py).
    last_inbound_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Une identité suspendue garde son identifiant pour empêcher sa réinscription.
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Les identifiants de connexion émis avant une réactivation restent inutilisables.
    reauthenticate_after: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class WhatsAppLink(Base):
    """Preuve Telegram et trace de la liaison d'une nouvelle identité WhatsApp."""

    __tablename__ = "whatsapp_links"
    __table_args__ = (
        CheckConstraint("attempts BETWEEN 0 AND 5", name="ck_whatsapp_links_attempts"),
        CheckConstraint("contested_at IS NULL OR linked_at IS NOT NULL", name="ck_whatsapp_links_contest"),
        CheckConstraint(
            "(decision IS NULL AND decided_at IS NULL AND decided_by IS NULL AND decision_reason IS NULL) OR "
            "(decision IS NOT NULL AND decision IN ('confirmed', 'rejected') AND contested_at IS NOT NULL "
            "AND decided_at IS NOT NULL AND decided_by IS NOT NULL AND decision_reason IS NOT NULL "
            "AND length(trim(decision_reason)) BETWEEN 1 AND 500)",
            name="ck_whatsapp_links_decision",
        ),
        Index("ix_whatsapp_links_sender_latest", "wa_bsuid", "id"),
        Index("ix_whatsapp_links_account_latest", "account_id", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    telegram_identity_id: Mapped[int] = mapped_column(ForeignKey("channel_identities.id"))
    wa_bsuid: Mapped[str] = mapped_column(String(160))
    phone_digest: Mapped[str] = mapped_column(String(64))
    nonce: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    linked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    previous_identity_id: Mapped[int | None] = mapped_column(
        ForeignKey("channel_identities.id", name="fk_whatsapp_links_previous_identity"), nullable=True
    )
    previous_phone_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    linked_identity_id: Mapped[int | None] = mapped_column(ForeignKey("channel_identities.id"), nullable=True)
    contested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_by: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", name="fk_whatsapp_links_decided_by"), nullable=True
    )
    decision: Mapped[str | None] = mapped_column(String(12), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)


class WhatsAppRecovery(Base):
    """Preuve examinée et trace d'une demande de récupération depuis WhatsApp."""

    __tablename__ = "whatsapp_recoveries"
    __table_args__ = (
        Index("ix_whatsapp_recoveries_sender_date", "sender_digest", "created_at"),
        Index("ix_whatsapp_recoveries_previous_date", "previous_phone_digest", "created_at"),
        CheckConstraint(
            "NOT evidence_matches OR (account_id IS NOT NULL AND new_phone_digest IS NOT NULL)",
            name="ck_whatsapp_recoveries_matched_identity",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    sender_digest: Mapped[str] = mapped_column(String(64))
    previous_phone_digest: Mapped[str] = mapped_column(String(64))
    new_phone_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evidence_matches: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class MoneyOperation(Base):
    """Une opération d'argent (paiement, libération, remboursement, partage,
    solde d'ouverture). Écrite uniquement par backend/app/ledger.py.

    (mission_id, phase) est unique : au plus un paiement (`funding`) et un
    règlement (`settlement`) par mission. C'est la base elle-même qui empêche
    de payer ou de régler deux fois, même sous requêtes simultanées.
    """

    __tablename__ = "money_operations"
    __table_args__ = (UniqueConstraint("mission_id", "phase", name="uq_money_operations_mission_phase"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(30))
    mission_id: Mapped[int | None] = mapped_column(ForeignKey("bot_missions.mission_id"), nullable=True, index=True)
    phase: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Qui a déclenché l'opération : son compte Nexis, et l'identifiant Telegram
    # quand l'action vient de Telegram (admin compris). Vides pour une
    # opération automatique.
    actor_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)
    actor_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DisputeDecision(Base):
    """Décision de Nexis Hub sur un litige, en deux temps (règles du
    8 novembre 2026, CONCEPTION_ARGENT.md). Écrite uniquement par
    backend/app/ledger.py ; une ligne n'est jamais effacée.

    - Tour 1 : décision de l'admin. Les montants sont calculés et figés ici,
      l'argent reste gelé, et la décision n'est exécutée qu'à `execute_after`
      (3 jours plus tard), sauf si le client ou le prestataire la conteste.
    - Tour 2 : révision d'une décision contestée, par une autre personne de
      Nexis Hub que celle du tour 1. Elle est finale et exécutée tout de suite.

    `executed_operation_id` pointe vers le règlement du registre : une
    décision exécutée l'est exactement une fois (règlement unique par
    mission dans `money_operations`)."""

    __tablename__ = "dispute_decisions"
    __table_args__ = (
        UniqueConstraint("mission_id", "round", name="uq_dispute_decisions_mission_round"),
        CheckConstraint("round IN (1, 2)", name="ck_dispute_decisions_round"),
        CheckConstraint("decision IN ('refund', 'release', 'split')", name="ck_dispute_decisions_decision"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    decision: Mapped[str] = mapped_column(String(20))
    # Pourcentage versé au prestataire (partage seulement), au centième.
    provider_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3))
    provider_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    client_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    platform_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    decided_by_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    decided_by_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime)
    execute_after: Mapped[datetime] = mapped_column(DateTime, index=True)
    contested_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    # `client` ou `provider` : qui a contesté, tel que montré aux parties.
    contested_by_role: Mapped[str | None] = mapped_column(String(20), nullable=True)
    contested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    contest_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    executed_operation_id: Mapped[int | None] = mapped_column(ForeignKey("money_operations.id"), nullable=True, unique=True)


class DisputeSettlementOffer(Base):
    """Proposition d'accord amiable sur un litige (« On s'est arrangés »).
    Écrite uniquement par backend/app/ledger.py ; une ligne n'est jamais
    effacée.

    Le client propose, le prestataire accepte ou refuse :

    - `redo` : le prestataire repasse. La mission revient en cours et
      l'argent reste bloqué ; quand il termine à nouveau, le client a de
      nouveau 48 h.
    - `release`, `refund` ou `split` : le serveur règle tout de suite à
      l'acceptation, avec les montants figés ici à la proposition. Il n'y a
      pas de délai de contestation, puisque les deux parties sont d'accord.

    Au plus une proposition en attente par mission. Sans réponse, elle expire
    à `expires_at` (48 h) ; une décision de Nexis Hub l'annule, et aucune
    proposition n'est possible une fois que Nexis Hub a décidé."""

    __tablename__ = "dispute_settlement_offers"
    __table_args__ = (
        CheckConstraint("kind IN ('redo', 'release', 'refund', 'split')", name="ck_dispute_offers_kind"),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'declined', 'expired', 'cancelled')", name="ck_dispute_offers_status"
        ),
        CheckConstraint(
            "(kind = 'split') = (provider_percentage IS NOT NULL)", name="ck_dispute_offers_split_percentage"
        ),
        Index(
            "uq_dispute_offers_pending_mission",
            "mission_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    # Pourcentage versé au prestataire (partage seulement), au centième.
    provider_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    # Montants figés à la proposition (vides pour `redo`) : le prestataire
    # accepte exactement ce qu'on lui a montré.
    currency: Mapped[str] = mapped_column(String(3))
    provider_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    client_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    platform_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    proposed_by_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    proposed_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    responded_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    # Réponse, expiration ou annulation : quand la proposition a cessé d'attendre.
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    settlement_operation_id: Mapped[int | None] = mapped_column(ForeignKey("money_operations.id"), nullable=True, unique=True)


class LedgerEntry(Base):
    """Un mouvement d'un compte. La somme des mouvements d'une opération vaut
    toujours 0 ; le solde d'un compte est la somme de ses mouvements.
    `account_id` : id `accounts` pour `wallet`, id de mission pour `escrow`,
    vide pour `platform`/`external`."""

    __tablename__ = "ledger_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operation_id: Mapped[int] = mapped_column(ForeignKey("money_operations.id"), index=True)
    account_type: Mapped[str] = mapped_column(String(20), index=True)
    account_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    currency: Mapped[str] = mapped_column(String(3))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PaymentIntent(Base):
    """Demande de paiement Mobile Money d'une mission (CONCEPTION_MOBILE_MONEY.md).

    N'est pas de l'argent : seul l'agrégateur, en confirmant, fait payer la
    mission dans le registre. Une seule intention ouverte (`created` ou
    `pending`) par mission, garanti par l'index partiel ci-dessous."""

    __tablename__ = "payment_intents"
    __table_args__ = (
        CheckConstraint(
            "(purpose = 'mission' AND offer_id IS NULL) OR (purpose = 'diagnostic' AND offer_id IS NOT NULL)",
            name="ck_payment_intents_purpose",
        ),
        Index(
            "uq_payment_intents_open_per_mission",
            "mission_id",
            unique=True,
            postgresql_where=text("status IN ('created', 'pending')"),
            sqlite_where=text("status IN ('created', 'pending')"),
        ),
        UniqueConstraint("gateway", "gateway_reference", name="uq_payment_intents_gateway_reference"),
        UniqueConstraint("reference", name="uq_payment_intents_reference"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Notre référence, unique dans toute l'histoire de Nexis Hub (tous
    # environnements) : créée avant tout appel, envoyée à l'agrégateur, qui
    # s'en sert pour le statut et refuse un second ordre qui la porte.
    reference: Mapped[str] = mapped_column(String(40))
    mission_id: Mapped[int] = mapped_column(ForeignKey("bot_missions.mission_id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    gateway: Mapped[str] = mapped_column(String(30))
    gateway_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    operator: Mapped[str] = mapped_column(String(20))
    phone: Mapped[str] = mapped_column(String(32))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3))
    # Tout ce que `ledger.fund_mission` doit recevoir quand l'argent arrive.
    funding_request: Mapped[dict] = mapped_column(JSON, default=dict)
    # Ce que l'argent paie : le devis de la mission (`mission`), ou une offre
    # de diagnostic payant (`diagnostic`, `offer_id`), choisie à l'arrivée de
    # l'argent (backend/app/diagnostic.py).
    purpose: Mapped[str] = mapped_column(String(20), default="mission", server_default="mission")
    offer_id: Mapped[int | None] = mapped_column(
        ForeignKey("diagnostic_offers.id", name="fk_payment_intents_offer"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="created", index=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Montant reçu par l'agrégateur quand il diffère de la demande (statut
    # `mismatch`), puis décision de l'admin (`mobile_money.resolve_mismatch`).
    received_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    received_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    resolved_by_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # Compte de l'admin qui a décidé (bot ou application).
    resolved_by_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", name="fk_payment_intents_resolved_by_account"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


PAYOUT_DESTINATION_STATUSES = ("active", "removed")
PAYOUT_DESTINATION_KINDS = ("mobile_money",)


class PayoutDestination(Base):
    """Numéro (plus tard carte ou compte bancaire) que la personne a
    enregistré pour recevoir ses retraits.

    La personne gère elle-même ses numéros (jusqu'à
    `destinations.MAX_ACTIVE_DESTINATIONS`) : aucun contrôle du nom du
    titulaire, peu fiable en RDC. Un retrait ne part que vers l'un d'eux, sorti
    de son délai de sécurité (`usable_after`). Voir `backend/app/destinations.py`."""

    __tablename__ = "payout_destinations"
    __table_args__ = (
        CheckConstraint(_in("status", PAYOUT_DESTINATION_STATUSES), name="ck_payout_destinations_status"),
        CheckConstraint(_in("kind", PAYOUT_DESTINATION_KINDS), name="ck_payout_destinations_kind"),
        # Un numéro retiré a toujours sa date de retrait, un numéro actif n'en a pas.
        CheckConstraint(
            "(status = 'active' AND removed_at IS NULL) OR (status = 'removed' AND removed_at IS NOT NULL)",
            name="ck_payout_destinations_removed",
        ),
        # Un même numéro n'est actif qu'une fois par compte.
        Index(
            "uq_payout_destinations_active",
            "account_id",
            "operator",
            "phone",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="mobile_money")
    operator: Mapped[str] = mapped_column(String(20))
    phone: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Aucun retrait vers ce numéro avant cette heure (vide : tout de suite).
    # Fixé à l'ajout, jamais repoussé ni avancé ensuite.
    usable_after: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Payout(Base):
    """Retrait d'un wallet vers le Mobile Money (CONCEPTION_MOBILE_MONEY.md).

    Le montant est bloqué dans le registre (compte `payout_pending`) dès la
    demande ; il n'en sort que vers l'extérieur (versement confirmé) ou vers
    le wallet (refus ou échec)."""

    __tablename__ = "payouts"
    __table_args__ = (
        UniqueConstraint("gateway", "gateway_reference", name="uq_payouts_gateway_reference"),
        UniqueConstraint("reference", name="uq_payouts_reference"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Notre référence (voir PaymentIntent.reference) : un versement renvoyé
    # après une coupure porte toujours la même.
    reference: Mapped[str] = mapped_column(String(40))
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    # Identité Telegram du demandeur (audit, messages) ; vide pour un autre canal.
    requested_by_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    gateway: Mapped[str] = mapped_column(String(30))
    gateway_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Numéro enregistré choisi (vide pour les retraits d'avant les numéros
    # enregistrés). Opérateur et numéro en sont recopiés à la demande : le
    # retrait part vers le numéro choisi, même s'il est retiré ensuite.
    destination_id: Mapped[int | None] = mapped_column(ForeignKey("payout_destinations.id"), nullable=True, index=True)
    operator: Mapped[str] = mapped_column(String(20))
    phone: Mapped[str] = mapped_column(String(32))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    fee: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(String(20), default="awaiting_approval", index=True)
    needs_review_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decided_by_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # Compte de l'admin qui a validé ou refusé (bot ou application).
    decided_by_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", name="fk_payouts_decided_by_account"), nullable=True
    )
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Dernier envoi de l'ordre à l'agrégateur (réponse reçue ou non). Un
    # versement inconnu de l'agrégateur n'est renvoyé qu'après un délai depuis
    # ce moment, pour ne pas croiser une demande encore en route.
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Nombre d'envois de l'ordre (même référence à chaque fois), plafonné par
    # `mobile_money.MAX_PAYOUT_SENDS`.
    send_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


MONEY_SWITCHES = ("collections", "payouts")
# Mode maintenance (`backend.app.maintenance`) : coupé, les bots et l'app
# répondent « en maintenance » et les délais des clients sont suspendus.
SERVICE_SWITCH = "service"
SWITCHES = MONEY_SWITCHES + (SERVICE_SWITCH,)
MONEY_SWITCH_SOURCES = ("bot", "cli", "app")


class ExchangeRate(Base):
    """Taux du dollar en francs congolais réglé par l'équipe (console, avec
    confirmation sur le téléphone de l'admin). Journal : une ligne par
    réglage, jamais modifiée ni effacée ; le taux en vigueur est la dernière.
    Sert au prix en francs d'un diagnostic payant (Ben, 23/12/2026)."""

    __tablename__ = "exchange_rates"
    __table_args__ = (
        CheckConstraint("currency = 'CDF'", name="ck_exchange_rates_currency"),
        CheckConstraint("rate > 0", name="ck_exchange_rates_rate"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    set_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    set_by_account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", name="fk_exchange_rates_set_by_account"), nullable=False
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)


class MoneySwitch(Base):
    """Interrupteur d'arrêt (`backend.app.interrupteurs`) : `collections`
    (encaissements), `payouts` (versements) ou `service` (mode maintenance).
    Une ligne par interrupteur ; sans ligne, il est ouvert (la ligne
    `service` est créée ouverte par sa migration). Seul `interrupteurs.switch`
    l'écrit, avec une ligne de journal dans la même transaction."""

    __tablename__ = "money_switches"
    __table_args__ = (CheckConstraint(_in("name", SWITCHES), name="ck_money_switches_name"),)

    name: Mapped[str] = mapped_column(String(20), primary_key=True)
    is_open: Mapped[bool] = mapped_column(Boolean)
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    # Admin qui a changé l'interrupteur depuis le bot ; vide depuis la
    # commande serveur (la personne a alors accès à la machine).
    changed_by_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # Compte de l'admin (bot ou application) ; vide depuis la commande serveur.
    changed_by_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", name="fk_money_switches_changed_by_account"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text)


class MoneySwitchEvent(Base):
    """Journal des changements d'interrupteur, jamais modifié ni effacé."""

    __tablename__ = "money_switch_events"
    __table_args__ = (
        CheckConstraint(_in("name", SWITCHES), name="ck_money_switch_events_name"),
        CheckConstraint(_in("source", MONEY_SWITCH_SOURCES), name="ck_money_switch_events_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(20), index=True)
    is_open: Mapped[bool] = mapped_column(Boolean)
    at: Mapped[datetime] = mapped_column(DateTime)
    by_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    by_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", name="fk_money_switch_events_by_account"), nullable=True
    )
    source: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(Text)


# ---------------------------------------------------------------------------
# Application mobile : appareils, sessions, codes de connexion
# (plan : app-mobile/plan-etape1-connexion-api-2026-11-07.md, section 4).
#
# Aucun secret n'est stocké en clair : jetons et codes sont hachés, seule la
# clé publique d'un appareil est connue (la clé privée ne quitte jamais le
# coffre matériel du téléphone). Les contraintes de base de données, et non le
# seul code, garantissent les états impossibles.
# ---------------------------------------------------------------------------

DEVICE_PLATFORMS = ("android", "ios")
# `verified` : Google (attestation de clé + Play Integrity) ou Apple (App
# Attest) a confirmé l'app et le téléphone. `unverified` : lecture permise,
# aucune action d'argent sortante (décision de Ben, 2026-11-07).
DEVICE_ATTESTATIONS = ("verified", "unverified")
DEVICE_ATTESTATION_SOURCES = ("apple_app_attest", "google_play_integrity")
LOGIN_PURPOSES = ("signup", "login")
LOGIN_DELIVERIES = ("whatsapp", "telegram", "sms")
# Ce qui ouvre la session : un code à six chiffres tapé dans l'app, ou le lien
# unique que le bot envoie (décision de Ben du 28/12/2026).
LOGIN_PROOFS = ("code", "link")
MAX_CODE_ATTEMPTS = 5


class Device(Base):
    """Un téléphone relié à un compte Nexis par l'application.

    Un appareil coupé (`revoked_at`) ne revit jamais : une reconnexion crée un
    nouvel appareil, avec une nouvelle clé. `money_unlocked_at` porte le délai
    de sécurité avant toute action d'argent sortante (72 h pour un appareil
    ajouté à un compte existant)."""

    __tablename__ = "devices"
    __table_args__ = (
        CheckConstraint(_in("platform", DEVICE_PLATFORMS), name="ck_devices_platform"),
        CheckConstraint(_in("attestation", DEVICE_ATTESTATIONS), name="ck_devices_attestation"),
        CheckConstraint(
            "(revoked_at IS NULL AND revoked_reason IS NULL) OR (revoked_at IS NOT NULL AND revoked_reason IS NOT NULL)",
            name="ck_devices_revocation_reason",
        ),
        CheckConstraint("money_unlocked_at >= created_at", name="ck_devices_money_unlock_after_creation"),
        CheckConstraint(
            "(attestation = 'verified' AND attested_at IS NOT NULL AND attestation_source IS NOT NULL)"
            " OR (attestation = 'unverified' AND attested_at IS NULL AND attestation_source IS NULL)",
            name="ck_devices_attestation_proof",
        ),
        CheckConstraint(_in("attestation_source", DEVICE_ATTESTATION_SOURCES), name="ck_devices_attestation_source"),
        UniqueConstraint("key_thumbprint", name="uq_devices_key_thumbprint"),
        *_person_only("devices"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    account_kind: Mapped[str] = _person_kind_column()
    platform: Mapped[str] = mapped_column(String(10))
    # Clé publique P-256 (SubjectPublicKeyInfo, DER en base64) et son empreinte
    # SHA-256 en hexadécimal, par laquelle l'appareil est retrouvé.
    public_key: Mapped[str] = mapped_column(Text)
    key_thumbprint: Mapped[str] = mapped_column(String(64))
    attestation: Mapped[str] = mapped_column(String(12))
    label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    app_version: Mapped[str] = mapped_column(String(20))
    money_unlocked_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Dernière vérification réussie par Apple ou Google (backend/app/attestation.py) :
    # elle vaut 30 jours, puis l'app la refait.
    attested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    attestation_source: Mapped[str | None] = mapped_column(String(24), nullable=True)
    # L'alerte « Nouvel appareil » est une notification (table `notifications`,
    # événement `new_device:<id>`), écrite avec le téléphone.


class AppSession(Base):
    """Jetons d'une session d'appareil, hachés (SHA-256). Chaque renouvellement
    crée une nouvelle ligne de la même famille et pointe l'ancienne vers elle
    (`replaced_by_id`) : un ancien jeton présenté à nouveau trahit un vol, et
    toute la famille est coupée."""

    __tablename__ = "app_sessions"
    __table_args__ = (
        CheckConstraint("access_expires_at > created_at", name="ck_app_sessions_access_expiry"),
        CheckConstraint("refresh_expires_at >= access_expires_at", name="ck_app_sessions_refresh_expiry"),
        CheckConstraint(
            "(revoked_at IS NULL AND revoked_reason IS NULL) OR (revoked_at IS NOT NULL AND revoked_reason IS NOT NULL)",
            name="ck_app_sessions_revocation_reason",
        ),
        UniqueConstraint("access_hash", name="uq_app_sessions_access_hash"),
        UniqueConstraint("refresh_hash", name="uq_app_sessions_refresh_hash"),
        UniqueConstraint("replaced_by_id", name="uq_app_sessions_replaced_by_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    family_id: Mapped[str] = mapped_column(String(32), index=True)
    source_identity_id: Mapped[int | None] = mapped_column(
        ForeignKey("channel_identities.id", name="fk_app_sessions_source_identity"), nullable=True, index=True
    )
    access_hash: Mapped[str] = mapped_column(String(64))
    access_expires_at: Mapped[datetime] = mapped_column(DateTime)
    refresh_hash: Mapped[str] = mapped_column(String(64))
    refresh_expires_at: Mapped[datetime] = mapped_column(DateTime)
    replaced_by_id: Mapped[int | None] = mapped_column(ForeignKey("app_sessions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)


class LoginChallenge(Base):
    """Une demande de connexion, liée à la clé de l'appareil qui l'a faite :
    le code ou le lien reçu ne vaut que pour ce téléphone.

    `public_id` est le seul identifiant montré à l'app (aléatoire, pour qu'on
    ne puisse pas parcourir les demandes). `code_hash` (HMAC avec une clé
    serveur) est vide tant que le code n'est pas parti, par exemple avant que
    la personne ait partagé son numéro au bot Telegram. `telegram_start_hash`
    est l'empreinte du lien de démarrage du bot, à usage unique.

    `proof = 'link'` : le bot répond avec un lien au lieu d'un code
    (`link_hash`, empreinte de son jeton). Le numéro n'est pas tapé : il est
    vide jusqu'à ce que le canal le prouve, en même temps que le lien part."""

    __tablename__ = "login_challenges"
    __table_args__ = (
        CheckConstraint(_in("purpose", LOGIN_PURPOSES), name="ck_login_challenges_purpose"),
        CheckConstraint(_in("delivery", LOGIN_DELIVERIES), name="ck_login_challenges_delivery"),
        CheckConstraint(f"attempts >= 0 AND attempts <= {MAX_CODE_ATTEMPTS}", name="ck_login_challenges_attempts"),
        CheckConstraint("expires_at > created_at", name="ck_login_challenges_expiry"),
        CheckConstraint(
            "consumed_at IS NULL OR code_hash IS NOT NULL OR link_hash IS NOT NULL",
            name="ck_login_challenges_consumed_needs_code",
        ),
        CheckConstraint(_in("proof", LOGIN_PROOFS), name="ck_login_challenges_proof"),
        # Un code et un lien ne se mélangent pas ; par SMS, toujours un code.
        CheckConstraint(
            "(proof = 'code' AND link_hash IS NULL) OR (proof = 'link' AND code_hash IS NULL AND delivery <> 'sms')",
            name="ck_login_challenges_proof_secret",
        ),
        # Numéro inconnu seulement tant qu'aucun lien n'est parti.
        CheckConstraint(
            "phone_e164 IS NOT NULL OR (proof = 'link' AND link_hash IS NULL)", name="ck_login_challenges_phone_known"
        ),
        Index("ix_login_challenges_phone_created", "phone_e164", "created_at"),
        Index("ix_login_challenges_device_created", "device_key_thumbprint", "created_at"),
        UniqueConstraint("public_id", name="uq_login_challenges_public_id"),
        UniqueConstraint("telegram_start_hash", name="uq_login_challenges_telegram_start_hash"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(32))
    phone_e164: Mapped[str | None] = mapped_column(String(32), nullable=True)
    purpose: Mapped[str] = mapped_column(String(10))
    delivery: Mapped[str] = mapped_column(String(10))
    proof: Mapped[str] = mapped_column(String(4), default="code", server_default="code")
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)
    device_key_thumbprint: Mapped[str] = mapped_column(String(64))
    source_identity_id: Mapped[int | None] = mapped_column(
        ForeignKey("channel_identities.id", name="fk_login_challenges_source_identity"), nullable=True, index=True
    )
    code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    link_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    telegram_start_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class LoginFailure(Base):
    """Un code faux, pour le numéro de la demande, quel que soit le canal :
    5 codes faux en 10 minutes bloquent ce numéro 15 minutes
    (`backend/app/app_auth.py`). Ajout seul ; ni code ni appareil."""

    __tablename__ = "login_failures"
    __table_args__ = (Index("ix_login_failures_phone_failed", "phone_e164", "failed_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_e164: Mapped[str] = mapped_column(String(32))
    failed_at: Mapped[datetime] = mapped_column(DateTime)


class DeviceAttestationChallenge(Base):
    """Défi à usage unique pour la vérification d'un téléphone par Apple ou
    Google : seule son empreinte est gardée. Consommé (`used_at`) avant toute
    vérification, réussie ou non ; un nouveau défi fait tomber l'ancien."""

    __tablename__ = "device_attestation_challenges"
    __table_args__ = (
        UniqueConstraint("challenge_hash", name="uq_device_attestation_challenges_hash"),
        CheckConstraint("expires_at > created_at", name="ck_device_attestation_challenges_expiry"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    challenge_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RequestNonce(Base):
    """Nonce d'une demande signée par un appareil : la base refuse de voir
    deux fois le même, même sous demandes simultanées (anti-rejeu)."""

    __tablename__ = "request_nonces"
    __table_args__ = (UniqueConstraint("device_id", "nonce", name="uq_request_nonces_device_nonce"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    nonce: Mapped[str] = mapped_column(String(64))
    seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class AuthEvent(Base):
    """Journal d'audit des connexions, en ajout seul : aucune fonction du
    backend ne le modifie ni ne l'efface. Ni numéro en clair, ni code, ni
    jeton : seulement le compte, l'appareil, le type, le résultat et une
    empreinte de l'adresse réseau."""

    __tablename__ = "auth_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id"), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(40))
    result: Mapped[str] = mapped_column(String(20))
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


# --- Profils (chantier « profils au backend ») ----------------------------
#
# Le backend est la seule mémoire des profils : un profil client et un profil
# prestataire au plus par compte Nexis, quel que soit le canal. L'identifiant
# Telegram ou WhatsApp ne vit que dans `channel_identities`. Les règles (qui
# change quoi, qui est éligible) sont dans `backend/app/profils.py` ; les
# contraintes ci-dessous rendent impossibles, dans la base elle-même, les états
# que ces règles interdisent.

SERVICE_MODULES = ("A", "B")
PROVIDER_STATUSES = ("pending_verification", "rejected", "available", "offline", "paused")
# Diagnostic payant : prix minimum en dollars (décision de Ben du 11/12/2026).
DIAGNOSTIC_MIN_FEE_USD = Decimal("5.00")
DIAGNOSTIC_CHOICES = ("offered", "paid")
# Statuts d'un prestataire vérifié, et d'eux seuls : un prestataire non
# vérifié ne peut jamais être disponible, donc jamais recevoir une mission.
PROVIDER_VERIFIED_STATUSES = ("available", "offline", "paused")
PROVIDER_BADGES = ("pending", "verified", "premium", "expert", "partner")
SERVICE_REQUEST_STATUSES = ("pending", "accepted", "rejected")
SERVICE_ADDITION_STATUSES = ("pending", "approved", "rejected", "cancelled")
# Pièce d'identité et vidéo du visage (backend/app/identite.py) : chiffrées
# avec leur propre clé, lues par les vérificateurs d'identité seulement.
IDENTITY_FILE_PURPOSES = ("identity_recto", "identity_verso", "identity_video")
# Photo de profil d'une personne (backend/app/photos_profil.py) : coffre des
# photos, montrée à d'autres personnes selon des règles écrites là.
# Documents d'une entreprise (RCCM, IDNAT, NIF, pouvoir) : coffre des photos,
# lus par l'équipe seulement, chaque ouverture inscrite (backend/app/organisations.py).
ORGANIZATION_DOCUMENT_PURPOSE = "organization_document"
STORED_FILE_PURPOSES = ("service_photo",) + IDENTITY_FILE_PURPOSES + ("profile_photo", ORGANIZATION_DOCUMENT_PURPOSE)
STORED_FILE_TYPES = ("image/jpeg", "image/png", "image/webp", "video/mp4")
# Vérification d'identité d'une personne (décisions de Ben du 25/12/2026).
IDENTITY_DOCUMENT_TYPES = ("voter_card", "driving_licence", "passport")
IDENTITY_SUBMISSION_STATUSES = ("submitted", "approved", "rejected", "superseded", "revoked")
IDENTITY_REJECTION_REASONS = ("unreadable", "document_expired", "face_mismatch", "video_incomplete", "name_mismatch", "other")
IDENTITY_HEAD_TURNS = ("left,right", "right,left")
# Photo de profil : `unchecked` (personne sans profil prestataire, rien à
# revoir), `pending` (prestataire : à comparer à la pièce), `approved`,
# `rejected`. Fin d'une photo : remplacée, retirée, refusée, identité retirée.
PROFILE_PHOTO_STATUSES = ("unchecked", "pending", "approved", "rejected")
PROFILE_PHOTO_END_REASONS = ("replaced", "removed", "rejected", "identity_revoked")
PROFILE_PHOTO_REJECTION_REASONS = ("face_mismatch", "not_a_face", "unclear", "other")
IDENTITY_EVENT_ACTIONS = (
    "submitted", "superseded", "approved", "rejected", "revoked", "hold_set", "hold_cleared", "purged",
)


def _sql_in(values) -> str:
    return "(" + ", ".join(f"'{value}'" for value in values) + ")"


class Service(Base):
    """Catalogue des services. Rempli et modifié par migration seulement :
    les frais de visite (module B) sont une règle d'argent, à un seul endroit."""

    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint(f"module IN {_sql_in(SERVICE_MODULES)}", name="ck_services_module"),
        # Module B = visite payante avant devis ; module A = ni visite ni frais.
        CheckConstraint(
            "(module = 'B' AND requires_inspection AND visit_fee_usd > 0)"
            " OR (module = 'A' AND NOT requires_inspection AND visit_fee_usd = 0)",
            name="ck_services_visit_fee",
        ),
        UniqueConstraint("position", name="uq_services_position"),
    )

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    name_fr: Mapped[str] = mapped_column(String(100))
    name_ln: Mapped[str] = mapped_column(String(100))
    name_en: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(50))
    icon_emoji: Mapped[str] = mapped_column(String(16))
    module: Mapped[str] = mapped_column(String(1))
    requires_inspection: Mapped[bool] = mapped_column(Boolean)
    visit_fee_usd: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    position: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Specialty(Base):
    """Spécialité identifiée par son service et son code stable."""

    __tablename__ = "specialties"
    __table_args__ = (
        CheckConstraint("position >= 0", name="ck_specialties_position"),
        CheckConstraint(
            "(modes IS NULL) = (diagnostic IS NULL)", name="ck_specialties_intervention_complete",
        ),
    )

    service_key: Mapped[str] = mapped_column(ForeignKey("services.key"), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    names: Mapped[dict] = mapped_column(JSON)
    position: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean)
    modes: Mapped[list[str] | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    diagnostic: Mapped[str | None] = mapped_column(String(32), nullable=True)


class SpecialtySheet(Base):
    """Versions publiées de la fiche « i » d'une spécialité (description,
    Inclus, Non inclus, par langue). Une version publiée ne change jamais."""

    __tablename__ = "specialty_sheets"
    __table_args__ = (
        ForeignKeyConstraint(
            ["service_key", "specialty_code"], ["specialties.service_key", "specialties.code"],
            name="fk_specialty_sheets_specialty",
        ),
        UniqueConstraint("service_key", "specialty_code", "version", name="uq_specialty_sheets_version"),
        Index("ix_specialty_sheets_latest", "service_key", "specialty_code", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_key: Mapped[str] = mapped_column(String(64))
    specialty_code: Mapped[str] = mapped_column(String(64))
    version: Mapped[str] = mapped_column(String(30))
    content: Mapped[dict] = mapped_column(JSON)
    published_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SpecialtyChange(Base):
    """Trace des modifications du catalogue par l'équipe."""

    __tablename__ = "specialty_changes"
    __table_args__ = (
        ForeignKeyConstraint(["service_key", "code"], ["specialties.service_key", "specialties.code"]),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    service_key: Mapped[str] = mapped_column(String(64))
    code: Mapped[str] = mapped_column(String(64))
    admin_role_id: Mapped[int] = mapped_column(ForeignKey("admin_roles.id"))
    state: Mapped[dict] = mapped_column(JSON)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Commune(Base):
    """Communes servies, telles que les canaux les proposent. Remplies par
    migration seulement."""

    __tablename__ = "communes"
    __table_args__ = (UniqueConstraint("position", name="uq_communes_position"),)

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)


class ClientProfile(Base):
    """Profil client d'un compte Nexis (Telegram, WhatsApp ou l'app)."""

    __tablename__ = "client_profiles"

    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True, autoincrement=False)
    first_name: Mapped[str] = mapped_column(String(255))
    # Nom et commune : demandés par l'app à l'inscription ; vides pour un
    # client inscrit par Telegram ou WhatsApp, qui ne les donne pas.
    last_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    commune: Mapped[str | None] = mapped_column(
        ForeignKey("communes.name", name="fk_client_profiles_commune_communes"), nullable=True
    )
    # Pseudo facultatif et services dont la personne dit avoir souvent besoin
    # (clés du catalogue, dans l'ordre choisi) : donnés à l'inscription dans
    # l'app, pour la retrouver pareille sur un autre téléphone.
    pseudo: Mapped[str | None] = mapped_column(String(40), nullable=True)
    needs: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    # Numéro donné par la personne, pour la contacter. Seul le numéro prouvé
    # du compte (`accounts.phone_e164`) sert à l'identifier.
    phone_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProviderProfile(Base):
    """Profil prestataire d'un compte Nexis. Services et communes : tables
    `provider_services` et `provider_communes`."""

    __tablename__ = "provider_profiles"
    __table_args__ = (
        CheckConstraint(f"status IN {_sql_in(PROVIDER_STATUSES)}", name="ck_provider_profiles_status"),
        # Vérifié <=> statut de prestataire vérifié. Un prestataire en attente
        # ou refusé ne peut pas être disponible, même par erreur de code.
        CheckConstraint(
            f"(verified_at IS NOT NULL AND status IN {_sql_in(PROVIDER_VERIFIED_STATUSES)})"
            f" OR (verified_at IS NULL AND status NOT IN {_sql_in(PROVIDER_VERIFIED_STATUSES)})",
            name="ck_provider_profiles_verified_status",
        ),
        CheckConstraint(
            "(is_suspended AND suspended_at IS NOT NULL) OR (NOT is_suspended AND suspended_at IS NULL)",
            name="ck_provider_profiles_suspension",
        ),
        CheckConstraint(f"badge IN {_sql_in(PROVIDER_BADGES)}", name="ck_provider_profiles_badge"),
        CheckConstraint("consecutive_ignored >= 0", name="ck_provider_profiles_ignored"),
        # Diagnostic (décision de Ben du 11/12/2026) : pas encore choisi, offert,
        # ou payant à un prix en dollars d'au moins DIAGNOSTIC_MIN_FEE_USD.
        CheckConstraint(
            "(diagnostic_choice IS NULL AND diagnostic_fee_usd IS NULL)"
            " OR (diagnostic_choice = 'offered' AND diagnostic_fee_usd IS NULL)"
            f" OR (diagnostic_choice = 'paid' AND diagnostic_fee_usd >= {DIAGNOSTIC_MIN_FEE_USD})",
            name="ck_provider_profiles_diagnostic",
        ),
        Index("ix_provider_profiles_status", "status"),
    )

    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True, autoincrement=False)
    full_name: Mapped[str] = mapped_column(String(255))
    phone_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending_verification")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Suspension par l'admin : indépendante du statut, qui est retrouvé tel
    # quel au rétablissement.
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    badge: Mapped[str] = mapped_column(String(20), default="pending")
    # Statistiques recalculées depuis les missions et les avis
    # (crud._recompute_provider_stats), jamais saisies.
    average_rating: Mapped[float] = mapped_column(Float, default=0.0)
    total_reviews: Mapped[int] = mapped_column(Integer, default=0)
    total_missions: Mapped[int] = mapped_column(Integer, default=0)
    success_rate: Mapped[float] = mapped_column(Float, default=0.0)
    consecutive_ignored: Mapped[int] = mapped_column(Integer, default=0)
    # Vérification à l'inscription : identifiants de fichiers Telegram. Leur
    # stockage chiffré relève du chantier « vérification des prestataires ».
    id_document_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    selfie_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    portfolio_file_ids: Mapped[list] = mapped_column(JSON, default=list)
    # Diagnostic : `offered` (offert) ou `paid` (payant, prix en dollars ;
    # l'équivalent en francs est fixé par le serveur). Choisi une fois par le
    # prestataire, pour toutes ses spécialités ; changé à tout moment, chaque
    # changement est journalisé (`provider_diagnostic_changes`). Une offre de
    # diagnostic déjà envoyée garde le prix du moment (`diagnostic_offers`).
    diagnostic_choice: Mapped[str | None] = mapped_column(String(16), nullable=True)
    diagnostic_fee_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProviderDiagnosticChange(Base):
    """Journal des choix de diagnostic d'un prestataire : ce qu'il a choisi,
    et quand. Jamais modifié."""

    __tablename__ = "provider_diagnostic_changes"
    __table_args__ = (
        CheckConstraint(
            "(choice = 'offered' AND fee_usd IS NULL)"
            f" OR (choice = 'paid' AND fee_usd >= {DIAGNOSTIC_MIN_FEE_USD})",
            name="ck_provider_diagnostic_changes_choice",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.account_id"), index=True, nullable=False)
    choice: Mapped[str] = mapped_column(String(16), nullable=False)
    fee_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class ProviderService(Base):
    __tablename__ = "provider_services"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("provider_profiles.account_id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    service_key: Mapped[str] = mapped_column(ForeignKey("services.key"), primary_key=True, index=True)


class ProviderSpecialty(Base):
    """Compétence choisie dans un service déjà déclaré par le prestataire."""

    __tablename__ = "provider_specialties"
    __table_args__ = (
        ForeignKeyConstraint(
            ("account_id", "service_key"), ("provider_services.account_id", "provider_services.service_key"),
            name="fk_provider_specialties_service", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ("service_key", "specialty_code"), ("specialties.service_key", "specialties.code"),
            name="fk_provider_specialties_catalogue",
        ),
        Index("ix_provider_specialties_lookup", "service_key", "specialty_code"),
    )

    account_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    service_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    specialty_code: Mapped[str] = mapped_column(String(64), primary_key=True)
    modes: Mapped[list[str]] = mapped_column(JSON)
    place_types: Mapped[list[str]] = mapped_column(JSON)


class ProviderPlaceType(Base):
    __tablename__ = "provider_place_types"
    __table_args__ = (
        CheckConstraint(
            _in("place_type", tuple(place.value for place in PlaceType)),
            name="ck_provider_place_types_type",
        ),
    )

    account_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.account_id"), primary_key=True)
    place_type: Mapped[str] = mapped_column(String(24), primary_key=True)


class ProviderCommune(Base):
    __tablename__ = "provider_communes"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("provider_profiles.account_id", ondelete="CASCADE"), primary_key=True, autoincrement=False
    )
    commune: Mapped[str] = mapped_column(ForeignKey("communes.name"), primary_key=True, index=True)


class ProviderServiceRequest(Base):
    """Demande d'un prestataire pour un service absent du catalogue."""

    __tablename__ = "provider_service_requests"
    __table_args__ = (
        CheckConstraint(f"status IN {_sql_in(SERVICE_REQUEST_STATUSES)}", name="ck_provider_service_requests_status"),
        CheckConstraint(
            "(status = 'pending' AND reviewed_at IS NULL) OR (status <> 'pending' AND reviewed_at IS NOT NULL)",
            name="ck_provider_service_requests_reviewed",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_account_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.account_id"), index=True)
    service_name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ProviderServiceAddition(Base):
    """Demande d'un prestataire vérifié pour proposer un service de plus
    (décision de Ben, 2026-11-15) : le service n'est actif qu'une fois
    approuvé par l'équipe, comme à l'inscription. Photos de réalisations
    facultatives : des `StoredFile` jointes à la demande.

    pending ──admin──> approved (service ajouté dans la même transaction)
       │ ──admin──> rejected
       └──le prestataire──> cancelled

    Une seule demande en attente par prestataire et par service (index
    unique partiel)."""

    __tablename__ = "provider_service_additions"
    __table_args__ = (
        CheckConstraint(f"status IN {_sql_in(SERVICE_ADDITION_STATUSES)}", name="ck_provider_service_additions_status"),
        CheckConstraint(
            "(status = 'pending' AND decided_at IS NULL) OR (status <> 'pending' AND decided_at IS NOT NULL)",
            name="ck_provider_service_additions_decided",
        ),
        Index(
            "uq_provider_service_additions_pending",
            "account_id",
            "service_key",
            unique=True,
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.account_id"), index=True)
    service_key: Mapped[str] = mapped_column(String(64), ForeignKey("services.key"))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class StoredFile(Base):
    """Fichier envoyé par une personne et gardé chiffré par le backend
    (backend/app/fichiers.py). Le contenu est sur disque sous `id` ; la ligne
    garde le type réel, la taille et l'empreinte du contenu en clair.

    `id` : 128 bits aléatoires, jamais un compteur. Jointe à une demande
    d'ajout de service au plus une fois (`service_addition_id`)."""

    __tablename__ = "stored_files"
    __table_args__ = (
        CheckConstraint(f"purpose IN {_sql_in(STORED_FILE_PURPOSES)}", name="ck_stored_files_purpose"),
        CheckConstraint(f"content_type IN {_sql_in(STORED_FILE_TYPES)}", name="ck_stored_files_content_type"),
        CheckConstraint("size_bytes > 0", name="ck_stored_files_size"),
        # Vidéo <=> durée lue par le serveur.
        CheckConstraint(
            "(content_type = 'video/mp4') = (duration_ms IS NOT NULL)", name="ck_stored_files_duration"
        ),
        # La vidéo du visage est le seul fichier vidéo, et toujours une vidéo.
        CheckConstraint(
            "(content_type = 'video/mp4') = (purpose = 'identity_video')", name="ck_stored_files_video_purpose"
        ),
        # Empreinte vidée à l'effacement réel d'un fichier d'identité.
        CheckConstraint("sha256 IS NOT NULL OR deleted_at IS NOT NULL", name="ck_stored_files_sha256"),
        Index("ix_stored_files_owner_created", "owner_account_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    purpose: Mapped[str] = mapped_column(String(30))
    content_type: Mapped[str] = mapped_column(String(30))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    service_addition_id: Mapped[int | None] = mapped_column(
        ForeignKey("provider_service_additions.id"), nullable=True, index=True
    )
    # Vidéo : durée lue par le serveur dans le fichier (boîte `mvhd`), jamais
    # celle annoncée par l'app.
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class IdentitySubmission(Base):
    """Dossier d'identité d'une personne (n'importe quel compte, client
    compris) : pièce et vidéo du visage, revus par un vérificateur de
    l'équipe. Une personne est vérifiée quand elle a un dossier `approved`
    (`identite.personne_verifiee`, seule source de cette règle).

    Au plus un dossier en attente et un dossier accepté par compte (index
    partiels). Un fichier n'appartient qu'à un dossier (uniques)."""

    __tablename__ = "identity_submissions"
    __table_args__ = (
        CheckConstraint(f"document_type IN {_sql_in(IDENTITY_DOCUMENT_TYPES)}", name="ck_identity_submissions_document_type"),
        CheckConstraint(f"status IN {_sql_in(IDENTITY_SUBMISSION_STATUSES)}", name="ck_identity_submissions_status"),
        CheckConstraint(f"head_turns IN {_sql_in(IDENTITY_HEAD_TURNS)}", name="ck_identity_submissions_head_turns"),
        CheckConstraint(
            f"reason_code IS NULL OR reason_code IN {_sql_in(IDENTITY_REJECTION_REASONS)}",
            name="ck_identity_submissions_reason_code",
        ),
        # Passeport : la seule page photo. Carte ou permis : recto et verso.
        CheckConstraint(
            "(document_type = 'passport') = (verso_file_id IS NULL)", name="ck_identity_submissions_verso"
        ),
        CheckConstraint("video_duration_ms > 0", name="ck_identity_submissions_video_duration"),
        # Une décision de l'équipe porte son auteur et sa date ; un refus, son motif.
        CheckConstraint(
            "(status IN ('submitted', 'superseded') AND decided_by_account_id IS NULL AND decided_at IS NULL)"
            " OR (status IN ('approved', 'rejected', 'revoked') AND decided_by_account_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="ck_identity_submissions_decision",
        ),
        CheckConstraint(
            "(status IN ('rejected', 'revoked')) = (reason_code IS NOT NULL)", name="ck_identity_submissions_reason"
        ),
        CheckConstraint(
            "(status = 'superseded') = (superseded_at IS NOT NULL)", name="ck_identity_submissions_superseded"
        ),
        CheckConstraint(
            "(legal_hold_reason IS NULL) = (legal_hold_at IS NULL)"
            " AND (legal_hold_reason IS NULL) = (legal_hold_by_account_id IS NULL)",
            name="ck_identity_submissions_legal_hold",
        ),
        Index(
            "uq_identity_submissions_one_pending", "account_id", unique=True,
            postgresql_where=text("status = 'submitted'"), sqlite_where=text("status = 'submitted'"),
        ),
        Index(
            "uq_identity_submissions_one_approved", "account_id", unique=True,
            postgresql_where=text("status = 'approved'"), sqlite_where=text("status = 'approved'"),
        ),
        Index("ix_identity_submissions_status_created", "status", "created_at"),
        Index("ix_identity_submissions_account_created", "account_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    document_type: Mapped[str] = mapped_column(String(20))
    recto_file_id: Mapped[str] = mapped_column(ForeignKey("stored_files.id"), unique=True)
    verso_file_id: Mapped[str | None] = mapped_column(ForeignKey("stored_files.id"), unique=True, nullable=True)
    video_file_id: Mapped[str] = mapped_column(ForeignKey("stored_files.id"), unique=True)
    # Ordre des mouvements de tête demandé par l'app (tiré au sort).
    head_turns: Mapped[str] = mapped_column(String(12))
    video_duration_ms: Mapped[int] = mapped_column(Integer)
    # D'où vient l'envoi : un téléphone vérifié par Apple ou Google, toujours.
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    platform: Mapped[str] = mapped_column(String(10))
    app_version: Mapped[str] = mapped_column(String(20))
    attestation_source: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(12), default="submitted")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Phrase montrée à la personne avec un refus ; note interne pour un retrait.
    reason_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Suspension de l'effacement (fraude signalée, enquête), posée par un
    # vérificateur avec une raison, inscrite au journal.
    legal_hold_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    legal_hold_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    legal_hold_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)


class ProfilePhoto(Base):
    """Photo de profil d'une personne (backend/app/photos_profil.py, seul
    endroit de ses règles). Une ligne par photo envoyée, jamais effacée ; le
    fichier, lui, est effacé quand la photo prend fin.

    Une photo « vivante » (`ended_at` vide) est au plus : une photo acceptée
    (celle que voient les clients d'un prestataire) et une autre, pas encore
    acceptée (`unchecked` ou `pending`, celle que la personne voit)."""

    __tablename__ = "profile_photos"
    __table_args__ = (
        CheckConstraint(f"status IN {_sql_in(PROFILE_PHOTO_STATUSES)}", name="ck_profile_photos_status"),
        CheckConstraint(
            f"end_reason IS NULL OR end_reason IN {_sql_in(PROFILE_PHOTO_END_REASONS)}", name="ck_profile_photos_end_reason"
        ),
        CheckConstraint("(ended_at IS NULL) = (end_reason IS NULL)", name="ck_profile_photos_ended"),
        CheckConstraint(
            f"reason_code IS NULL OR reason_code IN {_sql_in(PROFILE_PHOTO_REJECTION_REASONS)}",
            name="ck_profile_photos_reason_code",
        ),
        # Une décision porte son auteur et sa date ; un refus, son motif, et
        # met fin à la photo.
        CheckConstraint(
            "(status IN ('approved', 'rejected')) = (decided_by_account_id IS NOT NULL)"
            " AND (decided_by_account_id IS NULL) = (decided_at IS NULL)",
            name="ck_profile_photos_decision",
        ),
        CheckConstraint(
            "(status = 'rejected') = (reason_code IS NOT NULL)"
            " AND (status <> 'rejected' OR end_reason = 'rejected')",
            name="ck_profile_photos_rejected",
        ),
        Index(
            "uq_profile_photos_one_approved", "account_id", unique=True,
            postgresql_where=text("ended_at IS NULL AND status = 'approved'"),
            sqlite_where=text("ended_at IS NULL AND status = 'approved'"),
        ),
        Index(
            "uq_profile_photos_one_new", "account_id", unique=True,
            postgresql_where=text("ended_at IS NULL AND status IN ('unchecked', 'pending')"),
            sqlite_where=text("ended_at IS NULL AND status IN ('unchecked', 'pending')"),
        ),
        Index("ix_profile_photos_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    file_id: Mapped[str] = mapped_column(ForeignKey("stored_files.id"), unique=True)
    status: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decided_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)


class IdentitySubmissionEvent(Base):
    """Journal d'un dossier d'identité : envoi, décisions, blocage légal,
    effacement. Jamais modifié ni effacé."""

    __tablename__ = "identity_submission_events"
    __table_args__ = (
        CheckConstraint(f"action IN {_sql_in(IDENTITY_EVENT_ACTIONS)}", name="ck_identity_submission_events_action"),
        Index("ix_identity_submission_events_submission", "submission_id", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("identity_submissions.id"))
    action: Mapped[str] = mapped_column(String(20))
    # Vide pour ce que fait le serveur seul (remplacement, effacement).
    actor_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class IdentityFileRead(Base):
    """Chaque ouverture d'une pièce ou d'une vidéo par l'équipe : qui, quand,
    quel fichier. Écrite avant que le fichier ne parte ; jamais effacée."""

    __tablename__ = "identity_file_reads"
    __table_args__ = (
        Index("ix_identity_file_reads_submission", "submission_id", "read_at"),
        Index("ix_identity_file_reads_reader", "reader_account_id", "read_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("identity_submissions.id"))
    file_id: Mapped[str] = mapped_column(ForeignKey("stored_files.id"))
    reader_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    channel: Mapped[str] = mapped_column(String(12))
    read_at: Mapped[datetime] = mapped_column(DateTime)


class IdentityReviewer(Base):
    """Admin autorisé à ouvrir les pièces et les vidéos, et à décider des
    dossiers (décision de Ben du 25/12/2026 : rôle dédié). Donné et retiré par
    `python -m backend.app.identite`, jamais par l'API. Ne vaut que pour un
    admin actif. Une ligne n'est jamais effacée."""

    __tablename__ = "identity_reviewers"
    __table_args__ = (
        Index(
            "uq_identity_reviewers_active_account", "account_id", unique=True,
            postgresql_where=text("revoked_at IS NULL"), sqlite_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime)
    granted_reason: Mapped[str] = mapped_column(Text)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class ClientServiceRequest(Base):
    """Besoin d'un client qui n'entre dans aucun service du catalogue : il
    l'écrit et l'envoie à l'équipe Nexis Hub, qui lui répond. Ni mission ni
    argent (décision du 2026-11-15, remplace « Autre service » pour les
    clients)."""

    __tablename__ = "client_service_requests"
    __table_args__ = (
        CheckConstraint(f"status IN {_sql_in(SERVICE_REQUEST_STATUSES)}", name="ck_client_service_requests_status"),
        CheckConstraint(
            "(status = 'pending' AND reviewed_at IS NULL) OR (status <> 'pending' AND reviewed_at IS NOT NULL)",
            name="ck_client_service_requests_reviewed",
        ),
        CheckConstraint(
            "(service_key IS NULL) = (requested_specialty IS NULL)",
            name="ck_client_service_requests_specialty_context",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    description: Mapped[str] = mapped_column(Text)
    service_key: Mapped[str | None] = mapped_column(
        ForeignKey("services.key", name="fk_client_service_requests_service"), nullable=True,
    )
    requested_specialty: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class IdempotencyKey(Base):
    """Une action d'écriture déjà faite pour un canal, sous la clé choisie par
    ce canal (WhatsApp : l'identifiant du message, `wamid`). Écrite dans la
    **même transaction** que l'action : si l'action est annulée, la clé l'est
    aussi ; si elle est validée, un même message reçu de nouveau rend la même
    réponse sans rien refaire (backend/app/idempotency.py).

    `fingerprint` : empreinte de la demande (route, acteur, paramètres, corps).
    Une même clé avec une autre demande est refusée."""

    __tablename__ = "idempotency_keys"
    __table_args__ = (
        UniqueConstraint("channel", "key", name="uq_idempotency_keys_channel_key"),
        CheckConstraint("response_status >= 200 AND response_status < 300", name="ck_idempotency_keys_success_only"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel: Mapped[str] = mapped_column(String(20))
    key: Mapped[str] = mapped_column(String(200))
    fingerprint: Mapped[str] = mapped_column(String(64))
    response_status: Mapped[int] = mapped_column(Integer)
    response_body: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


# --- Conditions d'utilisation (backend/app/conditions.py) -------------------

LEGAL_DOCUMENTS = ("cgu", "conditions_prestataires", "conditions_entreprises")
# Rôles d'une personne. Les conditions des entreprises s'acceptent au nom de
# l'entreprise, par son représentant (rôle `organization`, jamais celui d'une
# personne : backend/app/conditions.py).
LEGAL_ROLES = ("client", "provider")
ORGANIZATION_LEGAL_ROLE = "organization"
LEGAL_ACCEPTANCE_ROLES = LEGAL_ROLES + (ORGANIZATION_LEGAL_ROLE,)
# D'où la personne a coché la case : le bot Telegram, la Mini App (même clé
# de service que le bot), WhatsApp ou l'application.
LEGAL_SURFACES = ("telegram_bot", "mini_app", "whatsapp", "app")


class LegalDocumentVersion(Base):
    """Une version publiée d'un document à accepter (CGU, conditions des
    prestataires). Publiée par `python -m backend.app.conditions publier`,
    jamais par l'API. **Jamais modifiée ni effacée** : un texte corrigé est
    une nouvelle version. Le texte exact est gardé avec son empreinte, pour
    prouver ce que la personne a accepté.

    Version en vigueur d'un document : la dernière dont `effective_at` est
    passée."""

    __tablename__ = "legal_document_versions"
    __table_args__ = (
        UniqueConstraint("document_key", "version", name="uq_legal_document_versions_key_version"),
        CheckConstraint(f"document_key IN {_sql_in(LEGAL_DOCUMENTS)}", name="ck_legal_document_versions_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_key: Mapped[str] = mapped_column(String(40), index=True)
    version: Mapped[str] = mapped_column(String(30))
    # Langue du texte publié (le français fait foi tant que le juriste n'a pas
    # dit autre chose).
    language: Mapped[str] = mapped_column(String(5))
    text: Mapped[str] = mapped_column(Text)
    text_sha256: Mapped[str] = mapped_column(String(64))
    effective_at: Mapped[datetime] = mapped_column(DateTime)
    published_at: Mapped[datetime] = mapped_column(DateTime)


class LegalAcceptance(Base):
    """Une personne a coché la case pour une version précise. **Ajout seul** :
    aucune ligne n'est modifiée ni effacée. Une seule ligne par compte et par
    version : cocher de nouveau ne crée rien (idempotence).

    `role` : le rôle pour lequel la case a été cochée (inscription client,
    inscription ou bascule prestataire, réacceptation). `surface` et
    `language` : où et dans quelle langue l'écran a été montré."""

    __tablename__ = "legal_acceptances"
    __table_args__ = (
        UniqueConstraint("account_id", "version_id", name="uq_legal_acceptances_account_version"),
        CheckConstraint(f"role IN {_sql_in(LEGAL_ACCEPTANCE_ROLES)}", name="ck_legal_acceptances_role"),
        CheckConstraint(f"surface IN {_sql_in(LEGAL_SURFACES)}", name="ck_legal_acceptances_surface"),
        # Acceptation au nom d'une entreprise : la personne qui a coché est
        # gardée ; pour une personne, c'est elle-même (colonne vide).
        CheckConstraint(
            "(role = 'organization') = (accepted_by_account_id IS NOT NULL)",
            name="ck_legal_acceptances_accepted_by",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("legal_document_versions.id"), index=True)
    role: Mapped[str] = mapped_column(String(12))
    surface: Mapped[str] = mapped_column(String(20))
    language: Mapped[str] = mapped_column(String(5))
    accepted_at: Mapped[datetime] = mapped_column(DateTime)
    accepted_by_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", name="fk_legal_acceptances_accepted_by"), nullable=True
    )


# --- Notifications (backend/app/notifications.py) ----------------------------

# Bots, puis push des téléphones (Android : FCM de Google ; iPhone : APNs d'Apple).
BOT_CHANNELS = ("telegram", "whatsapp")
PUSH_SERVICES = ("fcm", "apns")
NOTIFICATION_CHANNELS = BOT_CHANNELS + PUSH_SERVICES
PUSH_ENVIRONMENTS = ("test", "production")
NOTIFICATION_STATUSES = ("pending", "sending", "sent", "uncertain", "failed")
# Pour qui est la notification : la personne concernée par l'événement
# (montrée dans la cloche de l'app) ou l'équipe (alertes admin, jamais dans
# la cloche).
NOTIFICATION_AUDIENCES = ("person", "admin")


class Notification(Base):
    """Un message pour une personne, écrit **dans la transaction de
    l'événement** qui le cause (devis reçu, paiement confirmé, litige...) :
    si l'événement est annulé, la notification l'est aussi ; s'il est
    validé, elle ne peut plus se perdre (backend/app/notifications.py).

    Une seule notification par événement et par destinataire (`event_key`,
    `recipient_account_id`) : un événement rejoué n'en crée pas une seconde.

    Le contenu est gardé sous forme de clé de traduction et de paramètres,
    jamais de texte figé : il est rédigé à l'envoi ou à la lecture, dans la
    langue du destinataire et au format de son canal. Aucune notification ne
    porte d'action d'argent : l'argent a été décidé avant elle.

    L'envoi est suivi à part, une ligne par canal visé
    (`NotificationDelivery`). Une notification sans envoi existe quand même :
    une notification d'une personne est toujours lue dans la cloche de l'app
    (`read_at` : lue dans l'app)."""

    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("event_key", "recipient_account_id", name="uq_notifications_event_recipient"),
        CheckConstraint(_in("audience", NOTIFICATION_AUDIENCES), name="ck_notifications_audience"),
        Index("ix_notifications_bell", "recipient_account_id", "audience", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Événement métier qui cause le message, par exemple `quote_received:42`.
    event_key: Mapped[str] = mapped_column(String(120))
    recipient_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    audience: Mapped[str] = mapped_column(String(8), default="person", server_default=text("'person'"))
    message_key: Mapped[str] = mapped_column(String(80))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    # Boutons : lignes de {"label": clé de traduction, "action": identifiant}.
    buttons: Mapped[list] = mapped_column(JSON, default=list)
    # Pièce jointe : {"kind": "photo"|"voice"|"video_note", "channel": ..., "id": ...}.
    media: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    # Marquée comme lue par la personne dans l'app (jamais remise à vide).
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class NotificationDelivery(Base):
    """L'envoi d'une notification par un canal, avec son état : pending,
    sending, sent, uncertain, failed (backend/app/notifications.py). Un envoi
    par bot (`device_id` vide) ou un push vers un téléphone (`device_id`).
    Une notification a au plus un envoi par bot et un par téléphone : un
    événement rejoué ou un second passage de l'expéditeur n'envoie jamais
    deux fois au même endroit."""

    __tablename__ = "notification_deliveries"
    __table_args__ = (
        Index(
            "uq_notification_deliveries_bot", "notification_id", "channel", unique=True,
            postgresql_where=text("device_id IS NULL"), sqlite_where=text("device_id IS NULL"),
        ),
        Index(
            "uq_notification_deliveries_device", "notification_id", "device_id", unique=True,
            postgresql_where=text("device_id IS NOT NULL"), sqlite_where=text("device_id IS NOT NULL"),
        ),
        CheckConstraint(_in("status", NOTIFICATION_STATUSES), name="ck_notification_deliveries_status"),
        CheckConstraint(_in("channel", NOTIFICATION_CHANNELS), name="ck_notification_deliveries_channel"),
        CheckConstraint(
            f"({_in('channel', PUSH_SERVICES)}) = (device_id IS NOT NULL)", name="ck_notification_deliveries_push_device"
        ),
        CheckConstraint("attempts >= 0 AND uncertain_count >= 0", name="ck_notification_deliveries_counters"),
        CheckConstraint("(status = 'sent') = (sent_at IS NOT NULL)", name="ck_notification_deliveries_sent_at"),
        Index("ix_notification_deliveries_due", "status", "next_attempt_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey("notifications.id", ondelete="CASCADE"))
    # Canal choisi à la création : celui du destinataire, jamais celui de
    # l'événement.
    channel: Mapped[str] = mapped_column(String(16))
    # Push : le téléphone visé. Son jeton est lu au moment de l'envoi (le
    # système peut l'avoir changé entre-temps).
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    uncertain_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Début de l'envoi en cours (`sending`) : un envoi interrompu se reconnaît.
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Identifiant du message chez Telegram ou Meta (`wamid`), une fois accepté.
    provider_message_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # WhatsApp : Meta a refusé le message libre (fenêtre de 24 h fermée,
    # erreur 131047, connue par le webhook de statut) : le prochain envoi est
    # un modèle validé.
    template_required: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))


class DevicePushToken(Base):
    """Jeton de push d'un téléphone de l'app : FCM (Android) ou APNs (iPhone).

    Un seul jeton par téléphone : le système le change parfois, l'app envoie
    alors le nouveau, qui remplace l'ancien. Effacé à la déconnexion et quand
    le téléphone est coupé. Un même jeton n'appartient qu'à un téléphone (il
    quitte l'ancien s'il réapparaît ailleurs, après une réinstallation).
    `environment` : jetons de test (APNs sandbox, projet Firebase de test) et
    de production séparés ; un serveur n'accepte que ceux de son
    environnement. `disabled_at` : Google ou Apple ont dit que le jeton ne
    vaut plus ; il n'est plus jamais essayé."""

    __tablename__ = "device_push_tokens"
    __table_args__ = (
        UniqueConstraint("device_id", name="uq_device_push_tokens_device"),
        UniqueConstraint("service", "token", name="uq_device_push_tokens_token"),
        CheckConstraint(_in("service", PUSH_SERVICES), name="ck_device_push_tokens_service"),
        CheckConstraint(_in("environment", PUSH_ENVIRONMENTS), name="ck_device_push_tokens_environment"),
        CheckConstraint(
            "(disabled_at IS NULL AND disabled_reason IS NULL) OR (disabled_at IS NOT NULL AND disabled_reason IS NOT NULL)",
            name="ck_device_push_tokens_disabled_reason",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    service: Mapped[str] = mapped_column(String(8))
    environment: Mapped[str] = mapped_column(String(12))
    token: Mapped[str] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    disabled_reason: Mapped[str | None] = mapped_column(String(60), nullable=True)


# ---------------------------------------------------------------------------
# Console d'équipe (backend/app/console.py, décision de Ben du 12/12/2026) :
# l'équipe travaille sur l'ordinateur ; elle s'y connecte en scannant un code
# avec l'app NexisHub d'un admin, et chaque décision qui fait bouger de
# l'argent est confirmée sur ce téléphone. Aucun secret en clair : seules les
# empreintes des codes et des jetons sont gardées.
# ---------------------------------------------------------------------------

CONSOLE_ACTIONS = (
    "payout_approve",
    "payout_reject",
    "dispute_decide",
    "mismatch_resolve",
    "switch_open",
    "rate_set",
    "diagnostic_held_decide",
)
CONSOLE_CONFIRMATION_STATUSES = ("pending", "executing", "done", "failed", "refused", "expired", "cancelled")


class ConsoleLogin(Base):
    """Connexion d'un ordinateur à la console, en attente du téléphone.

    Deux secrets : celui du navigateur (il seul relève la session), et celui
    du code scanné (le téléphone prouve qu'il l'a lu à l'écran). Valable
    2 minutes, une seule fois."""

    __tablename__ = "console_logins"
    __table_args__ = (
        UniqueConstraint("public_id", name="uq_console_logins_public_id"),
        CheckConstraint("expires_at > created_at", name="ck_console_logins_expiry"),
        CheckConstraint(
            "(approved_at IS NULL AND approved_by_account_id IS NULL AND approved_device_id IS NULL)"
            " OR (approved_at IS NOT NULL AND approved_by_account_id IS NOT NULL AND approved_device_id IS NOT NULL)",
            name="ck_console_logins_approval",
        ),
        CheckConstraint("approved_at IS NULL OR refused_at IS NULL", name="ck_console_logins_one_answer"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(32))
    browser_secret_hash: Mapped[str] = mapped_column(String(64))
    phone_code_hash: Mapped[str] = mapped_column(String(64))
    user_agent: Mapped[str] = mapped_column(String(200))
    ip_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    approved_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    approved_device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id"), nullable=True)
    refused_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ConsoleSession(Base):
    """Session de la console sur un ordinateur : 8 heures au plus, coupée
    après une heure sans activité, ou depuis le téléphone qui l'a ouverte.
    Ce téléphone reçoit les confirmations ; s'il est coupé, ou si la
    personne n'est plus admin, la session ne vaut plus rien."""

    __tablename__ = "console_sessions"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_console_sessions_token_hash"),
        CheckConstraint("expires_at > created_at", name="ck_console_sessions_expiry"),
        CheckConstraint(
            "(revoked_at IS NULL AND revoked_reason IS NULL) OR (revoked_at IS NOT NULL AND revoked_reason IS NOT NULL)",
            name="ck_console_sessions_revocation_reason",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64))
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    login_id: Mapped[int] = mapped_column(ForeignKey("console_logins.id"))
    user_agent: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)


class ConsoleConfirmation(Base):
    """Décision d'argent préparée dans la console, en attente du téléphone.

    Le téléphone relit la décision en base (jamais ce que dit l'ordinateur),
    l'admin choisit le nombre affiché sur l'ordinateur parmi trois, puis
    confirme avec Face ID ou l'empreinte. `executing` : prise par le
    téléphone, avant l'exécution ; une décision n'est exécutée qu'une fois."""

    __tablename__ = "console_confirmations"
    __table_args__ = (
        UniqueConstraint("public_id", name="uq_console_confirmations_public_id"),
        CheckConstraint(_in("action", CONSOLE_ACTIONS), name="ck_console_confirmations_action"),
        CheckConstraint(_in("status", CONSOLE_CONFIRMATION_STATUSES), name="ck_console_confirmations_status"),
        CheckConstraint("number BETWEEN 10 AND 99", name="ck_console_confirmations_number"),
        CheckConstraint("expires_at > created_at", name="ck_console_confirmations_expiry"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(32))
    session_id: Mapped[int] = mapped_column(ForeignKey("console_sessions.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    action: Mapped[str] = mapped_column(String(24))
    target: Mapped[str] = mapped_column(String(32))
    params: Mapped[dict] = mapped_column(JSON)
    number: Mapped[int] = mapped_column(Integer)
    choices: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(12))
    result_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


# --- Comptes entreprises (conception du 27/11/2026, décisions de Ben du 27-28/11) ---

ORGANIZATION_STATUSES = (
    "draft",
    "pending_verification",
    "correction_requested",
    "verified",
    "rejected",
    "suspended",
    "closed",
)
# Statuts d'une entreprise vérifiée par l'équipe (badge, nom définitif).
ORGANIZATION_VERIFIED_STATUSES = ("verified", "suspended")
# Statuts qui libèrent le nom et les numéros légaux : une entreprise refusée
# ou fermée ne les garde pas.
ORGANIZATION_RELEASED_STATUSES = ("rejected", "closed")
ORGANIZATION_LEGAL_FORMS = ("sarl", "sarlu", "sa", "establishment", "other")
ORGANIZATION_ACTIVITIES = ("provides", "orders", "both")
ORGANIZATION_ROLES = ("representative", "manager", "accountant", "worker")
ORGANIZATION_MEMBER_STATUSES = ("invited", "active", "declined", "revoked")
# Liens qui comptent : une personne n'a qu'un lien vivant par entreprise.
ORGANIZATION_LIVE_MEMBER_STATUSES = ("invited", "active")


def _not_released() -> str:
    return f"status NOT IN {_sql_in(ORGANIZATION_RELEASED_STATUSES)}"


class Organization(Base):
    """Une entreprise : un compte `accounts` de type `organization`, avec son
    propre portefeuille dans le grand livre, géré par des personnes
    (`organization_members`) qui gardent leur compte personnel.

    Le nom et les numéros légaux sont gardés sous une forme normalisée
    (`*_key`, backend/app/organisations.py) qui sert à l'unicité : deux
    entreprises encore en vie ne peuvent pas avoir le même nom, RCCM, IDNAT ou
    NIF. Le nom devient définitif (`name_locked_at`) quand l'équipe valide le
    RCCM. Une ligne n'est jamais effacée : une entreprise fermée garde son
    historique."""

    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("account_kind = 'organization'", name="ck_organizations_organization_only"),
        ForeignKeyConstraint(
            ["account_id", "account_kind"],
            ["accounts.id", "accounts.kind"],
            name="fk_organizations_organization_account",
        ),
        ForeignKeyConstraint(
            ["created_by_account_id", "created_by_kind"],
            ["accounts.id", "accounts.kind"],
            name="fk_organizations_created_by_person",
        ),
        CheckConstraint("created_by_kind = 'person'", name="ck_organizations_created_by_person"),
        CheckConstraint(_in("status", ORGANIZATION_STATUSES), name="ck_organizations_status"),
        CheckConstraint(_in("legal_form", ORGANIZATION_LEGAL_FORMS), name="ck_organizations_legal_form"),
        CheckConstraint(_in("activity", ORGANIZATION_ACTIVITIES), name="ck_organizations_activity"),
        # Vérifiée <=> statut vérifié (ou suspendue après vérification) ; une
        # entreprise vérifiée a toujours un nom définitif.
        CheckConstraint(
            f"(verified_at IS NOT NULL AND status IN {_sql_in(ORGANIZATION_VERIFIED_STATUSES)})"
            f" OR (verified_at IS NULL AND status NOT IN {_sql_in(ORGANIZATION_VERIFIED_STATUSES)})",
            name="ck_organizations_verified_status",
        ),
        CheckConstraint("verified_at IS NULL OR name_locked_at IS NOT NULL", name="ck_organizations_name_locked"),
        CheckConstraint(
            "(status = 'closed' AND closed_at IS NOT NULL) OR (status <> 'closed' AND closed_at IS NULL)",
            name="ck_organizations_closed",
        ),
        CheckConstraint(
            "length(trim(legal_name)) > 0 AND length(name_key) > 0 AND length(rccm_key) > 0"
            " AND length(idnat_key) > 0 AND length(nif_key) > 0",
            name="ck_organizations_not_blank",
        ),
        *(
            Index(
                f"uq_organizations_{key}",
                key,
                unique=True,
                postgresql_where=text(_not_released()),
                sqlite_where=text(_not_released()),
            )
            for key in ("name_key", "rccm_key", "idnat_key", "nif_key")
        ),
        Index("ix_organizations_status", "status"),
    )

    account_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    account_kind: Mapped[str] = mapped_column(
        String(12), default=ORGANIZATION_KIND, server_default=ORGANIZATION_KIND
    )
    # Raison sociale telle que l'entreprise l'a écrite (« Kasa Services SARLU »).
    legal_name: Mapped[str] = mapped_column(String(200))
    name_key: Mapped[str] = mapped_column(String(200))
    legal_form: Mapped[str] = mapped_column(String(20))
    activity: Mapped[str] = mapped_column(String(10))
    rccm: Mapped[str] = mapped_column(String(64))
    rccm_key: Mapped[str] = mapped_column(String(64))
    idnat: Mapped[str] = mapped_column(String(64))
    idnat_key: Mapped[str] = mapped_column(String(64))
    nif: Mapped[str] = mapped_column(String(64))
    nif_key: Mapped[str] = mapped_column(String(64))
    commune: Mapped[str] = mapped_column(ForeignKey("communes.name"))
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    created_by_account_id: Mapped[int] = mapped_column(Integer, index=True)
    created_by_kind: Mapped[str] = _person_kind_column()
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    name_locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class OrganizationMember(Base):
    """Lien entre une personne et une entreprise : son rôle, ses droits et où
    en est l'invitation. Jamais effacé : un refus ou un retrait remplit sa
    date, et une nouvelle invitation crée une nouvelle ligne.

    `rights` : droits adaptés par le représentant pour cette personne (liste
    de noms, backend/app/organisations.py) ; vide, ceux du rôle."""

    __tablename__ = "organization_members"
    __table_args__ = (
        CheckConstraint("person_kind = 'person'", name="ck_organization_members_person_only"),
        ForeignKeyConstraint(
            ["person_account_id", "person_kind"],
            ["accounts.id", "accounts.kind"],
            name="fk_organization_members_person",
        ),
        CheckConstraint(_in("role", ORGANIZATION_ROLES), name="ck_organization_members_role"),
        CheckConstraint(_in("status", ORGANIZATION_MEMBER_STATUSES), name="ck_organization_members_status"),
        CheckConstraint(
            "(status = 'invited' AND responded_at IS NULL AND revoked_at IS NULL)"
            " OR (status IN ('active', 'declined') AND responded_at IS NOT NULL AND revoked_at IS NULL)"
            " OR (status = 'revoked' AND revoked_at IS NOT NULL)",
            name="ck_organization_members_dates",
        ),
        CheckConstraint(
            "(revoked_at IS NULL AND revoked_by_account_id IS NULL AND revoked_reason IS NULL)"
            " OR (revoked_at IS NOT NULL AND revoked_reason IS NOT NULL)",
            name="ck_organization_members_revocation",
        ),
        # Un seul lien vivant (invité ou actif) par personne et entreprise.
        Index(
            "uq_organization_members_live",
            "organization_account_id",
            "person_account_id",
            unique=True,
            postgresql_where=text(f"status IN {_sql_in(ORGANIZATION_LIVE_MEMBER_STATUSES)}"),
            sqlite_where=text(f"status IN {_sql_in(ORGANIZATION_LIVE_MEMBER_STATUSES)}"),
        ),
        # Un seul représentant actif, et une seule invitation de représentant
        # en attente (changement de représentant), par entreprise.
        Index(
            "uq_organization_members_active_representative",
            "organization_account_id",
            unique=True,
            postgresql_where=text("role = 'representative' AND status = 'active'"),
            sqlite_where=text("role = 'representative' AND status = 'active'"),
        ),
        Index(
            "uq_organization_members_invited_representative",
            "organization_account_id",
            unique=True,
            postgresql_where=text("role = 'representative' AND status = 'invited'"),
            sqlite_where=text("role = 'representative' AND status = 'invited'"),
        ),
        Index("ix_organization_members_person_status", "person_account_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_account_id: Mapped[int] = mapped_column(ForeignKey("organizations.account_id"))
    person_account_id: Mapped[int] = mapped_column(Integer)
    person_kind: Mapped[str] = _person_kind_column()
    role: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), default="invited")
    rights: Mapped[list | None] = mapped_column(JSON, nullable=True)
    invited_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    invited_at: Mapped[datetime] = mapped_column(DateTime)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)


class OrganizationEvent(Base):
    """Journal d'une entreprise : chaque changement (création, invitation,
    rôle, droits, statut), qui l'a fait et quand. Écrit dans la transaction du
    changement, jamais modifié ni effacé."""

    __tablename__ = "organization_events"
    __table_args__ = (Index("ix_organization_events_organization_id", "organization_account_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_account_id: Mapped[int] = mapped_column(ForeignKey("organizations.account_id"))
    actor_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime)


# --- Dossier d'une entreprise (backend/app/organisations.py, PR 3) -----------

ORGANIZATION_DOCUMENT_KINDS = ("rccm", "idnat", "nif", "mandate")
ORGANIZATION_SUBMISSION_STATUSES = ("submitted", "approved", "correction_requested", "rejected")
ORGANIZATION_DECISION_REASONS = (
    "unreadable_document",
    "document_mismatch",
    "name_mismatch",
    "missing_mandate",
    "invalid_number",
    "suspected_fraud",
    "other",
)


class OrganizationSubmission(Base):
    """Dossier envoyé à l'équipe par le représentant : documents légaux, et
    s'il n'est pas le gérant inscrit au RCCM, son pouvoir. L'équipe l'approuve
    (entreprise vérifiée, nom définitif), demande une correction (nouveau
    dossier ensuite) ou le refuse. Jamais effacé ; au plus un dossier en
    attente par entreprise."""

    __tablename__ = "organization_submissions"
    __table_args__ = (
        CheckConstraint(_in("status", ORGANIZATION_SUBMISSION_STATUSES), name="ck_organization_submissions_status"),
        CheckConstraint(
            f"reason_code IS NULL OR reason_code IN {_sql_in(ORGANIZATION_DECISION_REASONS)}",
            name="ck_organization_submissions_reason_code",
        ),
        CheckConstraint(
            "(status = 'submitted' AND decided_at IS NULL AND decided_by_account_id IS NULL AND reason_code IS NULL)"
            " OR (status = 'approved' AND decided_at IS NOT NULL AND decided_by_account_id IS NOT NULL"
            " AND reason_code IS NULL)"
            " OR (status IN ('correction_requested', 'rejected') AND decided_at IS NOT NULL"
            " AND decided_by_account_id IS NOT NULL AND reason_code IS NOT NULL)",
            name="ck_organization_submissions_decision",
        ),
        Index(
            "uq_organization_submissions_pending",
            "organization_account_id",
            unique=True,
            postgresql_where=text("status = 'submitted'"),
            sqlite_where=text("status = 'submitted'"),
        ),
        Index("ix_organization_submissions_status", "status", "submitted_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_account_id: Mapped[int] = mapped_column(ForeignKey("organizations.account_id"), index=True)
    status: Mapped[str] = mapped_column(String(24), default="submitted")
    submitted_by_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime)
    # Le représentant est-il le gérant inscrit au RCCM ? Sinon, pouvoir exigé.
    representative_is_manager: Mapped[bool] = mapped_column(Boolean)
    decided_by_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Texte de l'équipe pour l'entreprise (lu dans l'app, jamais dans un bot).
    message: Mapped[str | None] = mapped_column(Text, nullable=True)


class OrganizationSubmissionFile(Base):
    """Un document d'un dossier. Un fichier n'appartient qu'à un dossier."""

    __tablename__ = "organization_submission_files"
    __table_args__ = (
        CheckConstraint(_in("kind", ORGANIZATION_DOCUMENT_KINDS), name="ck_organization_submission_files_kind"),
        UniqueConstraint("submission_id", "kind", name="uq_organization_submission_files_kind"),
        UniqueConstraint("file_id", name="uq_organization_submission_files_file"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("organization_submissions.id"))
    kind: Mapped[str] = mapped_column(String(12))
    file_id: Mapped[str] = mapped_column(ForeignKey("stored_files.id"))


class OrganizationFileRead(Base):
    """Chaque ouverture d'un document d'entreprise par l'équipe : qui, quand,
    quel fichier. Écrite et validée avant que le fichier ne parte."""

    __tablename__ = "organization_file_reads"
    __table_args__ = (Index("ix_organization_file_reads_submission", "submission_id", "read_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("organization_submissions.id"))
    file_id: Mapped[str] = mapped_column(ForeignKey("stored_files.id"))
    reader_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    read_at: Mapped[datetime] = mapped_column(DateTime)
