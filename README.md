# TelegramGroupManager
Bot for the management of Telegram groups

## Installation

Python 3.10 or newer is required.

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

To update the dependencies: `pip install -U -r requirements.txt`.

The guide for the group admins (in Italian), with the list of all the commands, is in
[admin_guide.md](admin_guide.md).

## Technical notes

* **Configuration:** `bot/config.py` in the repository is a template; the real values are kept
  in `bot/config_real.py` (ignored by git) and copied over `config.py` on the server.
* **Log files:** `bot/Nika.log` is rotated when it reaches 2 MB (`Nika.log.1`, `Nika.log.2`,
  ...); the last 10 rotated files are kept. `/log -all` sends all of them in a .zip file.
* **Database** (`bot/warning-database.db`, SQLite):
    * `warning_list`: warnings of the users, per group;
    * `users`: users seen in each group, used to resolve `@username` in `/ban`, `/kick` and
      `/unban` (users not seen for 12 months are deleted);
    * `scheduled_actions`: delayed actions (CAPTCHA timeouts, `/autoban`, `/autokick`, ban after
      3 warnings, deletion of the welcome message), restored at startup;
    * `probation`: users in the 24-hour trial period after the CAPTCHA.
* **Slow mode settings** are stored in `bot/slowmode.ini`.
* **Anonymous admins** are recognised because their messages are sent on behalf of the group
  (`sender_chat` equal to the chat). Commands answering to messages sent on behalf of a group
  or a channel are refused, because their author is a placeholder account.
