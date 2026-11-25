# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_xmlid_renames = [
    ("uom.product_uom_form_action", "uom.uom_uom_action_list"),
    ("uom.product_uom_form_view", "uom.uom_uom_view_form"),
    ("uom.product_uom_tree_view", "uom.uom_uom_view_list"),
]


@openupgrade.migrate()
def migrate(env, version):
    # same records under new names: keep saved filters on the action and views
    # inheriting from the form and list views
    openupgrade.rename_xmlids(env.cr, _xmlid_renames)
