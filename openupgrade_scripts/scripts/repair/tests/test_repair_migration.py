from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestRepairMigration(TransactionCase):
    def _repair(self, name):
        return self.env["repair.order"].search(
            [("product_id.name", "=", f"OU v19 {name} device")]
        )

    def _sale_order(self, name):
        return self.env["sale.order"].search(
            [("client_order_ref", "=", f"OU v19 {name}")]
        )

    def test_uom_kept(self):
        """the unit of the order is kept, not recomputed from the product"""
        self.assertEqual(
            self._repair("dozen").uom_id, self.env.ref("uom.product_uom_dozen")
        )

    def test_under_repair(self):
        """an order under repair is confirmed"""
        self.assertEqual(self._repair("started").state, "confirmed")

    def test_service_lines(self):
        """a service on the sale order of a repair order becomes its service line"""
        repair = self._repair("from repair")
        line = repair.repair_service_line_ids
        self.assertEqual(line.product_id.name, "OU v19 repair service")
        self.assertEqual(line.quantity, 2)
        self.assertEqual(line.uom_id, line.product_id.uom_id)
        self.assertEqual(line.sale_line_id.order_id, repair.sale_order_id)
        self.assertEqual(
            line.invoice_line_ids.move_id, repair.sale_order_id.invoice_ids
        )
        self.assertEqual(line.invoice_line_ids.quantity, 2)
        # the part stays a move, the sale order keeps its lines
        self.assertEqual(repair.move_ids.product_id.name, "OU v19 repair part")
        self.assertEqual(len(repair.sale_order_id.order_line), 2)
        # a sale order that created its repair order keeps its services
        self.assertFalse(
            self._sale_order("from sale").repair_order_ids.repair_service_line_ids
        )

    def test_invoices(self):
        """the invoices of the sale order of one repair order are its invoices"""
        for repair in (
            self._repair("from repair") | self._sale_order("from sale").repair_order_ids
        ):
            self.assertTrue(repair.invoice_ids)
            self.assertEqual(repair.invoice_ids, repair.sale_order_id.invoice_ids)
            self.assertEqual(repair.invoice_count, 1)
        # two repair orders of one sale order: the invoice belongs to neither
        repairs = self._sale_order("two repairs").repair_order_ids
        self.assertEqual(len(repairs), 2)
        self.assertFalse(repairs.invoice_ids)
        # one invoice for one repair order's sale order and the sale order of two
        repair = self._repair("grouped")
        repairs = self._sale_order("grouped two repairs").repair_order_ids
        self.assertEqual(len(repairs), 2)
        invoice = repair.sale_order_id.invoice_ids
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice, repairs.sale_order_id.invoice_ids)
        self.assertFalse(repair.invoice_ids)
        self.assertFalse(repairs.invoice_ids)
