# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _completion_date(env):
    """New stored compute: the ORM would date every completed course of the
    database at the upgrade. Use the last completed content of the member, or
    the last write of the membership"""
    openupgrade.logged_query(
        env.cr,
        """
        ALTER TABLE slide_channel_partner
        ADD COLUMN IF NOT EXISTS completion_date timestamp
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE slide_channel_partner member
        SET completion_date = COALESCE(
            (
                SELECT MAX(slide_partner.write_date)
                FROM slide_slide_partner slide_partner
                JOIN slide_slide slide ON slide.id = slide_partner.slide_id
                WHERE slide.channel_id = member.channel_id
                    AND slide_partner.partner_id = member.partner_id
                    AND slide_partner.completed
            ),
            member.write_date,
            member.create_date
        )
        WHERE member.member_status = 'completed'
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_fields(
        env, [("slide.slide", "slide_slide", "date_published", "published_date")]
    )
    _completion_date(env)
