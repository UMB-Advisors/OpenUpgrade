import hashlib

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test

PDF = b"%PDF-1.4 OU v19\n%%EOF\n"

# (archived, in a done stage, kanban_state) -> state
STATES = {
    (archive, done, kanban_state): (
        "cancelled"
        if archive
        else "done"
        if done
        else {"normal": "normal", "blocked": "changes_requested", "done": "approved"}[
            kanban_state
        ]
    )
    for archive in (0, 1)
    for done in (0, 1)
    for kanban_state in ("normal", "blocked", "done")
}


@tagged("-at_install", "post_install")
@openupgrade_test
class TestMaintenanceMigration(TransactionCase):
    def _request(self, name):
        return self.env["maintenance.request"].search([("name", "=", f"OU v19 {name}")])

    def _technician(self):
        return self.env["res.users"].search([("login", "=", "ou_v19_technician")])

    def test_state(self):
        """state comes from archive, the stage's done flag and kanban_state"""
        technician = self._technician()
        for (archive, done, kanban_state), state in STATES.items():
            request = self._request(f"request {archive} {done} {kanban_state}")
            self.assertEqual(request.state, state, (archive, done, kanban_state))
            self.assertEqual(request.user_ids, technician)

    def test_user_ids(self):
        """each request keeps its technician, the equipment's isn't added"""
        field = self.env["maintenance.request"]._fields["user_ids"]
        self.assertEqual(field.relation, "maintenance_request_res_users_rel")
        self.assertEqual(field.column1, "maintenance_request_id")
        self.assertEqual(field.column2, "res_users_id")
        self.assertEqual(self._request("other technician").user_ids, self._technician())
        self.assertFalse(self._request("no technician").user_ids)

    def test_instructions(self):
        """a slide link joins the text instructions, an instruction PDF is attached"""
        text = self._request("slide instructions").instruction_text
        self.assertIn("<p>OU v19 text</p>", text)
        self.assertIn('href="https://docs.google.com/presentation/d/ou-v19"', text)
        text = self._request("unsafe slide instructions").instruction_text
        self.assertNotIn("href", text)
        self.assertNotIn("<a", text)
        self.assertIn("<p>javascript:alert(1)</p>", text)
        request = self._request("pdf instructions")
        attachment = self.env["ir.attachment"].search(
            [("res_model", "=", "maintenance.request"), ("res_id", "=", request.id)]
        )
        self.assertEqual(attachment.name, "instructions.pdf")
        self.assertEqual(attachment.checksum, hashlib.sha1(PDF).hexdigest())
