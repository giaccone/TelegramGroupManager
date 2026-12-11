# import modules
import os
from configparser import ConfigParser
from html import escape
from util.decorator import restricted

# allowed ranges for slow mode parameters
MSG_NUM_RANGE = (1, 5)
SECONDS_RANGE = (10, 300)

USAGE = ("Uso: /slow [0|1] [msg_num] [seconds]\n"
         f"• msg_num: intero tra {MSG_NUM_RANGE[0]} e {MSG_NUM_RANGE[1]} (default 3)\n"
         f"• seconds: intero tra {SECONDS_RANGE[0]} e {SECONDS_RANGE[1]} (default 30)\n"
         "• /slow -ls mostra le impostazioni")


def parse_args(args):
    """Validate /slow arguments and fill in defaults.

    Returns (active, msg_num, seconds) as strings, or None if the arguments are invalid.
    """
    defaults = ['1', '3', '30']
    if len(args) > 3:
        return None
    values = list(args) + defaults[len(args):]
    try:
        active, msg_num, seconds = (int(v) for v in values)
    except ValueError:
        return None
    if active not in (0, 1):
        return None
    if not MSG_NUM_RANGE[0] <= msg_num <= MSG_NUM_RANGE[1]:
        return None
    if not SECONDS_RANGE[0] <= seconds <= SECONDS_RANGE[1]:
        return None
    return str(active), str(msg_num), str(seconds)


@restricted
async def func(update, context):
    """
    This command is executed sending to the bot:
        /slow [options]

    Options:
        * flag: 0 or 1 used to activate/deactivate the slow mode (0 deactivate, 1 activate)
        * msg_num: integer representing the maximum consecutive allowed messages (default is 3)
        * seconds: integer representing the seconds that a user must wait to write again is msg_num is exceeded

    examples:
        /slow 1 5 60   # activate slow mode,  msg_num=5, seconds=60
        /slow 1 5      # equivalent to /slow 1 5 30
        /slow 0        # equivalent to /slow 0 3 30 (here 3 and 30 are meaningless, whatever value is ok for both)
        /slow          # equivalent to /slow 1 3 30
        /slow -ls      # shows settings applied
    """

    # get absolute path of the bot
    path = os.path.dirname(os.path.abspath(__file__))
    path = path[:path.index("/command")]

    # decode command
    msg = context.args

    # case: /slow -ls (show current settings)
    if msg == ['-ls']:
        text = read_file(path + '/slowmode.ini', update.message.chat_id, update.message.chat.title)
        await update.message.reply_text(text=text, parse_mode='HTML')
        await context.bot.delete_message(update.message.chat_id, update.message.message_id)
        return

    # validate arguments and fill in defaults
    parsed = parse_args(msg)
    if parsed is None:
        await update.message.reply_text(text=USAGE)
        await context.bot.delete_message(update.message.chat_id, update.message.message_id)
        return
    active, msg_num, seconds = parsed

    # read 'slowmode.ini'
    slowmode_cnf = ConfigParser()
    slowmode_cnf.read(path + '/slowmode.ini')

    # update 'slowmode.ini'
    if str(update.message.chat_id) in slowmode_cnf:   # the group already has an entry for slowmode
        slowmode_cnf[str(update.message.chat_id)]['active'] = active
        slowmode_cnf[str(update.message.chat_id)]['msg_num'] = msg_num
        slowmode_cnf[str(update.message.chat_id)]['seconds'] = seconds
    else:
        slowmode_cnf[str(update.message.chat_id)] = {'active': active, 'msg_num': msg_num, 'seconds': seconds}

    # save updated config
    with open(path + '/slowmode.ini', 'w') as file:
        slowmode_cnf.write(file)

    # delete previous config
    if 'slowmode_cnf' in context.bot_data:
        del context.bot_data['slowmode_cnf']
    
    await context.bot.delete_message(update.message.chat_id, update.message.message_id)


def read_file(file, chat, title):
    s = ConfigParser()
    s.read(file)
    lst = ['active', 'msg_num', 'seconds']
    message = f'<b>Slow mode settings</b>\n\n{escape(str(title))}\n{chat}\n\n'
    if not s.has_section(f'{chat}'):
        return message + 'nessuna impostazione (slow mode disattivato)\n'
    for x in lst:
        txt = s.get(f'{chat}', f'{x}', fallback='n/d')
        message += f'{x}: {escape(txt)}\n'
    return message
