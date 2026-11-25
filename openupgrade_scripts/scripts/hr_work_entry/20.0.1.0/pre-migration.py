# Copyright 2026 UMB Advisors
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from openupgradelib import openupgrade

# the generic types of 19.0 are the generic_* types of 20.0: without the rename,
# loading generic_work_entry_type_leave (LEAVE100) and _compensatory (LEAVE105) fails
# on _check_code_unicity, and calendars and leaves would keep pointing to the old rows
_renamed_xmlids = [
    (
        f"hr_work_entry.{name}",
        f"hr_work_entry.generic_{name}",
    )
    for name in (
        "hr_work_entry_type_out_of_contract",
        "work_entry_type_attendance",
        "work_entry_type_compensatory",
        "work_entry_type_home_working",
        "work_entry_type_leave",
        "work_entry_type_legal_leave",
        "work_entry_type_overtime",
        "work_entry_type_sick_leave",
        "work_entry_type_unpaid_leave",
    )
]


def hr_work_entry_type_count_as(env):
    """`is_leave` becomes the required selection `count_as`, which would otherwise be
    `working_time` for every existing type."""
    openupgrade.add_columns(
        env,
        [("hr.work.entry.type", "count_as", "selection", None, "hr_work_entry_type")],
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE hr_work_entry_type
        SET count_as = CASE WHEN is_leave THEN 'absence' ELSE 'working_time' END
        """,
    )


def hr_work_entry_legacy(env):
    """hr.work.entry is not in 20.0 community. The ORM leaves its table behind, with
    restricting foreign keys to employees, versions, companies and types that would
    block deleting any of them: keep the rows under a legacy name, without the keys."""
    if not openupgrade.table_exists(env.cr, "hr_work_entry"):
        return
    legacy = openupgrade.get_legacy_name("hr_work_entry")
    openupgrade.rename_tables(env.cr, [("hr_work_entry", legacy)])
    env.cr.execute(
        """
        SELECT conname FROM pg_constraint
        WHERE conrelid = %s::regclass AND contype = 'f'
        """,
        (legacy,),
    )
    for (conname,) in env.cr.fetchall():
        openupgrade.logged_query(
            env.cr, f'ALTER TABLE "{legacy}" DROP CONSTRAINT "{conname}"'
        )


@openupgrade.migrate()
def migrate(env, version):
    openupgrade.rename_xmlids(env.cr, _renamed_xmlids)
    hr_work_entry_type_count_as(env)
    hr_work_entry_legacy(env)
