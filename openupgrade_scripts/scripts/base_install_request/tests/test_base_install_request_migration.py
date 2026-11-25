from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestBaseInstallRequestMigration(TransactionCase):
    def test_mail_template_removed(self):
        """The v19 noupdate mail template, replaced by a qweb template, is gone"""
        self.assertFalse(
            self.env.ref(
                "base_install_request.mail_template_base_install_request",
                raise_if_not_found=False,
            )
        )
        self.assertFalse(
            self.env["ir.model.data"].search(
                [
                    ("module", "=", "base_install_request"),
                    ("name", "=", "mail_template_base_install_request"),
                ]
            )
        )
