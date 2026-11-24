from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestLunchMigration(TransactionCase):
    def test_supplier_time(self):
        suppliers = self.env["lunch.supplier"].search(
            [("name", "=like", "OU v19 supplier %")]
        )
        self.assertEqual(
            {supplier.name: supplier.automatic_email_time for supplier in suppliers},
            {
                "OU v19 supplier 1.5 pm": 13.5,
                "OU v19 supplier 12 pm": 24.0,
                "OU v19 supplier 12 am": 12.0,
                "OU v19 supplier 9 am": 9.0,
            },
        )

    def test_alert_time(self):
        alerts = self.env["lunch.alert"].search([("name", "=like", "OU v19 alert %")])
        self.assertEqual(
            {alert.name: alert.notification_time for alert in alerts},
            {"OU v19 alert 2 pm": 14.0, "OU v19 alert 10 am": 10.0},
        )

    def test_create_without_moment(self):
        """the kept moment columns were required"""
        partner = self.env["res.partner"].create({"name": "OU v20 lunch vendor"})
        supplier = self.env["lunch.supplier"].create(
            {"partner_id": partner.id, "automatic_email_time": 18.5}
        )
        alert = self.env["lunch.alert"].create(
            {
                "name": "OU v20 alert",
                "message": "<p>OU v20</p>",
                "notification_time": 20.0,
            }
        )
        supplier.flush_recordset()
        alert.flush_recordset()
        self.assertEqual(supplier.automatic_email_time, 18.5)
