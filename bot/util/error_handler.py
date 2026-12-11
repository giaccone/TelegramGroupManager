"""Global error handler of the bot.

* network errors and timeouts: one warning line in the log (no traceback)
* two bot instances running with the same token (Conflict): explicit error in the log
* any other error: full traceback in the log and a short notice in the log group,
  at most one notice every NOTIFY_INTERVAL seconds for the same error
"""
import logging
import time
import traceback
from html import escape
from telegram.constants import ParseMode
from telegram.error import NetworkError, TimedOut, Conflict, TelegramError
from config import group

logger = logging.getLogger(__name__)

# at most one notice in the log group every 10 minutes for the same error
NOTIFY_INTERVAL = 600

# error key -> {'last': time of the last notice, 'count': occurrences since the last notice}
_notified = {}


def error_key(error):
    """Identify an error by its type and the place of the bot code where it was raised."""
    place = "?"
    for frame in traceback.extract_tb(error.__traceback__):
        if "/bot/" in frame.filename and "site-packages" not in frame.filename:
            place = f"{frame.filename.split('/bot/')[-1]}:{frame.lineno}"
    return f"{type(error).__name__} @ {place}"


def should_notify(key, now):
    """Return (notify, repeated): notify the first time and then once every NOTIFY_INTERVAL seconds."""
    state = _notified.get(key)
    if state is None or now - state['last'] >= NOTIFY_INTERVAL:
        repeated = state['count'] if state is not None else 0
        _notified[key] = {'last': now, 'count': 0}
        return True, repeated
    state['count'] += 1
    return False, 0


async def handler(update, context):
    error = context.error

    # Conflict is a NetworkError subclass: check it first
    if isinstance(error, Conflict):
        logger.error("Conflict: another instance of the bot is running with the same token (%s)", error)
        return

    if isinstance(error, (NetworkError, TimedOut)):
        logger.warning("network error: %s", error)
        return

    key = error_key(error)
    logger.error("unhandled error (%s) while processing update %s", key,
                 getattr(update, "update_id", None), exc_info=error)

    notify, repeated = should_notify(key, time.monotonic())
    if not notify:
        return

    text = f"<b>⚠️ Errore nel bot</b>\n<code>{escape(key)}</code>\n{escape(str(error))[:300]}"
    if repeated:
        text += f"\n\n(ripetuto altre {repeated} volte dall'avviso precedente)"
    try:
        await context.bot.send_message(chat_id=group['log']['id'], text=text, parse_mode=ParseMode.HTML)
    except TelegramError as err:
        logger.error("cannot notify the log group: %s", err)
