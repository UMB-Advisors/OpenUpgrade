from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestLinkTrackerMigration(TransactionCase):
    def test_utm_reference(self):
        """mailing links point utm_reference at their mailing"""
        if "mass_mailing_id" not in self.env["link.tracker"]._fields:
            self.skipTest("mass_mailing is not migrated in this run")
        links = self.env["link.tracker"].search([("title", "=like", "OU v19 %")])
        mailing_link = links.filtered("mass_mailing_id")
        self.assertEqual(len(links), 2)
        self.assertEqual(mailing_link.utm_reference, mailing_link.mass_mailing_id)
        self.assertFalse((links - mailing_link).utm_reference)
