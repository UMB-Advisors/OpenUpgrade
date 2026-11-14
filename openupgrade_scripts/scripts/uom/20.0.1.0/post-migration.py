# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # rename the unit only while it still has its v19 name; noupdate_changes.xml is
    # not loaded, as that would also rename a unit the user renamed
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE uom_uom
        SET name = uom_uom.name || jsonb_build_object('en_US', 't')
        FROM ir_model_data imd
        WHERE imd.model = 'uom.uom'
        AND imd.module = 'uom'
        AND imd.name = 'product_uom_ton'
        AND imd.res_id = uom_uom.id
        AND uom_uom.name->>'en_US' = 'Ton'
        """,
    )
