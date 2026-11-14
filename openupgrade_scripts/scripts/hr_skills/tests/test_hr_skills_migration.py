from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestHrSkillsMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.employee = self.env["hr.employee"].search([("name", "=", "OU HRS E1")])

    def test_resume_line_certificate_filename(self):
        """The file name and the content of a certificate are kept on its attachment"""
        lines = self.employee.resume_line_ids.filtered(
            lambda line: line.name.startswith("OU HRS course")
        ).sorted("date_start")
        self.assertEqual(len(lines), 2)
        expected = [
            ("ou-hrs-first-aid.pdf", b"%PDF-1.4 OU HRS first aid"),
            ("certificate_file", b"%PDF-1.4 OU HRS unnamed"),
        ]
        for line, (name, content) in zip(lines, expected, strict=True):
            attachment = self.env["ir.attachment"].search(
                [
                    ("res_model", "=", "hr.resume.line"),
                    ("res_field", "=", "certificate_file"),
                    ("res_id", "=", line.id),
                ]
            )
            self.assertEqual(len(attachment), 1)
            self.assertEqual(attachment.name, name)
            self.assertEqual(attachment.raw.content, content)

    def test_upload_certification_activity_type(self):
        """Certification activities use the upload type of mail"""
        upload_type = self.env.ref("mail.mail_activity_data_upload_document")
        self.assertFalse(
            self.env.ref("hr_skills.mail_activity_data_upload_certification", False)
        )
        self.assertEqual(self.employee.activity_ids.summary, "OU HRS open")
        self.assertEqual(self.employee.activity_ids.activity_type_id, upload_type)
        done = self.employee.message_ids.filtered("mail_activity_type_id")
        self.assertEqual(len(done), 1)
        self.assertEqual(done.mail_activity_type_id, upload_type)
        self.env.cr.execute(
            """
            SELECT count(*) FROM ir_model_data
            WHERE module = 'hr_skills' AND name = %s
            """,
            ["mail_activity_data_upload_certification"],
        )
        self.assertEqual(self.env.cr.fetchone()[0], 0)
        user = self.env["res.users"].search([("login", "=", "ou_hrs_default")])
        self.assertEqual(
            self.env["ir.default"]._get(
                "mail.activity", "activity_type_id", user_id=user.id
            ),
            upload_type.id,
        )

    def test_employee_skills(self):
        """The current and the expired certification are kept"""
        skills = self.env["hr.employee.skill"].search(
            [("employee_id", "=", self.employee.id)], order="valid_from"
        )
        self.assertEqual(len(skills), 2)
        self.assertEqual(self.employee.employee_skill_ids.sorted("valid_from"), skills)
        self.assertEqual(
            skills.skill_level_id.mapped("name"), ["OU HRS basic", "OU HRS full"]
        )
        self.assertEqual(
            [(str(s.valid_from), str(s.valid_to)) for s in skills],
            [("2024-01-01", "2024-12-31"), ("2025-01-01", "False")],
        )

    def test_certification_report_view(self):
        """The SQL view of the removed certification report is dropped"""
        self.env.cr.execute("SELECT to_regclass('hr_employee_certification_report')")
        self.assertIsNone(self.env.cr.fetchone()[0])
