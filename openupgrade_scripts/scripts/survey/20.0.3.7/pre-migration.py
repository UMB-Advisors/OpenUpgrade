# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    """v20 certification templates take the company colors instead of a fixed
    purple, blue or gold one; classic-1 is the v19 classic layout"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE survey_survey SET certification_report_layout = CASE
            WHEN certification_report_layout LIKE 'modern%%' THEN 'modern_company'
            ELSE 'classic-1_company'
        END
        WHERE certification_report_layout IN (
            'modern_purple', 'modern_blue', 'modern_gold',
            'classic_purple', 'classic_blue', 'classic_gold'
        )
        """,
    )
