# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _published_date(env):
    """New publication date of the v20 published mixin: stamp the published
    courses and tag groups. Without it v20 handles them as never published,
    and publishing them again runs the first publication actions"""
    for table in ("slide_channel", "slide_channel_tag_group"):
        openupgrade.logged_query(
            env.cr,
            f"""
            UPDATE {table} SET published_date = create_date
            WHERE is_published AND published_date IS NULL
            """,
        )


@openupgrade.migrate()
def migrate(env, version):
    _published_date(env)
    openupgrade.load_data(env, "website_slides", "20.0.2.7/noupdate_changes_work.xml")
    # the v19 invitation layout, which the mail templates no longer use
    openupgrade.delete_records_safely_by_xml_id(
        env, ["website_slides.mail_notification_channel_invite"]
    )
