# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def res_company_security_lead(env):
    """
    security_lead (days of safety lead time) is an integer in v20. The ORM casts the
    float column, which rounds to the nearest integer; round fractional values up
    instead so that no delivery is promised earlier than in v19.
    """
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE res_company SET security_lead = CEIL(security_lead)
        WHERE security_lead <> TRUNC(security_lead)
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    res_company_security_lead(env)
