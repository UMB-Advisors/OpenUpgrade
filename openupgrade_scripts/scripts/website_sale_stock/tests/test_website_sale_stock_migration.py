from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestWebsiteSaleStockMigration(TransactionCase):
    def test_stock_notification(self):
        """a v19 back-in-stock subscription is kept for the website the cron used"""
        notification = self.env["product.stock.notification"].search(
            [("product_id.name", "=", "OpenUpgrade v20 back in stock")]
        )
        self.assertEqual(
            notification.partner_id.name, "OpenUpgrade v20 stock subscriber"
        )
        self.assertEqual(
            notification.website_id,
            self.env["website"].search([], order="sequence, id", limit=1),
        )

    def test_pickup_delivery_method(self):
        """a v19 pickup point address is tied to the carrier of its order"""
        pickup = self.env["res.partner"].search(
            [("name", "=", "OpenUpgrade v20 wss pickup point")]
        )
        order = self.env["sale.order"].search([("partner_shipping_id", "=", pickup.id)])
        self.assertTrue(order.carrier_id)
        self.assertEqual(pickup.pickup_delivery_method_id, order.carrier_id)

    def test_pickup_delivery_method_split(self):
        """orders sharing a v19 pickup address keep their own carrier on it"""
        customer = self.env["res.partner"].search(
            [("name", "=", "OpenUpgrade v20 wss shared customer")]
        )
        orders = self.env["sale.order"].search([("partner_id", "=", customer.id)])
        self.assertEqual(len(orders), 2)
        self.assertEqual(len(orders.partner_shipping_id), 2)
        for order in orders:
            address = order.partner_shipping_id
            self.assertEqual(address.pickup_delivery_method_id, order.carrier_id)
            self.assertEqual(order.picking_ids.partner_id, address)
            self.assertEqual(
                (address.street, address.parent_id), ("Vrijdagmarkt 1", customer)
            )
