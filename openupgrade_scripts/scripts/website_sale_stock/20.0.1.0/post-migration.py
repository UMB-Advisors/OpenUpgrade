# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def product_stock_notification(env):
    """
    v19 back-in-stock subscriptions were a many2many product.product <-> res.partner
    (stock_notification_product_partner_rel), mailed by a cron for the website
    get_current_website() returned without a request: a website whose domain is ''
    if any, else the first website by sequence. v20 stores one
    product.stock.notification per product, partner and website.
    """
    if not openupgrade.table_exists(env.cr, "stock_notification_product_partner_rel"):
        return
    openupgrade.logged_query(
        env.cr,
        """
        INSERT INTO product_stock_notification_rel
            (product_id, partner_id, website_id,
             create_uid, create_date, write_uid, write_date)
        SELECT rel.product_product_id, rel.res_partner_id, website.id,
            %(uid)s, now() AT TIME ZONE 'UTC', %(uid)s, now() AT TIME ZONE 'UTC'
        FROM stock_notification_product_partner_rel rel,
            (
                SELECT id FROM website
                ORDER BY domain IS DISTINCT FROM '', sequence, id
                LIMIT 1
            ) website
        ON CONFLICT DO NOTHING
        """,
        {"uid": env.uid},
    )


def split_shared_pickup_addresses(env):
    """
    v19 reused a pickup address for every confirmed order of the same customer to the
    same street and city, whatever its carrier; v20 ties a pickup address to one
    carrier. Each carrier after the one of the latest order gets its own copy of the
    address (stock_delivery already split them per pickup point and copied
    pickup_location_data), and the order's pickings follow (v20 refuses to confirm or
    validate a pickup picking whose address belongs to another carrier).
    """
    env.cr.execute(
        """
        SELECT so.partner_shipping_id, array_agg(so.id ORDER BY so.id)
        FROM sale_order so
        JOIN res_partner partner ON partner.id = so.partner_shipping_id
        WHERE partner.is_pickup_location AND so.carrier_id IS NOT NULL
        GROUP BY so.partner_shipping_id, so.carrier_id
        ORDER BY so.partner_shipping_id, max(so.id) DESC
        """
    )
    kept = set()
    for partner_id, order_ids in env.cr.fetchall():
        if partner_id not in kept:
            kept.add(partner_id)
            continue
        partner = env["res.partner"].browse(partner_id)
        address = partner.copy({"name": partner.name})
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


def res_partner_pickup_delivery_method(env):
    """
    v19 pickup point addresses (delivery res.partner#is_pickup_location) get the
    carrier of the last sale order shipped to them, which after the split above is the
    carrier of all of them: v20 recognises pickup addresses by
    pickup_delivery_method_id. Quotations got their pickup address in stock_delivery.
    The v19 columns are left in place by the framework.
    """
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE res_partner partner
        SET pickup_delivery_method_id = last_order.carrier_id
        FROM (
            SELECT DISTINCT ON (partner_shipping_id) partner_shipping_id, carrier_id
            FROM sale_order
            WHERE carrier_id IS NOT NULL
            ORDER BY partner_shipping_id, id DESC
        ) last_order
        WHERE last_order.partner_shipping_id = partner.id
            AND partner.is_pickup_location
            AND partner.pickup_delivery_method_id IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    product_stock_notification(env)
    if openupgrade.column_exists(env.cr, "res_partner", "is_pickup_location"):
        split_shared_pickup_addresses(env)
        res_partner_pickup_delivery_method(env)
