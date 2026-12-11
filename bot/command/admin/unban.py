# import modules
from util.decorator import restricted
from util.common import resolve_target, notify_admin_error, TargetNotFound, explain_telegram_error
from telegram.error import TelegramError
import asyncio
import logging

# setup logger
logger = logging.getLogger(__name__)


@restricted
async def func(update, context):

    # identify the target user (reply, @username, id or mention)
    try:
        user, text = await resolve_target(update, context, default_reason=None)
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

    # only_if_banned: never remove from the group a user who is currently a member
    try:
        await context.bot.unban_chat_member(chat_id, user_id, only_if_banned=True)
    except TelegramError as err:
        logger.warning("unban failed - chat_id: %s - user_id: %s - error: %s", chat_id, user_id, err)
        await notify_admin_error(update, context, f"Unban non riuscito: {explain_telegram_error(err)}.")
        await context.bot.delete_message(chat_id, update.message.message_id)
        return
    await asyncio.sleep(1)
    # log message
    log_message="action: unban - Chat: {}" \
                " - Chat_id: {}" \
                " - User_id: {}" \
                " - Name: {}" \
                " - Username: @{}" \
                " - Performed by admin: @{}".format(chat_title,
                                                    chat_id,
                                                    user_id,
                                                    first_name,
                                                    username,
                                                    admin_name)
    
    
    
    # clean chat
    await context.bot.delete_message(chat_id, update.message.message_id)
    # log ban
    logger.info(log_message)