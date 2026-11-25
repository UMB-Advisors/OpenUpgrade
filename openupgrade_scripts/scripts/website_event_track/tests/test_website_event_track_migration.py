from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestWebsiteEventTrackMigration(TransactionCase):
    def test_published_date(self):
        """published tracks are dated from their creation, the others not"""
        tracks = self.env["event.track"].with_context(active_test=False).search([])
        published = tracks.filtered("is_published")
        self.assertTrue(published and tracks - published)
        for track in published:
            self.assertEqual(track.published_date, track.create_date)
        self.assertFalse(any((tracks - published).mapped("published_date")))

    def test_noupdate_changes(self):
        """the v20 track mails"""
        self.assertEqual(
            self.env.ref(
                "website_event_track.mail_template_data_track_confirmation"
            ).email_layout_xmlid,
            "mail.mail_notification_light",
        )
        self.assertIn(
            "You recently showed interest for the talk",
            str(
                self.env.ref(
                    "website_event_track.mail_template_data_track_reminder"
                ).body_html
            ),
        )
