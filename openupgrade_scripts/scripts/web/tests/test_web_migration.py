from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestWebMigration(TransactionCase):
    def _company(self, name):
        return self.env["res.company"].search([("name", "=", name)])

    def test_report_layout(self):
        """
        Companies on a layout removed in v20 get the standard layout with their old
        table style, the others keep their layout and get its table style
        """
        standard = self.env.ref("web.external_layout_standard")
        main_company = self.env.ref("base.main_company")
        self.assertEqual(main_company.external_report_layout_id, standard)
        self.assertEqual(main_company.report_tables_id, "striped")
        bold = self._company("OU v19 bold layout")
        self.assertEqual(bold.external_report_layout_id, standard)
        self.assertEqual(bold.report_tables_id, "bold")
        wave = self._company("OU v19 wave layout")
        self.assertEqual(
            wave.external_report_layout_id, self.env.ref("web.external_layout_wave")
        )
        self.assertEqual(wave.report_tables_id, "striped")
