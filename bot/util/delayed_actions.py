"""Delayed ban, kick and message deletion (persistent: see util/scheduler.py).

Payload of 'ban' and 'kick':
    label        name of the action in the notices to the admins (e.g. "Autoban")
    chat_title, name, username   used in the notices
    log_message  line written in the log when the action succeeds
"""
import asyncio
import logging
from telegram.error import TelegramError
from util import scheduler
from util.common import notify_admin_group, describe_action_failure, safe_delete

logger = logging.getLogger(__name__)


async def _failed(context, chat_id, user_id, payload, label, err):
    logger.warning("%s failed - chat_id: %s - user_id: %s - error: %s", label, chat_id, user_id, err)
    await notify_admin_group(context, describe_action_failure(label, payload.get('chat_title'), user_id,
                                                              payload.get('name'), payload.get('username'), err))


@scheduler.action('ban')
async def ban(context, chat_id, user_id, payload):
    try:
        await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
    except TelegramError as err:
        await _failed(context, chat_id, user_id, payload, payload.get('label', 'Ban'), err)
        return
    logger.info(payload.get('log_message', f"action: ban - Chat_id: {chat_id} - User_id: {user_id}"))


@scheduler.action('kick')
async def kick(context, chat_id, user_id, payload):
    label = payload.get('label', 'Kick')
    try:
        await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
    except TelegramError as err:
        await _failed(context, chat_id, user_id, payload, label, err)
        return
    await asyncio.sleep(2)
    try:
        await context.bot.unban_chat_member(chat_id=chat_id, user_id=user_id, only_if_banned=True)
    except TelegramError as err:
        await _failed(context, chat_id, user_id, payload,
                      f"{label} (sblocco: l'utente è rimasto bannato, usa /unban)", err)
        return
    logger.info(payload.get('log_message', f"action: kick - Chat_id: {chat_id} - User_id: {user_id}"))


@scheduler.action('delete_message')
async def delete_message(context, chat_id, user_id, payload):
    await safe_delete(context.bot, chat_id, payload['message_id'])
