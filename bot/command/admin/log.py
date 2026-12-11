import io
import os
import re
import zipfile
from telegram.error import Forbidden
from util.decorator import restricted
from util.common import notify_admin_error, is_anonymous_admin, ANONYMOUS_ERROR

LOG_NAME = 'Nika.log'
USAGE = ("Uso: /log (log corrente), /log -err (solo warning ed errori), "
         "/log -all (tutti i log in un file .zip)")

# a new log record starts with a timestamp, e.g. "2026-12-11 10:39:46,123 - "
RECORD_START = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d+ - ')
LEVEL = re.compile(r' - (WARNING|ERROR|CRITICAL) - ')


def log_files(path):
    """Current log and rotated logs (Nika.log, Nika.log.1, ...), newest first."""
    names = [n for n in os.listdir(path) if n == LOG_NAME or re.fullmatch(re.escape(LOG_NAME) + r'\.\d+', n)]
    return sorted(names, key=lambda n: 0 if n == LOG_NAME else int(n.rsplit('.', 1)[1]))


def errors_only(text):
    """Keep only WARNING/ERROR/CRITICAL records (including their tracebacks)."""
    kept, keep = [], False
    for line in text.splitlines(keepends=True):
        if RECORD_START.match(line):
            keep = bool(LEVEL.search(line))
        if keep:
            kept.append(line)
    return "".join(kept)


def build_document(path, option):
    """Return (bytes, filename) for the given option ('', '-err', '-all')."""
    if option == '-all':
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name in log_files(path):
                archive.write(os.path.join(path, name), arcname=name)
        return buffer.getvalue(), 'Nika_logs.zip'

    with open(os.path.join(path, LOG_NAME), 'r', encoding='utf-8', errors='replace') as file:
        text = file.read()
    if option == '-err':
        return errors_only(text).encode('utf-8'), 'Nika_errors.log'
    return text.encode('utf-8'), LOG_NAME


@restricted
async def func(update, context):
    """
    This command is executed sending the command:
        /log        current log file
        /log -err   only warnings and errors of the current log file
        /log -all   all the log files (current and rotated) in a .zip file

    The file is sent to the admin in a private chat.
    """

    # get absolute path of the bot
    path = os.path.dirname(os.path.abspath(__file__))
    path = path[:path.index("/command")]


    # an anonymous admin cannot receive private messages (the sender is the group itself)
    if is_anonymous_admin(update):
        await notify_admin_error(update, context, ANONYMOUS_ERROR)
        await context.bot.delete_message(update.message.chat_id, update.message.message_id)
        return

    args = context.args or []
    option = args[0] if len(args) == 1 else ''
    if len(args) > 1 or option not in ('', '-err', '-all'):
        await notify_admin_error(update, context, USAGE)
        await context.bot.delete_message(update.message.chat_id, update.message.message_id)
        return

    content, filename = build_document(path, option)
    if not content:
        await notify_admin_error(update, context, "Nessuna riga da inviare.")
    else:
        try:
            await context.bot.send_document(chat_id=update.message.from_user.id,
                                            document=io.BytesIO(content), filename=filename)
        except Forbidden:
            await notify_admin_error(update, context, "Non posso scriverti in privato: avvia prima una chat con il bot e riprova.")

    # clean chat
    await context.bot.delete_message(update.message.chat_id, update.message.message_id)
