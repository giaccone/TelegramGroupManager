import logging
from telegram import MessageEntity
from telegram.error import BadRequest
from util.users import get_registry, normalize_username

# setup logger
logger = logging.getLogger(__name__)

# seconds before deleting the error messages sent to admins
ERROR_MESSAGE_TTL = 10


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
    if message.reply_to_message is not None:
        reason = " ".join(args) or default_reason
        return message.reply_to_message.from_user, reason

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


async def notify_admin_error(update, context, text):
    """Reply to the admin with an error message that deletes itself after a few seconds."""
    msg = await update.message.reply_text(text=text)

    async def delayed_clean(context, chat_id=msg.chat_id, message_id=msg.message_id):
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)

    context.job_queue.run_once(delayed_clean, ERROR_MESSAGE_TTL)
