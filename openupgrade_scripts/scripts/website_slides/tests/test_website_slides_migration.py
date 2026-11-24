from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestWebsiteSlidesMigration(TransactionCase):
    def test_slide_published_date(self):
        """date_published is published_date now"""
        slide = self.env["slide.slide"].search([("name", "=", "OU slide published")])
        self.assertEqual(
            slide.published_date, fields.Datetime.to_datetime("2020-04-05 06:07:08")
        )
        self.assertFalse(
            self.env["slide.slide"].search_count(
                [("is_published", "=", True), ("published_date", "=", False)]
            )
        )

    def test_completion_date(self):
        """completed members are dated from their last completed content, or
        else from their membership, not from the upgrade"""
        ids = (
            self.env["ir.config_parameter"].sudo().get_str("ou_website_slides_members")
        )
        member_a, member_b = self.env["slide.channel.partner"].browse(
            [int(i) for i in ids.split(",")]
        )
        self.assertEqual(
            member_a.completion_date, fields.Datetime.to_datetime("2020-02-01 00:00:00")
        )
        self.assertEqual(
            member_b.completion_date, fields.Datetime.to_datetime("2020-03-02 00:00:00")
        )

    def test_channel_published_date(self):
        """published courses and tag groups are dated from their creation"""
        for model in ("slide.channel", "slide.channel.tag.group"):
            records = self.env[model].search([("is_published", "=", True)])
            self.assertTrue(records)
            for record in records:
                self.assertEqual(record.published_date, record.create_date)

    def test_noupdate_changes(self):
        """the new KPIs and the light layout of the course mails"""
        digest = self.env.ref("digest.digest_digest_default")
        self.assertTrue(digest.kpi_nbr_of_new_attendees)
        self.assertEqual(
            self.env.ref(
                "website_slides.mail_template_channel_shared"
            ).email_layout_xmlid,
            "mail.mail_notification_light",
        )
        self.assertFalse(
            self.env.ref(
                "website_slides.mail_notification_channel_invite",
                raise_if_not_found=False,
            )
        )
