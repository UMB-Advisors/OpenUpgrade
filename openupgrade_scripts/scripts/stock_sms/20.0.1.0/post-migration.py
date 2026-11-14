# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# body of stock_sms.sms_template_data_stock_delivery in 19.0
_V19_BODY = (
    "{{ (object.company_id.name + ': We are glad to inform you that your order n° ' "
    "+ object.origin + ' has been shipped.' if object.origin else "
    "object.company_id.name + ': We are glad to inform you that your order has been "
    "shipped.') + (' Your tracking reference is ' + (object.carrier_tracking_ref) + "
    "'.' if hasattr(object, 'carrier_tracking_ref') and object.carrier_tracking_ref "
    "else '') }}"
)


def sms_template_delivery_body(env):
    """v20 adds an in-store pickup wording; only update a template nobody edited"""
    template = env.ref(
        "stock_sms.sms_template_data_stock_delivery", raise_if_not_found=False
    )
    if (
        template
        and (template.with_context(lang="en_US").body or "").strip() == _V19_BODY
    ):
        openupgrade.load_data(env, "stock_sms", "20.0.1.0/noupdate_changes_work.xml")


@openupgrade.migrate()
def migrate(env, version):
    sms_template_delivery_body(env)
