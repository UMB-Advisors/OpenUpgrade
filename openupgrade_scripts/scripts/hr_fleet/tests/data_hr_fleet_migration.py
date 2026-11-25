env = locals().get("env")
env["mail.activity.plan"].create(
    {
        "name": "OU v19 fleet plan",
        "res_model": "hr.employee",
        "template_ids": [
            (
                0,
                0,
                {
                    "summary": "OU v19 fleet manager step",
                    "responsible_type": "fleet_manager",
                    "activity_type_id": env.ref("mail.mail_activity_data_todo").id,
                },
            )
        ],
    }
)
env.cr.commit()
