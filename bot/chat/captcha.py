from telegram.constants import ParseMode
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram import ChatMember, ChatMemberRestricted, ChatPermissions
from telegram.error import TelegramError
from util.common import safe_delete, safe_mention
from util import scheduler
from chat.log_digest import queue_event
from random import randint, sample, shuffle, choice
import secrets
from datetime import datetime, timezone
from html import escape
import logging
import asyncio

# setup logger
logger = logging.getLogger(__name__)

# detect statu of the member entering or leaving the chat
def extract_status_change(chat_member_update):
    """Takes a ChatMemberUpdated instance and extracts whether the 'old_chat_member' was a member
    of the chat and whether the 'new_chat_member' is a member of the chat. Returns None, if
    the status didn't change.
    """
    status_change = chat_member_update.difference().get("status")
    old_is_member, new_is_member = chat_member_update.difference().get("is_member", (None, None))

    if status_change is None:
        return None

    old_status, new_status = status_change
    was_member = old_status in [
        ChatMember.MEMBER,
        ChatMember.OWNER,
        ChatMember.ADMINISTRATOR,
    ] or (old_status == ChatMember.RESTRICTED and old_is_member is True)
    is_member = new_status in [
        ChatMember.MEMBER,
        ChatMember.OWNER,
        ChatMember.ADMINISTRATOR,
    ] or (new_status == ChatMember.RESTRICTED and new_is_member is True)

    return was_member, is_member


# prefix of the data of the CAPTCHA buttons (the CallbackQueryHandler of the CAPTCHA reacts only to it)
CALLBACK_PREFIX = "cap:"

NUMBER_WORDS = ["zero", "uno", "due", "tre", "quattro", "cinque"]
FRUITS = ["🍎", "🍐", "🍋", "🍇", "🍓", "🍌"]
ANIMALS = {"gatto": "🐱", "cane": "🐶", "pesce": "🐟", "uccello": "🐦",
           "cavallo": "🐴", "mucca": "🐮", "maiale": "🐷", "rana": "🐸"}


def _sum_in_words():
    x, y = randint(0, 5), randint(0, 5)
    question = f"Quanto fa {NUMBER_WORDS[x]} più {NUMBER_WORDS[y]}?"
    answers = sample([k for k in range(11) if k != x + y], 3) + [x + y]
    return question, [str(a) for a in answers], str(x + y)


def _count_fruits():
    target, other = sample(FRUITS, 2)
    n, m = randint(2, 6), randint(1, 3)
    items = [target] * n + [other] * m
    shuffle(items)
    question = f"Quante {target} ci sono?\n\n{''.join(items)}"
    answers = sample([k for k in range(1, 10) if k != n], 3) + [n]
    return question, [str(a) for a in answers], str(n)


def _pick_animal():
    names = sample(list(ANIMALS), 4)
    target = names[0]
    question = f"Premi il pulsante con: {target}"
    return question, [ANIMALS[name] for name in names], ANIMALS[target]


QUESTION_TYPES = [_sum_in_words, _count_fruits, _pick_animal]


def generate_captcha():
    """Generate a CAPTCHA of a random type.

    Returns (question, buttons, answer): 'buttons' is a list of 4 (label, callback_data);
    the callback data are random codes, so the right button cannot be found by reading them;
    'answer' is the callback data of the right button.
    """
    question, labels, right = choice(QUESTION_TYPES)()
    shuffle(labels)
    codes = set()
    while len(codes) < len(labels):
        codes.add(CALLBACK_PREFIX + secrets.token_hex(4))
    buttons = list(zip(labels, codes))
    answer = next(code for label, code in buttons if label == right)
    return question, buttons, answer


# permissions stored in a ChatMemberRestricted (same names as in ChatPermissions)
PERMISSION_FIELDS = ["can_send_messages", "can_send_audios", "can_send_documents", "can_send_photos",
                     "can_send_videos", "can_send_video_notes", "can_send_voice_notes", "can_send_polls",
                     "can_send_other_messages", "can_add_web_page_previews", "can_change_info",
                     "can_invite_users", "can_pin_messages", "can_manage_topics"]

# restrictions ending within this time are considered expired
# (Telegram reads an 'until_date' less than 30 seconds away as "forever")
MIN_RESTRICTION_LEFT = 60


def previous_restrictions(member, now=None):
    """Return the restrictions that a joining member already has, or None.

    Telegram keeps the restrictions of a user who leaves and joins again: they
    must be restored after the CAPTCHA, otherwise leaving and rejoining would
    remove a mute.

    Returns None or a dict {'permissions': ChatPermissions, 'until_date': datetime or None}
    """
    if not isinstance(member, ChatMemberRestricted):
        return None
    until_date = member.until_date
    if until_date is not None:
        now = now or datetime.now(timezone.utc)
        if (until_date - now).total_seconds() < MIN_RESTRICTION_LEFT:
            return None  # restriction (almost) expired
    permissions = ChatPermissions(**{f: getattr(member, f, False) for f in PERMISSION_FIELDS})
    return {'permissions': permissions, 'until_date': until_date}


def mark_captcha_kick(context, user_id):
    """Remember that the bot is kicking a user who never solved the CAPTCHA (no LOST USER notice)."""
    context.chat_data.setdefault('captcha_kicked', set()).add(user_id)


def never_solved_captcha(context, user_id):
    """True if 'user_id' is leaving without having solved the CAPTCHA (so no NEW USER was sent).

    Also forgets the CAPTCHA still open for him, if any. Returns the list of message ids
    of the open CAPTCHAs (to be deleted) as second value.
    """
    kicked = context.chat_data.get('captcha_kicked', set())
    if user_id in kicked:
        kicked.discard(user_id)
        return True, []
    pending = [k for k, v in context.chat_data.items()
               if isinstance(v, dict) and 'answer' in v and v.get('user_id') == user_id]
    for message_id in pending:
        scheduler.cancel(context.chat_data.pop(message_id)['job'])
    return bool(pending), pending


# seconds to answer the CAPTCHA
CAPTCHA_TIMEOUT = 180


def serialize_previous(previous):
    """'previous' (see previous_restrictions) in a form that can be saved as JSON."""
    if previous is None:
        return None
    until_date = previous['until_date']
    return {'permissions': previous['permissions'].to_dict(),
            'until_date': until_date.timestamp() if until_date is not None else None}


def deserialize_previous(data):
    """Inverse of serialize_previous."""
    if data is None:
        return None
    until_date = data['until_date']
    return {'permissions': ChatPermissions.de_json(data['permissions'], None),
            'until_date': datetime.fromtimestamp(until_date, timezone.utc) if until_date is not None else None}


def _restore_captcha(application, row, job):
    """After a restart: bind the CAPTCHA message to the user again, so the buttons keep working."""
    payload = row['payload']
    application.chat_data[row['chat_id']][payload['message_id']] = {
        'user_id': row['user_id'],
        'answer': payload['answer'],
        'job': job,
        'previous': deserialize_previous(payload['previous'])}


@scheduler.action('captcha_timeout', on_restore=_restore_captcha)
async def captcha_timeout(context, chat_id, user_id, payload):
    """Kick a user who did not answer the CAPTCHA in time (persistent: see util/scheduler.py)."""
    # forget the CAPTCHA (the user never solved it: no LOST USER notice when he leaves)
    context.chat_data.pop(payload['message_id'], None)
    mark_captcha_kick(context, user_id)
    # kick (errors are logged, the chat is cleaned anyway)
    try:
        await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
        await asyncio.sleep(2)
        await context.bot.unban_chat_member(chat_id=chat_id, user_id=user_id, only_if_banned=True)
    except TelegramError as err:
        logger.warning("CAPTCHA timeout kick failed - user id: %s - chat id: %s - error: %s",
                       user_id, chat_id, err)
    # clean chat
    await safe_delete(context.bot, chat_id, payload['message_id'])
    logger.info("action: kick. id: %s - name: %s - chat: %s - chat id: %s - reason: CAPTCHA timeout",
                user_id, payload.get('name'), payload.get('chat_title'), chat_id)


# welcome message
async def func(update, context):
    """Welcome new users in chats and announces when someone leaves"""

    result = extract_status_change(update.chat_member)
    if result is None:
        return

    # detect change (user enters or exits the chat)
    was_member, is_member = result

    # # detect change (user enters or exits the chat)
    # was_member, is_member = update.chat_member.difference().get("is_member", (None, None))
    # member_name = update.chat_member.new_chat_member.user.mention_html()
    # welcome text
    question_text = ("Buongiorno {}\n\nPotrai scrivere nel gruppo solo dopo aver risposto alla seguente domanda "
                     "(hai {} minuti).\n\n<b>{}</b>")
    # handle new user
    if not was_member and is_member:
        # restrictions that the user already had (restored after the CAPTCHA)
        previous = previous_restrictions(update.chat_member.new_chat_member)

        # mute new member (first of all: if something fails later, the user stays muted)
        await context.bot.restrict_chat_member(update.chat_member.chat.id,
                                               update.chat_member.new_chat_member.user.id,
                                               ChatPermissions(can_send_messages=False))

        member_name = safe_mention(update.chat_member.new_chat_member.user)

        # generate CAPTCHA
        question, buttons, answer = generate_captcha()
        keys = [InlineKeyboardButton(label, callback_data=code) for label, code in buttons]
        reply_markup = InlineKeyboardMarkup([keys[:2], keys[2:]])
        
        # send CAPTCHA (in main thread if topics are enabled)
        msg = await context.bot.send_message(chat_id=update.chat_member.chat.id,
                                           text=question_text.format(member_name, CAPTCHA_TIMEOUT // 60, escape(question)),
                                           reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        
        
        # kick the user if he does not answer within CAPTCHA_TIMEOUT seconds
        # (saved in the database: it is executed also if the bot restarts)
        user = update.chat_member.new_chat_member.user
        job = scheduler.schedule(context.job_queue, 'captcha_timeout', CAPTCHA_TIMEOUT,
                                 update.chat_member.chat.id, user.id,
                                 {'message_id': msg.message_id, 'answer': answer,
                                  'previous': serialize_previous(previous),
                                  'name': user.name, 'chat_title': update.chat_member.chat.title})

        # bind the CAPTCHA message to the user
        context.chat_data[msg.message_id] = {'user_id': update.chat_member.new_chat_member.user.id,
                                             'answer': answer,
                                             'job': job,
                                             'previous': previous}
        
        # log CAPTCHA sent
        logger.info("CAPTCHA sent. id: %s - name: %s - chat: %s - chat id: %s",
                    update.chat_member.new_chat_member.user.id,
                    update.chat_member.new_chat_member.user.name,
                    update.chat_member.chat.title,
                    update.chat_member.chat.id)
        
    
    # hndle user who leave the group
    elif was_member and not is_member:
        user = update.chat_member.new_chat_member.user
        chat = update.chat_member.chat

        # users who never solved the CAPTCHA had no NEW USER notice: no LOST USER notice either
        skip, open_captchas = never_solved_captcha(context, user.id)
        if skip:
            for message_id in open_captchas:
                await safe_delete(context.bot, chat.id, message_id)
            logger.info("LEFT WITHOUT SOLVING CAPTCHA. id: %s - name: %s - chat: %s - chat id: %s",
                        user.id, user.name, chat.title, chat.id)
            return

        # notice in the next summary for the log chat
        queue_event(context, 'lost', user, chat)

        logger.info("LOST USER. id: %s - name: %s - chat: %s - chat id: %s",
                        update.chat_member.new_chat_member.user.id,
                        update.chat_member.new_chat_member.user.name,
                        update.chat_member.chat.title,
                        update.chat_member.chat.id)
