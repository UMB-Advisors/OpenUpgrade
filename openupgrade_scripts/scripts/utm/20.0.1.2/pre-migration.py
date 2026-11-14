# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# new noupdate records whose name a v19 database may already use (names are unique)
_new_records = [
    ("utm_medium_messaging", "utm.medium", "Messaging"),
    ("utm_medium_social_media", "utm.medium", "Social Media"),
    ("utm_source_google", "utm.source", "Google"),
    ("utm_source_instagram", "utm.source", "Instagram"),
    ("utm_source_livechat", "utm.source", "Livechat"),
    ("utm_source_survey", "utm.source", "Survey"),
    ("utm_source_youtube", "utm.source", "YouTube"),
]


def attach_new_xmlids(env):
    """
    Give the new data records' xmlids to existing records of the same name, so the
    module update doesn't create a second one named "<name> [2]"
    """
    for name, model, value in _new_records:
        env.cr.execute(
            "SELECT 1 FROM ir_model_data WHERE module = 'utm' AND name = %s",
            (name,),
        )
        if env.cr.fetchone():
            continue
        env.cr.execute(
            f"SELECT id FROM {model.replace('.', '_')} WHERE name = %s", (value,)
        )
        row = env.cr.fetchone()
        if row:
            openupgrade.add_xmlid(env.cr, "utm", name, model, row[0], noupdate=True)


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_xmlids(
        env.cr, [("crm_livechat.utm_source_livechat", "utm.utm_source_livechat")]
    )
    attach_new_xmlids(env)
