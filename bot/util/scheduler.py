"""Delayed actions that survive a restart of the bot.

The JobQueue of python-telegram-bot keeps its jobs only in memory: after a restart
(or a crash) the delayed bans, the CAPTCHA timeouts and the deletion of the welcome
messages would be lost. Each delayed action is therefore also written in the table
'scheduled_actions' of the bot database and deleted when it has been executed (or
cancelled). At startup 'restore' schedules again the actions still in the table:
the ones already expired are executed a few seconds after the start.

Usage:
    @action('kind')                     register the function executing 'kind'
    async def run(context, chat_id, user_id, payload): ...

    job = schedule(job_queue, 'kind', seconds, chat_id, user_id, payload)
    cancel(job)                         the action will not be executed

'payload' must be serializable in JSON. The job returned by 'schedule' has the id
of the row in 'job.data'.
"""
import os
import json
import time
import sqlite3
import logging

logger = logging.getLogger(__name__)

# actions already expired at startup are executed after STARTUP_DELAY seconds,
# spaced by STARTUP_SPACING seconds (to avoid the flood limits of Telegram)
STARTUP_DELAY = 5
STARTUP_SPACING = 1

# kind -> (run, on_restore)
_ACTIONS = {}
_conn = None


def action(kind, on_restore=None):
    """Register the coroutine executing the actions of type 'kind'.

    'on_restore(application, row, job)' (optional) is called by 'restore' for each
    action of this type found in the database, e.g. to rebuild the chat_data.
    """
    def register(func):
        _ACTIONS[kind] = (func, on_restore)
        return func
    return register


def init(database=None):
    """Open the database (default: warning-database.db in the bot folder) and create the table."""
    global _conn
    if database is None:
        path = os.path.dirname(os.path.abspath(__file__))
        database = path[:path.rindex("/util")] + '/warning-database.db'
    _conn = sqlite3.connect(database)
    _conn.execute("PRAGMA journal_mode=WAL")
    _conn.execute("CREATE TABLE IF NOT EXISTS scheduled_actions ("
                  "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                  "kind TEXT NOT NULL, "
                  "chat_id INTEGER NOT NULL, "
                  "user_id INTEGER, "
                  "due_at REAL NOT NULL, "
                  "payload TEXT NOT NULL)")
    _conn.commit()
    return _conn


def _db():
    return _conn if _conn is not None else init()


def _add_job(job_queue, row_id, chat_id, seconds):
    return job_queue.run_once(_run, max(seconds, 0), data=row_id, chat_id=chat_id,
                              name=f"scheduled_action_{row_id}")


def schedule(job_queue, kind, seconds, chat_id, user_id=None, payload=None):
    """Execute the action 'kind' after 'seconds' seconds, also if the bot restarts in the meantime."""
    if kind not in _ACTIONS:
        raise ValueError(f"unknown scheduled action: {kind}")
    conn = _db()
    with conn:
        cursor = conn.execute("INSERT INTO scheduled_actions (kind, chat_id, user_id, due_at, payload) "
                              "VALUES (?, ?, ?, ?, ?)",
                              (kind, chat_id, user_id, time.time() + seconds, json.dumps(payload or {})))
    return _add_job(job_queue, cursor.lastrowid, chat_id, seconds)


def _delete(row_id):
    conn = _db()
    with conn:
        conn.execute("DELETE FROM scheduled_actions WHERE id = ?", (row_id,))


def cancel(job):
    """Cancel an action created by 'schedule' (nothing happens if it has already been executed)."""
    if job is None:
        return
    if not job.removed:
        job.schedule_removal()
    _delete(job.data)


async def _run(context):
    """Job callback: execute the action stored in the row 'context.job.data'."""
    row_id = context.job.data
    row = _db().execute("SELECT kind, chat_id, user_id, payload FROM scheduled_actions WHERE id = ?",
                        (row_id,)).fetchone()
    if row is None:
        return  # cancelled in the meantime
    kind, chat_id, user_id, payload = row
    try:
        await _ACTIONS[kind][0](context, chat_id, user_id, json.loads(payload))
    finally:
        # executed once, also if it fails (the error is logged by the global error handler)
        _delete(row_id)


def restore(application, now=None):
    """Schedule again the actions found in the database (to be called once, before starting the bot).

    Returns the number of restored actions.
    """
    now = now if now is not None else time.time()
    rows = _db().execute("SELECT id, kind, chat_id, user_id, due_at, payload "
                         "FROM scheduled_actions ORDER BY due_at").fetchall()
    expired = 0
    restored = 0
    for row in rows:
        row_id, kind, chat_id, user_id, due_at, payload = row
        if kind not in _ACTIONS:
            logger.warning("scheduled action %s of unknown kind '%s' deleted", row_id, kind)
            _delete(row_id)
            continue
        if due_at <= now:
            seconds = STARTUP_DELAY + expired * STARTUP_SPACING
            expired += 1
        else:
            seconds = max(due_at - now, STARTUP_DELAY)
        job = _add_job(application.job_queue, row_id, chat_id, seconds)
        on_restore = _ACTIONS[kind][1]
        if on_restore is not None:
            on_restore(application, {'id': row_id, 'kind': kind, 'chat_id': chat_id, 'user_id': user_id,
                                     'due_at': due_at, 'payload': json.loads(payload)}, job)
        restored += 1
    if restored:
        logger.info("scheduled actions restored after restart: %s (%s already expired)", restored, expired)
    return restored
