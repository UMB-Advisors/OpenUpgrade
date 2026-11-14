from odoo import fields

env = locals().get("env")
company = env.company
if not env["account.account"].search_count([("company_ids", "in", company.ids)]):
    env["account.chart.template"].try_loading(
        "generic_coa", company, install_demo=False
    )
journal = env["account.journal"].search(
    [("type", "=", "general"), ("company_id", "=", company.id)], limit=1
)
accounts = env["account.account"].search(
    [("company_ids", "in", company.ids), ("account_type", "=", "income")], limit=2
)


def entry(ref, date=None):
    return env["account.move"].create(
        {
            "ref": ref,
            "journal_id": journal.id,
            "date": date or fields.Date.context_today(company),
            "line_ids": [
                (0, 0, {"account_id": accounts[0].id, "debit": 10.0}),
                (0, 0, {"account_id": accounts[-1].id, "credit": 10.0}),
            ],
        }
    )


# stock valuation closings as v19 company._save_closing_id() records them
past = entry("OpenUpgrade v20 closing past", "2026-01-15")
today = entry("OpenUpgrade v20 closing today")
draft = entry("OpenUpgrade v20 closing draft")
# commit first: mail tracking skips records created in the same transaction
env.cr.commit()
(past + today).action_post()
env["ir.config_parameter"].sudo().set_param(
    f"{company.id}.stock_valuation_closing_ids",
    f"{past.id},{draft.id},2147483000,{today.id}",
)
env.cr.commit()
