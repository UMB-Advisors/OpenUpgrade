# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_renamed_columns = {
    "hr_resume_line": [("certificate_filename", None)],
}


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_columns(env.cr, _renamed_columns)
    # the SQL view of the removed certification report is left behind by the ORM
    openupgrade.logged_query(
        env.cr, "DROP VIEW IF EXISTS hr_employee_certification_report"
    )
