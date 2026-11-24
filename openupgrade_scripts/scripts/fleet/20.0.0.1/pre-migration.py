# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_renamed_fields = [
    ("fleet.vehicle.log.services", "fleet_vehicle_log_services", "date", "date_from"),
]


def _fill_plan_to_change_vehicle(env):
    """
    v19 kept one flag per vehicle type and only showed and filtered on the one of the
    vehicle's own type, v20 has one flag. A flag of the other type was never visible,
    so it is not carried over. Saved filters and exports name the old flags: they
    name the new one, and the vehicle type conditions of v19's "Planned for Change"
    keep their meaning.
    """
    openupgrade.logged_query(
        env.cr, "ALTER TABLE fleet_vehicle ADD COLUMN plan_to_change_vehicle BOOLEAN"
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE fleet_vehicle vehicle
        SET plan_to_change_vehicle = CASE model.vehicle_type
            WHEN 'car' THEN COALESCE(vehicle.plan_to_change_car, FALSE)
            WHEN 'bike' THEN COALESCE(vehicle.plan_to_change_bike, FALSE)
            ELSE FALSE
        END
        FROM fleet_vehicle_model model
        WHERE model.id = vehicle.model_id
        """,
    )
    openupgrade.rename_field_references(
        env,
        [
            ("fleet.vehicle", "plan_to_change_car", "plan_to_change_vehicle"),
            ("fleet.vehicle", "plan_to_change_bike", "plan_to_change_vehicle"),
        ],
    )


def _keep_service_types_shared(env):
    """
    company_id is new and defaults to the current company, so the ORM would give every
    existing service type to the first company, and the new multi-company rule would
    hide it from the others. Create the column empty: existing types stay shared.
    """
    openupgrade.logged_query(
        env.cr, "ALTER TABLE fleet_service_type ADD COLUMN company_id INTEGER"
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_fields(env, _renamed_fields)
    _fill_plan_to_change_vehicle(env)
    _keep_service_types_shared(env)
