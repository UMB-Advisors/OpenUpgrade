from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestSmsMigration(TransactionCase):
    def test_sms_type(self):
        sms = self.env["sms.sms"].search([("body", "=like", "OU v19 %")])
        self.assertEqual(
            {s.body: s.sms_type for s in sms},
            {"OU v19 alert": "alert", "OU v19 marketing": "marketing"},
        )

    def test_scheduled_message_send_method(self):
        """the new required send_method is 'email' on v19 scheduled messages"""
        message = self.env["mail.scheduled.message"].search(
            [("subject", "=", "OU v19 scheduled")]
        )
        self.assertEqual(message.send_method, "email")
