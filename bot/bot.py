# PTB modules
import os
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CallbackQueryHandler, TypeHandler
from telegram.ext import ChatMemberHandler
from telegram.ext import filters
# import token
from config import TOKEN
import chat
from command import command_handler
from util import error_handler

# other modules
# ------------
import logging

# set basic logging
# -----------------
# get absolute path of the bot
path = os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(filename=path + '/Nika.log',
                    encoding='utf-8',
                    level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
# set higher logging level for httpx/apscheduler to avoid excessive verbosity
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


# bot - main
# ==========
def main():
    # initialize bot
    application = ApplicationBuilder().token(TOKEN).build()

    # global error handler (log + notice in the log group)
    application.add_error_handler(error_handler.handler)

    # Record the users seen in the groups (separate handler group: it runs before the others
    # and never prevents them from running)
    application.add_handler(TypeHandler(Update, chat.track_users.func), group=-1)
    # forget users not seen for a long time (once a day)
    application.job_queue.run_repeating(chat.track_users.purge, interval=24*3600, first=60)

    # Handle members joining/leaving chats
    application.add_handler(ChatMemberHandler(chat.captcha.func, ChatMemberHandler.CHAT_MEMBER))

    # Admin commands
    command_handler.admin_command(application)

    # User commands
    command_handler.user_command(application)

    # query reaction for inline buttons
    application.add_handler(CallbackQueryHandler(chat.catch_query.func))

    # check message text and react accordingly
    application.add_handler(MessageHandler(filters.TEXT, chat.conversation_handler.init))


    # Run the bot until the user presses Ctrl-C
    # We pass 'allowed_updates' handle *all* updates including `chat_member` updates
    # To reset this, simply pass `allowed_updates=[]`
    application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


# run the bot
# ===========
if __name__ == '__main__':
    main()
