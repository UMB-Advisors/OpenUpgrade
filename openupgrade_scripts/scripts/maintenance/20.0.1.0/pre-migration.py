# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from urllib.parse import urlsplit

from markupsafe import Markup
from openupgradelib import openupgrade

_renamed_columns = {
    "maintenance_request": [
        ("archive", None),
        ("kanban_state", None),
        ("request_date", None),
        ("user_id", None),
    ],
    "maintenance_stage": [("done", None)],
}


def _fill_state(env):
    """
    v19 kept a request's status in three places, v20 has one state. A cancelled
    (archived) request is cancelled, a request in a done stage is done, otherwise its
    kanban state maps to the new key. Filled before the ORM adds the column, so no
    request gets the default 'normal'.
    """
    archive = openupgrade.get_legacy_name("archive")
    kanban_state = openupgrade.get_legacy_name("kanban_state")
    done = openupgrade.get_legacy_name("done")
    openupgrade.logged_query(
        env.cr, "ALTER TABLE maintenance_request ADD COLUMN state VARCHAR"
    )
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE maintenance_request request
        SET state = CASE
            WHEN request.{archive} THEN 'cancelled'
            WHEN stage.{done} THEN 'done'
            WHEN request.{kanban_state} = 'blocked' THEN 'changes_requested'
            WHEN request.{kanban_state} = 'done' THEN 'approved'
            ELSE 'normal'
        END
        FROM maintenance_request r
        LEFT JOIN maintenance_stage stage ON stage.id = r.stage_id
        WHERE r.id = request.id
        """,
    )


def _fill_user_ids(env):
    """
    user_id becomes the many2many user_ids. Create its table here so the ORM doesn't
    compute it: the compute adds the equipment's technician and drops users of other
    companies, while each request should keep the technician it had.
    """
    openupgrade.logged_query(
        env.cr,
        """
        CREATE TABLE maintenance_request_res_users_rel (
            maintenance_request_id INTEGER NOT NULL,
            res_users_id INTEGER NOT NULL,
            PRIMARY KEY (maintenance_request_id, res_users_id)
        );
        CREATE INDEX ON maintenance_request_res_users_rel
            (res_users_id, maintenance_request_id)
        """,
    )
    openupgrade.logged_query(
        env.cr,
        f"""
        INSERT INTO maintenance_request_res_users_rel
            (maintenance_request_id, res_users_id)
        SELECT id, {openupgrade.get_legacy_name("user_id")}
        FROM maintenance_request
        WHERE {openupgrade.get_legacy_name("user_id")} IS NOT NULL
        """,
    )


def _keep_instructions(env):
    """
    v20 keeps only the text instructions. A Google Slide link is appended to them, an
    instruction PDF becomes an ordinary attachment of its request. This SQL bypasses
    the HTML sanitizer, so only an http(s) URL becomes a link, anything else is text.
    """
    env.cr.execute(
        """
        SELECT id, instruction_text, instruction_google_slide
        FROM maintenance_request
        WHERE instruction_type = 'google_slide'
            AND COALESCE(instruction_google_slide, '') != ''
        """
    )
    for request_id, text, url in env.cr.fetchall():
        url = url.strip()
        if urlsplit(url).scheme.lower() in ("http", "https"):
            link = Markup('<p><a href="{0}" target="_blank">{0}</a></p>').format(url)
        else:
            link = Markup("<p>{}</p>").format(url)
        env.cr.execute(
            "UPDATE maintenance_request SET instruction_text = %s WHERE id = %s",
            (Markup(text or "") + link, request_id),
        )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE ir_attachment
        SET res_field = NULL,
            name = CASE WHEN name = 'instruction_pdf' THEN 'instructions.pdf'
                ELSE name END
        WHERE res_model = 'maintenance.request' AND res_field = 'instruction_pdf'
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_columns(env.cr, _renamed_columns)
    _fill_state(env)
    _fill_user_ids(env)
    _keep_instructions(env)
