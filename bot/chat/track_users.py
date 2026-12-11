import logging
from config import allowed_group
from util.users import get_registry
from util.common import replied_message

# setup logger
logger = logging.getLogger(__name__)


async def func(update, context):
    """Record the users seen in the allowed groups (used to resolve @username in ban/kick/unban).

    Registered in a separate handler group, so it never interferes with the other handlers.
    """
    chat = update.effective_chat
    if chat is None or chat.id not in allowed_group:
        return

    registry = get_registry()

    # author of the message / button press
    if update.effective_user is not None:
        registry.see(chat.id, update.effective_user)

    # user joining or leaving
    if update.chat_member is not None:
        registry.see(chat.id, update.chat_member.new_chat_member.user)

    # author of the replied message (useful for users that rarely write)
    message = update.effective_message
    reply = replied_message(message) if message is not None else None
    if reply is not None and reply.from_user is not None:
        registry.see(chat.id, reply.from_user)


async def purge(context):
    """Periodic job: forget users not seen for a long time."""
    deleted = get_registry().purge()
    if deleted:
        logger.info("users registry: %s old entries deleted", deleted)
