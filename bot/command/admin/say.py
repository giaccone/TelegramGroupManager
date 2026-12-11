from util.decorator import restricted
from util.common import notify_admin_error, replied_message
from telegram.constants import ParseMode
from telegram import ReplyParameters
from telegram.error import BadRequest
import logging

# setup logger
logger = logging.getLogger(__name__)


@restricted
async def func(update, context):
    """
    'say' send a message in the group through the bot
    usage: /say message of the text
    """
    # get text: everything after the first word (works also with /say@BotName, keeps new lines)
    parts = update.message.text.split(maxsplit=1)
    msg = parts[1] if len(parts) > 1 else ''
    if not msg.strip():
        await notify_admin_error(update, context, "Uso: /say testo del messaggio")
        await context.bot.delete_message(chat_id=update.message.chat_id, message_id=update.message.message_id)
        return

    #clean chat
    await context.bot.delete_message(chat_id=update.message.chat_id, message_id=update.message.message_id)
    
    # reply to a message, if the command was sent in reply
    # (in a topic, the message is sent in the same topic also when it is not a reply)
    reply_parameters = None
    reply = replied_message(update.message)
    thread_id = update.message.message_thread_id if update.message.is_topic_message else None
    if reply is not None:
        reply_parameters = ReplyParameters(message_id=reply.message_id,
                                           allow_sending_without_reply=True)

    # the admin can use HTML formatting; if it is not valid, send the text as it is
    try:
        await context.bot.send_message(chat_id=update.message.chat_id,
                                       text=msg,
                                       parse_mode=ParseMode.HTML,
                                       disable_web_page_preview=True,
                                       message_thread_id=thread_id,
                                       reply_parameters=reply_parameters)
    except BadRequest as err:
        if "can't parse entities" not in str(err).lower():
            raise
        logger.warning("/say: invalid HTML, message sent as plain text (%s)", err)
        await context.bot.send_message(chat_id=update.message.chat_id,
                                       text=msg,
                                       disable_web_page_preview=True,
                                       message_thread_id=thread_id,
                                       reply_parameters=reply_parameters)
