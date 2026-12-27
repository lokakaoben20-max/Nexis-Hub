"""Lecture de la boîte d'envoi (table `notifications`) dans les tests.

Les messages aux personnes sont écrits dans la table avec l'événement
(backend/app/evenements.py) ; un test lit ce qui a été écrit, rédigé comme
il partira (langue du destinataire, HTML de Telegram), sans rien envoyer.
"""

from dataclasses import dataclass
from types import SimpleNamespace

# État d'un envoi (table `notification_deliveries`), recopié par `envois`.
DELIVERY_FIELDS = (
    "channel",
    "device_id",
    "status",
    "attempts",
    "uncertain_count",
    "next_attempt_at",
    "claimed_at",
    "sent_at",
    "provider_message_id",
    "last_error",
    "template_required",
)


@dataclass
class Message:
    id: int
    event_key: str
    telegram_id: int | None
    message_key: str
    text: str
    buttons: list
    media: dict | None
    status: str | None

    @property
    def actions(self) -> list[str]:
        return [action for row in self.buttons for _label, action in row]


def messages(db, *, telegram_id: int | None = None, event_prefix: str | None = None) -> list[Message]:
    """Notifications écrites, dans l'ordre de création. `telegram_id` : celles
    d'une personne ; `event_prefix` : celles d'un type d'événement."""
    from backend.app import models, notifications

    rows = db.query(models.Notification).order_by(models.Notification.id).all()
    found = []
    for row in rows:
        identity = (
            db.query(models.ChannelIdentity.external_id)
            .filter(models.ChannelIdentity.account_id == row.recipient_account_id, models.ChannelIdentity.channel == "telegram")
            .one_or_none()
        )
        recipient = int(identity[0]) if identity is not None and identity[0].lstrip("-").isdigit() else None
        if telegram_id is not None and recipient != telegram_id:
            continue
        if event_prefix is not None and not row.event_key.startswith(event_prefix):
            continue
        rendered = notifications.render(db, row)
        delivery = _delivery(db, row.id)
        status = delivery.status if delivery is not None else None
        found.append(
            Message(row.id, row.event_key, recipient, row.message_key, rendered.text, rendered.buttons, rendered.media, status)
        )
    return found


def _delivery(db, notification_id: int):
    """L'envoi par bot de la notification (au plus un), sinon son premier
    push, sinon None."""
    from backend.app import models

    deliveries = (
        db.query(models.NotificationDelivery)
        .filter_by(notification_id=notification_id)
        .order_by(models.NotificationDelivery.id)
        .all()
    )
    bots = [row for row in deliveries if row.device_id is None]
    assert len(bots) <= 1, "un seul envoi par bot pour une notification"
    return bots[0] if bots else (deliveries[0] if deliveries else None)


def deliveries_of(db, notification_id: int) -> list:
    """Tous les envois d'une notification (bot et push), dans l'ordre."""
    from backend.app import models

    return (
        db.query(models.NotificationDelivery)
        .filter_by(notification_id=notification_id)
        .order_by(models.NotificationDelivery.id)
        .all()
    )


def envoi(db, notification):
    """Une notification et l'état de son envoi, en une ligne : `id` reste
    celui de la notification, `delivery_id` celui de l'envoi ; sans envoi
    (compte de l'app seule), les champs d'état valent None."""
    delivery = _delivery(db, notification.id)
    fields = {
        name: getattr(notification, name)
        for name in ("id", "event_key", "recipient_account_id", "audience", "message_key", "params", "buttons", "media", "created_at", "read_at")
    }
    fields["delivery_id"] = delivery.id if delivery is not None else None
    fields.update({name: getattr(delivery, name) if delivery is not None else None for name in DELIVERY_FIELDS})
    return SimpleNamespace(**fields)


def envois(db, *filters) -> list:
    """Toutes les notifications (filtres SQLAlchemy facultatifs), dans
    l'ordre de création, avec l'état de leur envoi."""
    from backend.app import models

    rows = db.query(models.Notification).filter(*filters).order_by(models.Notification.id).all()
    return [envoi(db, row) for row in rows]


def delivery_of(db, notification_id: int):
    """L'envoi (ligne modifiable) d'une notification."""
    return _delivery(db, notification_id)


def recipients(db, **filters) -> list[int | None]:
    return [message.telegram_id for message in messages(db, **filters)]


class TelegramRecorder:
    """Expéditeur Telegram de test : la vraie mise en forme
    (backend/app/notify.py), sans appel réseau. Garde (destinataire, texte,
    boutons) ; une photo est notée « [photo <id>] <légende> », une photo
    gardée par NexisHub « [photo nexis] <légende> » (ses octets dans
    `uploads`). `refuse` :
    méthodes de l'API que Telegram refuse (ex. {"sendPhoto"})."""

    def __init__(self, on_send=None):
        from backend.app import notify

        recorder = self

        class _Transport(notify.TelegramTransport):
            def configured(self):
                return True

            def _call(self, method, content, markup, *, parse=True):
                from backend.app import notifications

                if method in recorder.refuse:
                    return notifications.Outcome("refused", error=f"telegram_400:{method}")
                if method == "sendMessage":
                    text = content["text"]
                elif method == "sendVideoNote":
                    text = f"[video_note {content['video_note']}]"
                else:
                    field = {"sendPhoto": "photo", "sendVoice": "voice"}[method]
                    text = f"[{field} {content[field]}] {content['caption']}"
                recorder.count += 1
                recorder.on_send(int(content["chat_id"]), text, markup)
                return notifications.Outcome("sent", message_id=str(recorder.count))

            def _call_upload(self, method, content, upload, markup):
                from backend.app import notifications

                if method in recorder.refuse:
                    return notifications.Outcome("refused", error=f"telegram_400:{method}")
                field, data = upload
                recorder.uploads.append(data)
                recorder.count += 1
                recorder.on_send(int(content["chat_id"]), f"[{field} nexis] {content['caption']}", markup)
                return notifications.Outcome("sent", message_id=str(recorder.count))

        self.transport = _Transport()
        self.sent: list = []
        self.refuse: set = set()
        self.uploads: list = []
        self.count = 0
        self.on_send = on_send or (lambda chat_id, text, markup: self.sent.append((chat_id, text, markup)))

    def deliver(self) -> list:
        """Envoie ce qui attend dans la boîte d'envoi ; rend les messages partis."""
        from backend.app import notifications

        notifications.send_due()
        return self.sent


def record_telegram(monkeypatch, on_send=None) -> TelegramRecorder:
    """Branche l'expéditeur de test. `on_send(chat_id, texte, boutons)` :
    au lieu de garder les messages dans `recorder.sent`."""
    from backend.app import notifications

    recorder = TelegramRecorder(on_send)
    monkeypatch.setattr(notifications, "_TRANSPORTS", {notifications.TELEGRAM: recorder.transport})
    return recorder
