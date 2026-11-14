from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestSalePdfQuoteBuilderMigration(TransactionCase):
    def test_inside_documents(self):
        """'inside' documents are 'hidden' and still go into the quote"""
        self.env.cr.execute(
            "SELECT count(*) FROM product_document WHERE attached_on_sale = 'inside'"
        )
        self.assertEqual(self.env.cr.fetchone()[0], 0)
        document = self.env.ref("sale_pdf_quote_builder.consu_delivery_02_document")
        self.assertEqual(document.attached_on_sale, "hidden")
        line = (
            self.env["sale.order"]
            .search([("client_order_ref", "=", "OU v19 quote builder order")])
            .order_line
        )
        self.assertEqual(line.product_document_ids, document)
        self.assertIn(document, line.available_product_document_ids)
