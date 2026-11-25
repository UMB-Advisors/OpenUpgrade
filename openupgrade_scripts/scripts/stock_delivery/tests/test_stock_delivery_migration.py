from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestStockDeliveryMigration(TransactionCase):
    def _template(self, name):
        return self.env["product.template"].search([("name", "=", name)])

    def test_hs_code_country_of_origin(self):
        """template hs_code and country_of_origin are kept on every variant"""
        belgium = self.env.ref("base.be")
        single = self._template("OpenUpgrade v20 hs single")
        self.assertEqual(single.product_variant_ids.hs_code, "0901.21")
        self.assertEqual(single.product_variant_ids.country_of_origin, belgium)
        self.assertEqual(single.hs_code, "0901.21")
        multi = self._template("OpenUpgrade v20 hs multi")
        self.assertEqual(len(multi.product_variant_ids), 2)
        self.assertEqual(set(multi.product_variant_ids.mapped("hs_code")), {"6109.10"})
        self.assertEqual(multi.product_variant_ids.country_of_origin, belgium)

    def test_pickup_location_data(self):
        """the pickup point address gets the data of the order that created it"""
        pickup = self.env["res.partner"].search(
            [("name", "=", "OpenUpgrade v20 pickup point")]
        )
        self.assertEqual(pickup.pickup_location_data["id"], "OU20-PICKUP")

    def test_pickup_address_quotation(self):
        """a quotation's chosen pickup point gets its pickup address"""
        customer = self.env["res.partner"].search(
            [("name", "=", "OpenUpgrade v20 quotation customer")]
        )
        quotation = self.env["sale.order"].search([("partner_id", "=", customer.id)])
        address = quotation.partner_shipping_id
        self.assertNotEqual(address, customer)
        self.assertEqual(address.parent_id, customer)
        self.assertEqual(address.type, "delivery")
        self.assertEqual(
            (address.street, address.city, address.zip, address.country_id.code),
            ("Meir 1", "Antwerp", "2000", "BE"),
        )
        self.assertEqual(address.email, "quote@example.com")
        self.assertEqual(address.pickup_location_data["id"], "OU20-QUOTE")
        # repointed without recomputing the quotation
        self.assertEqual(str(quotation.amount_total), quotation.client_order_ref)

    def test_pickup_address_split(self):
        """orders sharing a v19 pickup address keep their own pickup point"""
        customer = self.env["res.partner"].search(
            [("name", "=", "OpenUpgrade v20 shared pickup customer")]
        )
        orders = self.env["sale.order"].search(
            [("partner_id", "=", customer.id)], order="id"
        )
        self.assertEqual(len(orders), 2)
        self.assertEqual(len(orders.partner_shipping_id), 2)
        for order, point_id in zip(
            orders, ("OU20-SHARED-1", "OU20-SHARED-2"), strict=True
        ):
            address = order.partner_shipping_id
            self.assertEqual(address.pickup_location_data["id"], point_id)
            self.assertEqual(order.picking_ids.partner_id, order.partner_shipping_id)
