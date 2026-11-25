from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestWebsiteForumMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.question = self.env["forum.post"].search(
            [("content", "ilike", "OU edited question")]
        )

    def test_comments(self):
        """comments are forum.post.comment, by the user of their author"""
        comments = self.env["forum.post.comment"].search(
            [("body", "ilike", "OU comment")]
        )
        self.assertEqual(
            sorted(
                (c.post_id == self.question, str(c.body), c.create_uid.login)
                for c in comments
            ),
            [
                (False, "<p>OU comment outsider</p>", "__system__"),
                (True, "<p>OU comment admin</p>", "admin"),
                (True, "<p>OU comment demo</p>", "demo"),
            ],
        )
        self.assertFalse(
            self.env["forum.post.comment"].search(
                [("body", "ilike", "Question Edited")]
            ),
            "notifications are not comments",
        )
        self.assertFalse(
            self.env["forum.post.comment"].search([("body", "ilike", "OU internal")]),
            "internal messages are not public comments",
        )

    def test_followers(self):
        """followers of posts and tags are follower_ids"""
        self.assertIn(
            "OU forum outsider", self.question.sudo().follower_ids.mapped("name")
        )
        tag = self.env["forum.tag"].search([], order="id", limit=1)
        self.assertIn(
            self.env.ref("base.user_demo").partner_id, tag.sudo().follower_ids
        )

    def test_write_date_content(self):
        """the date of the last 'Question Edited'"""
        self.assertEqual(
            self.question.write_date_content,
            fields.Datetime.to_datetime("2020-05-06 09:10:11"),
        )

    def test_noupdate_changes(self):
        """the v20 notification templates and the v20 icons of the backend views"""
        for name in ("new_answer", "new_question", "validation"):
            template = self.env.ref(f"website_forum.forum_post_template_{name}")
            self.assertIn("website_forum.forum_post_link", template.arch)
        form = self.env.ref("website_forum.forum_post_view_form")
        self.assertIn('icon="public"', form.arch)
        self.env["forum.post"].get_view(form.id, "form")
