# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # rename the plan only while it still has its v19 name; noupdate_changes.xml is not
    # loaded, as that would also rename a plan the user renamed. Written through the
    # ORM so the stored complete_name of the plan and its sub-plans follows.
    plan = env.ref("analytic.analytic_plan_projects", raise_if_not_found=False)
    if plan and plan.with_context(lang="en_US").name == "Project":
        plan.with_context(lang="en_US").name = "Project Plan"
