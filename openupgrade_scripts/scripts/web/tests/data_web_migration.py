env = locals().get("env")
main_company = env.ref("base.main_company")
main_company.external_report_layout_id = env.ref("web.external_layout_striped")
for name, layout in (
    ("OU v19 bold layout", "web.external_layout_bold"),
    ("OU v19 wave layout", "web.external_layout_wave"),
):
    env["res.company"].create(
        {"name": name, "external_report_layout_id": env.ref(layout).id}
    )
env.cr.commit()
