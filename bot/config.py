# Token (from @BotFather)
TOKEN = 'TOKEN'

# group information (all the keys below are used by the code)
# * admin: private group of the admins (@admin reports, failed bans)
# * log: group/channel for the bot notices (new/lost users summary, errors)
# * pixel, macos, foss: active groups (custom welcome message)
# * modding, watch: inactive groups (welcome message with links to the active ones)
# * test: group used to test the bot
group = {'admin': {'id': -100000000001},
         'log': {'id': -100000000002},
         'pixel': {'id': -100000000003, 'main_topic': 654321},
         'macos': {'id': -100000000004},
         'foss': {'id': -100000000005},
         'modding': {'id': -100000000006},
         'watch': {'id': -100000000007},
         'test': {'id': -100000000008}}

# groups in privacy mode: the welcome message is deleted after 'delete_after' hours
enabled_privacy_group = [group['pixel']['id']]
delete_after = 10  # hours

# link to the rules (shown in the welcome message)
url_rules = "https://example.com/put-the-link-to-the-rules-here"

# the bot leaves any group not listed in 'group'
allowed_group = []
for item in group.items():
    allowed_group.append(item[1]['id'])
