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
from util import scheduler
import util.delayed_actions  # registers the delayed actions (ban, kick, message deletion)

# other modules
# ------------
import logging
from logging.handlers import RotatingFileHandler

# set basic logging
# -----------------
# get absolute path of the bot
path = os.path.dirname(os.path.abspath(__file__))
# rotate the log: when Nika.log reaches LOG_MAX_BYTES it becomes Nika.log.1 (and so on),
# keeping at most LOG_BACKUP_COUNT old files
LOG_MAX_BYTES = 2 * 1024 * 1024
LOG_BACKUP_COUNT = 10
log_handler = RotatingFileHandler(path + '/Nika.log', maxBytes=LOG_MAX_BYTES,
                                  backupCount=LOG_BACKUP_COUNT, encoding='utf-8')
logging.basicConfig(handlers=[log_handler],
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

    # trial period of the new users: suspicious messages are deleted before any other handler
    # (messages and edited messages of the groups)
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.StatusUpdate.ALL,
                                           chat.probation.check), group=-2)
    # forget the expired trial periods (once a day)
    application.job_queue.run_repeating(chat.probation.purge, interval=24*3600, first=120)

    # Record the users seen in the groups (separate handler group: it runs before the others
    # and never prevents them from running)
    application.add_handler(TypeHandler(Update, chat.track_users.func), group=-1)
    # forget users not seen for a long time (once a day)
    application.job_queue.run_repeating(chat.track_users.purge, interval=24*3600, first=60)
    # summary of new/lost users in the log group (every 5 minutes)
    application.job_queue.run_repeating(chat.log_digest.send_digest,
                                        interval=chat.log_digest.DIGEST_INTERVAL,
                                        first=chat.log_digest.DIGEST_INTERVAL)

    # Handle members joining/leaving chats
    application.add_handler(ChatMemberHandler(chat.captcha.func, ChatMemberHandler.CHAT_MEMBER))

    # Admin commands
    command_handler.admin_command(application)

    # User commands
    command_handler.user_command(application)

    # query reaction for inline buttons
    application.add_handler(CallbackQueryHandler(chat.catch_query.func,
                                                 pattern=f"^{chat.captcha.CALLBACK_PREFIX}"))

    # decisions of the admins on the suspicious messages of new users
    application.add_handler(CallbackQueryHandler(chat.probation.decide,
                                                 pattern=f"^{chat.probation.CALLBACK_PREFIX}"))

    # check message text and react accordingly
    application.add_handler(MessageHandler(filters.TEXT, chat.conversation_handler.init))


    # delayed actions saved before a restart (CAPTCHA timeouts, delayed bans, ...)
    scheduler.restore(application)

    # Run the bot until the user presses Ctrl-C
    # We pass 'allowed_updates' handle *all* updates including `chat_member` updates
    # To reset this, simply pass `allowed_updates=[]`
    application.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


# run the bot
# ===========
if __name__ == '__main__':
    main()
