# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging
import os

from lxml import etree
from openupgradelib import openupgrade

from odoo.modules.module import get_manifest, get_module_path

_logger = logging.getLogger(__name__)

_renamed_xmlids = [
    # same model, same code (model._cron_post_process()), v20 only renamed it
    ("payment.cron_post_process_payment_tx", "payment.post_processing_cron"),
]


def _provider_active_is_live(env):
    """
    v20 drops payment.provider.state (disabled/test/enabled) for is_live and active.

    - enabled -> is_live
    - test -> not is_live, active
    - disabled -> archived, but only if the provider's module is installed or it has
      no module. Placeholders of uninstalled provider modules are disabled in v19 and
      stay active, as on a fresh v20 database, where they are never archived.

    Both columns are created here, else the ORM would set active on every row.
    """
    openupgrade.add_columns(
        env,
        [
            ("payment.provider", "active", "boolean", True, "payment_provider"),
            ("payment.provider", "is_live", "boolean", False, "payment_provider"),
        ],
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE payment_provider
        SET is_live = TRUE
        WHERE state = 'enabled'
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE payment_provider p
        SET active = FALSE
        WHERE p.state = 'disabled'
            AND (
                p.module_id IS NULL
                OR EXISTS (
                    SELECT 1 FROM ir_module_module m
                    WHERE m.id = p.module_id
                        AND m.state IN ('installed', 'to upgrade')
                )
            )
        """,
    )


_STANDARD = """
    EXISTS (
        SELECT 1 FROM ir_model_data d
        WHERE d.model = 'payment.method' AND d.res_id = {}.id
            AND d.module NOT IN ('__export__', '__import__')
    )
"""


def _split_pairs(env, v20_xmlids):
    """
    Collect the (method, provider) pairs that need a v20 payment.method row in
    openupgrade_payment_method_split. linked says the v19 provider offered the
    method; rows only kept for history are archived.

    - links to providers whose module is installed, or that have no module; a
      method created by hand (no data xmlid) and linked to none of those is kept
      on its lowest linked provider rather than deleted
    - for a method referenced from another table, its lowest linked provider
    - the provider of every transaction and token, whatever its module state
    - a brand follows its primary method: a brand pair gives its primary one, and
      each linked pair of the primary gives the brand a pair if it is active (shown
      on the v19 payment form), was created by hand, or the v20 data of that kind
      of provider has it

    Links of data methods to placeholders of uninstalled provider modules get no
    row: a fresh v20 database has none, and the module creates them on install.
    """
    cr = env.cr
    openupgrade.logged_query(
        cr,
        """
        CREATE TABLE openupgrade_payment_method_split (
            method_id INTEGER NOT NULL,
            provider_id INTEGER NOT NULL,
            linked BOOLEAN NOT NULL,
            new_id INTEGER,
            PRIMARY KEY (method_id, provider_id)
        )
        """,
    )
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO openupgrade_payment_method_split (method_id, provider_id, linked)
        SELECT r.payment_method_id, r.payment_provider_id, TRUE
        FROM payment_method_payment_provider_rel r
        JOIN payment_method pm ON pm.id = r.payment_method_id
        JOIN payment_provider p ON p.id = r.payment_provider_id
        LEFT JOIN ir_module_module m ON m.id = p.module_id
        WHERE m.id IS NULL OR m.state IN ('installed', 'to upgrade')
        """,
    )
    openupgrade.logged_query(
        cr,
        f"""
        INSERT INTO openupgrade_payment_method_split (method_id, provider_id, linked)
        SELECT r.payment_method_id, min(r.payment_provider_id), TRUE
        FROM payment_method_payment_provider_rel r
        JOIN payment_method pm ON pm.id = r.payment_method_id
        WHERE pm.primary_payment_method_id IS NULL
            AND NOT {_STANDARD.format("pm")}
            AND pm.id NOT IN (SELECT method_id FROM openupgrade_payment_method_split)
        GROUP BY 1
        """,
    )
    references = _external_references(env)
    _referenced_elsewhere(env, references)
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO openupgrade_payment_method_split (method_id, provider_id, linked)
        SELECT payment_method_id, provider_id, FALSE FROM payment_transaction
        WHERE payment_method_id IS NOT NULL AND provider_id IS NOT NULL
        UNION
        SELECT payment_method_id, provider_id, FALSE FROM payment_token
        WHERE payment_method_id IS NOT NULL AND provider_id IS NOT NULL
        ON CONFLICT DO NOTHING
        """,
    )
    _deduplicate_codes(env, references)
    openupgrade.logged_query(
        cr,
        """
        INSERT INTO openupgrade_payment_method_split (method_id, provider_id, linked)
        SELECT pm.primary_payment_method_id, s.provider_id, bool_or(s.linked)
        FROM openupgrade_payment_method_split s
        JOIN payment_method pm ON pm.id = s.method_id
        WHERE pm.primary_payment_method_id IS NOT NULL
        GROUP BY 1, 2
        ON CONFLICT (method_id, provider_id) DO UPDATE
        SET linked = openupgrade_payment_method_split.linked OR EXCLUDED.linked
        """,
    )
    openupgrade.logged_query(
        cr,
        f"""
        INSERT INTO openupgrade_payment_method_split (method_id, provider_id, linked)
        SELECT brand.id, s.provider_id, bool_or(s.linked)
        FROM openupgrade_payment_method_split s
        JOIN payment_method brand ON brand.primary_payment_method_id = s.method_id
        JOIN payment_provider p ON p.id = s.provider_id
        WHERE s.linked AND (
            brand.active OR (p.code, brand.code) IN %s
            OR NOT {_STANDARD.format("brand")}
        )
        GROUP BY 1, 2
        ON CONFLICT (method_id, provider_id) DO UPDATE
        SET linked = openupgrade_payment_method_split.linked OR EXCLUDED.linked
        """,
        (_v20_provider_codes(env, v20_xmlids),),
    )
    _deduplicate_codes(env, references)


def _external_references(env):
    """(table, column) of the single-column foreign keys to payment_method that
    this script doesn't otherwise handle (add-ons, customizations)"""
    env.cr.execute(
        """
        SELECT c.conrelid::regclass::text, a.attname
        FROM pg_constraint c
        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
        WHERE c.contype = 'f' AND c.confrelid = 'payment_method'::regclass
            AND array_length(c.conkey, 1) = 1
            AND c.conrelid::regclass::text NOT IN (
                'payment_method', 'payment_method_payment_provider_rel',
                'payment_method_res_country_rel', 'payment_method_res_currency_rel',
                'payment_token', 'payment_transaction'
            )
        """
    )
    return env.cr.fetchall()


def _referenced_elsewhere(env, references):
    """
    A method referenced from a table outside payment is kept on its lowest linked
    provider, so deleting it can't cascade or clear the reference.
    """
    for table, column in references:
        openupgrade.logged_query(
            env.cr,
            f"""
            INSERT INTO openupgrade_payment_method_split
                (method_id, provider_id, linked)
            SELECT r.payment_method_id, min(r.payment_provider_id), TRUE
            FROM payment_method_payment_provider_rel r
            WHERE r.payment_method_id IN (SELECT "{column}" FROM {table})
                AND r.payment_method_id NOT IN (
                    SELECT method_id FROM openupgrade_payment_method_split
                )
            GROUP BY 1
            ON CONFLICT DO NOTHING
            """,
        )


def _deduplicate_codes(env, references):
    """
    v19 allowed two methods with one code (a duplicated method) on a provider; v20
    has UNIQUE(provider_id, code). Keep one per provider and code (data before hand
    made, active before archived, lowest id), and move that provider's tokens and
    transactions of the others to it. A method merged on all of its providers
    hands its brands, xmlids and outside references to the method it was merged
    into, and is deleted in post-migration.
    """
    cr = env.cr
    cr.execute(
        """
        SELECT provider_id, method_id, kept_id, linked FROM (
            SELECT s.provider_id, s.method_id, s.linked,
                first_value(s.method_id) OVER (
                    PARTITION BY s.provider_id, pm.code
                    ORDER BY EXISTS (
                        SELECT 1 FROM ir_model_data d
                        WHERE d.model = 'payment.method' AND d.res_id = pm.id
                            AND d.module NOT IN ('__export__', '__import__')
                    ) DESC, pm.active DESC, s.method_id
                ) AS kept_id
            FROM openupgrade_payment_method_split s
            JOIN payment_method pm ON pm.id = s.method_id
        ) ranked
        WHERE method_id <> kept_id
        ORDER BY method_id, provider_id
        """
    )
    merged_into = {}
    for provider_id, method_id, kept_id, linked in cr.fetchall():
        merged_into.setdefault(method_id, kept_id)
        args = {"p": provider_id, "m": method_id, "k": kept_id, "l": linked}
        for table in ("payment_token", "payment_transaction"):
            openupgrade.logged_query(
                cr,
                f"""
                UPDATE {table} SET payment_method_id = %(k)s
                WHERE provider_id = %(p)s AND payment_method_id = %(m)s
                """,
                args,
            )
        openupgrade.logged_query(
            cr,
            """
            UPDATE openupgrade_payment_method_split SET linked = linked OR %(l)s
            WHERE method_id = %(k)s AND provider_id = %(p)s;
            DELETE FROM openupgrade_payment_method_split
            WHERE method_id = %(m)s AND provider_id = %(p)s
            """,
            args,
        )
    for method_id, kept_id in merged_into.items():
        cr.execute(
            "SELECT 1 FROM openupgrade_payment_method_split WHERE method_id = %s",
            (method_id,),
        )
        if cr.fetchone():
            continue
        args = {"m": method_id, "k": kept_id}
        openupgrade.logged_query(
            cr,
            """
            UPDATE payment_method SET primary_payment_method_id = %(k)s
            WHERE primary_payment_method_id = %(m)s;
            UPDATE ir_model_data SET res_id = %(k)s
            WHERE model = 'payment.method' AND res_id = %(m)s
            """,
            args,
        )
        for table, column in references:
            openupgrade.logged_query(
                cr,
                f'UPDATE {table} SET "{column}" = %(k)s WHERE "{column}" = %(m)s',
                args,
            )


def _v20_provider_codes(env, v20_xmlids):
    """(provider code, method code) pairs of the v20 data, for any provider row"""
    codes = {("", "")}
    for provider_xmlid, code in v20_xmlids:
        module, name = provider_xmlid.split(".", 1)
        env.cr.execute(
            """
            SELECT p.code FROM payment_provider p
            JOIN ir_model_data d ON d.model = 'payment.provider' AND d.res_id = p.id
            WHERE d.module = %s AND d.name = %s
            """,
            (module, name),
        )
        codes.update((provider_code, code) for (provider_code,) in env.cr.fetchall())
    return tuple(codes)


def _choose_keepers(env, v20_xmlids):
    """
    Each v19 row keeps its id for one of its pairs (the keeper); the other pairs get
    a new id. The keeper is, in this order of preference, the pair whose provider and
    code the v20 data gives the row's current xmlid (so noupdate data finds it where
    it expects it), a pair the v20 data defines at all, a linked pair, a pair on a
    provider with an xmlid (not a per-company copy), and else the lowest provider id.
    """
    cr = env.cr
    cr.execute(
        """
        SELECT s.method_id, s.provider_id, s.linked, pm.code,
            (SELECT d.module || '.' || d.name FROM ir_model_data d
             WHERE d.model = 'payment.provider' AND d.res_id = s.provider_id
             ORDER BY d.id LIMIT 1),
            (SELECT d.module || '.' || d.name FROM ir_model_data d
             WHERE d.model = 'payment.method' AND d.res_id = s.method_id
             ORDER BY d.id LIMIT 1)
        FROM openupgrade_payment_method_split s
        JOIN payment_method pm ON pm.id = s.method_id
        ORDER BY s.method_id, s.provider_id
        """
    )
    by_method = {}
    for (
        method_id,
        provider_id,
        linked,
        code,
        provider_xmlid,
        method_xmlid,
    ) in cr.fetchall():
        target = v20_xmlids.get((provider_xmlid, code))
        rank = (
            not (target and target == method_xmlid),
            not target,
            not linked,
            not provider_xmlid,
            provider_id,
        )
        by_method.setdefault(method_id, []).append((rank, provider_id))
    for method_id, pairs in by_method.items():
        keeper = min(pairs)[1]
        cr.execute(
            """
            UPDATE openupgrade_payment_method_split
            SET new_id = CASE WHEN provider_id = %(keeper)s THEN method_id
                ELSE nextval('payment_method_id_seq') END
            WHERE method_id = %(method)s
            """,
            {"keeper": keeper, "method": method_id},
        )


def _columns(cr, table, exclude):
    cr.execute(
        """
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = %s
        ORDER BY ordinal_position
        """,
        (table,),
    )
    return [c for (c,) in cr.fetchall() if c not in exclude]


def _copy_rows(env):
    """
    Insert the non-keeper rows as copies of their v19 row, with the copied image
    attachments and country/currency links, as v20's payment.provider.copy() does.
    Brand copies point at their primary's row for the same provider.
    """
    cr = env.cr
    cols = _columns(cr, "payment_method", {"id", "provider_id"})
    collist = ", ".join(f'"{c}"' for c in cols)
    srclist = ", ".join(f'pm."{c}"' for c in cols)
    openupgrade.logged_query(
        cr,
        f"""
        INSERT INTO payment_method (id, provider_id, {collist})
        SELECT s.new_id, s.provider_id, {srclist}
        FROM openupgrade_payment_method_split s
        JOIN payment_method pm ON pm.id = s.method_id
        WHERE s.new_id <> s.method_id
        """,
    )
    openupgrade.logged_query(
        cr,
        """
        UPDATE payment_method pm
        SET provider_id = s.provider_id
        FROM openupgrade_payment_method_split s
        WHERE s.new_id = pm.id AND s.new_id = s.method_id
        """,
    )
    openupgrade.logged_query(
        cr,
        """
        UPDATE payment_method brand
        SET primary_payment_method_id = sp.new_id
        FROM openupgrade_payment_method_split sb, openupgrade_payment_method_split sp
        WHERE sb.new_id = brand.id
            AND sp.method_id = brand.primary_payment_method_id
            AND sp.provider_id = brand.provider_id
            AND sp.new_id <> brand.primary_payment_method_id
        """,
    )
    for rel, other in (
        ("payment_method_res_country_rel", "res_country_id"),
        ("payment_method_res_currency_rel", "res_currency_id"),
    ):
        if not openupgrade.table_exists(cr, rel):
            continue
        openupgrade.logged_query(
            cr,
            f"""
            INSERT INTO {rel} (payment_method_id, {other})
            SELECT s.new_id, r.{other}
            FROM openupgrade_payment_method_split s
            JOIN {rel} r ON r.payment_method_id = s.method_id
            WHERE s.new_id <> s.method_id
            ON CONFLICT DO NOTHING
            """,
        )
    cols = _columns(cr, "ir_attachment", {"id", "res_id"})
    collist = ", ".join(f'"{c}"' for c in cols)
    srclist = ", ".join(f'a."{c}"' for c in cols)
    openupgrade.logged_query(
        cr,
        f"""
        INSERT INTO ir_attachment (res_id, {collist})
        SELECT s.new_id, {srclist}
        FROM openupgrade_payment_method_split s
        JOIN ir_attachment a ON a.res_model = 'payment.method'
            AND a.res_id = s.method_id
        WHERE s.new_id <> s.method_id
        """,
    )


def _archive_unlinked(env):
    """Rows only kept for a transaction or token were not offered: archive them."""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE payment_method pm
        SET active = FALSE
        FROM openupgrade_payment_method_split s
        WHERE s.new_id = pm.id AND NOT s.linked AND pm.active
        """,
    )


def _repoint_references(env):
    """Tokens and transactions use the row of their own provider."""
    for table in ("payment_token", "payment_transaction"):
        openupgrade.logged_query(
            env.cr,
            f"""
            UPDATE {table} t
            SET payment_method_id = s.new_id
            FROM openupgrade_payment_method_split s
            WHERE s.method_id = t.payment_method_id
                AND s.provider_id = t.provider_id
                AND s.new_id <> s.method_id
            """,
        )


def _obsolete_rows(env):
    """
    Rows without any pair are removed in post-migration (with the ORM, so their
    image attachments are garbage collected). Until then they need a provider for
    the NOT NULL, one that has no row with their code yet, so the unique constraint
    can be added. They are gone before any provider module's v20 data loads.
    """
    cr = env.cr
    cr.execute(
        """
        SELECT id FROM payment_method
        WHERE provider_id IS NULL
        ORDER BY id
        """
    )
    for (method_id,) in cr.fetchall():
        cr.execute(
            """
            UPDATE payment_method pm
            SET provider_id = (
                SELECT min(p.id) FROM payment_provider p
                WHERE NOT EXISTS (
                    SELECT 1 FROM payment_method other
                    WHERE other.provider_id = p.id AND other.code = pm.code
                )
            )
            WHERE pm.id = %s
            """,
            (method_id,),
        )
    # a merged duplicate whose code every provider already has: give it a code of
    # its own until post-migration deletes it
    openupgrade.logged_query(
        cr,
        """
        UPDATE payment_method
        SET code = code || '_openupgrade_obsolete_' || id,
            provider_id = (SELECT min(id) FROM payment_provider)
        WHERE provider_id IS NULL
        """,
    )


def _v20_method_xmlids(env):
    """
    Map (provider xmlid, code) to the xmlid of every payment.method that the v20 data
    of an installed module or of any provider's module defines, e.g.
    (payment.payment_provider_stripe, card) to payment_stripe.payment_method_card.
    Uninstalled provider modules count too: a row kept for an old transaction must
    carry the xmlid, or installing the module later violates the unique constraint.
    The analysis' "[renamed to X module]" names one module per v19 xmlid, but codes
    like card exist in many provider modules, so the data files are read instead.
    """
    env.cr.execute(
        """
        SELECT name FROM ir_module_module
        WHERE state IN ('installed', 'to upgrade')
            OR id IN (SELECT module_id FROM payment_provider)
        """
    )
    result = {}
    for (module,) in env.cr.fetchall():
        path = get_module_path(module, display_warning=False)
        if not path:
            continue

        def qualify(xmlid, module=module):
            return xmlid if "." in xmlid else f"{module}.{xmlid}"

        for data_file in get_manifest(module).get("data", []):
            if not data_file.endswith(".xml"):
                continue
            try:
                with open(os.path.join(path, data_file), "rb") as data:
                    content = data.read()
            except OSError:
                continue
            if b"payment.method" not in content:
                continue
            try:
                root = etree.fromstring(content)
            except etree.XMLSyntaxError as error:
                _logger.warning("Skipping %s/%s: %s", module, data_file, error)
                continue
            for record in root.iter("record"):
                code = record.find("field[@name='code']")
                provider = record.find("field[@name='provider_id']")
                if (
                    record.get("model") != "payment.method"
                    or code is None
                    or provider is None
                    or not provider.get("ref")
                ):
                    continue
                result[(qualify(provider.get("ref")), code.text.strip())] = qualify(
                    record.get("id")
                )
    return result


def _method_xmlids(env, v20_xmlids):
    """
    Give each kept row the xmlid that the v20 data of its provider's module uses
    for it, so that module's noupdate data matches the row instead of creating a
    duplicate that violates UNIQUE(provider_id, code). The keeper reuses its v19
    xmlid record (keeping its noupdate flag); copies get a new noupdate xmlid. The
    v19 payment.payment_method_* xmlids of kept rows are dropped: v20 payment
    defines no payment methods. Obsolete rows keep theirs until post-migration.
    """
    cr = env.cr
    cr.execute(
        """
        SELECT s.new_id, s.new_id = s.method_id, pm.code,
            (SELECT d.module || '.' || d.name FROM ir_model_data d
             WHERE d.model = 'payment.provider' AND d.res_id = s.provider_id
             ORDER BY d.id LIMIT 1)
        FROM openupgrade_payment_method_split s
        JOIN payment_method pm ON pm.id = s.new_id
        """
    )
    for new_id, is_keeper, code, provider_xmlid in cr.fetchall():
        target = v20_xmlids.get((provider_xmlid, code))
        if not target:
            continue
        module, name = target.split(".", 1)
        cr.execute(
            """
            SELECT id, model, res_id FROM ir_model_data
            WHERE module = %s AND name = %s
            """,
            (module, name),
        )
        existing = cr.fetchone()
        if existing:
            if existing[1:] != ("payment.method", new_id):
                openupgrade.logged_query(
                    cr,
                    "UPDATE ir_model_data SET model = 'payment.method', res_id = %s "
                    "WHERE id = %s",
                    (new_id, existing[0]),
                )
            continue
        cr.execute(
            """
            SELECT id FROM ir_model_data
            WHERE model = 'payment.method' AND module = 'payment' AND res_id = %s
            ORDER BY id LIMIT 1
            """,
            (new_id,),
        )
        own = cr.fetchone()
        if is_keeper and own:
            openupgrade.logged_query(
                cr,
                "UPDATE ir_model_data SET module = %s, name = %s WHERE id = %s",
                (module, name, own[0]),
            )
        else:
            openupgrade.logged_query(
                cr,
                """
                INSERT INTO ir_model_data
                    (module, name, model, res_id, noupdate, create_date, write_date)
                VALUES (%s, %s, 'payment.method', %s, TRUE,
                    (now() at time zone 'UTC'), (now() at time zone 'UTC'))
                """,
                (module, name, new_id),
            )
    openupgrade.logged_query(
        cr,
        """
        DELETE FROM ir_model_data d
        USING openupgrade_payment_method_split s
        WHERE d.model = 'payment.method' AND d.module = 'payment'
            AND d.res_id = s.new_id
        """,
    )


def _payment_method_provider_id(env):
    """
    v19 payment.method rows were shared by providers (provider_ids many2many); v20
    gives each row one required provider_id with UNIQUE(provider_id, code). Fill it
    here, before payment's models load, so the NOT NULL and unique constraints can
    be added.
    """
    openupgrade.add_columns(
        env,
        [("payment.method", "provider_id", "many2one", None, "payment_method")],
    )
    v20_xmlids = _v20_method_xmlids(env)
    _split_pairs(env, v20_xmlids)
    _choose_keepers(env, v20_xmlids)
    _copy_rows(env)
    _archive_unlinked(env)
    _repoint_references(env)
    _obsolete_rows(env)
    _method_xmlids(env, v20_xmlids)


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_xmlids(env.cr, _renamed_xmlids)
    _provider_active_is_live(env)
    _payment_method_provider_id(env)
