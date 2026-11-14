from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestDigestMigration(TransactionCase):
    def test_mail_templates_updated(self):
        """The noupdate digest mail templates carry their v20 content"""
        arch = self.env.ref("digest.digest_mail_main").arch_db
        self.assertIn("kpi_is_cross_company", arch)
        self.assertNotIn("t-esc", arch)
