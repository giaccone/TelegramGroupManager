from telegram.constants import ParseMode
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
import config
from telegram import ChatMember, ChatMemberRestricted, ChatPermissions
from telegram.error import TelegramError
from telegram.helpers import mention_html
from util.common import safe_delete
from random import randint, sample, shuffle
from datetime import datetime, timezone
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


def generate_capthca():
    """generate data for captcha"""
    
    x = randint(0, 5)
    y = randint(0, 5)
    x_plus_y = x + y
    answers = sample([k for k in range(11) if k !=x_plus_y], 3) + [x_plus_y]
    shuffle(answers)
    
    return x, y, x_plus_y, answers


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


def safe_mention(user):
    """HTML mention that works also for users with an empty name."""
    return mention_html(user.id, user.full_name or str(user.id))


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
    question_text = "Buongiorno {}\n\nPotrai scrivere nel gruppo solo dopo aver risposto alla seguente domanda.\n\n<b>Quanto fa {} + {}?</b>"
    # handle new user
    if not was_member and is_member:
        # restrictions that the user already had (restored after the CAPTCHA)
        previous = previous_restrictions(update.chat_member.new_chat_member)

        # mute new member (first of all: if something fails later, the user stays muted)
        await context.bot.restrict_chat_member(update.chat_member.chat.id,
                                               update.chat_member.new_chat_member.user.id,
                                               ChatPermissions(can_send_messages=False))

        member_name = safe_mention(update.chat_member.new_chat_member.user)

        # generate capthca
        x, y, x_plus_y, answers = generate_capthca()

        reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton(answers[0], callback_data=str(answers[0])),
                                              InlineKeyboardButton(answers[1], callback_data=str(answers[1]))],
                                              [InlineKeyboardButton(answers[2], callback_data=str(answers[2])),
                                               InlineKeyboardButton(answers[3], callback_data=str(answers[3]))]])
        
        # send CAPTCHA (in main thread if topics are enabled)
        msg = await context.bot.send_message(chat_id=update.chat_member.chat.id,
                                           text=question_text.format(member_name, x, y),
                                           reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        
        
        # set delayed kick for users that do not respond to the captcha after a given delay
        async def delayed_ban(context, update=update, msg=msg):
            # forget the CAPTCHA
            context.chat_data.pop(msg.message_id, None)
            # kick (errors are logged, the chat is cleaned anyway)
            try:
                await context.bot.ban_chat_member(chat_id=update.chat_member.chat.id,
                                                  user_id=update.chat_member.new_chat_member.user.id)
                await asyncio.sleep(2)
                await context.bot.unban_chat_member(chat_id=update.chat_member.chat.id,
                                                    user_id=update.chat_member.new_chat_member.user.id,
                                                    only_if_banned=True)
            except TelegramError as err:
                logger.warning("CAPTCHA timeout kick failed - user id: %s - chat id: %s - error: %s",
                               update.chat_member.new_chat_member.user.id, update.chat_member.chat.id, err)
            # clean chat
            await safe_delete(context.bot, update.chat_member.chat.id, msg.message_id)
            # log CAPTCHA sent
            logger.info("action: kick. id: %s - name: %s - chat: %s - chat id: %s - reason: CAPTCHA timeout",
                        update.chat_member.new_chat_member.user.id,
                        update.chat_member.new_chat_member.user.name,
                        update.chat_member.chat.title,
                        update.chat_member.chat.id)

        seconds = 600  # 10 minutes
        # (chat_id is needed to access chat_data inside the job)
        job = context.job_queue.run_once(delayed_ban, seconds, chat_id=update.chat_member.chat.id)

        # bind the CAPTCHA message to the user
        context.chat_data[msg.message_id] = {'user_id': update.chat_member.new_chat_member.user.id,
                                             'answer': x_plus_y,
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
        await context.bot.send_message(chat_id=config.group['log']['id'],
                                       text="<b>LOST USER:</b>\n * id: {}\n * name: {}\n * chat id: {}\n * chat: {}".format(update.chat_member.new_chat_member.user.id,
                                                                                                                            update.chat_member.new_chat_member.user.name,
                                                                                                                            update.chat_member.chat.id,
                                                                                                                            update.chat_member.chat.title),
                                       parse_mode=ParseMode.HTML)

        logger.info("LOST USER. id: %s - name: %s - chat: %s - chat id: %s",
                        update.chat_member.new_chat_member.user.id,
                        update.chat_member.new_chat_member.user.name,
                        update.chat_member.chat.title,
                        update.chat_member.chat.id)
