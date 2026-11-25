from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestUtmMigration(TransactionCase):
    def test_livechat_source(self):
        """crm_livechat's source is utm's now, no second one"""
        sources = self.env["utm.source"].search([("name", "=like", "Livechat%")])
        self.assertEqual(sources.mapped("name"), ["Livechat"])
        self.assertEqual(self.env.ref("utm.utm_source_livechat"), sources)

    def test_existing_name_reused(self):
        """a v19 source named like a new data record becomes that record"""
        sources = self.env["utm.source"].search([("name", "=like", "Google%")])
        self.assertEqual(sources.mapped("name"), ["Google"])
        self.assertEqual(self.env.ref("utm.utm_source_google"), sources)

    def test_removed_records(self):
        """removed media/sources go only when unused"""
        if "sale.order" not in self.env:
            self.skipTest("sale is not migrated in this run")
        order = self.env["sale.order"].search(
            [("client_order_ref", "=", "OU v19 utm order")]
        )
        self.assertEqual(order.medium_id, self.env.ref("utm.utm_medium_television"))
        self.assertEqual(order.source_id, self.env.ref("utm.utm_source_search_engine"))
        self.assertFalse(
            self.env.ref("utm.utm_medium_google_adwords", raise_if_not_found=False)
        )
        self.assertFalse(
            self.env["utm.medium"].search([("name", "=", "Google Adwords")])
        )

    def test_source_mailing_renamed(self):
        self.assertEqual(self.env.ref("utm.utm_source_mailing").name, "Mass Mailing")
