from util.decorator import restricted
from util.common import resolve_target, notify_admin_error, TargetNotFound
import asyncio
import logging
from telegram.constants import ParseMode

# setup logger
logger = logging.getLogger(__name__)


@restricted
async def func(update, context):

    # identify the target user (reply, @username, id or mention)
    try:
        user, text = await resolve_target(update, context, default_reason="starndard kick")
    except TargetNotFound as err:
        await notify_admin_error(update, context, str(err))
        await context.bot.delete_message(update.message.chat_id, update.message.message_id)
        return

    # get data
    chat_title = update.message.chat.title
    chat_id = update.message.chat_id
    user_id = user.id
    first_name = user.first_name
    username = user.username
    admin_name = update.message.from_user.username

    # kick
    await context.bot.ban_chat_member(chat_id, user_id)
    await asyncio.sleep(2)
    await context.bot.unban_chat_member(chat_id, user_id)
    # log message
    log_message="action: kick - Chat: {}" \
                " - Chat_id: {}" \
                " - User_id: {}" \
                " - Name: {}" \
                " - Username: @{}" \
                " - Performed by admin: @{}" \
                " - kick reason: {}".format(chat_title,
                                            chat_id,
                                            user_id,
                                            first_name,
                                            username,
                                            admin_name,
                                            text)
   
    
    
    # log kick
    logger.info(log_message)

    # clean chat
    await context.bot.delete_message(chat_id, update.message.message_id)

    # notify action in chat
    notification_message = "<b>Utente kickato con successo:</b>" \
                           " - User_id: {}" \
                           " - Name: {}" \
                           " - Username: @{}" \
                           " - kick reason: {}".format(user_id,
                                                     first_name,
                                                     username,
                                                     text)
                            
    msg = await context.bot.send_message(chat_id=update.message.chat_id,
                                         text=notification_message,
                                         parse_mode=ParseMode.HTML,
                                         disable_web_page_preview=True)
    

    # set delayed action
    async def delayed_clean(context, update=update, msg=msg):
        await context.bot.delete_message(chat_id=update.message.chat.id,
                                         message_id=msg.message_id)
        
    
    # schedule action
    seconds = 120
    context.job_queue.run_once(delayed_clean, seconds)

