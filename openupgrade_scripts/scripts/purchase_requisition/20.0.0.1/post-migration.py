# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # the setting is the purchase_alternative module now, see pre-migration
    openupgrade.delete_records_safely_by_xml_id(
        env, ["purchase_requisition.group_purchase_alternatives"]
    )
