# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_social_fields = [
    "social_discord",
    "social_facebook",
    "social_github",
    "social_instagram",
    "social_linkedin",
    "social_tiktok",
    "social_twitter",
    "social_youtube",
]

# fields removed in v20: keep their values in legacy columns, read in post-migration
_legacy_columns = {
    "website": [(name, None) for name in _social_fields],
    "website_page": [("date_publish", None)],
}


def _ir_ui_view_visibility(env):
    """The public visibility was the empty key, it is 'public' now and the field is
    required. The ORM only fills NULL with the default, not the empty string"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE ir_ui_view
        SET visibility = 'public'
        WHERE visibility IS NULL OR visibility = ''
        """,
    )


def _website_rewrite_required(env):
    """url_from and redirect_type are required now. A rewrite without them never
    matched a request: keep it inert instead of letting the ORM default of
    redirect_type (301) turn it into a live redirect"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE website_rewrite
        SET redirect_type = '302', active = FALSE
        WHERE redirect_type IS NULL
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE website_rewrite
        SET url_from = ''
        WHERE url_from IS NULL
        """,
    )


def _website_menu_manual_url(env):
    """website.menu url is computed now: from the page if the menu has one, else
    from the new manual_url. Without this, every link that is not a page (custom,
    external, controller page) becomes '#'"""
    if not openupgrade.column_exists(env.cr, "website_menu", "manual_url"):
        openupgrade.logged_query(
            env.cr, "ALTER TABLE website_menu ADD COLUMN manual_url varchar"
        )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE website_menu
        SET manual_url = url
        WHERE page_id IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_columns(env.cr, _legacy_columns)
    _ir_ui_view_visibility(env)
    _website_rewrite_required(env)
    _website_menu_manual_url(env)
