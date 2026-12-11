# import modules
from util.decorator import restricted, needs_user_reply
from telegram.error import TelegramError
from util.common import notify_admin_group, describe_action_failure, replied_message
import asyncio
import logging

# setup logger
logger = logging.getLogger(__name__)


@restricted
@needs_user_reply
async def func(update, context):
    """
    This command is executed sending the command:
        /autokick reason
    
    where 'reason' is a message to explain to the user the reason of the kick

    The command must be used in reply to the user's message. The bot sends a message
    in the chat to the user providing the 'reason'. After 60 seconds the user is kicked.
    """
    # decode command
    # (context.args also works with /cmd@BotName and keeps the reason empty if missing)
    reason = " ".join(context.args or []).strip()
    # get username
    name = "@" + replied_message(update.message).from_user.username \
        if replied_message(update.message).from_user.username is not None \
        else replied_message(update.message).from_user.name

    # set and send message to the user
    msg = f"{name}, sarai kickato dal gruppo fra 60 secondi"
    msg += f" per questo motivo:\n\n{reason}" if reason else "."
    await update.message.reply_text(text=msg)
    # log message
    log_message="action: kick - Chat: {}" \
                " - Chat_id: {}" \
                " - User_id: {}" \
                " - Name: {}" \
                " - Username: @{}" \
                " - Performed by admin: @{}" \
                " - kick reason: {}".format(update.message.chat.title,
                                                     update.message.chat_id,
                                                     replied_message(update.message).from_user.id,
                                                     replied_message(update.message).from_user.first_name,
                                                     replied_message(update.message).from_user.username,
                                                     update.message.from_user.username,
                                                     reason)
    await context.bot.delete_message(update.message.chat_id, update.message.message_id)

    # set delayed action
    async def delayed_kick(context, update=update):
        target = replied_message(update.message).from_user
        user_id = target.id
        try:
            await context.bot.ban_chat_member(chat_id=update.message.chat.id, user_id=user_id)
        except TelegramError as err:
            logger.warning("autokick failed - chat_id: %s - user_id: %s - error: %s", update.message.chat.id, user_id, err)
            await notify_admin_group(context, describe_action_failure("Autokick", update.message.chat.title,
                                                                      user_id, target.first_name, target.username, err))
            return
        await asyncio.sleep(2)
        try:
            await context.bot.unban_chat_member(chat_id=update.message.chat.id, user_id=user_id)
        except TelegramError as err:
            logger.warning("autokick (unban step) failed - chat_id: %s - user_id: %s - error: %s", update.message.chat.id, user_id, err)
            await notify_admin_group(context, describe_action_failure("Autokick (sblocco: l'utente è rimasto bannato, usa /unban)",
                                                                      update.message.chat.title,
                                                                      user_id, target.first_name, target.username, err))
            return
        logger.info(log_message)
            
        
    # schedule action
    seconds = 60
    context.job_queue.run_once(delayed_kick, seconds)
