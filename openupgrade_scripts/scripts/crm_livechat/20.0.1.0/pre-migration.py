# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    """'Create Lead & Forward' steps become 'Create Lead' steps, followed by a
    'Forward to Operator' step that post-migration adds"""
    openupgrade.copy_columns(
        env.cr, {"chatbot_script_step": [("step_type", None, None)]}
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE chatbot_script_step SET step_type = 'create_lead'
        WHERE step_type = 'create_lead_and_forward'
        """,
    )
