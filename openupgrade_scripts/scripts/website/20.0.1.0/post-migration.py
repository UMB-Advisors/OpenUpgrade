# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import functools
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
# the whole attribute value: the route, optionally with a query or fragment, which the
# v19 route dropped when it redirected; absolute urls and longer paths are left alone
_social_href = re.compile(
    r"""(?<![\w-])href=(["'])/website/social/("""
    + "|".join(_social_names)
    + r""")/?(?:[?#][^"'<>]*)?\1"""
)


def _website_page_publication(env):
    """date_publish is gone: in v19 a published page with a future date_publish was
    not visible yet, in v20 is_published alone makes it visible. Schedule those with
    publish_on, which the new cron publishes. Published pages get published_date,
    from date_publish or else their creation date. Unpublished pages keep none: v20
    stamps it, and runs the publication side effects, only when a page without one
    gets published"""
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


def _social_links(env):
    """The v19 links per website, the links all websites agree on, and the names
    the websites differ on"""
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
    values = {}
    for site in links.values():
        for name, value in site.items():
            values.setdefault(name, set()).add(value)
    shared = {name: value.pop() for name, value in values.items() if len(value) == 1}
    return links, shared, set(values) - set(shared)


def _rewrite_social_links(env, table, column, rows, social, qweb):
    """Replace the /website/social/<name> hrefs of the rows (id, website_id, html
    per lang) with the link of their website. A row of no website gets the link all
    websites agree on, else, in a QWeb view, the link of the company of the website
    rendering it, which is what v20 uses. A link that was not set (the route answered
    404) is left alone"""
    links, shared, differ = social

    def link(match, site, generic, left):
        name = match.group(2)
        if site.get(name):
            # the html is XML: escape the link as an attribute value
            return f'href="{html.escape(site[name], quote=True)}"'
        if generic and name in differ:
            if qweb:
                return f't-att-href="website.company_id.social_{name}"'
            left.add(name)
        return match.group(0)

    for row_id, website_id, value in rows:
        if not isinstance(value, dict):
            continue
        site = links.get(website_id, shared)
        left = set()
        sub = functools.partial(link, site=site, generic=not website_id, left=left)
        new = {
            lang: _social_href.sub(sub, text) if isinstance(text, str) else text
            for lang, text in value.items()
        }
        if new != value:
            openupgrade.logged_query(
                env.cr,
                f"UPDATE {table} SET {column} = %s WHERE id = %s",
                (Json(new), row_id),
            )
        if left:
            _logger.warning(
                "%s %s: /website/social/ links to %s left, the websites differ",
                table,
                row_id,
                ", ".join(sorted(left)),
            )


def _social_links_out(env):
    """v19 snippets linked to /website/social/<name>, a route that redirected to the
    link of the website. v20 has no such route and writes the links themselves, in
    views and in the mega menus copied from the snippets"""
    social = _social_links(env)
    if not social[0]:
        return
    env.cr.execute(
        """
        SELECT id, website_id, arch_db
        FROM ir_ui_view
        WHERE arch_db::text LIKE '%/website/social/%'
        """
    )
    rows = env.cr.fetchall()
    _rewrite_social_links(env, "ir_ui_view", "arch_db", rows, social, True)
    env.cr.execute(
        """
        SELECT id, website_id, mega_menu_content
        FROM website_menu
        WHERE mega_menu_content::text LIKE '%/website/social/%'
        """
    )
    rows = env.cr.fetchall()
    _rewrite_social_links(env, "website_menu", "mega_menu_content", rows, social, False)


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
    _social_links_out(env)
    _website_cookie_policy(env)
    _digest_website_kpis(env)
