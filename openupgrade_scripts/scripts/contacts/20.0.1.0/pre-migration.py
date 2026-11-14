# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # the city menu moved from base_address_extended: keep the same menu, with its
    # groups and child menus, instead of deleting it and creating a new one
    openupgrade.rename_xmlids(
        env.cr, [("base_address_extended.menu_res_city", "contacts.menu_res_city")]
    )
