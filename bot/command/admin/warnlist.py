# import modules
import io
import os
import sqlite3
import logging
from telegram.error import Forbidden
from util.decorator import restricted
from util.common import notify_admin_error, is_anonymous_admin, ANONYMOUS_ERROR

# setup logger
logger = logging.getLogger(__name__)

USAGE = "Uso: /warnlist (solo questo gruppo) oppure /warnlist -all (tutti i gruppi)"


def get_warnings(database, chat_id=None):
    """Return the rows of warning_list for 'chat_id' (all the chats if chat_id is None)."""
    conn = sqlite3.connect(database)
    try:
        if chat_id is None:
            rows = conn.execute("SELECT * FROM warning_list ORDER BY chat_title, chat_id, warn_count DESC").fetchall()
        else:
            rows = conn.execute("SELECT * FROM warning_list WHERE chat_id = :chat_id ORDER BY warn_count DESC",
                                {"chat_id": chat_id}).fetchall()
    finally:
        conn.close()
    return rows


def format_warnings(rows):
    """Text of the file sent to the admin."""
    lines = []
    for k, ele in enumerate(rows):
        lines.append("{}) user_id: {}, username: {}, name: {}, chat_id: {}, chat_title: {}, warn_count: {}".format(k + 1, *ele))
    return "\n".join(lines) + "\n"


@restricted
async def func(update, context):
    """
    This command is executed sending the command:
        /warnlist        users with warnings in this chat
        /warnlist -all   users with warnings in all the chats

    The bot sends a txt file to the admin, in a private chat.
    """

    # get absolute path of the database
    path = os.path.dirname(os.path.abspath(__file__))
    path = path[:path.index("/command")]
    database = path + '/warning-database.db'


    # an anonymous admin cannot receive private messages (the sender is the group itself)
    if is_anonymous_admin(update):
        await notify_admin_error(update, context, ANONYMOUS_ERROR)
        await context.bot.delete_message(update.message.chat_id, update.message.message_id)
        return

    # decode command
    args = context.args or []
    if args == ['-all']:
        chat_id, filename = None, 'warning_list_all.txt'
    elif not args:
        chat_id, filename = update.message.chat_id, f'warning_list_{update.message.chat_id}.txt'
    else:
        await notify_admin_error(update, context, USAGE)
        await context.bot.delete_message(update.message.chat_id, update.message.message_id)
        return

    rows = get_warnings(database, chat_id)

    if not rows:
        await notify_admin_error(update, context, "Nessun utente con warn" + (" in questo gruppo." if chat_id else "."))
    else:
        # send file (built in memory) in a private chat
        document = io.BytesIO(format_warnings(rows).encode('utf-8'))
        try:
            await context.bot.send_document(chat_id=update.message.from_user.id, document=document, filename=filename)
        except Forbidden:
            await notify_admin_error(update, context, "Non posso scriverti in privato: avvia prima una chat con il bot e riprova.")

    # clean chat
    await context.bot.delete_message(update.message.chat_id, update.message.message_id)
