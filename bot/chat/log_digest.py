"""Summary of the users joining/leaving the groups, sent to the log group every DIGEST_INTERVAL seconds.

Sending one message per event hits the Telegram flood control during spam waves
(about 20 messages per minute per group): events are queued and sent together.
"""
import logging
from html import escape
from telegram.error import TelegramError
from telegram.constants import ParseMode
import config

logger = logging.getLogger(__name__)

# send the summary every 5 minutes
DIGEST_INTERVAL = 300
# Telegram limit is 4096 characters per message: keep some margin
MAX_MESSAGE_LEN = 3500
# events kept when the summary cannot be sent (the oldest are dropped)
MAX_QUEUED = 1000

TITLES = {'new': 'NEW USER', 'lost': 'LOST USER'}


def queue_event(context, kind, user, chat):
    """Queue a 'new' or 'lost' user event for the next summary."""
    context.bot_data.setdefault('log_digest', []).append({'kind': kind,
                                                          'user_id': user.id,
                                                          'name': user.name,
                                                          'chat_id': chat.id,
                                                          'chat_title': chat.title})


def format_digest(events):
    """Return the list of messages (HTML) summarizing 'events'."""
    lines = [f"<b>Riepilogo ultimi {DIGEST_INTERVAL // 60} minuti</b>"]
    for kind in ('new', 'lost'):
        selected = [e for e in events if e['kind'] == kind]
        if not selected:
            continue
        lines.append("")
        lines.append(f"<b>{TITLES[kind]} ({len(selected)})</b>")
        for e in selected:
            lines.append(f" * id: {e['user_id']} - name: {escape(str(e['name']))} - "
                         f"chat: {escape(str(e['chat_title']))} ({e['chat_id']})")

    # split in messages shorter than MAX_MESSAGE_LEN
    messages, current = [], ""
    for line in lines:
        if current and len(current) + len(line) + 1 > MAX_MESSAGE_LEN:
            messages.append(current)
            current = ""
        current = f"{current}\n{line}" if current else line
    if current:
        messages.append(current)
    return messages


async def send_digest(context):
    """Periodic job: send the queued events to the log group."""
    events = context.bot_data.pop('log_digest', [])
    if not events:
        return
    messages = format_digest(events)
    for k, text in enumerate(messages):
        try:
            await context.bot.send_message(chat_id=config.group['log']['id'], text=text, parse_mode=ParseMode.HTML)
        except TelegramError as err:
            if k == 0:
                # nothing sent: keep the events for the next summary (up to MAX_QUEUED events)
                logger.warning("log summary not sent (%s): events kept for the next one", err)
                queued = events + context.bot_data.get('log_digest', [])
                context.bot_data['log_digest'] = queued[-MAX_QUEUED:]
            else:
                logger.warning("log summary sent only in part (%s)", err)
            return
