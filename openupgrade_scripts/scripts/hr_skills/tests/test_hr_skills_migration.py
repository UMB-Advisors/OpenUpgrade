import hashlib

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestHrSkillsMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.employee = self.env["hr.employee"].search([("name", "=", "OU HRS E1")])

    def test_resume_line_certificate_filename(self):
        """The file name of a certificate is kept on its attachment"""
        lines = self.employee.resume_line_ids.filtered(
            lambda line: line.name.startswith("OU HRS course")
        ).sorted("date_start")
        attachments = self.env["ir.attachment"].search(
            [
                ("res_model", "=", "hr.resume.line"),
                ("res_field", "=", "certificate_file"),
                ("res_id", "in", lines.ids),
            ],
            order="res_id",
        )
        self.assertEqual(
            attachments.mapped("name"), ["ou-hrs-first-aid.pdf", "certificate_file"]
        )
        checksum = hashlib.sha1(b"%PDF-1.4 OU HRS certificate").hexdigest()
        self.assertEqual(set(attachments.mapped("checksum")), {checksum})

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

    def test_employee_skills(self):
        """The current and the expired certification are kept"""
        skills = self.employee.employee_skill_ids.sorted("valid_from")
        self.assertEqual(
            skills.skill_level_id.mapped("name"), ["OU HRS basic", "OU HRS full"]
        )
        self.assertEqual(str(skills[0].valid_to), "2024-12-31")
        self.assertEqual(self.employee.employee_skill_ids, skills)

    def test_certification_report_view(self):
        """The SQL view of the removed certification report is dropped"""
        self.env.cr.execute("SELECT to_regclass('hr_employee_certification_report')")
        self.assertIsNone(self.env.cr.fetchone()[0])
