# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def fill_utm_reference(env, table):
    """
    v19 linked an order or invoice to a mailing through the mailing's own UTM
    source; v20 counts them by utm_reference. Sources shared by several mailings,
    and data sources (with a module xmlid) a mailing was set to, are left alone:
    they can't tell which mailing, if any, the record came from. An __export__
    xmlid only means the source was exported once, so it doesn't count.
    """
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE {table} rec
        SET utm_reference = 'mailing.mailing,' || mailing.id
        FROM (
            SELECT source_id, min(id) AS id
            FROM mailing_mailing
            WHERE source_id IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1 FROM ir_model_data imd
                    WHERE imd.model = 'utm.source' AND imd.res_id = source_id
                        AND imd.module != '__export__'
                )
            GROUP BY source_id
            HAVING count(*) = 1
        ) mailing
        WHERE rec.source_id = mailing.source_id AND rec.utm_reference IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    fill_utm_reference(env, "sale_order")
    fill_utm_reference(env, "account_move")
