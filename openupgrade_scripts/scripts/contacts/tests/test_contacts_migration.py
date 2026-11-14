from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestContactsMigration(TransactionCase):
    def test_city_menu_moved(self):
        """The city menu keeps its groups and child menus when it moves to contacts"""
        menu = self.env.ref("contacts.menu_res_city")
        self.assertFalse(
            self.env.ref(
                "base_address_extended.menu_res_city", raise_if_not_found=False
            )
        )
        self.assertIn("OU v19 city menu group", menu.group_ids.mapped("name"))
        self.assertIn("OU v19 city child menu", menu.child_id.mapped("name"))
