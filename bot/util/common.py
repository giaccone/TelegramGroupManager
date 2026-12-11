import logging
from html import escape
from telegram.helpers import mention_html
from telegram import MessageEntity
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden, TelegramError
from config import group
from util.users import get_registry, normalize_username

# setup logger
logger = logging.getLogger(__name__)

# seconds before deleting the error messages sent to admins
ERROR_MESSAGE_TTL = 10


# message for anonymous admins using a command that sends a private file
ANONYMOUS_ERROR = ("Comando non disponibile in modalità anonima: non posso inviarti il file in privato. "
                   "Disattiva \"Resta anonimo\" e riprova.")


def is_anonymous_admin(update):
    """True if the message was sent by an admin with "Remain anonymous" enabled.

    Telegram shows these messages as sent by the group itself: 'sender_chat' is the group
    and 'from_user' is the placeholder account GroupAnonymousBot. Only admins can post on
    behalf of the group, so this is a reliable check.
    """
    message = update.effective_message
    chat = update.effective_chat
    return (message is not None and chat is not None
            and message.sender_chat is not None and message.sender_chat.id == chat.id)


def replied_message(message):
    """Return the message 'message' replies to, or None.

    In groups with topics, Telegram sets 'reply_to_message' to the service message that created
    the topic for every message written in the topic, even when it is not a reply: that message
    is ignored, so commands sent in a topic without a reply are treated as standalone commands.
    """
    reply = message.reply_to_message
    if reply is None:
        return None
    if reply.forum_topic_created is not None:
        return None
    if message.is_topic_message and reply.message_id == message.message_thread_id:
        return None
    return reply


# message for admin commands used in reply to a message sent on behalf of a group or a channel
CHAT_SENDER_ERROR = ("Il messaggio è stato inviato a nome di un gruppo o di un canale: "
                     "questo comando vale solo per gli utenti.")


class TargetNotFound(Exception):
    """Raised when the target of an admin command cannot be identified safely."""


async def resolve_target(update, context, default_reason=None):
    """Identify the user targeted by an admin command (ban, kick, unban).

    Accepted forms:
        * the command in reply to a message (any kind: text, photo, sticker...)
        * /cmd @username [reason]  or  /cmd username [reason]
        * /cmd user_id [reason]
        * /cmd <mention picked from the menu> [reason]  (users without username)

    Returns
    -------
    (user, reason): telegram.User, str

    Raises
    ------
    TargetNotFound
        with a message for the admin if the target cannot be identified safely.
    """
    message = update.message
    chat_id = message.chat_id
    args = context.args or []

    # 1) reply to a message
    reply = replied_message(message)
    if reply is not None:
        # the author is a placeholder account (anonymous admin, channel), not a real user
        if reply.sender_chat is not None:
            raise TargetNotFound(CHAT_SENDER_ERROR)
        reason = " ".join(args) or default_reason
        return reply.from_user, reason

    # 2) mention picked from the menu (the entity already contains the user)
    for entity, text in message.parse_entities([MessageEntity.TEXT_MENTION]).items():
        parts = message.text.split(maxsplit=1)
        rest = parts[1] if len(parts) > 1 else ""
        reason = rest.replace(text, "", 1).strip() or default_reason
        return entity.user, reason

    if not args:
        raise TargetNotFound("Indica l'utente: rispondi a un suo messaggio, "
                             "oppure scrivi il suo @username o il suo id.")

    user_input = args[0]
    reason = " ".join(args[1:]) or default_reason

    # 3) numeric user id
    try:
        user_id = int(user_input)
    except ValueError:
        user_id = None

    if user_id is not None:
        try:
            member = await context.bot.get_chat_member(chat_id, user_id)
        except BadRequest:
            raise TargetNotFound(f"Utente con id {user_id} non trovato in questo gruppo.")
        return member.user, reason

    # 4) username: look it up among the users seen in this group...
    username = normalize_username(user_input)
    not_found = f"Utente @{username} non trovato: rispondi a un suo messaggio o usa il suo id."
    user_id = get_registry().find(chat_id, username)
    if user_id is None:
        raise TargetNotFound(not_found)

    # ...and act only if it still is the current username of that user
    try:
        member = await context.bot.get_chat_member(chat_id, user_id)
    except BadRequest:
        raise TargetNotFound(not_found)
    if normalize_username(member.user.username) != username:
        logger.warning("username @%s is not the current username of user %s anymore", username, user_id)
        raise TargetNotFound(f"@{username} non corrisponde più all'utente registrato: "
                             "rispondi a un suo messaggio o usa il suo id.")
    return member.user, reason


async def notify_admin_error(update, context, text, ttl=ERROR_MESSAGE_TTL):
    """Reply to the admin with an error message that deletes itself after 'ttl' seconds."""
    msg = await update.message.reply_text(text=text)

    async def delayed_clean(context, chat_id=msg.chat_id, message_id=msg.message_id):
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)

    context.job_queue.run_once(delayed_clean, ttl)


# known Telegram error messages (lowercase fragments) and their explanation for the admins
_TELEGRAM_ERRORS = [
    (("administrator", "chat owner", "user_admin_invalid"), "non posso agire su un amministratore o sul proprietario del gruppo"),
    (("not enough rights", "chat_admin_required", "have no rights"), "il bot non ha i permessi necessari in questo gruppo"),
    (("user not found", "participant_id_invalid", "user_id_invalid"), "utente non trovato"),
]


def explain_telegram_error(err):
    """Return a short Italian explanation of a TelegramError for the admins."""
    text = str(err)
    low = text.lower()
    for fragments, explanation in _TELEGRAM_ERRORS:
        if any(f in low for f in fragments):
            return explanation
    if isinstance(err, Forbidden):
        return "il bot non può agire in questo gruppo (non è admin o è stato rimosso)"
    return f"errore di Telegram: {text}"


async def notify_admin_group(context, text):
    """Send a message to the admin group (used when a delayed action fails).

    Errors are only logged: a failed notification must never raise.
    """
    try:
        await context.bot.send_message(chat_id=group['admin']['id'], text=text, parse_mode=ParseMode.HTML)
    except TelegramError as err:
        logger.error("cannot notify the admin group: %s", err)


def describe_action_failure(action, chat_title, user_id, first_name, username, err):
    """Text for the admin group when a delayed action fails (HTML, escaped)."""
    who = f"@{username}" if username else (first_name or "")
    return (f"<b>⚠️ {escape(action)} non riuscito</b>\n"
            f" * gruppo: {escape(str(chat_title))}\n"
            f" * utente: {escape(who)} (id <code>{user_id}</code>)\n"
            f" * motivo: {escape(explain_telegram_error(err))}")


async def safe_delete(bot, chat_id, message_id):
    """Delete a message, ignoring the error raised when it does not exist anymore.

    Returns True if the message was deleted, False if it was already gone.
    """
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except BadRequest as err:
        if "message to delete not found" in str(err).lower():
            logger.debug("message %s in chat %s already deleted", message_id, chat_id)
            return False
        raise
    return True


def safe_mention(user):
    """HTML mention that works also for users with an empty name (the name is escaped)."""
    return mention_html(user.id, user.full_name or str(user.id))
