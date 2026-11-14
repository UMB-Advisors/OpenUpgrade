from types import SimpleNamespace
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test
from odoo.addons.portal.controllers.portal import CustomerPortal


@tagged("-at_install", "post_install")
@openupgrade_test
class TestPortalMigration(TransactionCase):
    def _v19_tokens(self):
        self.env.cr.execute("SELECT model, res_id, token FROM ou_v19_portal_token")
        rows = self.env.cr.fetchall()
        self.assertEqual(len(rows), 2)
        # sale/account may not be migrated in this run
        return [row for row in rows if row[0] in self.env]

    def test_access_tokens(self):
        """v19 access tokens are kept and still pass the portal access check"""
        for model, res_id, token in self._v19_tokens():
            record = self.env[model].browse(res_id)
            self.assertEqual(record.access_token, token)
            self.assertIn(f"access_token={token}", record.get_portal_url())
            self.assertEqual(
                self.env[model].search([("access_token", "in", [token])]), record
            )

    def test_token_opens_document(self):
        """the portal controller's check lets a v19 token in and a wrong one out"""
        public = self.env.ref("base.public_user")
        request = SimpleNamespace(env=self.env(user=public))
        portal = CustomerPortal()
        with patch("odoo.addons.portal.controllers.portal.request", request):
            for model, res_id, token in self._v19_tokens():
                document = portal._document_check_access(model, res_id, token)
                self.assertEqual(document, self.env[model].browse(res_id))
                with self.assertRaises(AccessError):
                    portal._document_check_access(model, res_id, token + "x")

    def test_portal_user(self):
        """the v19 portal user is still a portal user and reads its own documents"""
        user = self.env["res.users"].search([("login", "=", "ou_v19_portal_user")])
        self.assertTrue(user._is_portal())
        self.assertTrue(user.share)
        for model, res_id, _token in self._v19_tokens():
            self.env[model].browse(res_id).with_user(user).check_access("read")

    def test_share_template(self):
        """noupdate_changes.xml updated the v19 share template"""
        view = self.env.ref("portal.portal_share_template")
        self.assertEqual(view.technical_usage, "mail_post_source")
        self.assertNotIn("t-esc", view.arch_db)
        self.assertIn('t-out="partner.name"', view.arch_db)
