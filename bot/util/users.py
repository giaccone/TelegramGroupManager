"""Registry of the users seen by the bot in each group.

The Bot API cannot resolve a user's @username into a user id, so the bot keeps
its own mapping (chat_id, user_id) -> (username, name, last_seen).

To limit writes on the SD card of the server, the whole table is kept in memory
and the database is written only when something changes: a new user, a new
username or name, or a 'last_seen' older than SEEN_REFRESH seconds.
"""
import os
import sqlite3
import time
import logging

logger = logging.getLogger(__name__)

# refresh 'last_seen' on disk at most once per day per user
SEEN_REFRESH = 24 * 3600
# forget users not seen for 12 months
RETENTION = 365 * 24 * 3600


def normalize_username(username):
    """Return the username without '@' and in lowercase (None if empty)."""
    if not username:
        return None
    username = username.strip().lstrip('@').lower()
    return username or None


class UserRegistry:

    def __init__(self, database):
        self.conn = sqlite3.connect(database)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("CREATE TABLE IF NOT EXISTS users ("
                          "chat_id INTEGER NOT NULL, "
                          "user_id INTEGER NOT NULL, "
                          "username TEXT, "
                          "name TEXT, "
                          "last_seen INTEGER NOT NULL, "
                          "PRIMARY KEY (chat_id, user_id))")
        self.conn.commit()
        # in-memory copy of the table
        self.cache = {(chat_id, user_id): (username, name, last_seen)
                      for chat_id, user_id, username, name, last_seen
                      in self.conn.execute("SELECT chat_id, user_id, username, name, last_seen FROM users")}

    def see(self, chat_id, user, now=None):
        """Record that 'user' (telegram.User) has been seen in 'chat_id'."""
        if user is None or user.is_bot:
            return
        now = int(now if now is not None else time.time())
        username = normalize_username(user.username)
        name = user.full_name
        key = (chat_id, user.id)

        old = self.cache.get(key)
        if old is not None and old[0] == username and old[1] == name and now - old[2] < SEEN_REFRESH:
            return  # nothing new: no disk access

        with self.conn:
            if username is not None and (old is None or old[0] != username):
                # usernames are unique on Telegram: if another user had it, it is not theirs anymore
                self.conn.execute("UPDATE users SET username = NULL WHERE username = ? AND user_id <> ?",
                                  (username, user.id))
                for k, v in self.cache.items():
                    if v[0] == username and k[1] != user.id:
                        self.cache[k] = (None, v[1], v[2])
            self.conn.execute("INSERT INTO users (chat_id, user_id, username, name, last_seen) "
                              "VALUES (?, ?, ?, ?, ?) "
                              "ON CONFLICT (chat_id, user_id) DO UPDATE SET "
                              "username = excluded.username, name = excluded.name, last_seen = excluded.last_seen",
                              (chat_id, user.id, username, name, now))
        self.cache[key] = (username, name, now)

    def find(self, chat_id, username):
        """Return the user_id of the user with 'username' seen in 'chat_id', or None."""
        username = normalize_username(username)
        if username is None:
            return None
        for (c, user_id), (u, _, _) in self.cache.items():
            if c == chat_id and u == username:
                return user_id
        return None

    def purge(self, now=None):
        """Delete users not seen for more than RETENTION seconds. Return how many were deleted."""
        now = int(now if now is not None else time.time())
        limit = now - RETENTION
        with self.conn:
            deleted = self.conn.execute("DELETE FROM users WHERE last_seen < ?", (limit,)).rowcount
        self.cache = {k: v for k, v in self.cache.items() if v[2] >= limit}
        return deleted


_registry = None


def get_registry():
    """Return the registry stored in the bot database (created on first use)."""
    global _registry
    if _registry is None:
        path = os.path.dirname(os.path.abspath(__file__))
        path = path[:path.rindex("/util")]
        _registry = UserRegistry(path + '/warning-database.db')
    return _registry
