import os
import re

import yaml

from odoo.tests import TransactionCase
from odoo.tools import SQL

from odoo.addons.openupgrade_framework import openupgrade_test

REMOVED_DATA = os.path.join(
    os.path.dirname(__file__), os.pardir, "20.0.1.19", "removed_data.md"
)
# columns stashed by data_mail_migration_chat_removed.py on the 19.0 database
SOURCE_COLUMNS = {
    "discuss_channel": "id int, channel_type varchar, last_interest_dt timestamp",
    "discuss_channel_member": "id int, channel_id int, partner_id int, guest_id int",
    "discuss_channel_rtc_session": "id int, channel_id int, channel_member_id int",
    "mail_followers": "id int, res_model varchar, res_id int, partner_id int",
    "ir_model_data": "id int, model varchar, res_id int",
}
SCHEMA = "openupgrade_test_mail_chat_v19"


@openupgrade_test
class TestMailMigrationChatRemoved(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with open(REMOVED_DATA) as removed_data:
            text = removed_data.read()
        cls.spec = yaml.safe_load(
            re.search(r"```yaml\n(.*?)```", text, re.DOTALL).group(1)
        )
        cr = cls.env.cr
        cr.execute(SQL("CREATE SCHEMA %s", SQL.identifier(SCHEMA)))
        for table, columns in SOURCE_COLUMNS.items():
            cr.execute(
                SQL(
                    """
                    CREATE TABLE %s AS
                    SELECT r.* FROM openupgrade_test_mail_chat_source s,
                        jsonb_to_record(s.source_row) AS r(%s)
                    WHERE s.source_table = %s
                    """,
                    SQL.identifier(SCHEMA, table),
                    SQL(columns),
                    table,
                )
            )
        # set definitions name the source tables unqualified
        cr.execute("SELECT current_setting('search_path')")
        search_path = cr.fetchone()[0]
        cr.execute("SELECT set_config('search_path', %s, false)", (SCHEMA,))
        try:
            cls.sets = {}
            for name, definition in cls.spec["sets"].items():
                cr.execute(SQL(definition["source_sql"]))
                cls.sets[name] = {row[0] for row in cr.fetchall()}
        finally:
            cr.execute("SELECT set_config('search_path', %s, false)", (search_path,))

    def _predicted(self, table):
        """Source ids the removed entries of ``table`` select"""
        ids = set()
        for entry in self.spec["removed"]:
            if entry["table"] != table:
                continue
            pattern = r"\bIN ([A-Z]\w*)\b"
            params = [
                list(self.sets[name]) for name in re.findall(pattern, entry["where"])
            ]
            where = re.sub(pattern, "IN (SELECT unnest(%s::int[]))", entry["where"])
            self.env.cr.execute(
                SQL(
                    "SELECT id FROM %s WHERE %s",
                    SQL.identifier(SCHEMA, table),
                    SQL(where, *params),
                )
            )
            ids |= {row[0] for row in self.env.cr.fetchall()}
        return ids

    def _gone(self, table):
        """Source ids of ``table`` without a row on the migrated database"""
        self.env.cr.execute(
            SQL(
                """
                SELECT s.id FROM %s s
                WHERE NOT EXISTS (SELECT 1 FROM %s t WHERE t.id = s.id)
                """,
                SQL.identifier(SCHEMA, table),
                SQL.identifier("public", table),
            )
        )
        return {row[0] for row in self.env.cr.fetchall()}

    def _chat(self, name):
        return self.env["discuss.channel"].search([("name", "=", name)])

    def test_deleted_chats_are_set_d(self):
        """D, computed on the 19.0 rows, is exactly the chats the migration deleted"""
        deleted = self._gone("discuss_channel")
        self.assertEqual(self.sets["D"], deleted)
        self.assertEqual(self._predicted("discuss_channel"), deleted)
        # the older/newer pair of data_mail_migration_chat.py and two of the
        # three chats of data_mail_migration_chat_removed.py
        self.assertGreaterEqual(len(deleted), 3)
        for name in (
            "OpenUpgrade v20 removed chat keeper",
            "OpenUpgrade v20 removed chat single",
        ):
            self.assertTrue(self._chat(name), name)
        for name in (
            "OpenUpgrade v20 removed chat older",
            "OpenUpgrade v20 removed chat idle",
        ):
            self.assertFalse(self._chat(name), name)

    def test_removed_rows_match_the_predicates(self):
        """Each removed predicate selects exactly the rows gone from its table"""
        self.assertTrue(self.sets["F"])
        for table in SOURCE_COLUMNS:
            gone = self._gone(table)
            self.assertEqual(self._predicted(table), gone, table)
        self.assertTrue(self._gone("discuss_channel_rtc_session"))
        self.assertTrue(self._gone("ir_model_data"))
