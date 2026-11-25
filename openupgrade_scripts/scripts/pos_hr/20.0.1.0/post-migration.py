# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _pos_config_employee_roles(env):
    """The basic/advanced/minimal employee lists become cashier/manager/
    restrictive (supervised is new). 19.0 gives an employee the manager role
    before the minimal one before the cashier one, and lets every employee of
    the company log in as cashier when the basic list is empty; 20.0 only lets
    listed employees in and expects one list per employee. 19.0 also let the
    employee of the user who opened the session in as cashier, which 20.0 loads
    with no role: list them as cashier for the sessions still open (not rescue
    sessions, which 19.0 skips when it picks the session's user)"""
    cr = env.cr
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO pos_hr_manager_employee_hr_employee (pos_config_id, hr_employee_id)
        SELECT pos_config_id, hr_employee_id FROM pos_hr_advanced_employee_hr_employee
        ON CONFLICT DO NOTHING
        """,
    )
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO pos_hr_restrictive_employee_hr_employee (
            pos_config_id, hr_employee_id
        )
        SELECT pos_config_id, hr_employee_id FROM pos_hr_minimal_employee_hr_employee
        EXCEPT
        SELECT pos_config_id, hr_employee_id FROM pos_hr_manager_employee_hr_employee
        ON CONFLICT DO NOTHING
        """,
    )
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO pos_hr_cashier_employee_hr_employee (pos_config_id, hr_employee_id)
        (
            SELECT pos_config_id, hr_employee_id
            FROM pos_hr_basic_employee_hr_employee
            UNION
            SELECT config.id, employee.id
            FROM pos_config config
            JOIN hr_employee employee
                ON employee.company_id = config.company_id AND employee.active
            WHERE config.module_pos_hr AND NOT EXISTS (
                SELECT FROM pos_hr_basic_employee_hr_employee basic
                WHERE basic.pos_config_id = config.id
            )
            UNION
            SELECT config.id, employee.id
            FROM pos_session session
            JOIN pos_config config ON config.id = session.config_id
            JOIN hr_employee employee
                ON employee.user_id = session.user_id
                AND employee.company_id = config.company_id
                AND employee.active
            WHERE config.module_pos_hr AND session.state != 'closed'
                AND NOT COALESCE(session.rescue, FALSE)
        )
        EXCEPT
        SELECT pos_config_id, hr_employee_id FROM pos_hr_manager_employee_hr_employee
        EXCEPT
        SELECT pos_config_id, hr_employee_id
        FROM pos_hr_restrictive_employee_hr_employee
        ON CONFLICT DO NOTHING
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    _pos_config_employee_roles(env)
