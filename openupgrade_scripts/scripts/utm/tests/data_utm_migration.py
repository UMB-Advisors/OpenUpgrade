env = locals().get("env")
if not env.ref("crm_livechat.utm_source_livechat", raise_if_not_found=False):
    # as crm_livechat (not installed here) shipped it in v19
    source = env["utm.source"].create({"name": "Livechat"})
    env["ir.model.data"].create(
        {
            "module": "crm_livechat",
            "name": "utm_source_livechat",
            "model": "utm.source",
            "res_id": source.id,
            "noupdate": True,
        }
    )
env["utm.source"].create({"name": "Google"})
partner = env["res.partner"].create({"name": "OU v19 utm partner"})
env["sale.order"].create(
    {
        "partner_id": partner.id,
        "client_order_ref": "OU v19 utm order",
        "medium_id": env.ref("utm.utm_medium_television").id,
        "source_id": env.ref("utm.utm_source_search_engine").id,
    }
)
env.cr.commit()
