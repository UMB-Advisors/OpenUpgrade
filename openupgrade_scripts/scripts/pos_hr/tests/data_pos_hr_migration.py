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
# a register with a basic list and a session still open, opened by a POS user
# who is in no list: 19.0 lets their employee in as cashier
seller = env["res.users"].create(
    {
        "name": "OU G3 session seller",
        "login": "ou_g3_session_seller",
        "group_ids": [(6, 0, env.ref("point_of_sale.group_pos_user").ids)],
    }
)
seller_employee = env["hr.employee"].create(
    {"name": "OU G3 session seller", "user_id": seller.id}
)
session_config = env["pos.config"].create(
    {
        "name": "OU G3 session register",
        "module_pos_hr": True,
        "basic_employee_ids": [(6, 0, employees[:1].ids)],
    }
)
env["pos.session"].create({"config_id": session_config.id, "user_id": seller.id})
# a rescue session on the same register, opened by another POS user in no list:
# 19.0 does not take its user as the session's user, so their employee stays out
rescuer = env["res.users"].create(
    {
        "name": "OU G3 rescue session user",
        "login": "ou_g3_rescue_session_user",
        "group_ids": [(6, 0, env.ref("point_of_sale.group_pos_user").ids)],
    }
)
rescuer_employee = env["hr.employee"].create(
    {"name": "OU G3 rescue session user", "user_id": rescuer.id}
)
env["pos.session"].create(
    {"config_id": session_config.id, "user_id": rescuer.id, "rescue": True}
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
env.flush_all()
allowed = env["hr.employee"].search(session_config._employee_domain(seller.id))
for row in allowed._load_pos_data_read(allowed, session_config):
    if row["id"] == seller_employee.id:
        env.cr.execute(
            "CREATE TABLE ou_g3_pos_hr_session AS "
            "SELECT %s AS config_id, %s AS employee_id, %s::varchar AS role",
            (session_config.id, row["id"], row["_role"]),
        )
env.cr.execute(
    "CREATE TABLE ou_g3_pos_hr_rescue AS SELECT %s AS config_id, %s AS employee_id",
    (session_config.id, rescuer_employee.id),
)
env.cr.commit()
