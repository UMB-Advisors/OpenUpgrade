# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# v19 layout -> v20 table design (res.company#report_tables_id). In v19 the table style
# came with the layout; v20 splits it into its own field and drops the three layouts
# that differed from the standard one mostly by their table style.
_LAYOUT_TABLES = {
    "external_layout_standard": "light",
    "external_layout_bold": "bold",
    "external_layout_boxed": "boxed",
    "external_layout_striped": "striped",
    "external_layout_bubble": "bubble",
    "external_layout_folder": "striped",
    "external_layout_wave": "striped",
}
_REMOVED_LAYOUTS = (
    "external_layout_bold",
    "external_layout_boxed",
    "external_layout_striped",
)


def res_company_report_layout(env):
    """
    Keep each company's v19 table style, and move companies on a layout removed in
    v20 to the standard one, which then renders with the same table style
    """
    for name, tables in _LAYOUT_TABLES.items():
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE res_company
            SET report_tables_id = %s
            FROM ir_model_data imd
            WHERE imd.model = 'ir.ui.view'
            AND imd.module = 'web'
            AND imd.name = %s
            AND imd.res_id = res_company.external_report_layout_id
            """,
            (tables, name),
        )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE res_company
        SET external_report_layout_id = %s
        FROM ir_model_data imd
        WHERE imd.model = 'ir.ui.view'
        AND imd.module = 'web'
        AND imd.name IN %s
        AND imd.res_id = res_company.external_report_layout_id
        """,
        (env.ref("web.external_layout_standard").id, _REMOVED_LAYOUTS),
    )
    env["res.company"].invalidate_model(
        ["external_report_layout_id", "report_tables_id"]
    )
    # the company report style sheet was rendered when web loaded its data, before
    # report_tables_id was set here
    env["res.company"]._update_asset_style()


@openupgrade.migrate()
def migrate(env, version):
    res_company_report_layout(env)
