env = locals().get("env")
Equipment = env["maintenance.equipment"]
user = env["res.users"].create({"name": "OU v19 employee", "login": "ou_v19_employee"})
employee = env["hr.employee"].create({"name": "OU v19 employee", "user_id": user.id})
department = env["hr.department"].create(
    {"name": "OU v19 department", "manager_id": employee.id}
)
employee_equipment = Equipment.create(
    {
        "name": "OU v19 employee equipment",
        "equipment_assign_to": "employee",
        "employee_id": employee.id,
    }
)
department_equipment = Equipment.create(
    {
        "name": "OU v19 department equipment",
        "equipment_assign_to": "department",
        "department_id": department.id,
    }
)
other_equipment = Equipment.create(
    {"name": "OU v19 other equipment", "equipment_assign_to": "other"}
)
# past dates, after the assignment that sets today's date
employee_equipment.assign_date = "2021-03-04"
department_equipment.assign_date = "2022-05-06"
other_equipment.assign_date = "2023-07-08"
env.cr.commit()
