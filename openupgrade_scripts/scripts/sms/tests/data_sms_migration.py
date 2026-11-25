from odoo import fields

env = locals().get("env")
partner = env["res.partner"].create({"name": "OU v19 sms partner"})
mailing = env["mailing.mailing"].create(
    {
        "subject": "OU v19 sms mailing",
        "mailing_type": "sms",
        "body_plaintext": "OU v19",
        "mailing_model_id": env.ref("base.model_res_partner").id,
    }
)
env["sms.sms"].create(
    [
        {"number": "+15555550101", "body": "OU v19 alert", "state": "outgoing"},
        {
            "number": "+15555550102",
            "body": "OU v19 marketing",
            "state": "outgoing",
            "mailing_id": mailing.id,
        },
    ]
)
env["mail.scheduled.message"].create(
    {
        "model": "res.partner",
        "res_id": partner.id,
        "author_id": env.user.partner_id.id,
        "subject": "OU v19 scheduled",
        "body": "<p>OU v19</p>",
        "scheduled_date": fields.Datetime.add(fields.Datetime.now(), days=30),
    }
)
env.cr.commit()
