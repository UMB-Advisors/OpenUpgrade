from collections import defaultdict
from datetime import timedelta

from odoo.tests import TransactionCase, tagged

from odoo.addons.openupgrade_framework import openupgrade_test


@tagged("-at_install", "post_install")
@openupgrade_test
class TestCrmMigration(TransactionCase):
    def _legacy(self, record, column):
        self.env.cr.execute(
            f"SELECT openupgrade_legacy_20_0_{column} FROM {record._table} "
            "WHERE id = %s",
            (record.id,),
        )
        return self.env.cr.fetchone()[0]

    def _by_name(self, model, name):
        return (
            self.env[model]
            .with_context(active_test=False)
            .search([("name", "=", name)])
        )

    def test_team_member_assignment_rules(self):
        """paused members get capacity 0 ('opt-out'), the old one is legacy.
        The others keep theirs: 0 assigned nothing in v19 either, 30000 and
        more is 'unlimited' in v20, the v19 default 30 stays 'limited'"""
        members = self._by_name("crm.team", "OU crm team").crm_team_member_ids
        self.assertEqual(
            sorted(
                (
                    self._legacy(m, "assignment_max"),
                    self._legacy(m, "assignment_optout"),
                    m.assignment_max,
                    m.assignment_rules,
                )
                for m in members
            ),
            [
                (0, None, 0, "opt-out"),
                (20, False, 20, "limited"),
                (30, None, 30, "limited"),
                (45, True, 0, "opt-out"),
                (30000, None, 30000, "unlimited"),
            ],
        )

    def test_removed_fields_kept(self):
        """email_cc and the stage color are kept in legacy columns"""
        self.assertEqual(
            self._legacy(self._by_name("crm.stage", "OU crm stage"), "color"), 7
        )
        self.assertEqual(
            self._legacy(self._by_name("crm.lead", "OU crm lead with cc"), "email_cc"),
            "cc1@example.com, cc2@example.com",
        )

    def test_duration_tracking(self):
        """the time spent in previous stages is kept, in minutes, and the
        current stage counts from its last change, not from the upgrade.
        Revisits add up seconds before rounding down"""
        lead = self._by_name("crm.lead", "OU crm lead with stage history")
        stage_new, stage_qualified, stage_proposition = (
            self.env.ref("crm.stage_lead1"),
            self.env.ref("crm.stage_lead2"),
            self.env.ref("crm.stage_lead3"),
        )
        self.assertEqual(
            lead.duration_tracking,
            {
                str(stage_new.id): 120,
                str(stage_qualified.id): 1440,
                "s": stage_proposition.id,
                "d": "2020-01-02 02:00:00",
            },
        )
        # 2 x 90 and 2 x 100 seconds are 3 minutes each: v19 added up seconds
        self.assertEqual(
            self._by_name(
                "crm.lead", "OU crm lead with stage revisits"
            ).duration_tracking,
            {
                str(stage_new.id): 3,
                str(stage_qualified.id): 3,
                "s": stage_proposition.id,
                "d": "2020-01-01 00:06:20",
            },
        )
        # the next stage change accrues the time spent in the current stage
        lead.stage_id = stage_new
        lead.flush_recordset()
        self.assertEqual(lead.duration_tracking["s"], stage_new.id)
        self.assertGreater(lead.duration_tracking[str(stage_proposition.id)], 0)
        self.assertEqual(lead.duration_tracking[str(stage_new.id)], 120)

    def test_duration_tracking_all_leads(self):
        """every lead matches a recomputation from its raw stage trackings:
        whole minutes per previous stage, entered at its last stage change"""
        self.env.cr.execute(
            """
            SELECT message.res_id, value.create_date, value.old_value_integer
            FROM mail_tracking_value value
            JOIN mail_message message ON message.id = value.mail_message_id
            JOIN ir_model_fields field ON field.id = value.field_id
            WHERE message.model = 'crm.lead'
                AND field.model = 'crm.lead'
                AND field.name = 'stage_id'
            ORDER BY value.id
            """
        )
        trackings = defaultdict(list)
        for lead_id, date, old_stage_id in self.env.cr.fetchall():
            trackings[lead_id].append((date, old_stage_id or 0))
        leads = self.env["crm.lead"].with_context(active_test=False).search([])
        self.assertTrue(leads)
        expected = {}
        for lead in leads:
            spent = defaultdict(timedelta)
            entered = lead.create_date
            for date, old_stage_id in trackings[lead.id]:
                spent[str(old_stage_id)] += max(timedelta(0), date - entered)
                entered = date
            expected[lead.id] = {
                **{
                    stage: time // timedelta(minutes=1) for stage, time in spent.items()
                },
                "s": lead.stage_id.id or 0,
                "d": entered.strftime("%Y-%m-%d %H:%M:%S"),
            }
        self.assertEqual({lead.id: lead.duration_tracking for lead in leads}, expected)
