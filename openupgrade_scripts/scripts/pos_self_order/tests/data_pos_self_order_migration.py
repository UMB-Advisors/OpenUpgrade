env = locals().get("env")
env.flush_all()
env.cr.execute(
    "CREATE TABLE ou_g3_pos_self_order AS "
    "SELECT pos_category_id, pos_config_id FROM pos_category_pos_config_rel"
)
env.cr.commit()
