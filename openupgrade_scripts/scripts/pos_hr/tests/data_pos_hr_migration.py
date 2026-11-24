env = locals().get("env")
employees = env["hr.employee"].search([("company_id", "=", env.company.id)], order="id")
open_config = env.ref("point_of_sale.pos_config_main")
listed_config = env["pos.config"].search(
    [("id", "!=", open_config.id)], order="id", limit=1
)
# no list: every employee of the company may log in, as cashier
open_config.write(
    {
        "module_pos_hr": True,
        "basic_employee_ids": [(5,)],
        "minimal_employee_ids": [(5,)],
    }
)
# overlapping lists: manager wins over minimal, minimal over basic
listed_config.write(
    {
        "module_pos_hr": True,
        "basic_employee_ids": [(6, 0, employees[0:3].ids)],
        "minimal_employee_ids": [(6, 0, employees[2:4].ids)],
        "advanced_employee_ids": [(4, employees[4].id)],
    }
)
env.flush_all()
env.cr.execute(
    "CREATE TABLE ou_g3_pos_hr (config_id int, employee_id int, role varchar)"
)
for config in open_config | listed_config:
    allowed = env["hr.employee"].search(config._employee_domain(env.uid))
    for row in allowed._load_pos_data_read(allowed, config):
        env.cr.execute(
            "INSERT INTO ou_g3_pos_hr VALUES (%s, %s, %s)",
            (config.id, row["id"], row["_role"]),
        )
env.cr.commit()
