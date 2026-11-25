env = locals().get("env")
env["account.analytic.distribution.model"].create({"analytic_distribution": False})
# a sub-plan of the project plan, which keeps its v19 default name
env["account.analytic.plan"].create(
    {
        "name": "OU v19 sub-plan",
        "parent_id": env.ref("analytic.analytic_plan_projects").id,
    }
)
env.cr.commit()
