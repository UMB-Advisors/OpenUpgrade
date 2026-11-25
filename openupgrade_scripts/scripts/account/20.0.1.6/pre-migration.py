# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# The stock valuation cron moved from stock_account to account. Its action and the
# cron itself are renamed by the 20.0.1.5 pre-migration; the server action the
# cron is built on (ir.cron _inherits ir.actions.server) has an xmlid of its own,
# which would stay in stock_account and be removed with it.
_renamed_xmlids = [
    (
        "stock_account.ir_cron_post_stock_valuation_ir_actions_server",
        "account.ir_cron_post_stock_valuation_ir_actions_server",
    ),
]


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_xmlids(env.cr, _renamed_xmlids)
