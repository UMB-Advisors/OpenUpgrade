# Copyright 2026 Dustin Powers
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


def account_move_review_state(env):
    """
    v20 replaces account.move#checked by the required review_state, which defaults
    to 'no_review' for every move. A posted v19 move that is not checked is "To
    check", which v20 calls 'todo' (set_moves_checked(False)). v19 checks posted
    moves automatically, as v20 leaves them at 'no_review', so every other move
    keeps the default.
    """
    if not openupgrade.column_exists(env.cr, "account_move", "checked"):
        return
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE account_move
        SET review_state = 'todo'
        WHERE state = 'posted' AND checked IS NOT TRUE
        """,
    )


@openupgrade.migrate()
def migrate(env, version):
    account_move_review_state(env)
