from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPosLoyaltyMigration(TransactionCase):
    def test_card_id(self):
        """pos.order.line coupon_id is card_id in 20.0"""
        self.env.cr.execute("SELECT id, coupon_id FROM ou_g3_pos_loyalty")
        before = dict(self.env.cr.fetchall())
        self.assertTrue(before)
        lines = self.env["pos.order.line"].browse(before)
        self.assertEqual({line.id: line.card_id.id for line in lines}, before)
