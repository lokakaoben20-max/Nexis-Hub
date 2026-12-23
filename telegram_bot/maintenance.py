"""Mode maintenance dans le bot Telegram (backend/app/maintenance.py).

Le filtre `MaintenanceGate` passe devant chaque message et chaque bouton,
avant celui des conditions : NexisHub en maintenance, la personne reçoit
« NexisHub est en maintenance » dans sa langue, et rien d'autre n'est fait.
Les admins passent : ils gardent tous leurs outils, dont `/rouvrir service`.
Le backend refuse de toute façon (503 `maintenance`) : ce filtre évite
seulement de commencer un parcours qui ne pourrait pas aboutir.
"""

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from messages import get_message
from telegram_bot import backend_client


class MaintenanceGate(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if user is None or not await backend_client.under_maintenance():
            return await handler(event, data)
        if await backend_client.admin_status(user.id) is True:
            return await handler(event, data)
        text = get_message("maintenance_message", await backend_client.get_language(user))
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=True)
        elif isinstance(event, Message):
            await event.answer(text)
        return None
