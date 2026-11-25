env = locals().get("env")
mailing = env["mailing.mailing"].create(
    {
        "subject": "OU v19 link mailing",
        "body_html": "<p>OU v19</p>",
        "mailing_model_id": env.ref("base.model_res_partner").id,
    }
)
env["link.tracker"].create(
    [
        {
            "url": "https://example.com/ou-v19-mailing",
            "title": "OU v19 mailing link",
            "mass_mailing_id": mailing.id,
        },
        {"url": "https://example.com/ou-v19-plain", "title": "OU v19 plain link"},
    ]
)
env.cr.commit()
