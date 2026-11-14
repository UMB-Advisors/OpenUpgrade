# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_renamed_fields = [
    ("repair.order", "repair_order", "product_uom", "uom_id"),
]


@openupgrade.migrate()
def migrate(env, version):
    # keep the unit of each order; a new uom_id column would be recomputed from the
    # product's unit
    openupgrade.rename_fields(env, _renamed_fields)
    # v20 drops the 'Under Repair' step: a confirmed order is the one being repaired
    openupgrade.logged_query(
        env.cr,
        "UPDATE repair_order SET state = 'confirmed' WHERE state = 'under_repair'",
    )
