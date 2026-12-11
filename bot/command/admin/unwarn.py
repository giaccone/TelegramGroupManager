import os
import sqlite3
import logging
from util.decorator import restricted, needs_user_reply
from util.common import replied_message
from telegram.constants import ParseMode
from util.database_functions import isin, update_user, remove_user
from telegram import ReplyParameters

# setup logger
logger = logging.getLogger(__name__)

# get absolute path of the database
path = os.path.dirname(os.path.abspath(__file__))
path = path[:path.index("/command")]
database = path + '/warning-database.db'
# open database
conn = sqlite3.connect(database)
# get cursor
cursor = conn.cursor()
# create table (if not present)
cursor.execute("CREATE TABLE IF NOT EXISTS warning_list ( \
            user_id int, \
            username text, \
            name text, \
            chat_id text, \
            chat_title text, \
            warn_count int)")
conn.commit()

@restricted
@needs_user_reply
async def func(update, context):
    """
    This command is executed sending the command:
        /unrwarn

    The command must be used in reply to the user's message. The bot removes 1 warn to the
    user. A message providing the updated number of 'warn' collected so far by the user is
    sent in the chat.
    """

    # get data
    chat_title = update.message.chat.title
    chat_id = update.message.chat_id
    user_id = replied_message(update.message).from_user.id
    name = replied_message(update.message).from_user.first_name
    username = replied_message(update.message).from_user.username
    admin_name = update.message.from_user.username

    if isin(conn, user_id, chat_id):
        counter = update_user(conn, user_id, chat_id , -1)
        if counter == 0:
            remove_user(conn, user_id, chat_id)

        # set and send message to the user
        msg = f"<b>One 'warn' removed:</b>\n" \
            f"Current status:\n" \
            f"<b>  * User</b>: @{username}\n" \
            f"<b>  * Warn {counter}/3</b>.\n"
        await context.bot.send_message(chat_id=update.message.chat_id,
                                        text=msg,
                                        parse_mode=ParseMode.HTML,
                                        reply_parameters=ReplyParameters(message_id=replied_message(update.message).message_id,
                                                                        allow_sending_without_reply=True))


        # log message
        log_message="action: unwarn - Chat: {}" \
                    " - Chat_id: {}" \
                    " - User_id: {}" \
                    " - Name: {}" \
                    " - Username: @{}" \
                    " - Performed by admin: @{}" \
                    " - counter: {}".format(chat_title,
                                                        chat_id,
                                                        user_id,
                                                        name,
                                                        username,
                                                        admin_name,
                                                        counter)
        
        logger.info(log_message)

    # clean chat
    await context.bot.delete_message(chat_id=update.message.chat_id, message_id=update.message.message_id)
