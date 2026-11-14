# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# fields removed in v20: keep their values in legacy columns
_legacy_columns = {
    "crm_lead": [("email_cc", None)],
    "crm_stage": [("color", None)],
    "crm_team_member": [("assignment_optout", None)],
}

# kept field that post-migration overwrites for paused members
_copied_columns = {
    "crm_team_member": [("assignment_max", None, None)],
}


def _crm_lead_duration_tracking(env):
    """duration_tracking is now stored, and the ORM would compute it as if
    every lead entered its current stage during the upgrade. Compute it from
    the stage trackings as v19 did, in the v20 format: minutes spent in each
    previous stage, 's' the current stage and 'd' the date it was entered.
    Like v19, an interval is credited to the stage that was left, the first
    one starts at the creation of the lead, a lead without stage is 0 and
    the seconds of all the visits to a stage are added up, then floored"""
    openupgrade.logged_query(
        env.cr,
        """
        ALTER TABLE crm_lead
        ADD COLUMN IF NOT EXISTS duration_tracking jsonb
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        WITH tracking AS (
            SELECT
                message.res_id AS lead_id,
                value.id,
                value.create_date,
                COALESCE(value.old_value_integer, 0) AS stage_id,
                LAG(value.create_date) OVER (
                    PARTITION BY message.res_id ORDER BY value.id
                ) AS previous_date
            FROM mail_tracking_value value
            JOIN mail_message message ON message.id = value.mail_message_id
            JOIN ir_model_fields field ON field.id = value.field_id
            WHERE message.model = 'crm.lead'
                AND field.model = 'crm.lead'
                AND field.name = 'stage_id'
        ),
        minutes AS (
            SELECT
                tracking.lead_id,
                jsonb_object_agg(tracking.stage_id::text, tracking.minutes)
                    AS durations
            FROM (
                SELECT
                    tracking.lead_id,
                    tracking.stage_id,
                    FLOOR(SUM(GREATEST(0, EXTRACT(EPOCH FROM (
                        tracking.create_date
                        - COALESCE(tracking.previous_date, lead.create_date)
                    )))) / 60)::integer AS minutes
                FROM tracking
                JOIN crm_lead lead ON lead.id = tracking.lead_id
                GROUP BY tracking.lead_id, tracking.stage_id
            ) tracking
            GROUP BY tracking.lead_id
        ),
        last_change AS (
            SELECT DISTINCT ON (lead_id) lead_id, create_date
            FROM tracking
            ORDER BY lead_id, id DESC
        )
        UPDATE crm_lead lead
        SET duration_tracking = COALESCE(minutes.durations, '{}'::jsonb)
            || jsonb_build_object(
                's', COALESCE(lead.stage_id, 0),
                'd', to_char(
                    COALESCE(
                        last_change.create_date,
                        lead.create_date,
                        now() AT TIME ZONE 'UTC'
                    ),
                    'YYYY-MM-DD HH24:MI:SS'
                )
            )
        FROM crm_lead lead2
        LEFT JOIN minutes ON minutes.lead_id = lead2.id
        LEFT JOIN last_change ON last_change.lead_id = lead2.id
        WHERE lead2.id = lead.id AND lead.duration_tracking IS NULL
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.copy_columns(env.cr, _copied_columns)
    openupgrade.rename_columns(env.cr, _legacy_columns)
    _crm_lead_duration_tracking(env)
