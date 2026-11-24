# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def _loyalty_history_points_changed_date(env):
    """The date points moved is new and required: it is the creation date of
    the line, the only date 19.0 has"""
    openupgrade.add_columns(
        env, [("loyalty.history", "points_changed_date", "datetime")]
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE loyalty_history SET points_changed_date = create_date
        WHERE points_changed_date IS NULL
        """,
    )


def _loyalty_history_split_lines(env):
    """20.0 adds CHECK (issued = 0 OR used = 0) and CHECK (issued >= 0 AND
    used >= 0). 19.0 writes one line per order and card with both the points
    won and spent, and allows negative amounts: move negative amounts to the
    other side, then split lines that both award and consume points. The
    balance (issued - used) of each card stays the same"""
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE loyalty_history
        SET issued = GREATEST(COALESCE(issued, 0), 0)
                + GREATEST(-COALESCE(used, 0), 0),
            used = GREATEST(COALESCE(used, 0), 0)
                + GREATEST(-COALESCE(issued, 0), 0)
        WHERE issued IS NULL OR used IS NULL OR issued < 0 OR used < 0
        """,
    )
    openupgrade.logged_query(
        env.cr,
        """
        INSERT INTO loyalty_history (
            card_id, description, issued, used, order_model, order_id,
            points_changed_date, create_uid, create_date, write_uid, write_date
        )
        SELECT card_id, description, 0, used, order_model, order_id,
            points_changed_date, create_uid, create_date, write_uid, write_date
        FROM loyalty_history
        WHERE issued <> 0 AND used <> 0
        """,
    )
    openupgrade.logged_query(
        env.cr,
        "UPDATE loyalty_history SET used = 0 WHERE issued <> 0 AND used <> 0",
    )


def _loyalty_card_balance(env):
    """loyalty.card points is computed from the history in 20.0. 19.0 stores
    it, and sets it without history for generated coupons, gift cards and
    manual edits: add one line per card that brings the history to the 19.0
    balance, dated when the card was created (no history) or last written.
    Points show with 2 decimals: compare the rounded balances, so that a
    difference smaller than 0.01 that changes the shown balance is kept"""
    openupgrade.logged_query(
        env.cr,
        """
        INSERT INTO loyalty_history (
            card_id, description, issued, used, points_changed_date,
            create_uid, create_date, write_uid, write_date
        )
        SELECT card.id, 'Balance before the upgrade to 20.0',
            GREATEST(COALESCE(card.points, 0) - COALESCE(history.balance, 0), 0),
            GREATEST(COALESCE(history.balance, 0) - COALESCE(card.points, 0), 0),
            CASE WHEN history.card_id IS NULL THEN card.create_date
                ELSE card.write_date END,
            card.write_uid, card.create_date, card.write_uid, card.write_date
        FROM loyalty_card card
        LEFT JOIN (
            SELECT card_id, SUM(issued - used) AS balance
            FROM loyalty_history GROUP BY card_id
        ) history ON history.card_id = card.id
        WHERE ROUND(COALESCE(card.points, 0)::numeric, 2)
            <> ROUND(COALESCE(history.balance, 0)::numeric, 2)
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    _loyalty_history_points_changed_date(env)
    _loyalty_history_split_lines(env)
    _loyalty_card_balance(env)
