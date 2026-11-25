# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from openupgradelib import openupgrade

_PICKUP_DATA = """
    so.pickup_location_data IS NOT NULL
    AND so.pickup_location_data NOT IN ('{}'::jsonb, 'null'::jsonb)
"""


def res_partner_pickup_address_pending_orders(env):
    """
    v19 created the pickup point address (delivery res.partner#is_pickup_location)
    only when the order was confirmed: a quotation kept the chosen point in
    sale.order#pickup_location_data alone, removed in v20. v20 points
    partner_shipping_id of the quotation to the pickup address as soon as the point is
    chosen (website_sale_stock sale.order#set_pickup_location). Create that address
    for draft and sent orders, one per customer, carrier and point, child of the
    customer as in v20 (the v20 checkout shows its parent as the delivery address).
    The order is repointed in SQL: the fiscal position and taxes of the quotation are
    kept as they were in v19.
    """
    env.cr.execute(
        f"""
        SELECT so.partner_id, so.carrier_id, so.pickup_location_data,
            array_agg(so.id ORDER BY so.id)
        FROM sale_order so
        JOIN res_partner shipping ON shipping.id = so.partner_shipping_id
        WHERE so.state IN ('draft', 'sent') AND {_PICKUP_DATA}
            AND NOT COALESCE(shipping.is_pickup_location, FALSE)
        GROUP BY so.partner_id, so.carrier_id, so.pickup_location_data
        """
    )
    for partner_id, _carrier_id, data, order_ids in env.cr.fetchall():
        if isinstance(data, str):
            data = json.loads(data)
        customer = env["res.partner"].browse(partner_id)
        country = env["res.country"].search(
            [("code", "=", data.get("country_code"))], limit=1
        )
        state = env["res.country.state"]
        if data.get("state") and country:
            state = state.search(
                [("code", "=", data["state"]), ("country_id", "=", country.id)],
                limit=1,
            )
        # the values v19 sale.order#_action_confirm() and v20
        # res.partner#_address_from_json() give a pickup address
        address = env["res.partner"].create(
            {
                "parent_id": customer.id,
                "type": "delivery",
                "name": data.get("name") or customer.name,
                "street": data.get("street"),
                "city": data.get("city"),
                "zip": data.get("zip_code"),
                "state_id": state.id,
                "country_id": country.id,
                "email": customer.email,
                "phone": customer.phone,
            }
        )
        openupgrade.logged_query(
            env.cr,
            "UPDATE res_partner SET is_pickup_location = TRUE WHERE id = %s",
            (address.id,),
        )
        openupgrade.logged_query(
            env.cr,
            "UPDATE sale_order SET partner_shipping_id = %s WHERE id = ANY(%s)",
            (address.id, order_ids),
        )


def split_shared_pickup_addresses(env, key, copy_default):
    """
    v19 reused a pickup address for every confirmed order of the same customer to the
    same street and city, whatever its carrier or pickup point; v20 keeps one carrier
    and one point per pickup address. Each group of orders (by ``key``, an SQL
    expression on the sale order ``so``) after the one with the latest order gets its
    own copy of the address, and the order's pickings follow (v20 refuses to confirm
    or validate a pickup picking whose address belongs to another carrier).
    """
    env.cr.execute(
        f"""
        SELECT so.partner_shipping_id, array_agg(so.id ORDER BY so.id)
        FROM sale_order so
        JOIN res_partner partner ON partner.id = so.partner_shipping_id
        WHERE partner.is_pickup_location AND {key} IS NOT NULL
        GROUP BY so.partner_shipping_id, {key}
        ORDER BY so.partner_shipping_id, max(so.id) DESC
        """
    )
    kept = set()
    for partner_id, order_ids in env.cr.fetchall():
        if partner_id not in kept:
            kept.add(partner_id)
            continue
        partner = env["res.partner"].browse(partner_id)
        address = partner.copy(dict(copy_default, name=partner.name))
        openupgrade.logged_query(
            env.cr,
            "UPDATE res_partner SET is_pickup_location = TRUE WHERE id = %s",
            (address.id,),
        )
        openupgrade.logged_query(
            env.cr,
            "UPDATE sale_order SET partner_shipping_id = %s WHERE id = ANY(%s)",
            (address.id, order_ids),
        )
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE stock_picking SET partner_id = %s
            WHERE sale_id = ANY(%s) AND partner_id = %s
            """,
            (address.id, order_ids, partner_id),
        )


def res_partner_pickup_location_data(env):
    """
    v20 keeps the pickup point data on the pickup address. Take it from the last order
    shipped to the address, which after the split above is the data of all of them.
    The v19 columns are left in place by the framework.
    """
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE res_partner partner
        SET pickup_location_data = last_order.pickup_location_data
        FROM (
            SELECT DISTINCT ON (partner_shipping_id)
                partner_shipping_id, pickup_location_data
            FROM sale_order so
            WHERE {_PICKUP_DATA}
            ORDER BY partner_shipping_id, id DESC
        ) last_order
        WHERE last_order.partner_shipping_id = partner.id
            AND partner.is_pickup_location
            AND partner.pickup_location_data IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    if not openupgrade.column_exists(
        env.cr, "res_partner", "is_pickup_location"
    ) or not openupgrade.column_exists(env.cr, "sale_order", "pickup_location_data"):
        return
    res_partner_pickup_address_pending_orders(env)
    split_shared_pickup_addresses(
        env,
        f"CASE WHEN {_PICKUP_DATA} THEN so.pickup_location_data END",
        {"pickup_location_data": False},
    )
    res_partner_pickup_location_data(env)
