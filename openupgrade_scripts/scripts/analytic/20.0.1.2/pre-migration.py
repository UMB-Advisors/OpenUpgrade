# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # analytic_distribution is required in v20. A model without a distribution has no
    # account, so _get_distribution never applies it; an empty one behaves the same.
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE account_analytic_distribution_model
        SET analytic_distribution = '{}'::jsonb
        WHERE analytic_distribution IS NULL
        """,
    )
