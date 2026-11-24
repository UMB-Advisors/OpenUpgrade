# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade, openupgrade_merge_records


def fill_chat_member_indices(env):
    """
    v20 adds the stored discuss.channel#member_indices with a unique index over chats
    and a check that every chat has members. v19 allowed several chats between the
    same people and chats whose members are all gone, so computing the column fails
    on the unique index and aborts the migration. Fill it here the way
    _member_indices() computes it and merge the chats between the same people into
    the most recently active one, so no message is lost. They are not turned into
    groups: in v20 any member of a group can invite others, who would then read the
    private history. A chat without members becomes a group: nobody can invite there.

    Messages, attachments and followers of a merged-away chat move to the kept one, but
    its member rows are dropped, so their per-member state is lost: the last seen and
    fetched message, mute and notification settings, and pin state. The kept chat's
    member rows keep theirs.
    """
    openupgrade.add_columns(env, [("discuss.channel", "member_indices", "char")])
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE discuss_channel channel
        SET member_indices = members.indices
        FROM (
            SELECT channel_id,
                string_agg(token, ',' ORDER BY kind, record_id) AS indices
            FROM (
                SELECT DISTINCT channel_id, 0 AS kind, partner_id AS record_id,
                    'p' || partner_id AS token
                FROM discuss_channel_member WHERE partner_id IS NOT NULL
                UNION ALL
                SELECT DISTINCT channel_id, 1, guest_id, 'g' || guest_id
                FROM discuss_channel_member WHERE guest_id IS NOT NULL
            ) tokens
            GROUP BY channel_id
        ) members
        WHERE channel.id = members.channel_id AND channel.channel_type = 'chat'
        """,
    )
    env.cr.execute(
        """
        SELECT array_agg(id ORDER BY last_interest_dt DESC NULLS LAST, id DESC)
        FROM discuss_channel
        WHERE channel_type = 'chat' AND member_indices IS NOT NULL
        GROUP BY member_indices
        HAVING count(*) > 1
        """
    )
    duplicates = env.cr.fetchall()
    if duplicates:
        # the duplicates' members are the target's members: drop their rows, which
        # would otherwise clash with the target's on the unique index
        openupgrade.logged_query(
            env.cr,
            "DELETE FROM discuss_channel_member WHERE channel_id IN %s",
            (tuple(i for (ids,) in duplicates for i in ids[1:]),),
        )
    # mail's ir.model.fields rows get relation_model_field only when mail loads, so
    # let get_many2one_references() list mail.message and co. the v19 way. This sets
    # openupgradelib's module-wide version_info for the duration of the merge only; it
    # goes once get_many2one_references() handles this case on 20.0 (to be reported to
    # openupgradelib, together with the NULL model id column merge_models trips on)
    version_info = openupgrade.version_info
    openupgrade.version_info = (19,)
    try:
        for (ids,) in duplicates:
            openupgrade_merge_records.merge_records(
                env,
                "discuss.channel",
                ids[1:],
                ids[0],
                method="sql",
                model_table="discuss_channel",
            )
    finally:
        openupgrade.version_info = version_info
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE discuss_channel
        SET channel_type = 'group', member_indices = NULL
        WHERE channel_type = 'chat' AND coalesce(trim(member_indices), '') = ''
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    fill_chat_member_indices(env)
