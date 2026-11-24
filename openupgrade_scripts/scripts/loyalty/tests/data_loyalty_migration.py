env = locals().get("env")
env = env(context=dict(env.context, loyalty_no_mail=True))
Card = env["loyalty.card"]
History = env["loyalty.history"]
loyalty = env["loyalty.program"].search([("program_type", "=", "loyalty")], limit=1)
gift_card = env["loyalty.program"].search([("program_type", "=", "gift_card")], limit=1)
# a pos order that earned and spent points on the same card: one combined line
card_a = Card.create({"program_id": loyalty.id, "code": "OU-G3-A"})
History.create(
    {"card_id": card_a.id, "description": "OU G3 combined", "issued": 10, "used": 4}
)
card_a.points = 6
env.flush_all()
env.cr.execute(
    "UPDATE loyalty_history SET create_date = '2020-01-01 00:00:00' WHERE card_id = %s",
    (card_a.id,),
)
# a balance without any history, as gift cards and coupons get it in 19.0
Card.create({"program_id": gift_card.id, "code": "OU-G3-B", "points": 50})
# a balance written over the history
card_c = Card.create({"program_id": loyalty.id, "code": "OU-G3-C"})
History.create({"card_id": card_c.id, "description": "OU G3 award", "issued": 20})
card_c.points = 15
# a negative award, which 20.0 forbids
card_d = Card.create({"program_id": loyalty.id, "code": "OU-G3-D"})
History.create(
    [
        {"card_id": card_d.id, "description": "OU G3 award", "issued": 5},
        {"card_id": card_d.id, "description": "OU G3 negative", "issued": -2},
    ]
)
card_d.points = 3
# a balance written less than 0.01 over the history, which changes the shown one
card_e = Card.create({"program_id": loyalty.id, "code": "OU-G3-E"})
History.create({"card_id": card_e.id, "description": "OU G3 award", "issued": 1.004})
card_e.points = 1.006
# a balance written less than 0.01 over the history, with the same rounded value
card_f = Card.create({"program_id": loyalty.id, "code": "OU-G3-F"})
History.create({"card_id": card_f.id, "description": "OU G3 award", "issued": 0.996})
card_f.points = 1.004
env.flush_all()
env.cr.execute(
    "CREATE TABLE ou_g3_loyalty_points AS SELECT id, points FROM loyalty_card"
)
env.cr.commit()
