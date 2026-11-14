env = locals().get("env")

# collaborators with full, limited and unset (NULL) limited_access
shared_project = env["project.project"].create(
    {
        "name": "OU project shared",
        "privacy_visibility": "portal",
    }
)
collaborators = env["project.collaborator"].create(
    [
        {
            "project_id": shared_project.id,
            "partner_id": env.ref("base.partner_demo_portal").id,
            "limited_access": False,
        },
        {
            "project_id": shared_project.id,
            "partner_id": env.ref("base.res_partner_2").id,
            "limited_access": True,
        },
        {
            "project_id": shared_project.id,
            "partner_id": env.ref("base.res_partner_3").id,
        },
    ]
)
env.cr.execute(
    "UPDATE project_collaborator SET limited_access = NULL WHERE id = %s",
    (collaborators[2].id,),
)

# private project visible to an internal follower
private_project = env["project.project"].create(
    {
        "name": "OU project private",
        "privacy_visibility": "followers",
    }
)
private_project.message_subscribe(partner_ids=env.ref("base.partner_demo").ids)

# removed fields: stage colors and cc addresses
task_type = env["project.task.type"].create({"name": "OU project stage", "color": 5})
project_stage = env["project.project.stage"].create(
    {"name": "OU project project stage", "color": 7}
)
env["project.task"].create(
    {
        "name": "OU project task with cc",
        "project_id": shared_project.id,
        "stage_id": task_type.id,
        "email_cc": "cc1@example.com, cc2@example.com",
    }
)
env["project.update"].create(
    {
        "name": "OU project update with cc",
        "project_id": shared_project.id,
        "status": "on_track",
        "email_cc": "cc3@example.com",
    }
)


def track_stages(record, changes):
    """log stage changes (old stage, new stage, date) as v19 tracked them"""
    stage_field = env["ir.model.fields"]._get(record._name, "stage_id")
    for old_stage, new_stage, date in changes:
        message = record.message_post(body="stage changed")
        tracking = env["mail.tracking.value"].create(
            {
                "mail_message_id": message.id,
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
            "UPDATE mail_message SET date = %s WHERE id = %s", (date, message.id)
        )


# a project created on 2019-12-31 in its first stage, moved on 2020-01-02
initial_stage = env["project.project.stage"].create(
    {"name": "OU project project stage initial"}
)
private_project.with_context(tracking_disable=True).stage_id = project_stage
track_stages(private_project, [(initial_stage, project_stage, "2020-01-02 03:04:05")])
env.cr.execute(
    "UPDATE project_project SET create_date = %s WHERE id = %s",
    ("2019-12-31 00:00:00", private_project.id),
)
env.cr.execute(
    "UPDATE project_project SET create_date = '2019-01-02 03:04:05' WHERE id = %s",
    (shared_project.id,),
)

# a task created on 2020-01-01 in A, then B after 120.5 minutes, back to A a
# day later and C 30.5 minutes after that: 151 minutes in A
stage_a, stage_b, stage_c = env["project.task.type"].create(
    [{"name": f"OU project duration stage {name}"} for name in "ABC"]
)
duration_task = (
    env["project.task"]
    .with_context(tracking_disable=True)
    .create(
        {
            "name": "OU project task with stage history",
            "project_id": shared_project.id,
            "stage_id": stage_c.id,
        }
    )
)
track_stages(
    duration_task,
    [
        (stage_a, stage_b, "2020-01-01 02:00:30"),
        (stage_b, stage_a, "2020-01-02 02:00:30"),
        (stage_a, stage_c, "2020-01-02 02:31:00"),
    ],
)
env.cr.execute(
    "UPDATE project_task SET create_date = '2020-01-01 00:00:00' WHERE id = %s",
    (duration_task.id,),
)

# portal access to a shared project: a limited collaborator and a follower
# who is not a collaborator, both following one task, and an outsider
access_project = env["project.project"].create(
    {"name": "OU project sharing access", "privacy_visibility": "portal"}
)
limited_user, follower_user, outsider_user = (
    env["res.users"]
    .with_context(no_reset_password=True)
    .create(
        [
            {
                "name": f"OU project portal {name}",
                "login": f"ou_project_portal_{name}",
                "group_ids": [(6, 0, env.ref("base.group_portal").ids)],
            }
            for name in ("limited", "follower", "outsider")
        ]
    )
)
followed_task, other_task = env["project.task"].create(
    [
        {"name": "OU project followed task", "project_id": access_project.id},
        {"name": "OU project other task", "project_id": access_project.id},
    ]
)
env["project.collaborator"].create(
    {
        "project_id": access_project.id,
        "partner_id": limited_user.partner_id.id,
        "limited_access": True,
    }
)
followed_task.message_subscribe(
    partner_ids=(limited_user | follower_user).partner_id.ids
)
access_project.message_subscribe(partner_ids=follower_user.partner_id.ids)

env.cr.commit()
