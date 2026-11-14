import base64
import time
from unittest.mock import patch

from odoo.exceptions import AccessDenied
from odoo.tests import TransactionCase, tagged

from odoo.addons.auth_totp.models.res_users import ResUsers
from odoo.addons.auth_totp.models.totp import TIMESTEP, hotp
from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestAuthTotpMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.user = self.env["res.users"].search([("login", "=", "ou_v19_totp_user")])
        param = self.env["ir.config_parameter"].sudo()
        self.secret = param.get_str("openupgrade_test.totp_secret")
        self.api_key = param.get_str("openupgrade_test.api_key")

    def test_totp(self):
        """A v19 TOTP user still has 2FA and its v19 secret validates a code"""
        self.assertTrue(self.user.totp_enabled)
        self.assertEqual(self.user._mfa_type(), "totp")
        code = hotp(base64.b32decode(self.secret), int(time.time() / TIMESTEP))
        user = self.user.with_user(self.user)
        # _totp_rate_limit needs an HTTP request; the login controller passes the
        # code as an int
        with (
            patch.object(ResUsers, "_totp_rate_limit"),
            patch.object(ResUsers, "_totp_rate_limit_purge"),
        ):
            with self.assertRaises(AccessDenied):
                user._check_credentials(
                    {"type": "totp", "token": (code + 1) % 10**6},
                    {"interactive": True},
                )
            auth_info = user._check_credentials(
                {"type": "totp", "token": code}, {"interactive": True}
            )
        self.assertEqual(auth_info["uid"], self.user.id)

    def test_api_key(self):
        """A v19 API key still authenticates its user over RPC"""
        self.assertEqual(
            self.env["res.users.apikeys"]._check_credentials(
                scope="rpc", key=self.api_key
            ),
            self.user.id,
        )
        auth_info = self.env["res.users"].authenticate(
            {
                "type": "password",
                "login": "ou_v19_totp_user",
                "password": self.api_key,
            },
            {"interactive": False},
        )
        self.assertEqual(auth_info["uid"], self.user.id)
        # 2FA means password RPC is refused
        with self.assertRaises(AccessDenied):
            self.env["res.users"].authenticate(
                {
                    "type": "password",
                    "login": "ou_v19_totp_user",
                    "password": "ou-v19-Totp-pass-1",
                },
                {"interactive": False},
            )
