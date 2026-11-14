from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestProjectMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.shared_project = self.env["project.project"].search(
            [("name", "=", "OU project shared")]
        )
        self.private_project = self.env["project.project"].search(
            [("name", "=", "OU project private")]
        )

    def _legacy(self, record, column):
        self.env.cr.execute(
            f"SELECT openupgrade_legacy_20_0_{column} FROM {record._table} "
            "WHERE id = %s",
            (record.id,),
        )
        return self.env.cr.fetchone()[0]

    def test_collaborator_access_mode(self):
        """limited_access is mapped to access_mode, sharing stays enabled"""
        self.assertEqual(
            {
                (c.partner_id, c.access_mode)
                for c in self.shared_project.collaborator_ids
            },
            {
                (self.env.ref("base.partner_demo_portal"), "advanced_edit"),
                (self.env.ref("base.res_partner_2"), "edit"),
                (self.env.ref("base.res_partner_3"), "advanced_edit"),
            },
        )
        self.assertTrue(
            self.env.ref("project.project_task_rule_portal_project_sharing").active
        )

    def test_private_project_team_members(self):
        """internal followers of a private project become its team members"""
        self.assertIn(
            self.env.ref("base.user_demo"),
            self.private_project.allowed_internal_user_ids,
        )
        self.assertTrue(
            self.private_project.with_user(self.env.ref("base.user_demo")).has_access(
                "read"
            )
        )

    def test_removed_fields_kept(self):
        """email_cc and stage colors are kept in legacy columns"""

        def by_name(model, name):
            return self.env[model].search([("name", "=", name)])

        self.assertEqual(
            self._legacy(
                by_name("project.task", "OU project task with cc"), "email_cc"
            ),
            "cc1@example.com, cc2@example.com",
        )
        self.assertEqual(
            self._legacy(
                by_name("project.update", "OU project update with cc"), "email_cc"
            ),
            "cc3@example.com",
        )
        self.assertEqual(
            self._legacy(by_name("project.task.type", "OU project stage"), "color"), 5
        )
        self.assertEqual(
            self._legacy(
                by_name("project.project.stage", "OU project project stage"), "color"
            ),
            7,
        )

    def test_date_last_stage_update(self):
        """last stage update is the last tracked stage change or the creation"""
        self.assertEqual(
            self.private_project.date_last_stage_update,
            fields.Datetime.to_datetime("2020-01-02 03:04:05"),
        )
        self.assertEqual(
            self.shared_project.date_last_stage_update,
            fields.Datetime.to_datetime("2019-01-02 03:04:05"),
        )

    def _by_name(self, model, name):
        return (
            self.env[model]
            .with_context(active_test=False)
            .search([("name", "=", name)])
        )

    def test_duration_tracking(self):
        """the time spent in previous stages is kept, in minutes with seconds
        summed per stage as v19 did, and the current stage counts from its last
        change, not from the upgrade"""
        stage_a, stage_b, stage_c = (
            self._by_name("project.task.type", f"OU project duration stage {name}")
            for name in "ABC"
        )
        task = self._by_name("project.task", "OU project task with stage history")
        self.assertEqual(
            task.duration_tracking,
            {
                str(stage_a.id): 151,
                str(stage_b.id): 1440,
                "s": stage_c.id,
                "d": "2020-01-02 02:31:00",
            },
        )
        self.assertEqual(
            self.private_project.duration_tracking,
            {
                str(
                    self._by_name(
                        "project.project.stage", "OU project project stage initial"
                    ).id
                ): 3064,
                "s": self.private_project.stage_id.id,
                "d": "2020-01-02 03:04:05",
            },
        )
        # the next stage change accrues the time spent in the current stage
        task.stage_id = stage_a
        task.flush_recordset()
        self.assertEqual(task.duration_tracking["s"], stage_a.id)
        self.assertGreater(task.duration_tracking[str(stage_c.id)], 0)
        self.assertEqual(task.duration_tracking[str(stage_a.id)], 151)
        self.assertEqual(task.duration_tracking[str(stage_b.id)], 1440)

    def test_duration_tracking_all_records(self):
        """every task and project entered its current stage at its last stage
        change, or at its creation, not during the upgrade"""
        for model in ("project.task", "project.project"):
            records = self.env[model].with_context(active_test=False).search([])
            self.assertTrue(records)
            self.env.cr.execute(
                f"""
                SELECT record.id, to_char(COALESCE(
                    (
                        SELECT value.create_date
                        FROM mail_tracking_value value
                        JOIN mail_message message
                            ON message.id = value.mail_message_id
                        JOIN ir_model_fields field ON field.id = value.field_id
                        WHERE message.model = %(model)s
                            AND message.res_id = record.id
                            AND field.model = %(model)s
                            AND field.name = 'stage_id'
                        ORDER BY value.id DESC
                        LIMIT 1
                    ),
                    record.create_date
                ), 'YYYY-MM-DD HH24:MI:SS')
                FROM {records._table} record
                """,
                {"model": model},
            )
            expected = dict(self.env.cr.fetchall())
            self.assertEqual(
                {record.id: record.duration_tracking.get("d") for record in records},
                expected,
            )
            self.assertEqual(
                {record.id: record.duration_tracking.get("s") for record in records},
                {record.id: record.stage_id.id or 0 for record in records},
            )

    def test_portal_sharing_access(self):
        """v20 has no collaborator access limited to followed tasks: the
        limited collaborator now reads and edits every task of the project. A
        portal follower who is not a collaborator keeps the task they follow
        but no longer reads the project; an outsider reads nothing"""
        project = self._by_name("project.project", "OU project sharing access")
        followed_task = self._by_name("project.task", "OU project followed task")
        other_task = self._by_name("project.task", "OU project other task")
        limited, follower, outsider = (
            self.env["res.users"].search([("login", "=", f"ou_project_portal_{name}")])
            for name in ("limited", "follower", "outsider")
        )
        self.assertEqual(project.collaborator_ids.partner_id, limited.partner_id)
        self.assertEqual(project.collaborator_ids.access_mode, "edit")
        self.assertTrue(project.with_user(limited).has_access("read"))
        for task in followed_task | other_task:
            self.assertTrue(task.with_user(limited).has_access("read"))
            self.assertTrue(task.with_user(limited).has_access("write"))
        self.assertFalse(project.with_user(follower).has_access("read"))
        self.assertTrue(followed_task.with_user(follower).has_access("read"))
        self.assertFalse(other_task.with_user(follower).has_access("read"))
        self.assertFalse(project.with_user(outsider).has_access("read"))
        for task in followed_task | other_task:
            self.assertFalse(task.with_user(outsider).has_access("read"))
            self.assertFalse(task.with_user(outsider).has_access("write"))
