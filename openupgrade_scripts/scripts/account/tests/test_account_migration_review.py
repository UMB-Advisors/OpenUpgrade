from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestAccountMigrationReview(TransactionCase):
    def _state(self, ref):
        return self.env["account.move"].search([("ref", "=", ref)]).review_state

    def test_review_state(self):
        """A v19 "to check" move becomes todo, the other moves keep no_review"""
        self.assertEqual(self._state("OpenUpgrade v20 review checked"), "no_review")
        self.assertEqual(self._state("OpenUpgrade v20 review to check"), "todo")
        self.assertEqual(self._state("OpenUpgrade v20 review draft"), "no_review")
