# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _crm_team_member_assignment_rules(env):
    """assignment_optout became the 'opt-out' assignment rule, computed from
    assignment_max 0: pause the members that were paused. Their former
    capacity stays in the legacy copy of assignment_max"""
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE crm_team_member
        SET assignment_max = 0
        WHERE {openupgrade.get_legacy_name("assignment_optout")}
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    _crm_team_member_assignment_rules(env)
