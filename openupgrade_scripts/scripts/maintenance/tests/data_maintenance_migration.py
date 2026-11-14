import base64

env = locals().get("env")
Request = env["maintenance.request"]
stages = env["maintenance.stage"].search([])
admin = env.ref("base.user_admin")
technician = env["res.users"].create(
    {"name": "OU v19 technician", "login": "ou_v19_technician"}
)
# every (archived, done stage, kanban state) combination
for archive in (False, True):
    for stage in (
        stages.filtered(lambda s: not s.done)[:1],
        stages.filtered("done")[:1],
    ):
        for kanban_state in ("normal", "blocked", "done"):
            name = f"OU v19 request {int(archive)} {int(stage.done)} {kanban_state}"
            Request.create({"name": name}).write(
                {
                    "stage_id": stage.id,
                    "kanban_state": kanban_state,
                    "archive": archive,
                    "user_id": technician.id,
                }
            )
# a technician that is not the equipment's, and a request without one
equipment = env["maintenance.equipment"].create(
    {"name": "OU v19 equipment", "technician_user_id": admin.id}
)
for name, user in [("other technician", technician), ("no technician", False)]:
    request = Request.create({"name": f"OU v19 {name}", "equipment_id": equipment.id})
    request.user_id = user
Request.create(
    {
        "name": "OU v19 slide instructions",
        "instruction_type": "google_slide",
        "instruction_google_slide": "https://docs.google.com/presentation/d/ou-v19",
        "instruction_text": "<p>OU v19 text</p>",
    }
)
Request.create(
    {
        "name": "OU v19 unsafe slide instructions",
        "instruction_type": "google_slide",
        "instruction_google_slide": " javascript:alert(1)",
    }
)
Request.create(
    {
        "name": "OU v19 pdf instructions",
        "instruction_type": "pdf",
        "instruction_pdf": base64.b64encode(b"%PDF-1.4 OU v19\n%%EOF\n"),
    }
)
env.cr.commit()
