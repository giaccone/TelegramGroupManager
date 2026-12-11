import asyncio
import logging
from telegram import ChatPermissions
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
import config
from telegram.constants import ParseMode
from config import url_rules
from html import escape
from util.common import safe_delete, safe_mention
from chat.captcha import mark_captcha_kick
from chat.log_digest import queue_event
from chat import probation
from util import scheduler
import util.delayed_actions  # registers the delayed actions

# setup logger
logger = logging.getLogger(__name__)


async def func(update, context):

    # get query
    query = update.callback_query

    # get the CAPTCHA bound to this message (missing: expired, already answered or bot restarted)
    captcha = context.chat_data.get(query.message.message_id)
    if captcha is None:
        await query.answer(text="Captcha scaduto.", show_alert=True)
        return

    # check if the user is answering to his own question
    if query.from_user.id == captcha['user_id']:
        # answer the query (removes the loading icon on the button) and forget the CAPTCHA
        await query.answer()
        del context.chat_data[query.message.message_id]

        # cancel the timeout kick (also in the database)
        scheduler.cancel(captcha['job'])

        # if answer is correct send welcome message
        if query.data == str(captcha['answer']):
            # delete captcha
            await safe_delete(context.bot, query.message.chat_id, query.message.message_id)

            # unmute member: restore the restrictions he already had or apply the group default permissions
            previous = captcha['previous']
            if previous is not None:
                await context.bot.restrict_chat_member(query.message.chat.id,
                                                       query.from_user.id,
                                                       previous['permissions'],
                                                       until_date=previous['until_date'],
                                                       use_independent_chat_permissions=True)
            else:
                chat = await context.bot.get_chat(query.message.chat.id)
                permissions = chat.permissions or ChatPermissions(can_send_messages=True,
                                                                  can_send_other_messages=True,
                                                                  can_add_web_page_previews=True,
                                                                  can_send_polls=True)
                await context.bot.restrict_chat_member(query.message.chat.id,
                                                       query.from_user.id,
                                                       permissions,
                                                       use_independent_chat_permissions=True)
            
            # trial period: for a while, links, forwards and mass mentions are checked (see chat/probation.py)
            probation.start(query.message.chat.id, query.from_user.id)

            # welcome message
            welcome_text = "Benvenuto {} in <b>{}</b>!\n\nTi preghiamo di rispettare le regole per non ricevere sanzioni e ti invitiamo anche a visitare gli altri gruppi del nostro network!"
            welcome_inactive = "Benvenuto {}!\nQuesto gruppo è stato disattivato. Questi sono i nostri gruppi attivi.\n Se stai cercando il mercatino. Adesso è integrato nel gruppo Google Pixel Italia (link qui sotto)."
            member_name = safe_mention(query.from_user)

            if query.message.chat.id == config.group['pixel']['id']:
                
                keyboard = [
                    [InlineKeyboardButton("Somme Regole 📜", url=url_rules)],
                    [InlineKeyboardButton("macOS Italia", url='https://t.me/macOSItalia')],
                    [InlineKeyboardButton("FOSS Italia", url='https://t.me/fossitaly')]]
                reply_markup = InlineKeyboardMarkup(keyboard)

                msg = await context.bot.send_message(chat_id=config.group['pixel']['id'],
                                                     text=welcome_text.format(member_name, escape(str(query.message.chat.title))),
                                                     reply_markup=reply_markup, parse_mode=ParseMode.HTML)
            
            elif query.message.chat.id == config.group['macos']['id']:
                
                keyboard = [
                    [InlineKeyboardButton("Somme Regole 📜", url=url_rules)],
                    [InlineKeyboardButton("Google Pixel Italia", url='https://t.me/googlepixelit')],
                    [InlineKeyboardButton("FOSS Italia", url='https://t.me/fossitaly')]]
                reply_markup = InlineKeyboardMarkup(keyboard)

                msg = await context.bot.send_message(chat_id=config.group['macos']['id'],
                                                     text=welcome_text.format(member_name, escape(str(query.message.chat.title))),
                                                     reply_markup=reply_markup, parse_mode=ParseMode.HTML)
            
            elif query.message.chat.id == config.group['foss']['id']:
                
                keyboard = [
                    [InlineKeyboardButton("Somme Regole 📜", url=url_rules)],
                    [InlineKeyboardButton("Google Pixel Italia", url='https://t.me/googlepixelit')],
                    [InlineKeyboardButton("macOS Italia", url='https://t.me/macOSItalia')]]
                reply_markup = InlineKeyboardMarkup(keyboard)

                msg = await context.bot.send_message(chat_id=config.group['foss']['id'],
                                                     text=welcome_text.format(member_name, escape(str(query.message.chat.title))),
                                                     reply_markup=reply_markup, parse_mode=ParseMode.HTML)
            
            elif (query.message.chat.id == config.group['modding']['id']) or (query.message.chat.id == config.group['watch']['id']):

                keyboard = [
                    [InlineKeyboardButton("Google Pixel Italia", url='https://t.me/googlepixelit')],
                    [InlineKeyboardButton("macOS Italia", url='https://t.me/macOSItalia')],
                    [InlineKeyboardButton("FOSS Italia", url='https://t.me/fossitaly')]]
                reply_markup = InlineKeyboardMarkup(keyboard)

                msg = await context.bot.send_message(chat_id=query.message.chat.id,
                                                     text=welcome_inactive.format(member_name),
                                                     reply_markup=reply_markup, parse_mode=ParseMode.HTML)
            
            else:
                
                keyboard = [
                    [InlineKeyboardButton("Somme Regole 📜", url=url_rules)],
                    [InlineKeyboardButton("Google Pixel Italia", url='https://t.me/googlepixelit')],
                    [InlineKeyboardButton("macOS Italia", url='https://t.me/macOSItalia')],
                    [InlineKeyboardButton("FOSS Italia", url='https://t.me/fossitaly')]]
                reply_markup = InlineKeyboardMarkup(keyboard)

                msg = await context.bot.send_message(chat_id=query.message.chat.id,
                                            text=welcome_text.format(member_name, escape(str(query.message.chat.title))),
                                            reply_markup=reply_markup, parse_mode=ParseMode.HTML)

            # check if the group uses privacy mode
            if query.message.chat.id in config.enabled_privacy_group:
                
                # delete the welcome message after a given time to preserve privacy (hopefully limiting spam)
                # (saved in the database: it is executed also if the bot restarts)
                scheduler.schedule(context.job_queue, 'delete_message', config.delete_after*3600,
                                   query.message.chat.id, payload={'message_id': msg.message_id})

            # log new unrestricted user
            logger.info("NEW USER. id: %s - name: %s - chat id: %s - chat: %s",
                    query.from_user.id,
                    query.from_user.name,
                    query.message.chat.id,
                    query.message.chat.title)
            
            # new unrestricted user info in the next summary for the log chat
            queue_event(context, 'new', query.from_user, query.message.chat)
        
        # if answer is wrong kick user
        else:
            # delet captcha
            await safe_delete(context.bot, query.message.chat_id, query.message.message_id)

            # kick (the user never solved the CAPTCHA: no LOST USER notice when he leaves)
            mark_captcha_kick(context, query.from_user.id)
            await context.bot.ban_chat_member(query.message.chat.id,
                                              query.from_user.id)
            await asyncio.sleep(2)
            await context.bot.unban_chat_member(query.message.chat.id,
                                                query.from_user.id,
                                                only_if_banned=True)
            
            # log message
            log_message="action: kick - Chat: {}" \
                        " - Chat_id: {}" \
                        " - User_id: {}" \
                        " - Name: {}" \
                        " - Username: @{}" \
                        " - ban reason: CAPTCHA failed".format(query.message.chat.title,
                                                               query.message.chat.id,
                                                               query.from_user.id,
                                                               query.from_user.first_name,
                                                               query.from_user.username)
            # log kink
            logger.info(log_message)

    # someone else pressed the button
    else:
        await query.answer(text="Questo captcha non è per te.", show_alert=True)
