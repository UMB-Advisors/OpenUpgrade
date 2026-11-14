from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestMailMigrationChat(TransactionCase):
    def _channel(self, name):
        return self.env["discuss.channel"].search([("name", "=", name)])

    def _message(self, body):
        return self.env["mail.message"].search(
            [("model", "=", "discuss.channel"), ("body", "ilike", body)]
        )

    def test_duplicate_chats(self):
        """
        Two v19 chats between the same people are merged into the most recently
        active one, with the messages and attachments of both
        """
        self.assertFalse(self._channel("OpenUpgrade v20 chat older"))
        newer = self._channel("OpenUpgrade v20 chat newer")
        self.assertEqual(newer.channel_type, "chat")
        self.assertEqual(len(newer.channel_member_ids), 2)
        self.assertEqual(
            newer.member_indices,
            newer._member_indices(
                newer.channel_member_ids.partner_id, self.env["mail.guest"]
            ),
        )
        for body in ("message in the older chat", "message in the newer chat"):
            self.assertEqual(self._message(body).res_id, newer.id)
        attachment = self.env["ir.attachment"].search(
            [("name", "=", "openupgrade_v20_chat_older.txt")]
        )
        self.assertEqual(attachment.res_id, newer.id)

    def test_merged_history_stays_private(self):
        """
        An internal user in the chat cannot invite anyone to the older chat's history
        """
        user = self.env["res.users"].search(
            [("login", "=", "openupgrade_v20_chat_user")]
        )
        self.assertTrue(user.has_group("base.group_user"))
        self.assertFalse(user.has_group("base.group_system"))
        message = self._message("message in the older chat")
        outsider = self.env["res.partner"].search(
            [("name", "=", "OpenUpgrade v20 chat outsider")]
        )
        with self.assertRaises((AccessError, UserError)):
            self.env["discuss.channel.member"].with_user(user).create(
                {"channel_id": message.res_id, "partner_id": outsider.id}
            )
        self.assertEqual(
            self.env["discuss.channel"].browse(message.res_id).channel_type, "chat"
        )

    def test_chat_without_members(self):
        """A v19 chat whose members are gone becomes a group"""
        empty = self._channel("OpenUpgrade v20 chat without members")
        self.assertEqual(empty.channel_type, "group")
        self.assertFalse(empty.member_indices)
