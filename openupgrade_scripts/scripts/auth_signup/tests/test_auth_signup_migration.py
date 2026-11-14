from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestAuthSignupMigration(TransactionCase):
    def test_set_password_email_renders(self):
        """
        The v19 invitation body called ir.config_parameter#get_param, which is gone in
        v20; the noupdate change replaces it and the template renders again
        """
        template = self.env.ref("auth_signup.set_password_email")
        self.assertNotIn("get_param", template.body_html)
        user = self.env.ref("base.user_admin")
        body = template._render_field("body_html", user.ids)[user.id]
        self.assertIn("days", body)
