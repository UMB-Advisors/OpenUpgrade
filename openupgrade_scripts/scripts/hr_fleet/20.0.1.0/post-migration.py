# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _fleet_manager_to_on_demand(env):
    """
    v20 has no 'fleet_manager' responsible type and declares no ondelete for it, so
    the ORM leaves the value in place. v19 declared 'set default' for it, and the
    default is 'on_demand' (ask at launch).
    """
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE mail_activity_plan_template
        SET responsible_type = 'on_demand'
        WHERE responsible_type = 'fleet_manager'
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    _fleet_manager_to_on_demand(env)
    openupgrade.delete_records_safely_by_xml_id(env, ["hr_fleet.offboarding_fleet"])
