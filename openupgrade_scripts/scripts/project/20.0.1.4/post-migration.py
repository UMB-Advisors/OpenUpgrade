# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _project_collaborator_access_mode(env):
    """v19 collaborators could edit all tasks, or only followed tasks with
    limited_access: map to advanced_edit and edit, as Odoo's own v20 tests do.
    map_values reads True/False as set/unset, so the booleans are passed as
    't'/'f' and NULL (unset) is treated as False"""
    openupgrade.map_values(
        env.cr,
        openupgrade.get_legacy_name("limited_access"),
        "access_mode",
        [("t", "edit"), ("f", "advanced_edit"), (False, "advanced_edit")],
        table="project_collaborator",
    )
    # the portal sharing access is new, inactive data: enable it as v19 had its
    # rule enabled while collaborators exist
    collaborator = env["project.collaborator"]
    collaborator._toggle_project_sharing_portal_rules(
        bool(collaborator.search_count([], limit=1))
    )


def _project_allowed_internal_users(env):
    """Private projects were visible to their internal followers, in v20 to
    their team members: make those followers team members"""
    openupgrade.logged_query(
        env.cr,
        """
        INSERT INTO project_allowed_internal_users_rel
            (project_project_id, res_users_id)
        SELECT DISTINCT project.id, users.id
        FROM project_project project
        JOIN mail_followers follower
            ON follower.res_model = 'project.project'
            AND follower.res_id = project.id
        JOIN res_users users
            ON users.partner_id = follower.partner_id
            AND NOT users.share
        WHERE project.privacy_visibility IN ('followers', 'invited_users')
        ON CONFLICT DO NOTHING
        """,
    )


def _project_sharing_access_changes(env):
    """v20 has no collaborator access limited to followed tasks, and only
    collaborators read shared projects: no mapping keeps the v19 access, so
    report the portal access that changes for the administrator to review"""
    env.cr.execute(
        f"""
        SELECT count(*)
        FROM project_collaborator
        WHERE {openupgrade.get_legacy_name("limited_access")}
        """
    )
    limited = env.cr.fetchone()[0]
    if limited:
        openupgrade.logger.warning(
            "%s project collaborators had limited access (followed tasks only) "
            "and now read and edit every task of their project (access_mode "
            "edit): review them",
            limited,
        )
    env.cr.execute(
        """
        SELECT count(*)
        FROM (
            SELECT DISTINCT project.id, follower.partner_id
            FROM project_project project
            JOIN mail_followers follower
                ON follower.res_model = 'project.project'
                AND follower.res_id = project.id
            JOIN res_users users
                ON users.partner_id = follower.partner_id
                AND users.share
            WHERE project.privacy_visibility IN ('invited_users', 'portal')
                AND NOT EXISTS (
                    SELECT 1
                    FROM project_collaborator collaborator
                    WHERE collaborator.project_id = project.id
                        AND collaborator.partner_id = follower.partner_id
                )
        ) followers
        """
    )
    followers = env.cr.fetchone()[0]
    if followers:
        openupgrade.logger.warning(
            "%s portal followers of shared projects are not collaborators and "
            "no longer read the project, only the tasks they follow: add them "
            "as collaborators where they should",
            followers,
        )


@openupgrade.migrate()
def migrate(env, version):
    _project_collaborator_access_mode(env)
    _project_sharing_access_changes(env)
    _project_allowed_internal_users(env)
    openupgrade.load_data(env, "project", "20.0.1.4/noupdate_changes.xml")
