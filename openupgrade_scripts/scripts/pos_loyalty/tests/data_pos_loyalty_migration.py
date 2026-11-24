env = locals().get("env")
card = env["loyalty.card"].search(
    [("program_id.program_type", "=", "coupons")], limit=1
)
line = env["pos.order.line"].search([], order="id", limit=1)
env.cr.execute(
    "UPDATE pos_order_line SET coupon_id = %s, reward_identifier_code = 'OU-G3' "
    "WHERE id = %s",
    (card.id, line.id),
)
env.flush_all()
env.cr.execute(
    "CREATE TABLE ou_g3_pos_loyalty AS SELECT id, coupon_id FROM pos_order_line "
    "WHERE coupon_id IS NOT NULL"
)
env.cr.commit()
