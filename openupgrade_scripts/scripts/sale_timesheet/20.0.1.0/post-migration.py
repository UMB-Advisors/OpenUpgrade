# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _recompute_billable_type(env):
    """
    billable_type and category_report are new stored fields of sale_project, so the
    ORM computed them when sale_project was loaded, before this module's override for
    timesheets (lines with a project) existed. Recompute them for timesheets.
    """
    AnalyticLine = env["account.analytic.line"]
    env.cr.execute(
        "SELECT id FROM account_analytic_line WHERE project_id IS NOT NULL ORDER BY id"
    )
    ids = [row[0] for row in env.cr.fetchall()]
    for start in range(0, len(ids), 10000):
        lines = AnalyticLine.browse(ids[start : start + 10000])
        env.add_to_compute(AnalyticLine._fields["billable_type"], lines)
        env.add_to_compute(AnalyticLine._fields["category_report"], lines)
        lines.flush_recordset(["billable_type", "category_report"])
        env.invalidate_all()


@openupgrade.migrate()
def migrate(env, version):
    _recompute_billable_type(env)
    openupgrade.load_data(env, "sale_timesheet", "20.0.1.0/noupdate_changes_work.xml")
