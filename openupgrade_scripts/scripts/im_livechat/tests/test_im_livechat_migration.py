from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestImLivechatMigration(TransactionCase):
    def test_livechat_status(self):
        """'waiting' is gone, the chat is in progress again"""
        channel = self.env["discuss.channel"].search(
            [("name", "=", "OU livechat waiting")]
        )
        self.assertEqual(channel.livechat_status, "in_progress")

    def test_looking_for_help_since(self):
        """chats looking for help keep their v19 date, not the upgrade's"""
        channels = self.env["discuss.channel"].search(
            [("livechat_status", "=", "need_help")]
        )
        self.assertTrue(channels)
        for channel in channels:
            self.assertEqual(
                channel.livechat_looking_for_help_since_dt,
                fields.Datetime.to_datetime("2020-01-02 03:04:05"),
            )

    def test_livechat_rating(self):
        """the last v19 rating of a chat is its v20 rating, and the one of
        its agent history"""
        self.env.cr.execute(
            """
            SELECT id, rating_last_value, livechat_rating FROM discuss_channel
            WHERE channel_type = 'livechat'
            """
        )
        rows = self.env.cr.fetchall()
        expected = {
            channel_id: (
                None
                if not value or value < 1
                else "5"
                if value >= 4
                else "3"
                if value >= 3
                else "1"
            )
            for channel_id, value, _rating in rows
        }
        self.assertEqual({r[0]: r[2] for r in rows}, expected)
        self.assertEqual(
            {v for v in expected.values() if v}, {"1", "3", "5"}, "demo has all three"
        )
        rated = self.env["discuss.channel"].browse(
            [channel_id for channel_id, value in expected.items() if value]
        )
        for channel in rated:
            agents = channel.livechat_agent_history_ids or (
                channel.livechat_channel_member_history_ids.filtered(
                    lambda h: h.livechat_member_type == "bot"
                )
            )
            self.assertTrue(agents)
            self.assertEqual(set(agents.mapped("rating")), {channel.livechat_rating})

    def test_transcript_template(self):
        """the noupdate transcript template no longer uses livechat_operator_id"""
        channel = self.env["discuss.channel"].search(
            [("channel_type", "=", "livechat")], limit=1
        )
        body = self.env["ir.qweb"]._render(
            "im_livechat.livechat_email_template",
            {
                "company": self.env.company,
                "channel": channel,
                "is_html_empty": lambda html: not html,
                "tz": channel._get_livechat_customer_timezone(),
                "correspondent_names": "OU agent",
            },
            minimal_qcontext=True,
        )
        self.assertIn("OU agent", body)

    def test_utm_source_chatbot(self):
        """the existing 'Chatbot' source became the module's, no duplicate"""
        source = self.env.ref("im_livechat.utm_source_chatbot")
        self.assertEqual(source.name, "Chatbot")
        self.assertFalse(
            self.env["utm.source"].search([("name", "=like", "Chatbot [%")])
        )
