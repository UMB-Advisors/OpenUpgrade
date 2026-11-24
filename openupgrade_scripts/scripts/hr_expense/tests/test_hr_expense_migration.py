from odoo.tests import TransactionCase

from odoo.addons.openupgrade_framework import openupgrade_test


@openupgrade_test
class TestHrExpenseMigration(TransactionCase):
    def test_noupdate_changes(self):
        self.assertIn(
            "Product: not found",
            self.env.ref("hr_expense.hr_expense_template_register").arch_db,
        )
        self.assertIn(
            "employee_breakdown",
            self.env.ref("hr_expense.hr_expense_template_submitted_expenses").arch_db,
        )
        self.assertEqual(
            self.env.ref(
                "hr_expense.hr_expense_template_refuse_reason"
            ).technical_usage,
            "mail_post_source",
        )
        self.assertEqual(
            self.env.ref("hr_expense.mail_act_expense_approval").icon, "attach_money"
        )

    def test_removed_sequence(self):
        self.assertFalse(
            self.env.ref("hr_expense.seq_hr_expense_invoice", raise_if_not_found=False)
        )
