# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

from odoo.addons.payment import setup_provider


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


def transfer_pending_msg(env):
    """
    v19 filled the wire transfer pending_msg with the company's bank accounts
    (action_recompute_pending_msg). v20 renders the bank details from the new
    partner_bank_id under a short generic message instead, so the v19 text would
    show the accounts twice. Replace it where it is empty or still the generated
    text (the English one exactly, the others by structure); leave customized
    messages alone.
    """
    structure = (
        r"^<div><h5>{}</h5><p><br></p><h6>{}</h6>"
        r"<ul>(<li><pre>[^<]*</pre></li>)*</ul><p><br></p></div>$"
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE payment_provider p
        SET pending_msg = %s::jsonb
        WHERE p.custom_mode = 'wire_transfer'
            AND coalesce(p.pending_msg->>'en_US', '') ~ %s
            AND NOT EXISTS (
                SELECT 1 FROM jsonb_each_text(coalesce(p.pending_msg, '{}'::jsonb)) v
                WHERE v.value !~ %s
            )
        """,
        (
            '{"en_US": "<p>Please find the payment details below.</p>"}',
            # the English text is known: any edit to it keeps the message
            "^$|"
            + structure.format(
                "Please use the following transfer details", "Bank Accounts?"
            ),
            structure.format("[^<]*", "[^<]*"),
        ),
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.load_data(env, "payment_custom", "20.0.2.0/noupdate_changes_work.xml")
    provider_redirect_form_view(env)
    transfer_pending_msg(env)
    # set up the new provider as installing payment_custom does on 20.0: activate
    # its default payment method, copy it to the other companies
    setup_provider(env, "custom", custom_mode="pay_on_invoice")
