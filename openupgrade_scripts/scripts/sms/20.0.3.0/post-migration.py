# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def sms_sms_type(env):
    """v20 sends SMS of a mass mailing as 'marketing', every other one as 'alert'"""
    if openupgrade.column_exists(env.cr, "sms_sms", "mailing_id"):
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE sms_sms SET sms_type = 'marketing'
            WHERE sms_type IS NULL AND mailing_id IS NOT NULL
            """,
        )
    openupgrade.logged_query(
        env.cr, "UPDATE sms_sms SET sms_type = 'alert' WHERE sms_type IS NULL"
    )


@openupgrade.migrate()
def migrate(env, version):
    sms_sms_type(env)
