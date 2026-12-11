from util.decorator import restricted
from util.common import resolve_target, notify_admin_error, TargetNotFound, explain_telegram_error, safe_delete
from telegram.error import TelegramError
import logging
from telegram.constants import ParseMode
from html import escape

# setup logger
logger = logging.getLogger(__name__)

@restricted
async def func(update, context):

    # identify the target user (reply, @username, id or mention)
    try:
        user, text = await resolve_target(update, context, default_reason="starndard ban")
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

    # ban
    try:
        await context.bot.ban_chat_member(chat_id, user_id)
    except TelegramError as err:
        logger.warning("ban failed - chat_id: %s - user_id: %s - error: %s", chat_id, user_id, err)
        await notify_admin_error(update, context, f"Ban non riuscito: {explain_telegram_error(err)}.")
        await context.bot.delete_message(chat_id, update.message.message_id)
        return
    # log message
    log_message="action: ban - Chat: {}" \
                " - Chat_id: {}" \
                " - User_id: {}" \
                " - Name: {}" \
                " - Username: @{}" \
                " - Performed by admin: @{}" \
                " - ban reason: {}".format(chat_title,
                                           chat_id,
                                           user_id,
                                           first_name,
                                           username,
                                           admin_name,
                                           text)
    # log ban
    logger.info(log_message)

    # clean chat
    await context.bot.delete_message(chat_id, update.message.message_id)

    # notify action in chat
    notification_message = "<b>Utente bannato con successo:</b>" \
                           " - User_id: {}" \
                           " - Name: {}" \
                           " - Username: @{}" \
                           " - ban reason: {}".format(user_id,
                                                     escape(str(first_name)),
                                                     username,
                                                     escape(str(text)))
                            
    msg = await context.bot.send_message(chat_id=update.message.chat_id,
                                         text=notification_message,
                                         parse_mode=ParseMode.HTML,
                                         disable_web_page_preview=True,
                                         # in a topic, the notification stays in the same topic
                                         message_thread_id=update.message.message_thread_id if update.message.is_topic_message else None)
    

    # set delayed action
    async def delayed_clean(context, update=update, msg=msg):
        await safe_delete(context.bot, update.message.chat.id, msg.message_id)
        
    
    # schedule action
    seconds = 120
    context.job_queue.run_once(delayed_clean, seconds)
    
    