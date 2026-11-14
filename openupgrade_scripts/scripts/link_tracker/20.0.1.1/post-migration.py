# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # mass_mailing's v19 column; v20 mailings write the mailing in utm_reference
    if openupgrade.column_exists(env.cr, "link_tracker", "mass_mailing_id"):
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE link_tracker
            SET utm_reference = 'mailing.mailing,' || mass_mailing_id
            WHERE mass_mailing_id IS NOT NULL AND utm_reference IS NULL
            """,
        )
