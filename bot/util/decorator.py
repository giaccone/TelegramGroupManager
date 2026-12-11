from functools import wraps
from telegram.error import BadRequest
import logging
from util.common import is_anonymous_admin, replied_message, CHAT_SENDER_ERROR

# get logger
logger = logging.getLogger(__name__)


# only people from config.LIST_OF_ADMINS can perform that command
def restricted(func):
    @wraps(func)
    async def wrapped(update, context):
        # get user id
        user_id = update.effective_user.id
        # anonymous admins write on behalf of the group: only admins can do it
        if is_anonymous_admin(update):
            logger.info("ANONYMOUS ADMIN command. chat_id: %s - chat_title: %s - signature: %s",
                        update.effective_chat.id, update.effective_chat.title,
                        update.effective_message.author_signature)
            return await func(update, context)
        # get admin list
        try:
            admin_list = await context.bot.get_chat_administrators(update.effective_chat.id)
            admin_list = [ele.user.id for ele in admin_list]
        except BadRequest:
            logger.warning("PRIVATE CHAT. user id: %s - username %s", user_id, update.effective_user.name)
            return None
        # run 'func' inly if user is admin
        if user_id not in admin_list:
            logger.warning("UNAUTHORIZED access. user id: %s - username: %s - chat_id: %s - chat_title: %s", user_id,
                                                                                                            update.effective_user.name,
                                                                                                            update.effective_chat.id,
                                                                                                            update.effective_chat.title)
            return
        return await func(update, context)
    return wrapped



# seconds before deleting the usage message sent by 'needs_reply'
USAGE_MESSAGE_TTL = 10


async def _usage_error(update, context, text):
    """Reply with 'text' and delete both the reply and the command after USAGE_MESSAGE_TTL seconds."""
    msg = await update.effective_message.reply_text(text=text)

    async def delayed_clean(context, chat_id=msg.chat_id, message_ids=(msg.message_id, update.effective_message.message_id)):
        for message_id in message_ids:
            await context.bot.delete_message(chat_id=chat_id, message_id=message_id)

    context.job_queue.run_once(delayed_clean, USAGE_MESSAGE_TTL)


# the command must be sent in reply to a message (to be used below @restricted)
def needs_reply(func):
    @wraps(func)
    async def wrapped(update, context):
        if update.message is None or replied_message(update.message) is None:
            await _usage_error(update, context, "Usa questo comando in risposta a un messaggio.")
            return None
        return await func(update, context)
    return wrapped


# the command must be sent in reply to a message written by a user (to be used below @restricted):
# messages sent on behalf of a group or a channel (anonymous admins, channels) are rejected, because
# their author is a placeholder account shared by everyone
def needs_user_reply(func):
    @wraps(func)
    @needs_reply
    async def wrapped(update, context):
        if replied_message(update.message).sender_chat is not None:
            await _usage_error(update, context, CHAT_SENDER_ERROR)
            return None
        return await func(update, context)
    return wrapped
