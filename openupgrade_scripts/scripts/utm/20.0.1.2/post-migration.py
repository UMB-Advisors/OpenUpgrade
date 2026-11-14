# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

_removed_xmlids = [
    "utm.utm_medium_banner",
    "utm.utm_medium_facebook",
    "utm.utm_medium_google_adwords",
    "utm.utm_medium_linkedin",
    "utm.utm_medium_television",
    "utm.utm_medium_twitter",
    "utm.utm_source_search_engine",
]


def _is_referenced(env, table, res_id):
    """Whether any foreign key column (many2one or many2many) points to the row"""
    env.cr.execute(
        """
        SELECT cl.relname, att.attname
        FROM pg_constraint con
        JOIN pg_class cl ON cl.oid = con.conrelid
        JOIN pg_attribute att
            ON att.attrelid = con.conrelid AND att.attnum = con.conkey[1]
        WHERE con.contype = 'f' AND con.confrelid = %s::regclass
        """,
        (table,),
    )
    for ref_table, ref_column in env.cr.fetchall():
        env.cr.execute(
            f'SELECT 1 FROM "{ref_table}" WHERE "{ref_column}" = %s LIMIT 1',
            (res_id,),
        )
        if env.cr.fetchone():
            return True
    return False


def delete_unused_removed_records(env):
    """
    The v19 media and source dropped from the data are deleted only when unused:
    the foreign keys to them are ondelete set null, so deleting a used one would
    blank the medium/source of leads, orders and mailings
    """
    unused = []
    for xmlid in _removed_xmlids:
        record = env.ref(xmlid, raise_if_not_found=False)
        if record and not _is_referenced(env, record._table, record.id):
            unused.append(xmlid)
    openupgrade.delete_records_safely_by_xml_id(env, unused)


def rename_source_mailing(env):
    """noupdate_changes.xml renames it, but source names are unique and editable"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE utm_source source
        SET name = 'Mass Mailing'
        FROM ir_model_data imd
        WHERE imd.module = 'utm' AND imd.name = 'utm_source_mailing'
            AND imd.res_id = source.id AND source.name = 'Lead Recall'
            AND NOT EXISTS (
                SELECT 1 FROM utm_source other WHERE other.name = 'Mass Mailing'
            )
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    delete_unused_removed_records(env)
    rename_source_mailing(env)
