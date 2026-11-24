from odoo import fields
from odoo.tests import TransactionCase, tagged
from odoo.tools import float_compare

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestLoyaltyMigration(TransactionCase):
    def _card(self, code):
        return self.env["loyalty.card"].search([("code", "=", code)])

    def test_points_kept(self):
        """points are computed from the history in 20.0: every card keeps its
        19.0 balance, also the ones without (complete) history"""
        self.env.cr.execute("SELECT id, points FROM ou_g3_loyalty_points")
        before = {card_id: points or 0 for card_id, points in self.env.cr.fetchall()}
        cards = self.env["loyalty.card"].with_context(active_test=False).browse(before)
        self.assertTrue(cards)
        wrong = {
            card.id: (before[card.id], card.points)
            for card in cards
            if float_compare(card.points, before[card.id], precision_digits=2)
        }
        self.assertEqual(wrong, {})
        self.assertEqual(self._card("OU-G3-A").points, 6)
        self.assertEqual(self._card("OU-G3-B").points, 50)
        self.assertEqual(self._card("OU-G3-C").points, 15)
        self.assertEqual(self._card("OU-G3-D").points, 3)
        self.assertAlmostEqual(self._card("OU-G3-E").points, 1.006)
        self.assertAlmostEqual(self._card("OU-G3-F").points, 1.004)

    def test_history_lines(self):
        """combined lines are split, negative amounts swap sides, the dates
        come from the creation date"""
        history = self._card("OU-G3-A").history_ids
        self.assertEqual(
            sorted(history.mapped(lambda h: (h.description, h.issued, h.used))),
            [("OU G3 combined", 0, 4), ("OU G3 combined", 10, 0)],
        )
        self.assertEqual(
            set(history.mapped("points_changed_date")),
            {fields.Datetime.to_datetime("2020-01-01 00:00:00")},
        )
        history = self._card("OU-G3-D").history_ids
        self.assertEqual(
            sorted(history.mapped(lambda h: (h.description, h.issued, h.used))),
            [("OU G3 award", 5, 0), ("OU G3 negative", 0, 2)],
        )
        self.assertFalse(
            self.env["loyalty.history"].search_count(
                [
                    "|",
                    "|",
                    "&",
                    ("issued", "!=", 0),
                    ("used", "!=", 0),
                    ("issued", "<", 0),
                    ("used", "<", 0),
                ]
            )
        )

    def test_constraints(self):
        self.env.cr.execute(
            "SELECT conname FROM pg_constraint "
            "WHERE conrelid = 'loyalty_history'::regclass"
        )
        names = {row[0] for row in self.env.cr.fetchall()}
        self.assertIn("loyalty_history_issued_or_used", names)
        self.assertIn("loyalty_history_issued_and_used_positive", names)
