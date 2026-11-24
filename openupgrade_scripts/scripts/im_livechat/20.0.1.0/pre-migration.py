# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _livechat_status(env):
    """v19 'waiting' (for the customer) went back to 'in_progress' on the
    visitor's next message; v20 dropped the state"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE discuss_channel SET livechat_status = 'in_progress'
        WHERE livechat_status = 'waiting'
        """,
    )


def _livechat_looking_for_help_since_dt(env):
    """New stored compute, required by a new CHECK on chats looking for help.
    The ORM would stamp the upgrade time; the last write of the channel is the
    best v19 trace of when it asked for help"""
    openupgrade.logged_query(
        env.cr,
        """
        ALTER TABLE discuss_channel
        ADD COLUMN IF NOT EXISTS livechat_looking_for_help_since_dt timestamp
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE discuss_channel
        SET livechat_looking_for_help_since_dt = COALESCE(write_date, create_date)
        WHERE livechat_status = 'need_help'
        """,
    )


def _livechat_rating(env):
    """discuss.channel is no longer a rating.mixin in im_livechat: the rating of
    a chat is the new selection livechat_rating. Take it from the last consumed
    rating (rating_last_value), with the v19 rating_text thresholds. The member
    history rating is computed from it by the ORM"""
    openupgrade.logged_query(
        env.cr,
        """
        ALTER TABLE discuss_channel
        ADD COLUMN IF NOT EXISTS livechat_rating varchar
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE discuss_channel
        SET livechat_rating = CASE
            WHEN rating_last_value >= 4 THEN '5'
            WHEN rating_last_value >= 3 THEN '3'
            ELSE '1'
        END
        WHERE channel_type = 'livechat' AND rating_last_value >= 1
        """,
    )


def _attach_utm_source_chatbot(env):
    """The new source is named 'Chatbot' and names are unique: reuse a v19
    source of that name instead of creating 'Chatbot [2]'"""
    env.cr.execute(
        """
        SELECT 1 FROM ir_model_data
        WHERE module = 'im_livechat' AND name = 'utm_source_chatbot'
        """
    )
    if env.cr.fetchone():
        return
    env.cr.execute("SELECT id FROM utm_source WHERE name = 'Chatbot'")
    row = env.cr.fetchone()
    if row:
        openupgrade.add_xmlid(
            env.cr, "im_livechat", "utm_source_chatbot", "utm.source", row[0]
        )


@openupgrade.migrate()
def migrate(env, version):
    _livechat_status(env)
    _livechat_looking_for_help_since_dt(env)
    _livechat_rating(env)
    _attach_utm_source_chatbot(env)
