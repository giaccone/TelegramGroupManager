"""Trial period for new users.

Many spammers solve the CAPTCHA (probably by hand) and post spam right after. For
PROBATION_SECONDS after the CAPTCHA, a message of the new user containing a link, a
forward, a message sent via an inline bot or many mentions is deleted, the user is
muted and the admins receive a notice with two buttons: "it's fine" (unmute and end
of the trial period) or "ban".

The users in the trial period are kept in the table 'probation' of the bot database
(they survive a restart); the database is written only when a trial period starts or ends.
"""
import os
import time
import sqlite3
import logging
from html import escape
from telegram import ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup, MessageEntity
from telegram.constants import ParseMode, ChatMemberStatus
from telegram.error import TelegramError
from telegram.ext import ApplicationHandlerStop
from config import group
from util.common import safe_delete, safe_mention, explain_telegram_error

logger = logging.getLogger(__name__)

# duration of the trial period
PROBATION_SECONDS = 24 * 3600
# messages with at least this number of mentions are suspicious
MAX_MENTIONS = 3
# characters of the suspicious message shown to the admins
EXCERPT_LENGTH = 500
# prefix of the data of the buttons in the notice to the admins
CALLBACK_PREFIX = "prob:"


class ProbationRegistry:

    def __init__(self, database):
        self.conn = sqlite3.connect(database)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("CREATE TABLE IF NOT EXISTS probation ("
                          "chat_id INTEGER NOT NULL, "
                          "user_id INTEGER NOT NULL, "
                          "until REAL NOT NULL, "
                          "PRIMARY KEY (chat_id, user_id))")
        self.conn.commit()
        # in-memory copy of the table (read at every message of the groups)
        self.cache = {(chat_id, user_id): until for chat_id, user_id, until
                      in self.conn.execute("SELECT chat_id, user_id, until FROM probation")}

    def start(self, chat_id, user_id, now=None):
        until = (now if now is not None else time.time()) + PROBATION_SECONDS
        self.cache[(chat_id, user_id)] = until
        with self.conn:
            self.conn.execute("INSERT INTO probation (chat_id, user_id, until) VALUES (?, ?, ?) "
                              "ON CONFLICT(chat_id, user_id) DO UPDATE SET until = excluded.until",
                              (chat_id, user_id, until))

    def end(self, chat_id, user_id):
        if self.cache.pop((chat_id, user_id), None) is not None:
            with self.conn:
                self.conn.execute("DELETE FROM probation WHERE chat_id = ? AND user_id = ?", (chat_id, user_id))

    def is_on(self, chat_id, user_id, now=None):
        until = self.cache.get((chat_id, user_id))
        if until is None:
            return False
        if until <= (now if now is not None else time.time()):
            self.end(chat_id, user_id)
            return False
        return True

    def purge(self, now=None):
        """Delete the expired trial periods. Returns the number of deleted rows."""
        now = now if now is not None else time.time()
        expired = [key for key, until in self.cache.items() if until <= now]
        for chat_id, user_id in expired:
            self.end(chat_id, user_id)
        return len(expired)


_registry = None


def init(database=None):
    """Open the registry (default: warning-database.db in the bot folder)."""
    global _registry
    if database is None:
        path = os.path.dirname(os.path.abspath(__file__))
        database = path[:path.rindex("/chat")] + '/warning-database.db'
    _registry = ProbationRegistry(database)
    return _registry


def get_registry():
    return _registry if _registry is not None else init()


def start(chat_id, user_id):
    """Start the trial period of a user who has just solved the CAPTCHA."""
    get_registry().start(chat_id, user_id)


def violation(message):
    """Return the reason why 'message' is suspicious for a new user, or None."""
    if message.forward_origin is not None:
        return "messaggio inoltrato"
    if message.via_bot is not None:
        return "messaggio inviato tramite un bot"
    entities = list(message.entities or ()) + list(message.caption_entities or ())
    types = [entity.type for entity in entities]
    if MessageEntity.URL in types or MessageEntity.TEXT_LINK in types:
        return "link"
    if sum(t in (MessageEntity.MENTION, MessageEntity.TEXT_MENTION) for t in types) >= MAX_MENTIONS:
        return "troppe menzioni"
    return None


def _keyboard(chat_id, user_id):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ È a posto", callback_data=f"{CALLBACK_PREFIX}ok:{chat_id}:{user_id}"),
        InlineKeyboardButton("🔨 Banna", callback_data=f"{CALLBACK_PREFIX}ban:{chat_id}:{user_id}")]])


async def check(update, context):
    """Message handler (messages and edited messages of the groups): enforce the trial period."""
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if message is None or user is None or chat is None or message.sender_chat is not None:
        return
    if not get_registry().is_on(chat.id, user.id):
        return
    reason = violation(message)
    if reason is None:
        return

    # delete and mute (each step is independent: errors are only logged)
    await safe_delete(context.bot, chat.id, message.message_id)
    try:
        await context.bot.restrict_chat_member(chat.id, user.id, ChatPermissions(can_send_messages=False))
    except TelegramError as err:
        logger.warning("PROBATION mute failed - user id: %s - chat id: %s - error: %s", user.id, chat.id, err)

    logger.info("PROBATION violation. id: %s - name: %s - chat: %s - chat id: %s - reason: %s",
                user.id, user.name, chat.title, chat.id, reason)

    # one notice per user (more messages before the decision of the admins are only deleted)
    pending = context.bot_data.setdefault('probation_pending', set())
    if (chat.id, user.id) not in pending:
        pending.add((chat.id, user.id))
        text = (message.text or message.caption or "")[:EXCERPT_LENGTH]
        notice = (f"🚨 <b>Possibile spam da un nuovo utente</b>\n\n"
                  f"Gruppo: {escape(str(chat.title))}\n"
                  f"Utente: {safe_mention(user)} (id <code>{user.id}</code>)\n"
                  f"Motivo: {reason}\n\n"
                  f"Il messaggio è stato cancellato e l'utente silenziato.\n\n"
                  f"<blockquote>{escape(text) or '(nessun testo)'}</blockquote>")
        try:
            await context.bot.send_message(chat_id=group['admin']['id'], text=notice, parse_mode=ParseMode.HTML,
                                           reply_markup=_keyboard(chat.id, user.id),
                                           disable_web_page_preview=True)
        except TelegramError as err:
            logger.error("cannot notify the admin group: %s", err)

    # the message has been handled: the other handlers must not react to it
    raise ApplicationHandlerStop


async def decide(update, context):
    """Buttons of the notice to the admins: 'prob:ok:<chat_id>:<user_id>' or 'prob:ban:<chat_id>:<user_id>'."""
    query = update.callback_query
    try:
        _, decision, chat_id, user_id = query.data.split(":")
        chat_id, user_id = int(chat_id), int(user_id)
    except ValueError:
        await query.answer()
        return

    # only the admins of the group where the message was sent can decide
    try:
        member = await context.bot.get_chat_member(chat_id, query.from_user.id)
        is_admin = member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)
    except TelegramError:
        is_admin = False
    if not is_admin:
        await query.answer(text="Solo gli admin di quel gruppo possono decidere.", show_alert=True)
        return

    try:
        if decision == "ok":
            chat = await context.bot.get_chat(chat_id)
            permissions = chat.permissions or ChatPermissions(can_send_messages=True,
                                                              can_send_other_messages=True,
                                                              can_add_web_page_previews=True,
                                                              can_send_polls=True)
            await context.bot.restrict_chat_member(chat_id, user_id, permissions,
                                                   use_independent_chat_permissions=True)
            outcome = f"✅ Approvato da {safe_mention(query.from_user)}: utente riattivato."
            logger.info("PROBATION approved. id: %s - chat id: %s - by admin: %s", user_id, chat_id,
                        query.from_user.name)
        elif decision == "ban":
            await context.bot.ban_chat_member(chat_id, user_id)
            outcome = f"🔨 Bannato da {safe_mention(query.from_user)}."
            logger.info("action: ban - Chat_id: %s - User_id: %s - Performed by admin: %s - "
                        "ban reason: spam during the trial period", chat_id, user_id, query.from_user.name)
        else:
            await query.answer()
            return
    except TelegramError as err:
        await query.answer(text=f"Non riuscito: {explain_telegram_error(err)}", show_alert=True)
        return

    await query.answer()
    get_registry().end(chat_id, user_id)
    context.bot_data.get('probation_pending', set()).discard((chat_id, user_id))
    # keep the notice, without buttons, with the decision
    try:
        await query.edit_message_text(text=f"{query.message.text_html}\n\n{outcome}", parse_mode=ParseMode.HTML)
    except TelegramError as err:
        logger.warning("cannot update the probation notice: %s", err)


async def purge(context):
    """Periodic job: forget the expired trial periods."""
    deleted = get_registry().purge()
    if deleted:
        logger.info("probation: %s expired entries deleted", deleted)
