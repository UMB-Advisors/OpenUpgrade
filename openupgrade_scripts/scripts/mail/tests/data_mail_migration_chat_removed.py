from odoo import Command

env = locals().get("env")
admin_user = env.ref("base.user_admin")
admin = admin_user.partner_id
user = env["res.users"].create(
    {
        "name": "OpenUpgrade v20 removed chat user",
        "login": "openupgrade_v20_removed_chat_user",
        "group_ids": [Command.set([env.ref("base.group_user").id])],
    }
)
Partner = env["res.partner"]
loner = Partner.create({"name": "OpenUpgrade v20 removed chat loner"})
follower_a = Partner.create({"name": "OpenUpgrade v20 removed chat follower A"})
follower_b = Partner.create({"name": "OpenUpgrade v20 removed chat follower B"})
follower_c = Partner.create({"name": "OpenUpgrade v20 removed chat follower C"})


# created by admin, a member: a chat takes no third member
Channel = env["discuss.channel"].with_user(admin_user)


def chat(name, partner, idle_for):
    channel = Channel.create(
        {
            "name": name,
            "channel_type": "chat",
            "channel_member_ids": [
                Command.create({"partner_id": admin.id}),
                Command.create({"partner_id": partner.id}),
            ],
        }
    )
    env.cr.execute(
        "UPDATE discuss_channel SET last_interest_dt = now() - %s::interval "
        "WHERE id = %s",
        (idle_for, channel.id),
    )
    return channel


# three chats with the same members: the keeper is the most recently active one,
# the never-active one (NULL) comes last
keeper = chat("OpenUpgrade v20 removed chat keeper", user.partner_id, "0 days")
older = chat("OpenUpgrade v20 removed chat older", user.partner_id, "2 days")
idle = chat("OpenUpgrade v20 removed chat idle", user.partner_id, None)
# a chat with other members: not a duplicate, kept as is
chat("OpenUpgrade v20 removed chat single", loner, "3 days")
# a call in a duplicate chat
env["discuss.channel.rtc.session"].sudo().create(
    {"channel_member_id": older.channel_member_ids[:1].id}
)
# followers: A on the keeper and a duplicate (duplicate's row dropped), B on two
# duplicates (the first one merged keeps it), C on one duplicate (moved)
for channel, partner in (
    (keeper, follower_a),
    (older, follower_a),
    (older, follower_b),
    (idle, follower_b),
    (idle, follower_c),
):
    env.cr.execute(
        "INSERT INTO mail_followers (res_model, res_id, partner_id) "
        "VALUES ('discuss.channel', %s, %s)",
        (channel.id, partner.id),
    )
env["ir.model.data"].create(
    {
        "module": "__openupgrade_test__",
        "name": "removed_chat_older",
        "model": "discuss.channel",
        "res_id": older.id,
    }
)
env.flush_all()
# what removed_data.md is evaluated on: the source rows, stashed as json in one
# table so that no table name of the migrated schema is duplicated
env.cr.execute(
    """
    CREATE TABLE openupgrade_test_mail_chat_source AS
    SELECT 'discuss_channel' AS source_table, to_jsonb(t) AS source_row
    FROM (SELECT id, channel_type, last_interest_dt FROM discuss_channel) t
    UNION ALL
    SELECT 'discuss_channel_member', to_jsonb(t)
    FROM (SELECT id, channel_id, partner_id, guest_id FROM discuss_channel_member) t
    UNION ALL
    SELECT 'discuss_channel_rtc_session', to_jsonb(t)
    FROM (SELECT id, channel_id, channel_member_id
        FROM discuss_channel_rtc_session) t
    UNION ALL
    SELECT 'mail_followers', to_jsonb(t)
    FROM (SELECT id, res_model, res_id, partner_id FROM mail_followers
        WHERE res_model = 'discuss.channel') t
    UNION ALL
    SELECT 'ir_model_data', to_jsonb(t)
    FROM (SELECT id, model, res_id FROM ir_model_data
        WHERE model = 'discuss.channel') t
    """
)
env.cr.commit()
