# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # 'inside' is gone: v20 offers every PDF product document for the quote, and
    # 'hidden' keeps the document off the customer portal like 'inside' did
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE product_document SET attached_on_sale = 'hidden'
        WHERE attached_on_sale = 'inside'
        """,
    )
