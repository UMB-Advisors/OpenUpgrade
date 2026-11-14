env = locals().get("env")
mailing = env["mailing.mailing"].create(
    {
        "subject": "OU v19 sale mailing",
        "body_html": "<p>OU v19</p>",
        "mailing_model_id": env.ref("base.model_res_partner").id,
    }
)
partner = env["res.partner"].create({"name": "OU v19 mailing customer"})
env["sale.order"].create(
    {
        "partner_id": partner.id,
        "client_order_ref": "OU v19 mailing order",
        "source_id": mailing.source_id.id,
        "order_line": [(0, 0, {"product_id": env.ref("product.product_product_4").id})],
    }
)
invoice = env["account.move"].create(
    {
        "move_type": "out_invoice",
        "partner_id": partner.id,
        "ref": "OU v19 mailing invoice",
        "source_id": mailing.source_id.id,
        "invoice_line_ids": [(0, 0, {"name": "OU v19 line", "price_unit": 250.0})],
    }
)
invoice.action_post()
exported = env["mailing.mailing"].create(
    {
        "subject": "OU v19 exported sale mailing",
        "body_html": "<p>OU v19</p>",
        "mailing_model_id": env.ref("base.model_res_partner").id,
    }
)
# an export of the source gives it an __export__ xmlid
exported.source_id._export_rows([["id"]])
env["sale.order"].create(
    {
        "partner_id": partner.id,
        "client_order_ref": "OU v19 exported mailing order",
        "source_id": exported.source_id.id,
    }
)
assert mailing.sale_quotation_count == 1, mailing.sale_quotation_count
assert mailing.sale_invoiced_amount, mailing.sale_invoiced_amount
env.cr.commit()
