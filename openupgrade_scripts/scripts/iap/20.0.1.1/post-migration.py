# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def iap_account_balance_amount(env):
    """
    Fill the new iap.account#balance_amount from the v19 balance text ("<amount>
    <unit>"), so accounts don't show 0 credits (and a low balance warning) until
    their balance is next fetched from IAP
    """
    openupgrade.logged_query(
        env.cr,
        r"""
        UPDATE iap_account
        SET balance_amount =
            substring(balance FROM '^\s*(-?[0-9]+(?:\.[0-9]+)?)')::float
        WHERE balance ~ '^\s*-?[0-9]+(\.[0-9]+)?'
        AND (balance_amount IS NULL OR balance_amount = 0)
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    if openupgrade.column_exists(env.cr, "iap_account", "balance"):
        iap_account_balance_amount(env)
