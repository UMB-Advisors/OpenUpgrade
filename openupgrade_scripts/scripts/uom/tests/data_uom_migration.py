env = locals().get("env")
# a saved filter on the units action and a custom view inheriting the form view
env["ir.filters"].create(
    {
        "name": "OU v19 uom filter",
        "model_id": "uom.uom",
        "action_id": env.ref("uom.product_uom_form_action").id,
    }
)
env["ir.ui.view"].create(
    {
        "name": "OU v19 uom form customisation",
        "model": "uom.uom",
        "inherit_id": env.ref("uom.product_uom_form_view").id,
        "arch": '<field name="name" position="after"><field name="active"/></field>',
    }
)
env.cr.commit()
