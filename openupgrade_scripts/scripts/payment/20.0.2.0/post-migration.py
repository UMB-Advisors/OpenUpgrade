# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)


def _unlink_obsolete_methods(env):
    """
    Remove the payment.method rows that pre-migration found no provider for (only
    linked to placeholders of uninstalled provider modules, or to nothing). A fresh
    v20 database has none of them; each provider module creates its own on install.
    The ORM removes their image attachments and xmlids. Its guard refuses to delete
    the 'unknown' method (v20 moved it to payment_demo), so that one is removed in
    SQL, its files marked for garbage collection.
    """
    env.cr.execute(
        """
        SELECT id FROM payment_method
        WHERE id NOT IN (SELECT new_id FROM openupgrade_payment_method_split)
        ORDER BY id
        """
    )
    methods = env["payment.method"].with_context(active_test=False)
    methods = methods.browse([i for (i,) in env.cr.fetchall()])
    refused = methods.filtered(lambda m: m.code == "unknown")
    try:
        with env.cr.savepoint():
            (methods - refused).unlink()
    except Exception:  # noqa: BLE001
        for method in methods - refused:
            try:
                with env.cr.savepoint():
                    method.unlink()
            except Exception as error:  # noqa: BLE001
                # it keeps its provider_id, so nothing breaks
                _logger.warning(
                    "Could not delete payment method %s: %s", method.id, error
                )
    if refused:
        ids = tuple(refused.ids)
        env.cr.execute(
            """
            SELECT DISTINCT store_fname FROM ir_attachment
            WHERE res_model = 'payment.method' AND res_id IN %s
                AND store_fname IS NOT NULL
            """,
            (ids,),
        )
        for (fname,) in env.cr.fetchall():
            env["ir.attachment"]._mark_for_gc(fname)
        for query in (
            "DELETE FROM ir_attachment WHERE res_model = %s AND res_id IN %s",
            "DELETE FROM ir_model_data WHERE model = %s AND res_id IN %s",
        ):
            openupgrade.logged_query(env.cr, query, ("payment.method", ids))
        openupgrade.logged_query(
            env.cr, "DELETE FROM payment_method WHERE id IN %s", (ids,)
        )
        env["payment.method"].invalidate_model()
    _logger.info(
        "Deleted %s of %s obsolete payment methods",
        len(methods) - len(methods.exists()),
        len(methods),
    )
    openupgrade.logged_query(env.cr, "DROP TABLE openupgrade_payment_method_split")


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.load_data(env, "payment", "20.0.2.0/noupdate_changes_work.xml")
    _unlink_obsolete_methods(env)
