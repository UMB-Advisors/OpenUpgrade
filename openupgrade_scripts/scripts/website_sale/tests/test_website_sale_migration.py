import json

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestWebsiteSaleMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.ids = json.loads(
            self.env["ir.config_parameter"]
            .sudo()
            .search([("key", "=", "openupgrade.test.website_sale")])
            .value
        )
        self.website = self.env.ref("base.default_website")
        self.Template = self.env["product.template"].with_context(active_test=False)

    def test_base_unit(self):
        """website.base.unit is product.base.unit with the same rows and xmlids"""
        unit = self.env["product.base.unit"].search([("name", "=", "OU unit")])
        self.assertEqual(len(unit), 1)
        product = self.Template.search([("name", "=", "OU unit product")])
        self.assertEqual(product.base_unit_id, unit)
        self.assertEqual(product.product_variant_id.base_unit_count, 2)
        field = self.env["ir.model.fields"]._get("product.template", "base_unit_id")
        self.assertEqual(field.relation, "product.base.unit")
        model = self.env.ref("product.model_product_base_unit")
        self.assertEqual(model.id, self.ids["website_sale.model_website_base_unit"])
        group = self.env.ref("product.group_show_uom_price")
        self.assertEqual(group.id, self.ids["website_sale.group_show_uom_price"])
        self.assertIn(
            group,
            self.env["res.users"].search([("login", "=", "ou_uom_user")]).group_ids,
        )
        self.assertEqual(
            self.env.ref("product.base_unit_action").id,
            self.ids["website_sale.base_unit_action"],
        )
        self.assertFalse(
            self.env["ir.model.data"].search(
                [
                    ("module", "=", "website_sale"),
                    ("model", "in", ["ir.model", "ir.model.fields"]),
                    ("name", "like", "product_base_unit"),
                ]
            )
        )

    def test_merged_modules(self):
        """wishlist and comparison records and xmlids belong to website_sale"""
        merged = ["website_sale_wishlist", "website_sale_comparison"]
        merged.append("website_sale_comparison_wishlist")
        self.assertFalse(self.env["ir.module.module"].search([("name", "in", merged)]))
        self.assertFalse(self.env["ir.model.data"].search([("module", "in", merged)]))
        self.assertFalse(
            self.env["ir.model.data"].search(
                [
                    ("module", "=", "website_sale"),
                    ("model", "!=", "ir.model.fields"),
                    ("name", "like", "_openupgrade_"),
                ]
            )
        )
        page = self.env.ref("website_sale.product_wishlist")
        self.assertEqual(page.id, self.ids["website_sale_wishlist.product_wishlist"])
        self.assertFalse(page.inherit_id)
        self.assertEqual(
            self.env.ref("website_sale.model_product_wishlist").model,
            "product.wishlist",
        )
        product = self.Template.search([("name", "=", "OU unit product")])
        self.assertTrue(
            self.env["product.wishlist"]
            .with_context(active_test=False)
            .search([("product_id", "=", product.product_variant_id.id)])
        )
        attribute = self.env["product.attribute"].search([("name", "=", "OU colour")])
        self.assertEqual(attribute.category_id.name, "OU specs")

    def test_variant_image(self):
        """A v19 variant image belongs to the template, for that variant only"""
        template = self.Template.search([("name", "=", "OU variant product")])
        image = self.env["product.image"].search([("name", "=", "OU red image")])
        self.assertEqual(image.product_tmpl_id, template)
        self.assertEqual(image.attribute_value_ids.name, "OU red")
        self.assertTrue(image.has_attribute_value)
        red, blue = template.product_variant_ids.sorted(
            lambda p: p.product_template_attribute_value_ids.name != "OU red"
        )
        self.assertEqual(red.variant_image_ids, image)
        self.assertFalse(blue.variant_image_ids)
        common = self.env["product.image"].search([("name", "=", "OU template image")])
        self.assertFalse(common.has_attribute_value)

    def test_document(self):
        """Documents shown on the product page get attached_on_sale for it"""
        docs = self.env["product.document"].search([("name", "like", "OU %doc")])
        self.assertEqual(
            {doc.name: doc.attached_on_sale for doc in docs},
            {
                "OU shown doc": "shown_on_product_page",
                "OU shown quote doc": "shown_on_product_page",
                "OU quote doc": "quotation",
                "OU shown inside doc": "shown_on_product_page",
            },
        )

    def test_website_settings(self):
        """Renamed and replaced website settings keep their v19 meaning"""
        website = self.website
        self.assertTrue(website.prevent_sale)
        self.assertEqual(website.prevent_sale_for, "zero_price")
        self.assertTrue(website.send_abandoned_cart_followup)
        self.assertEqual(website.contact_us_link_url, "/ou-contact")
        self.assertEqual(website.show_line_subtotals_tax_selection, "tax_excluded")
        self.assertEqual(website.salesperson_id.login, "ou_uom_user")
        self.assertTrue(website.rating_email_template_id)
        self.assertTrue(website.show_category_title)
        self.assertFalse(website.show_category_description)
        self.assertFalse(website.align_category_content)

    def test_crons(self):
        """The v19 abandoned cart cron xmlid is the v20 availability cron"""
        availability = self.env.ref("website_sale.ir_cron_send_availability_email")
        self.assertEqual(
            availability.id, self.ids["website_sale.ir_cron_send_availability_email"]
        )
        self.assertEqual(availability.code, "model._send_availability_email()")
        self.assertEqual(availability.model_id.model, "product.product")
        if self.ids["website_sale_stock"]:
            expected = (False, 2, "days", "ou_uom_user")
        else:
            expected = (True, 1, "hours", "__system__")
        self.assertEqual(
            (
                availability.active,
                availability.interval_number,
                availability.interval_type,
                availability.user_id.login,
            ),
            expected,
        )
        self.assertEqual(availability.priority, 5)
        self.assertEqual(
            self.env["ir.cron"]
            .with_context(active_test=False)
            .search_count([("code", "=", "model._send_availability_email()")]),
            1,
        )
        abandoned = self.env.ref("website_sale.ir_cron_send_abandoned_email")
        self.assertTrue(abandoned.active)

    def test_publication_and_orders(self):
        """Published products are stamped; website orders get assigned_website_id"""
        product = self.Template.search([("name", "=", "OU unit product")])
        self.assertTrue(product.is_published)
        self.assertEqual(product.published_date, product.publish_date)
        order = self.env["sale.order"].browse(self.ids["order"])
        self.assertEqual(order.assigned_website_id, self.website)
        carrier = self.env["delivery.carrier"].browse(self.ids["carrier"])
        self.assertTrue(carrier.is_published)
        self.assertEqual(carrier.published_date, carrier.create_date)
        self.assertTrue(self.ids["checkout_step"])
        step = self.env["website.checkout.step"].browse(self.ids["checkout_step"])
        self.assertTrue(step.is_published)
        self.assertEqual(step.published_date, step.create_date)

    def test_donation(self):
        """The donation asset moves to website_sale; the v19 donation mail is gone"""
        asset = self.env.ref("website_sale.s_donation_000_scss")
        self.assertEqual(asset.id, self.ids["website_payment.s_donation_000_scss"])
        self.assertFalse(
            self.env.ref("website_payment.donation_mail_body", raise_if_not_found=False)
        )
