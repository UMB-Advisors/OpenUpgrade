# Runs on 19.0 with payment_demo, payment_stripe, payment_custom and account_payment
# installed; ids and references the 20.0 tests need are kept in ir.config_parameter.
env = locals().get("env")
ICP = env["ir.config_parameter"]


def keep(key, value):
    ICP.set_param(f"openupgrade_payment_test.{key}", str(value))


demo = env.ref("payment.payment_provider_demo")
stripe = env.ref("payment.payment_provider_stripe")
transfer = env.ref("payment.payment_provider_transfer")
card = env.ref("payment.payment_method_card")
visa = env.ref("payment.payment_method_visa")
paypal = env.ref("payment.payment_method_paypal")
adyen = env.ref("payment.payment_provider_adyen")
if demo.module_state == stripe.module_state == "installed":
    # v19 state -> v20 is_live/active, set without the ORM's key checks
    env.cr.execute(
        "UPDATE payment_provider SET state = %s WHERE id = %s", ("enabled", transfer.id)
    )
    env.cr.execute(
        "UPDATE payment_provider SET state = %s WHERE id = %s", ("test", demo.id)
    )
    env.cr.execute(
        "UPDATE payment_provider SET state = %s WHERE id = %s", ("disabled", stripe.id)
    )
    # card and paypal are offered (active), so archiving rows kept only for
    # history is visible
    env.cr.execute(
        "UPDATE payment_method SET active = TRUE WHERE id IN %s",
        ((card.id, paypal.id),),
    )
    # card is shared by stripe (data) and demo
    demo.payment_method_ids = [(4, card.id)]
    # a second company with its own wire transfer provider sharing the method
    company2 = env["res.company"].create({"name": "OpenUpgrade payment company"})
    transfer2 = transfer.copy({"company_id": company2.id})
    transfer2.payment_method_ids = [
        (6, 0, env.ref("payment_custom.payment_method_wire_transfer").ids)
    ]
    transfer.action_recompute_pending_msg()
    transfer2.pending_msg = "<p>Our own instructions</p>"
    keep("transfer2", transfer2.id)
    # a hand-made duplicate of card (v19 has no unique code) and an archived
    # hand-made brand of card
    card_copy = card.copy({"name": "Card copy"})
    keep("card_copy", card_copy.id)
    env["ir.model.data"].create(
        {
            "module": "__export__",
            "name": "openupgrade_card_copy",
            "model": "payment.method",
            "res_id": card_copy.id,
        }
    )
    env["payment.method"].create(
        {
            "name": "OpenUpgrade copy brand",
            "code": "ou_copy_brand",
            "primary_payment_method_id": card_copy.id,
            "active": False,
            "image": card.image,
        }
    )
    env["payment.method"].create(
        {
            "name": "OpenUpgrade brand",
            "code": "ou_brand",
            "primary_payment_method_id": card.id,
            "active": False,
            "image": card.image,
        }
    )
    keep("cron", env.ref("payment.cron_post_process_payment_tx").id)
    keep("card", card.id)
    partner = env["res.partner"].create({"name": "OpenUpgrade payment partner"})
    tokens = env["payment.token"].create(
        [
            {
                "provider_id": demo.id,
                "payment_method_id": visa.id,
                "partner_id": partner.id,
                "provider_ref": "ou-demo-visa",
                "payment_details": "4242",
            },
            {
                "provider_id": stripe.id,
                "payment_method_id": card.id,
                "partner_id": partner.id,
                "provider_ref": "ou-stripe-card",
                "payment_details": "1111",
            },
            {
                "provider_id": stripe.id,
                "payment_method_id": card_copy.id,
                "partner_id": partner.id,
                "provider_ref": "ou-stripe-card-copy",
                "payment_details": "2222",
            },
        ]
    )
    keep("tokens", ",".join(map(str, tokens.ids)))
    invoices = env["account.move"].create(
        [
            {
                "move_type": "out_invoice",
                "partner_id": partner.id,
                "invoice_line_ids": [
                    (0, 0, {"name": "OpenUpgrade payment line", "price_unit": price})
                ],
            }
            for price in (100.0, 250.0)
        ]
    )
    invoices.action_post()
    txs = env["payment.transaction"].create(
        [
            {
                "provider_id": provider.id,
                "payment_method_id": method.id,
                "token_id": token.id,
                "reference": reference,
                "amount": invoice.amount_total,
                "currency_id": invoice.currency_id.id,
                "partner_id": partner.id,
                "invoice_ids": [(6, 0, invoice.ids)],
            }
            for provider, method, token, reference, invoice in (
                (demo, card, env["payment.token"], "OU-PAY-DEMO-CARD", invoices[0]),
                (stripe, card, tokens[1], "OU-PAY-STRIPE-CARD", invoices[1]),
                # paypal is not linked to demo: the transaction alone keeps a row
                (demo, paypal, env["payment.token"], "OU-PAY-DEMO-PAYPAL", invoices[1]),
                # adyen's module is not installed: the old transaction keeps a row
                (adyen, card, env["payment.token"], "OU-PAY-ADYEN-CARD", invoices[0]),
            )
        ]
    )
    env.cr.execute(
        "UPDATE payment_transaction SET state = 'done' WHERE id IN %s",
        (tuple(txs.ids),),
    )
env.cr.commit()
