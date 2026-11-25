# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _times_to_24h(env):
    """
    v19 stored 0-12 hours plus an am/pm moment, v20 stores 0-24 hours. As in v19's
    float_to_time, pm adds 12 hours (12.0 pm is the end of the day, which v20 reads
    as 24.0) and am is unchanged (12.0 am is noon). Runs after the new 0-24
    constraints replaced the 0-12 ones; the moment columns are kept.
    """
    for table, time_column, moment_column in (
        ("lunch_supplier", "automatic_email_time", "moment"),
        ("lunch_alert", "notification_time", "notification_moment"),
    ):
        if not openupgrade.column_exists(env.cr, table, moment_column):
            continue
        openupgrade.logged_query(
            env.cr,
            f"""
            UPDATE {table}
            SET {time_column} = {time_column} + 12
            WHERE {moment_column} = 'pm'
            """,
        )


@openupgrade.migrate()
def migrate(env, version):
    _times_to_24h(env)
