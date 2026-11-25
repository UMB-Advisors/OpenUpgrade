# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # donations are sale orders of website_sale in v20; the v19 mail body is unused
    openupgrade.delete_records_safely_by_xml_id(
        env, ["website_payment.donation_mail_body"]
    )
