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


def entry(ref):
    return env["account.move"].create(
        {
            "ref": ref,
            "journal_id": journal.id,
            "line_ids": [
                (0, 0, {"account_id": accounts[0].id, "debit": 10.0}),
                (0, 0, {"account_id": accounts[-1].id, "credit": 10.0}),
            ],
        }
    )


checked = entry("OpenUpgrade v20 review checked")
to_check = entry("OpenUpgrade v20 review to check")
entry("OpenUpgrade v20 review draft")
(checked + to_check).action_post()
env.cr.execute(
    "UPDATE account_move SET checked = (id = %s) WHERE id IN %s",
    (checked.id, (checked.id, to_check.id)),
)
env.cr.commit()
