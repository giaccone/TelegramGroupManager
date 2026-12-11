# Available commands

## admin commands

| admin command                    | notes                                    |
|----------------------------------|------------------------------------------|
| `/autokick reason`               | answering to the user message (reason can be omitted) |
| `/autoban reason`                | answering to the user message (reason can be omitted) |
| `/ban reason`                    | answering to the user message (reason can be omitted)            |
| `/ban user_id reason`            | standalone message (reason can be omitted)                       |
| `/ban username reason`           | standalone message (reason can be omitted)                       |
| `/ban @mention reason`           | standalone message, user picked from the mention menu (reason can be omitted) |
| `/unban`                         | answering to the user message            |
| `/unban user_id`                 | standalone message                        |
| `/unban username`                | standalone message                        |
| `/unban @mention`                | standalone message, user picked from the mention menu |
| `/kick reason`                   | answering to the user message (reason can be omitted)            |
| `/kick user_id reason`           | standalone message (reason can be omitted)                       |
| `/kick username reason`          | standalone message (reason can be omitted)                       |
| `/kick @mention reason`          | standalone message, user picked from the mention menu (reason can be omitted) |
| `/warn reason`                   | answering to the user message (reason can be omitted)            |
| `/unwarn`                        | answering to the user message            |
| `/clearwarn`                     | answering to the user message            |
| `/warnlist`                      | users with warnings in this group (file sent in private chat) [3] |
| `/warnlist -all`                 | users with warnings in all the groups (file sent in private chat) |
| `/mute`                          | answering to the user message            |
| `/unmute`                        | answering to the user message            |
| `/pin`                           | answering to the message to be pinned    |
| `/slow flag n_mex seconds`       | read footnote [1]                        |
| `/say message`                   | standalone message or answering to a message                        |
| `/log`                           | current log file (file sent in private chat) [3] |
| `/log -err`                      | only warnings and errors of the current log file (private chat) |
| `/log -all`                      | all log files, current and rotated, in a .zip file (private chat) |


[0] how `ban`, `kick` and `unban` identify the user:
* answering to a message works with any kind of message (text, photo, sticker, ...)
* `username` can be written with or without `@`, case does not matter
* `username` works only for users seen by the bot in the same group (they joined or wrote after
  the users registry was introduced) and only if it is still their current username
* users without a username: answer to one of their messages, use their `user_id`, or pick them
  from the mention menu
* if the user cannot be identified safely, the bot replies with a short error message that
  deletes itself after a few seconds
* `unban` never removes from the group a user who is currently a member

[1] meaning of the `\slow` parameters:
* `flag`:
    * 0: deactivate
    * 1: activate
* `n_mex`: max allowed consecutive number of messages
* `seconds`: seconds muted if `n+1` consecutive messages are sent


[2] log files: `Nika.log` is rotated when it reaches 2 MB (`Nika.log.1`, `Nika.log.2`, ...);
the last 10 rotated files are kept.


[3] anonymous admins ("Remain anonymous" enabled): all the admin commands work, except
`/log` and `/warnlist`, which send a private file and need a visible admin. Messages
sent on behalf of the group or of a channel are not limited by slow mode.

[4] commands answering to a message (all except `/pin` and `/say`) are refused when the message
was sent on behalf of a group or a channel: its author is a placeholder account, not a user.


## user commands

These commands are not very useful. They are implemented only for completeness.

| user command                     | notes         |
|----------------------------------|---------------|
| `/start`                         |               |
| `/help`                          |               |
    
