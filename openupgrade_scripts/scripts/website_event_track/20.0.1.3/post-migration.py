# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # new publication date of the v20 published mixin: stamp the published
    # tracks, without it v20 handles them as never published
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE event_track SET published_date = create_date
        WHERE is_published AND published_date IS NULL
        """,
    )
    openupgrade.load_data(env, "website_event_track", "20.0.1.3/noupdate_changes.xml")
