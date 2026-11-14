# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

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


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_xmlids(env.cr, _renamed_xmlids)
    _provider_active_is_live(env)
