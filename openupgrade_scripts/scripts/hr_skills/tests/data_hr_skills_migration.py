import base64

env = locals().get("env")

employee = env["hr.employee"].create({"name": "OU HRS E1"})

# resume lines with a certificate, with and without its file name
Line = env["hr.resume.line"]
Line.create(
    {
        "employee_id": employee.id,
        "name": "OU HRS course",
        "date_start": "2025-03-01",
        "certificate_file": base64.b64encode(b"%PDF-1.4 OU HRS first aid"),
        "certificate_filename": "ou-hrs-first-aid.pdf",
    }
)
Line.create(
    {
        "employee_id": employee.id,
        "name": "OU HRS course without name",
        "date_start": "2025-04-01",
        "certificate_file": base64.b64encode(b"%PDF-1.4 OU HRS unnamed"),
    }
)

# a certification skill, current and expired
skill_type = env["hr.skill.type"].create(
    {
        "name": "OU HRS certifications",
        "is_certification": True,
        "skill_ids": [(0, 0, {"name": "OU HRS first aid"})],
        "skill_level_ids": [
            (0, 0, {"name": "OU HRS basic", "level_progress": 50}),
            (0, 0, {"name": "OU HRS full", "level_progress": 100}),
        ],
    }
)
basic, full = skill_type.skill_level_ids.sorted("level_progress")
env["hr.employee.skill"].create(
    [
        {
            "employee_id": employee.id,
            "skill_type_id": skill_type.id,
            "skill_id": skill_type.skill_ids.id,
            "skill_level_id": level.id,
            "valid_from": valid_from,
            "valid_to": valid_to,
        }
        for level, valid_from, valid_to in [
            (basic, "2024-01-01", "2024-12-31"),
            (full, "2025-01-01", False),
        ]
    ]
)

# activities of the certification type of hr_skills, an open one and a done one
upload_type = env.ref("hr_skills.mail_activity_data_upload_certification")
employee.activity_schedule(
    activity_type_id=upload_type.id, summary="OU HRS open", user_id=env.uid
)
employee.activity_schedule(
    activity_type_id=upload_type.id, summary="OU HRS done", user_id=env.uid
).action_feedback(feedback="OU HRS uploaded")
# a default on the type, for a user of its own not to change the other activities
default_user = env["res.users"].create(
    {"name": "OU HRS default", "login": "ou_hrs_default"}
)
env["ir.default"].set(
    "mail.activity", "activity_type_id", upload_type.id, user_id=default_user.id
)
env.cr.commit()
