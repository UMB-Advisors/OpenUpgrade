env = locals().get("env")
# 1x1 transparent png
image = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAAS"
    "UVORK5CYII="
)
config = env.ref("pos_restaurant.pos_config_main_restaurant")
floor = env["restaurant.floor"].create(
    {
        "name": "OU G3 Floor",
        "background_color": "#123456",
        "floor_background_image": image,
        "pos_config_ids": [(4, config.id)],
    }
)
values = [
    ("round", 100, 100, "rgb(1,2,3)"),
    ("round", 120, 80, False),
    ("square", 150, 90, "#abcdef"),
    ("square", 90, 90, False),
]
for number, (shape, width, height, color) in enumerate(values, start=901):
    env["restaurant.table"].create(
        {
            "floor_id": floor.id,
            "table_number": number,
            "shape": shape,
            "width": width,
            "height": height,
            "color": color,
            "position_h": number - 800,
            "position_v": number - 850,
        }
    )
config.write({"set_tip_after_payment": True, "iface_printbill": False})
env.flush_all()
env.cr.execute(
    "CREATE TABLE ou_g3_restaurant_table AS SELECT id, shape, color, position_h, "
    "position_v, width, height FROM restaurant_table"
)
env.cr.commit()
