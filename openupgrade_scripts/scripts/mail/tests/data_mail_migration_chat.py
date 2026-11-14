from odoo import Command

env = locals().get("env")
admin = env.ref("base.user_admin").partner_id
user = env["res.users"].create(
    {
        "name": "OpenUpgrade v20 chat user",
        "login": "openupgrade_v20_chat_user",
        "group_ids": [Command.set([env.ref("base.group_user").id])],
    }
)
env["res.partner"].create({"name": "OpenUpgrade v20 chat outsider"})
Channel = env["discuss.channel"].with_user(user)


def chat(name):
    return Channel.create(
        {
            "name": name,
            "channel_type": "chat",
            "channel_member_ids": [
                Command.create({"partner_id": admin.id}),
                Command.create({"partner_id": user.partner_id.id}),
            ],
        }
    )


older = chat("OpenUpgrade v20 chat older")
newer = chat("OpenUpgrade v20 chat newer")
older.message_post(body="OpenUpgrade v20 message in the older chat")
newer.message_post(body="OpenUpgrade v20 message in the newer chat")
env["ir.attachment"].create(
    {
        "name": "openupgrade_v20_chat_older.txt",
        "raw": b"older chat",
        "res_model": "discuss.channel",
        "res_id": older.id,
    }
)
env.cr.execute(
    "UPDATE discuss_channel SET last_interest_dt = now() - interval '1 day' "
    "WHERE id = %s",
    (older.id,),
)
env.cr.execute(
    "UPDATE discuss_channel SET last_interest_dt = now() WHERE id = %s", (newer.id,)
)
empty = chat("OpenUpgrade v20 chat without members")
env.cr.execute("DELETE FROM discuss_channel_member WHERE channel_id = %s", (empty.id,))
env.cr.commit()
