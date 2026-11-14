env = locals().get("env")

# a paused and an active member of a sales team
team = env["crm.team"].create({"name": "OU crm team"})
env["crm.team.member"].create(
    [
        {
            "crm_team_id": team.id,
            "user_id": env.ref("base.user_admin").id,
            "assignment_optout": True,
            "assignment_max": 45,
        },
        {
            "crm_team_id": team.id,
            "user_id": env.ref("base.user_demo").id,
            "assignment_optout": False,
            "assignment_max": 20,
        },
    ]
)

# active members at the boundaries of the v20 assignment rules: capacity 0,
# the v20 'unlimited' threshold and the v19 default, pause flag left unset
env["crm.team.member"].create(
    [
        {
            "crm_team_id": team.id,
            "user_id": env["res.users"]
            .create({"name": f"OU crm member {max_}", "login": f"ou_crm_{max_}"})
            .id,
            "assignment_max": max_,
        }
        for max_ in (0, 30000, 30)
    ]
)

# removed fields: stage color and lead cc addresses
env["crm.stage"].create({"name": "OU crm stage", "color": 7})
env["crm.lead"].create(
    {
        "name": "OU crm lead with cc",
        "email_cc": "cc1@example.com, cc2@example.com",
    }
)

stage_new, stage_qualified, stage_proposition = (
    env.ref("crm.stage_lead1"),
    env.ref("crm.stage_lead2"),
    env.ref("crm.stage_lead3"),
)
stage_field = env["ir.model.fields"]._get("crm.lead", "stage_id")


def _lead_with_history(name, changes):
    """a lead created on 2020-01-01, a stage tracking per (old, new, date)"""
    lead = env["crm.lead"].create(
        {
            "name": name,
            "type": "opportunity",
            "team_id": team.id,
            "stage_id": changes[-1][1].id,
        }
    )
    for old_stage, new_stage, date in changes:
        tracking = env["mail.tracking.value"].create(
            {
                "mail_message_id": lead.message_post(body="stage").id,
                "field_id": stage_field.id,
                "old_value_integer": old_stage.id,
                "old_value_char": old_stage.name,
                "new_value_integer": new_stage.id,
                "new_value_char": new_stage.name,
            }
        )
        env.flush_all()
        env.cr.execute(
            "UPDATE mail_tracking_value SET create_date = %s WHERE id = %s",
            (date, tracking.id),
        )
    env.cr.execute(
        "UPDATE crm_lead SET create_date = '2020-01-01 00:00:00' WHERE id = %s",
        (lead.id,),
    )


# created in New, 2 hours later Qualified, 1 day later Proposition
_lead_with_history(
    "OU crm lead with stage history",
    [
        (stage_new, stage_qualified, "2020-01-01 02:00:00"),
        (stage_qualified, stage_proposition, "2020-01-02 02:00:00"),
    ],
)
# visits New and Qualified twice, 90 and 100 seconds each time, then Proposition
_lead_with_history(
    "OU crm lead with stage revisits",
    [
        (stage_new, stage_qualified, "2020-01-01 00:01:30"),
        (stage_qualified, stage_new, "2020-01-01 00:03:10"),
        (stage_new, stage_qualified, "2020-01-01 00:04:40"),
        (stage_qualified, stage_proposition, "2020-01-01 00:06:20"),
    ],
)

env.cr.commit()
