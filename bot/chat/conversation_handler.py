import os
import time
from datetime import datetime, timedelta, timezone
from telegram.constants import ParseMode
from telegram import ChatPermissions
from telegram.error import Forbidden
from configparser import ConfigParser
from config import allowed_group, group
from util.common import safe_mention, is_anonymous_admin
import logging
from telegram import ReplyParameters

# setup logger
logger = logging.getLogger(__name__)


# leave group if not allowed
async def check_group(update, context):
    # restrict to real messages (not None) and groups (chat_id < 1) and (not allowed groups)
    if (update.message is not None) and (update.message.chat_id < 1)  and (update.message.chat_id not in allowed_group):
        
        # log message
        log_message="action: leave chat - chat: {}" \
            " - chat_id: {}".format(update.message.chat.title,
                                    update.message.chat_id)
        
        # leave chat
        await context.bot.leaveChat(update.message.chat_id)

        # log action
        logger.warning(log_message)

        return True

    return False

# check market-related words
async def market_words(update, context):
    # restrict to real messages (not None)
    if update.message is not None:
        words = ["-vendo-", "-vende-", "-vendi-", "-vendere-"]
        for w in words:
            text_message = "-" + str(update.message.text).lower().replace("\n", " ").replace(" ", "-").replace("?", "") + "-"
            if w in text_message:
                await update.message.reply_text(text='Ciao {}!\n'
                                                     '<b>Sembra che tu stia cercando o vendendo qualcosa</b> all\'interno del gruppo.\n'
                                                     'Per questo abbiamo un topic dedicato '
                                                     "all'interno del gruppo @googlepixelit .\n\n"
                                                     'Per postare un annucio abbiamo un bot dedicato: @aospitaliashopbot\n\n'
                                                     'N.B. e comunque eventuali trattative vanno gestite in privato!'.format(safe_mention(update.message.from_user)),
                                                reply_parameters=ReplyParameters(message_id=update.message.message_id,
                                                                                 allow_sending_without_reply=True), parse_mode=ParseMode.HTML,
                                                disable_web_page_preview=True)

# seconds after which the cached list of admins of a chat is refreshed
ADMINS_REFRESH = 600

# seconds between two '@admin' reports of the same user in the same chat
ADMIN_TAG_COOLDOWN = 600

# minimum duration of the slow mode mute given to Telegram (shorter 'until_date' values mean "forever");
# the bot itself unmutes the user after the configured seconds
SLOWMODE_MIN_UNTIL = 35


async def get_admins(update, context):
    """Return the ids of the (human) admins of the chat, cached for ADMINS_REFRESH seconds."""
    now = time.monotonic()
    if ('admins' not in context.chat_data) or (now - context.chat_data.get('admins_time', 0) > ADMINS_REFRESH):
        all_admins = await context.bot.get_chat_administrators(update.effective_chat.id)
        context.chat_data['admins'] = [ele.user.id for ele in all_admins if (ele.user.is_bot is False)]
        context.chat_data['admins_time'] = now
    return context.chat_data['admins']


# slow mode
async def slowmode_check(update, context):
    # get absolute path of the bot
    path = os.path.dirname(os.path.abspath(__file__))
    path = path[:path.index("/chat")]
    # restrict to real messages (not None) and groups (chat_id < 1)
    if (update.message is not None) and (update.message.chat_id < 1):
        # read config from file only once ('/slow' clears bot_data when it changes the file)
        if 'slowmode_cnf' not in context.bot_data:
            slowmode_cnf = ConfigParser()
            slowmode_cnf.read(path + '/slowmode.ini')
            context.bot_data['slowmode_cnf'] = slowmode_cnf
        slowmode_cnf = context.bot_data['slowmode_cnf']

        # chats without a configuration: slow mode inactive (nothing is written on disk)
        if str(update.message.chat_id) not in slowmode_cnf:
            return

        # read slowmode parameters (invalid values disable slow mode for this chat)
        try:
            active = bool(int(slowmode_cnf[str(update.message.chat_id)]['active']))
            msg_num = int(slowmode_cnf[str(update.message.chat_id)]['msg_num'])
            seconds = int(slowmode_cnf[str(update.message.chat_id)]['seconds'])
        except (KeyError, ValueError):
            logger.warning("slowmode: invalid config for chat %s, slow mode disabled",
                           update.message.chat_id)
            return

        # nothing to do if slow mode is not active
        if not active:
            return

        # messages sent on behalf of a chat (anonymous admins, channels) are not limited:
        # 'from_user' is a placeholder account shared by everyone and cannot be restricted
        if update.message.sender_chat is not None:
            return

        # get list of admin (refreshed every ADMINS_REFRESH seconds)
        await get_admins(update, context)

        # counters of consecutive messages are kept per chat (user_data is shared among all groups)
        state = context.user_data.setdefault('slowmode', {}).setdefault(update.message.chat_id, {})

        # check if the user is not an admin
        if update.message.from_user.id not in context.chat_data['admins']:
            # check if the user has already an active counter for consecutive messages
            if ('slow_counter' in state) and (update.message.message_thread_id == state['thread']):
                # check continuity
                delta = update.message.message_id - state['last_msg_id']
                if delta == 1:  # if new message is consecutive
                    if state['slow_counter'] == msg_num:   # if new message exceeds msg_num
                        # notify the user
                        if update.message.from_user.username is None:
                            msg = f"{update.message.from_user.name} hai superato il limite di "
                        else:
                            msg = f"@{update.message.from_user.username} hai superato il limite di "
                        msg += f"{msg_num} messaggi consecutivi\n"
                        msg += f"non potrai scrivere per {seconds} secondi\n\n"
                        msg += f"Per favore, scrivi tutto in un unico messaggio la prossima volta."
                        sent_message = await context.bot.send_message(chat_id=update.message.chat_id, text=msg,
                                                                    message_thread_id=update.message.message_thread_id)

                        # mute the user, with an expiry date: if the bot restarts before the unmute
                        # below, Telegram itself lifts the restriction
                        # (Telegram reads an 'until_date' less than 30 seconds away as "forever")
                        until_date = datetime.now(timezone.utc) + timedelta(seconds=max(seconds, SLOWMODE_MIN_UNTIL))
                        await context.bot.restrictChatMember(chat_id=update.message.chat_id,
                                                    user_id=update.message.from_user.id,
                                                    permissions=ChatPermissions(can_send_messages=False),
                                                    until_date=until_date)

                        # unmute function (delayed by 'seconds')
                        async def delayed_unmute(context, update=update, sent_message=sent_message.message_id):
                            # unmute user: apply the default permissions of the group
                            chat = await context.bot.get_chat(update.message.chat_id)
                            permissions = chat.permissions or ChatPermissions(can_send_messages=True,
                                                                              can_send_other_messages=True,
                                                                              can_add_web_page_previews=True)
                            await context.bot.restrictChatMember(chat_id=update.message.chat_id,
                                                        user_id=update.message.from_user.id,
                                                        permissions=permissions,
                                                        use_independent_chat_permissions=True)
                            # clean chat
                            await context.bot.delete_message(chat_id=update.message.chat_id,
                                                    message_id=sent_message)
                        # schedule unmute task
                        context.job_queue.run_once(delayed_unmute, seconds)

                        # clean counters for this user
                        state.clear()

                    else:  # increase counter and update last_msg_id
                        state['thread'] = update.message.message_thread_id
                        state['slow_counter'] += 1
                        state['last_msg_id'] = update.message.message_id

                else:  # message is not consecutive, reset counters
                    state['thread'] = update.message.message_thread_id
                    state['slow_counter'] = 1
                    state['last_msg_id'] = update.message.message_id

            else:  # first message by the user, initialize counters
                state['thread'] = update.message.message_thread_id
                state['slow_counter'] = 1
                state['last_msg_id'] = update.message.message_id


async def admin_tag(update, context):
    """
    This rule, allow to notify the admins in their private group
    """

    # restrict to real messages (not None) and groups (chat_id < 1)
    if (update.message is not None) and (update.message.chat_id < 1):
        if "@admin" in update.message.text.lower():
            user = update.message.from_user
            chat = update.message.chat

            # at most one report every ADMIN_TAG_COOLDOWN seconds for the same user in the same chat
            # (admins are not limited, e.g. to test the function)
            # (anonymous admins are admins; other messages sent on behalf of a channel share the same
            #  placeholder user, so the channel id is used as key)
            now = time.monotonic()
            last_reports = context.chat_data.setdefault('admin_tag_last', {})
            key = update.message.sender_chat.id if update.message.sender_chat is not None else user.id
            last = last_reports.get(key)
            if (last is not None and now - last < ADMIN_TAG_COOLDOWN
                    and not is_anonymous_admin(update) and user.id not in await get_admins(update, context)):
                logger.info("ADMIN TAG ignored (cooldown). id: %s - name: %s - chat: %s - chat id: %s - link: %s",
                            user.id, user.name, chat.title, chat.id, update.message.link)
                await update.message.reply_text(text="Gli admin sono già stati avvisati.")
                return
            last_reports[key] = now

            # log the report
            logger.info("ADMIN TAG. id: %s - name: %s - chat: %s - chat id: %s - link: %s",
                        user.id, user.name, chat.title, chat.id, update.message.link)

            # message for user
            msg = "Grazie della segnalazione, ho avvisato gli admin del gruppo."
            await update.message.reply_text(text=msg)

            # message for admins
            msg = "Qualcuna/o ha richiesto la vostra attenzione qui:\n\n"
            msg += f"Gruppo: {update.message.chat.title}\n"
            msg += f"link: {update.message.link}"

            notification_message = await context.bot.send_message(chat_id=group['admin']['id'], text=msg)
            await context.bot.pin_chat_message(chat_id=group['admin']['id'],
                                         message_id=notification_message.message_id,
                                         disable_notification=False)


# trigger all functions defined above
async def init(update, context):
    # stop here if the bot has just left a group that is not allowed
    try:
        if await check_group(update, context):
            return
    except Exception:
        logger.exception("error in check_group")

    # run each check independently: an error in one must not block the others
    for check in (slowmode_check, market_words, admin_tag):
        try:
            await check(update, context)
        except Exception:
            logger.exception("error in %s", check.__name__)
