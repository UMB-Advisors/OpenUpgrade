# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade

# fields removed in v20: keep their values in legacy columns
_legacy_columns = {
    "project_collaborator": [("limited_access", None)],
    "project_project_stage": [("color", None)],
    "project_task": [("email_cc", None)],
    "project_task_type": [("color", None)],
    "project_update": [("email_cc", None)],
}


def _project_date_last_stage_update(env):
    """New field defaults to now(): use the last stage change instead, falling
    back to the creation date of the project"""
    openupgrade.logged_query(
        env.cr,
        """
        ALTER TABLE project_project
        ADD COLUMN IF NOT EXISTS date_last_stage_update timestamp
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE project_project project
        SET date_last_stage_update = COALESCE(
            (
                SELECT max(tracking.create_date)
                FROM mail_tracking_value tracking
                JOIN mail_message message ON message.id = tracking.mail_message_id
                JOIN ir_model_fields field ON field.id = tracking.field_id
                WHERE message.model = 'project.project'
                    AND message.res_id = project.id
                    AND field.model = 'project.project'
                    AND field.name = 'stage_id'
            ),
            project.create_date
        )
        WHERE date_last_stage_update IS NULL
        """,
    )


def _duration_tracking(env, model, table):
    """duration_tracking is now stored, and the ORM would compute it as if
    every record entered its current stage during the upgrade. Compute it from
    the stage trackings as v19 did, in the v20 format: minutes spent in each
    stage, 's' the current stage and 'd' the date it was entered. Like v19, an
    interval is credited to the stage that was left, the first one starts at
    the creation of the record, seconds are summed per stage and no stage is 0"""
    openupgrade.logged_query(
        env.cr,
        f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS duration_tracking jsonb",
    )
    openupgrade.logged_query(
        env.cr,
        f"""
        WITH tracking AS (
            SELECT
                message.res_id,
                value.id,
                value.create_date,
                COALESCE(value.old_value_integer, 0) AS stage_id,
                LAG(value.create_date) OVER (
                    PARTITION BY message.res_id ORDER BY value.id
                ) AS previous_date
            FROM mail_tracking_value value
            JOIN mail_message message ON message.id = value.mail_message_id
            JOIN ir_model_fields field ON field.id = value.field_id
            WHERE message.model = %(model)s
                AND field.model = %(model)s
                AND field.name = 'stage_id'
        ),
        durations AS (
            SELECT
                res_id,
                jsonb_object_agg(stage_id::text, FLOOR(seconds / 60)::integer)
                    AS durations
            FROM (
                SELECT
                    tracking.res_id,
                    tracking.stage_id,
                    SUM(GREATEST(0, TRUNC(EXTRACT(EPOCH FROM (
                        tracking.create_date
                        - COALESCE(tracking.previous_date, record.create_date)
                    ))))) AS seconds
                FROM tracking
                JOIN {table} record ON record.id = tracking.res_id
                GROUP BY tracking.res_id, tracking.stage_id
            ) stage_seconds
            GROUP BY res_id
        ),
        last_change AS (
            SELECT DISTINCT ON (res_id) res_id, create_date
            FROM tracking
            ORDER BY res_id, id DESC
        )
        UPDATE {table} record
        SET duration_tracking = COALESCE(durations.durations, '{{}}'::jsonb)
            || jsonb_build_object(
                's', COALESCE(record.stage_id, 0),
                'd', to_char(
                    COALESCE(
                        last_change.create_date,
                        record.create_date,
                        now() AT TIME ZONE 'UTC'
                    ),
                    'YYYY-MM-DD HH24:MI:SS'
                )
            )
        FROM {table} record2
        LEFT JOIN durations ON durations.res_id = record2.id
        LEFT JOIN last_change ON last_change.res_id = record2.id
        WHERE record2.id = record.id AND record.duration_tracking IS NULL
        """,
        {"model": model},
    )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_columns(
        env.cr,
        {
            table: columns
            for table, columns in _legacy_columns.items()
            if all(
                openupgrade.column_exists(env.cr, table, column)
                for column, _new in columns
            )
        },
    )
    _project_date_last_stage_update(env)
    _duration_tracking(env, "project.project", "project_project")
    _duration_tracking(env, "project.task", "project_task")
