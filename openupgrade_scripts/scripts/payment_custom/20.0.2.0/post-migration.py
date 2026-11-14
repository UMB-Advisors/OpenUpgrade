# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def provider_redirect_form_view(env):
    """
    v20 deletes payment_custom.redirect_form and its noupdate provider data points
    the custom providers at payment.generic_redirect_form instead. Providers keep
    the noupdate v19 value, so the view can't be deleted (foreign key) and stays
    orphaned. Point them at the generic form, as v20 data does.
    """
    old_view = env.ref("payment_custom.redirect_form", raise_if_not_found=False)
    if not old_view:
        return
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE payment_provider
        SET redirect_form_view_id = %s
        WHERE redirect_form_view_id = %s
        """,
        (env.ref("payment.generic_redirect_form").id, old_view.id),
    )


@openupgrade.migrate()
def migrate(env, version):
    provider_redirect_form_view(env)
