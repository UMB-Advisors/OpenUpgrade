# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _comments(env):
    """forum.post is no longer a mail.thread: its comments, the messages v19
    showed on the website (website_message_ids), become forum.post.comment.
    Only the messages v19 showed to portal and public users: not internal and
    with a subtype that is not internal (mail.message _get_search_domain_share),
    because forum.post.comment has no internal flag. Internal notes stay
    mail.message only. v20 takes the author of a comment from create_uid: the
    user of the message author, else the user that created the message. The
    messages stay"""
    openupgrade.logged_query(
        env.cr,
        """
        INSERT INTO forum_post_comment (
            post_id, body, create_uid, create_date, write_uid, write_date
        )
        SELECT
            message.res_id,
            message.body,
            COALESCE(author_user.id, message.create_uid),
            message.date,
            COALESCE(message.write_uid, message.create_uid),
            COALESCE(message.write_date, message.date)
        FROM mail_message message
        JOIN forum_post post ON post.id = message.res_id
        JOIN mail_message_subtype subtype ON subtype.id = message.subtype_id
        LEFT JOIN LATERAL (
            SELECT users.id FROM res_users users
            WHERE users.partner_id = message.author_id
            ORDER BY users.active DESC, users.id
            LIMIT 1
        ) author_user ON TRUE
        WHERE message.model = 'forum.post'
            AND message.message_type IN ('email', 'comment', 'email_outgoing')
            AND NOT COALESCE(message.is_internal, FALSE)
            AND NOT COALESCE(subtype.internal, FALSE)
        ORDER BY message.id
        """,
    )


def _followers(env):
    """Followers of posts and tags are the new follower_ids"""
    for table, model in (
        ("forum_post_follower_rel", "forum.post"),
        ("forum_tag_follower_rel", "forum.tag"),
    ):
        source = model.replace(".", "_")
        openupgrade.logged_query(
            env.cr,
            f"""
            INSERT INTO {table} ({source}_id, res_partner_id)
            SELECT follower.res_id, follower.partner_id
            FROM mail_followers follower
            JOIN {source} record ON record.id = follower.res_id
            WHERE follower.res_model = %s AND follower.partner_id IS NOT NULL
            ON CONFLICT DO NOTHING
            """,
            (model,),
        )


def _write_date_content(env):
    """v19 posted 'Question Edited' on a question when its title or content
    changed: that is the new content date of questions. v19 posted 'Answer
    Edited' on the question too, so answers keep none"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE forum_post post SET write_date_content = edit.date
        FROM (
            SELECT message.res_id, MAX(message.date) AS date
            FROM mail_message message
            JOIN ir_model_data imd ON imd.res_id = message.subtype_id
                AND imd.model = 'mail.message.subtype'
                AND imd.module = 'website_forum' AND imd.name = 'mt_question_edit'
            WHERE message.model = 'forum.post'
            GROUP BY message.res_id
        ) edit
        WHERE edit.res_id = post.id AND post.parent_id IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    _comments(env)
    _followers(env)
    _write_date_content(env)
    openupgrade.load_data(env, "website_forum", "20.0.1.2/noupdate_changes.xml")
