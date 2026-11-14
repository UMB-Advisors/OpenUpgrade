# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import html
import logging
import re

from openupgradelib import openupgrade
from psycopg2.extras import Json

_logger = logging.getLogger(__name__)

_social_names = [
    "discord",
    "facebook",
    "github",
    "instagram",
    "linkedin",
    "tiktok",
    "twitter",
    "youtube",
]
_social_route = re.compile(rf"/website/social/({'|'.join(_social_names)})\b")


def _website_page_publication(env):
    """date_publish is gone: in v19 a published page with a future date_publish was
    not visible yet, in v20 is_published alone makes it visible. Schedule those with
    publish_on, which the new cron publishes. Published pages get published_date,
    from date_publish or else their creation date"""
    date_publish = openupgrade.get_legacy_name("date_publish")
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE website_page
        SET is_published = FALSE, publish_on = {date_publish}
        WHERE is_published
            AND {date_publish} > (now() at time zone 'UTC')
        """,
    )
    scheduled = env.cr.rowcount
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE website_page
        SET published_date = COALESCE({date_publish}, create_date)
        WHERE is_published AND published_date IS NULL
        """,
    )
    if scheduled:
        env["website.published.mixin"]._manage_next_scheduled_action()


def _website_social_to_company(env):
    """The social links of the website are gone, v20 reads those of its company:
    fill the company where it has none, from its first website"""
    for name in _social_names:
        legacy = openupgrade.get_legacy_name(f"social_{name}")
        openupgrade.logged_query(
            env.cr,
            f"""
            UPDATE res_company company
            SET social_{name} = site.value
            FROM (
                SELECT DISTINCT ON (company_id) company_id, {legacy} AS value
                FROM website
                WHERE COALESCE({legacy}, '') != ''
                ORDER BY company_id, sequence, id
            ) site
            WHERE site.company_id = company.id
                AND COALESCE(company.social_{name}, '') = ''
            """,
        )
        env.cr.execute(
            f"""
            SELECT website.id
            FROM website
            JOIN res_company company ON company.id = website.company_id
            WHERE COALESCE(website.{legacy}, '') != ''
                AND website.{legacy} != company.social_{name}
            """
        )
        for (website_id,) in env.cr.fetchall():
            _logger.warning(
                "website %s: its %s link differs from its company's, which v20 uses",
                website_id,
                name,
            )


def _ir_ui_view_social_links(env):
    """v19 snippets linked to /website/social/<name>, a route that redirected to the
    link of the website. v20 has no such route and writes the links themselves:
    replace the route with the link of the view's website, else the default one.
    A link that was not set (the route answered 404) is left alone"""
    legacy = [openupgrade.get_legacy_name(f"social_{name}") for name in _social_names]
    env.cr.execute(f"SELECT id, {', '.join(legacy)} FROM website ORDER BY sequence, id")
    links = {
        row[0]: {
            name: value
            for name, value in zip(_social_names, row[1:], strict=True)
            if value
        }
        for row in env.cr.fetchall()
    }
    if not links:
        return
    default = next(iter(links))
    env.cr.execute(
        """
        SELECT id, website_id, arch_db
        FROM ir_ui_view
        WHERE arch_db::text LIKE '%/website/social/%'
        """
    )
    for view_id, website_id, arch_db in env.cr.fetchall():
        site = links.get(website_id or default, {})

        def link(match, site=site):
            value = site.get(match.group(1))
            # the arch is XML: escape the link as an attribute value
            return html.escape(value, quote=True) if value else match.group(0)

        new = {lang: _social_route.sub(link, arch) for lang, arch in arch_db.items()}
        if new != arch_db:
            env.cr.execute(
                "UPDATE ir_ui_view SET arch_db = %s WHERE id = %s",
                (Json(new), view_id),
            )
            _logger.info("view %s: /website/social/ links replaced", view_id)


def _website_cookie_policy(env):
    """New cookie_policy_id: link the /cookie-policy page that v19 created for
    websites with the cookies bar"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE website
        SET cookie_policy_id = page.id
        FROM website_page page
        WHERE website.cookies_bar
            AND website.cookie_policy_id IS NULL
            AND page.website_id = website.id
            AND page.url->>'en_US' = '/cookie-policy'
        """,
    )


def _digest_website_kpis(env):
    """From noupdate_changes.xml, which is not loaded: see upgrade_analysis_work.txt"""
    digest = env.ref("digest.digest_digest_default", raise_if_not_found=False)
    if digest:
        digest.write(
            {"kpi_website_track_count": True, "kpi_website_visitor_count": True}
        )


@openupgrade.migrate()
def migrate(env, version):
    _website_page_publication(env)
    _website_social_to_company(env)
    _ir_ui_view_social_links(env)
    _website_cookie_policy(env)
    _digest_website_kpis(env)
