import json

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestBaseMigration(TransactionCase):
    def test_ir_access(self):
        """
        Test that manual ir.model.access/ir.rule records have been migrated correctly
        """
        expected_access = (
            (self.env["res.groups"], "r", False),
            (self.env["res.groups"], "d", "[('create_uid', '=', user.id)]"),
            (self.env.ref("base.group_user"), "cru", "[('create_uid', '=', user.id)]"),
            (self.env.ref("base.group_erp_manager"), "u", "[(1, '=', 1)]"),
            (self.env.ref("base.group_system"), "d", "[(1, '=', 1)]"),
            (self.env.ref("base.group_portal"), "ru", "[('create_uid', '=', user.id)]"),
        )
        test_model_access = self.env["ir.access"].search(
            [
                ("model_id.model", "=", "x_v19_base_test_model"),
            ]
        )
        self.assertItemsEqual(
            expected_access,
            test_model_access.mapped(lambda x: (x.group_id, x.operation, x.domain)),
        )
        expected_access2 = ((self.env.ref("base.group_everyone"), "r", False),)
        test_model_access2 = self.env["ir.access"].search(
            [
                ("model_id.model", "=", "x_v19_base_test_model2"),
            ]
        )
        self.assertItemsEqual(
            expected_access2,
            test_model_access2.mapped(lambda x: (x.group_id, x.operation, x.domain)),
        )

    def test_ir_actions_client(self):
        """
        Test that ir.actions.client#params_store has been converted
        """
        action = self.env["ir.actions.client"].search(
            [("name", "=", "Test action for params_store")]
        )
        self.assertEqual(action.params["some"], "value")

    def test_user_role_assignment(self):
        """
        Test that previous base.group_user members are regular users
        """
        user = self.env["res.users"].search([("login", "=", "test_user_v19")])
        self.assertEqual(user.role, "regular_user")
        self.assertIn(self.env.ref("base.group_user_regular"), user.group_ids)
        self.assertNotIn(
            self.env.ref("base.group_user_regular"),
            self.env.ref("base.user_admin").group_ids,
        )

    def test_api_keys(self):
        """
        Test that a v19 global API key (scope NULL) still logs in over RPC, and
        that both keys keep owner, expiry, index and hash
        """
        param = self.env["ir.config_parameter"].sudo()
        expected = json.loads(param.get_str("openupgrade_test.base_api_key_rows"))
        self.env.cr.execute(
            """
            SELECT name, id, user_id, scope, expiration_date::text, index, key
            FROM res_users_apikeys WHERE name LIKE 'OU v19 % key'
            """
        )
        rows = {row[0]: list(row[1:]) for row in self.env.cr.fetchall()}
        global_row = expected["OU v19 global key"]
        self.assertIsNone(global_row[2])
        global_row[2] = "rpc"
        self.assertEqual(rows["OU v19 global key"], global_row)
        self.assertEqual(rows["OU v19 scoped key"], expected["OU v19 scoped key"])
        user = self.env["res.users"].search([("login", "=", "test_user_v19")])
        self.assertEqual(global_row[1], user.id)
        auth_info = self.env["res.users"].authenticate(
            {
                "type": "password",
                "login": "test_user_v19",
                "password": param.get_str("openupgrade_test.base_api_key"),
            },
            {"interactive": False},
        )
        self.assertEqual(auth_info["uid"], user.id)

    def test_bank_account_has_clearing_label(self):
        """
        Test that bank accounts have clearing_label_id assigned
        """
        self.assertFalse(
            self.env["res.partner.bank"].search([("clearing_label_id", "=", False)])
        )
