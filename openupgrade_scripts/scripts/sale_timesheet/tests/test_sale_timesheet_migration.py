from odoo.exceptions import UserError
from odoo.tests import TransactionCase
from odoo.tools.safe_eval import safe_eval

from odoo.addons.openupgrade_framework import openupgrade_test

TIMESHEET_TYPES = (
    "02_billable_fixed",
    "04_billable_time",
    "06_billable_milestones",
    "08_billable_manual",
    "09_non_billable",
)


@openupgrade_test
class TestSaleTimesheetMigration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.order = self.env["sale.order"].search(
            [("client_order_ref", "=", "OU v19 timesheet order")]
        )
        Line = self.env["account.analytic.line"]
        self.invoiced = Line.search([("name", "=", "OU v19 invoiced timesheet")])
        self.open = Line.search([("name", "=", "OU v19 open timesheet")])

    def test_invoiced_timesheet(self):
        self.assertEqual(len(self.order.invoice_ids), 1)
        self.assertEqual(self.invoiced.reinvoice_move_id, self.order.invoice_ids)
        self.assertFalse(self.open.reinvoice_move_id)
        with self.assertRaises(UserError):
            self.invoiced.unit_amount = 3.0
        self.env.cr.execute(
            "SELECT COUNT(*) FROM account_analytic_line "
            "WHERE timesheet_invoice_id IS DISTINCT FROM reinvoice_move_id "
            "AND timesheet_invoice_id IS NOT NULL"
        )
        self.assertEqual(self.env.cr.fetchone()[0], 0)

    def test_order_and_product(self):
        product = self.order.order_line.product_id
        for line in self.invoiced | self.open:
            self.assertEqual(line.order_id, self.order)
            self.assertEqual(line.product_id, product)

    def test_billable_type(self):
        self.assertEqual(self.invoiced.billable_type, "04_billable_time")
        self.assertEqual(self.invoiced.category_report, "costs")
        self.env.cr.execute(
            """
            SELECT COUNT(*) FROM account_analytic_line
            WHERE project_id IS NOT NULL
                AND (billable_type NOT IN %s OR category_report != 'costs')
            """,
            [TIMESHEET_TYPES],
        )
        self.assertEqual(self.env.cr.fetchone()[0], 0)

    def test_noupdate_changes(self):
        for xmlid in (
            "account.account_analytic_line_rule_billing_user",
            "account.account_analytic_line_rule_readonly_user",
        ):
            self.assertFalse(self.env.ref(xmlid).active, xmlid)
        report = self.env.ref("sale_timesheet.timesheet_report_account_move")
        for xmlid in (
            "account.email_template_edi_invoice",
            "account.email_template_edi_self_billing_invoice",
        ):
            self.assertIn(report, self.env.ref(xmlid).report_template_ids, xmlid)

    def test_saved_filters(self):
        """favorites on the v19 fields use the v20 fields and keys"""
        Filter = self.env["ir.filters"].with_context(active_test=False)
        by_invoice = Filter.search([("name", "=", "OU v19 by invoice")])
        billed = Filter.search([("name", "=", "OU v19 billed on timesheets")])
        self.assertEqual(by_invoice.context, "{'group_by': ['reinvoice_move_id']}")
        self.assertEqual(billed.domain, "[('billable_type', '=', '04_billable_time')]")
        self.assertEqual(billed.context, "{'group_by': ['billable_type']}")
        Line = self.env["account.analytic.line"]
        for favorite in by_invoice | billed:
            Line._read_group(
                safe_eval(favorite.domain),
                groupby=safe_eval(favorite.context)["group_by"],
                aggregates=["__count"],
            )
        self.assertIn(self.invoiced, Line.search(safe_eval(billed.domain)))
        # only the values of the billing type change
        mixed = Filter.search(
            [("name", "=", "OU v19 billed, description not a billing type")]
        )
        self.assertEqual(
            mixed.domain,
            "[('billable_type', 'in', ['04_billable_time', '09_non_billable']), "
            "('name', '!=', 'non_billable')]",
        )
