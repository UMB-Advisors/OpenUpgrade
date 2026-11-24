from datetime import date

from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestFleetMigration(TransactionCase):
    def test_plan_to_change_vehicle(self):
        expected = {
            "OU-CAR-PLAN": True,
            "OU-CAR-OTHER": False,
            "OU-BIKE-PLAN": True,
            "OU-BIKE-NONE": False,
        }
        vehicles = self.env["fleet.vehicle"].search(
            [("license_plate", "in", list(expected))]
        )
        self.assertEqual(
            {
                vehicle.license_plate: vehicle.plan_to_change_vehicle
                for vehicle in vehicles
            },
            expected,
        )

    def test_service_date(self):
        service = self.env["fleet.vehicle.log.services"].search(
            [("description", "=", "OU v19 service")]
        )
        self.assertEqual(service.date_from, date(2025, 3, 4))
        self.assertFalse(service.date_to)

    def test_service_type_stays_shared(self):
        service_type = self.env["fleet.service.type"].search(
            [("name", "=", "OU v19 service type")]
        )
        self.assertTrue(service_type)
        self.assertFalse(service_type.company_id)

    def test_activity_type_icon(self):
        self.assertEqual(
            self.env.ref("fleet.mail_act_fleet_contract_to_renew").icon,
            "directions_car",
        )
