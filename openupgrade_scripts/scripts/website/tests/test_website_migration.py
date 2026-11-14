from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestWebsiteMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.website = self.env.ref("base.default_website")
        self.Page = self.env["website.page"].with_context(active_test=False)

    def _page(self, url):
        return self.Page.search([("url", "=", url)])

    def test_scheduled_page(self):
        """A published page with a future date_publish is scheduled, not visible"""
        page = self._page("/ou-future")
        self.assertFalse(page.is_published)
        self.assertTrue(page.publish_on)
        self.assertGreater(page.publish_on, fields.Datetime.now())
        cron = self.env.ref("website.ir_cron_publish_scheduled_pages")
        self.assertIn(
            page.publish_on,
            self.env["ir.cron.trigger"]
            .search([("cron_id", "=", cron.id)])
            .mapped("call_at"),
        )

    def test_published_date(self):
        """Published pages keep date_publish as published_date, else creation"""
        self.assertEqual(
            self._page("/ou-past").published_date,
            fields.Datetime.to_datetime("2025-01-01 12:00:00"),
        )
        homepage = self.env.ref("website.homepage_page")
        self.assertEqual(homepage.published_date, homepage.create_date)
        self.assertFalse(
            self.Page.search(
                [("is_published", "=", True), ("published_date", "=", False)]
            )
        )

    def test_view_visibility(self):
        """The empty visibility is 'public' now, others are kept"""
        self.assertEqual(self._page("/ou-public").view_id.visibility, "public")
        self.assertEqual(self._page("/ou-connected").view_id.visibility, "connected")
        protected = self._page("/ou-password").view_id.sudo()
        self.assertEqual(protected.visibility, "password")
        self.assertTrue(protected.visibility_password)
        restricted = self._page("/ou-group").view_id
        self.assertEqual(restricted.visibility, "restricted_group")
        self.assertEqual(restricted.group_ids, self.env.ref("base.group_system"))
        self.env.cr.execute(
            "SELECT count(*) FROM ir_ui_view "
            "WHERE visibility IS NULL OR visibility NOT IN "
            "('public', 'connected', 'restricted_group', 'password')"
        )
        self.assertEqual(self.env.cr.fetchone()[0], 0)

    def test_menu_url(self):
        """Menus that are not pages keep their link, page menus keep their page"""
        menu = self.env["website.menu"].search([("name", "=", "OU external menu")])
        self.assertEqual(menu.url, "https://example.com/ou")
        home = self.env.ref("website.menu_home")
        self.assertEqual(home.page_id, self.env.ref("website.homepage_page"))
        self.assertEqual(home.url, "/")

    def test_rewrite_required(self):
        """Rewrites without url_from or redirect_type stay inert"""
        Rewrite = self.env["website.rewrite"].with_context(active_test=False)
        not_found = Rewrite.search([("name", "=", "OU rewrite 404")])
        self.assertEqual(
            (not_found.url_from, not_found.redirect_type, not_found.active),
            ("", "404", True),
        )
        untyped = Rewrite.search([("name", "=", "OU rewrite untyped")])
        self.assertEqual((untyped.redirect_type, untyped.active), ("302", False))

    def test_social_links(self):
        """Website social links fill the company's empty ones, the view links
        that went through the removed /website/social/ route are written out"""
        company = self.website.company_id
        self.assertEqual(
            company.social_github, "https://github.com/ou-website?tab=repos&q=ou"
        )
        self.assertEqual(company.social_twitter, "https://x.com/ou-company")
        arch = self._page("/ou-social").view_id.arch_db
        github = 'href="https://github.com/ou-website?tab=repos&amp;q=ou"'
        self.assertEqual(arch.count(github), 2)
        self.assertIn('href="/website/social/tiktok"', arch)
        self.assertIn('href="https://example.com/website/social/github"', arch)
        self.assertIn('href="/website/social/facebook-icon"', arch)

    def test_social_links_shared(self):
        """A view of no website gets the links the websites agree on, and the link
        of the website's company where they differ"""
        arch = self._page("/ou-social-shared").view_id.arch_db
        self.assertIn('t-att-href="website.company_id.social_twitter"', arch)
        self.assertIn('href="https://www.linkedin.com/company/ou"', arch)
        self.assertIn('href="https://github.com/ou-website?tab=repos&amp;q=ou"', arch)
        self.assertIn('href="/website/social/tiktok"', arch)

    def test_social_links_mega_menu(self):
        """Mega menus copied from the snippet get the links of their website"""
        menu = self.env["website.menu"].search([("name", "=", "OU mega menu")])
        self.assertIn(
            'href="https://github.com/ou-website?tab=repos&amp;q=ou"',
            menu.mega_menu_content,
        )
        self.assertNotIn("/website/social/", menu.mega_menu_content)

    def test_cookie_policy(self):
        """The /cookie-policy page of the cookies bar is the cookie policy page"""
        self.assertTrue(self.website.cookies_bar)
        self.assertEqual(self.website.cookie_policy_id.url, "/cookie-policy")
