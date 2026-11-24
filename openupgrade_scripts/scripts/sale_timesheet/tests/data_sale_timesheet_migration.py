env = locals().get("env")
product = env["product.product"].create(
    {
        "name": "OU v19 timesheet service",
        "type": "service",
        "invoice_policy": "delivery",
        "service_type": "timesheet",
        "service_tracking": "task_in_project",
        "uom_id": env.ref("uom.product_uom_hour").id,
        "list_price": 100.0,
    }
)
order = env["sale.order"].create(
    {
        "partner_id": env["res.partner"].create({"name": "OU v19 customer"}).id,
        "client_order_ref": "OU v19 timesheet order",
        "order_line": [(0, 0, {"product_id": product.id, "product_uom_qty": 10})],
    }
)
order.action_confirm()
task = order.order_line.task_id
employee = env["hr.employee"].create({"name": "OU v19 timesheet employee"})
Line = env["account.analytic.line"]
Line.create(
    {
        "name": "OU v19 invoiced timesheet",
        "project_id": task.project_id.id,
        "task_id": task.id,
        "employee_id": employee.id,
        "unit_amount": 2.0,
    }
)
order._create_invoices().action_post()
Line.create(
    {
        "name": "OU v19 open timesheet",
        "project_id": task.project_id.id,
        "task_id": task.id,
        "employee_id": employee.id,
        "unit_amount": 1.0,
    }
)
# saved favorites on the v19 fields: a grouping and a billing type filter
env["ir.filters"].create(
    [
        {
            "name": "OU v19 by invoice",
            "model_id": "account.analytic.line",
            "domain": "[]",
            "context": "{'group_by': ['timesheet_invoice_id']}",
        },
        {
            "name": "OU v19 billed on timesheets",
            "model_id": "account.analytic.line",
            "domain": "[('timesheet_invoice_type', '=', 'billable_time')]",
            "context": "{'group_by': ['timesheet_invoice_type']}",
        },
        {
            "name": "OU v19 billed, description not a billing type",
            "model_id": "account.analytic.line",
            "domain": "[('timesheet_invoice_type', 'in', ['billable_time', "
            "'non_billable']), ('name', '!=', 'non_billable')]",
        },
    ]
)
env.cr.commit()
