env = locals().get("env")
# a group restriction and a child menu on the city menu
city_menu = env.ref("base_address_extended.menu_res_city")
group = env["res.groups"].create({"name": "OU v19 city menu group"})
city_menu.group_ids = [(4, group.id)]
env["ir.ui.menu"].create({"name": "OU v19 city child menu", "parent_id": city_menu.id})
env.cr.commit()
