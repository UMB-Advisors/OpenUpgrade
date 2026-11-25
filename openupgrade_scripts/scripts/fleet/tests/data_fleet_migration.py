env = locals().get("env")
brand = env["fleet.vehicle.model.brand"].create({"name": "OU v19 brand"})
car, bike = env["fleet.vehicle.model"].create(
    [
        {"name": "OU v19 car", "brand_id": brand.id, "vehicle_type": "car"},
        {"name": "OU v19 bike", "brand_id": brand.id, "vehicle_type": "bike"},
    ]
)
# v19 shows and filters on the flag of the vehicle's own type only
for plate, model, values in [
    ("OU-CAR-PLAN", car, {"plan_to_change_car": True}),
    ("OU-CAR-OTHER", car, {"plan_to_change_bike": True}),
    ("OU-BIKE-PLAN", bike, {"plan_to_change_bike": True}),
    ("OU-BIKE-NONE", bike, {}),
]:
    env["fleet.vehicle"].create(dict(values, model_id=model.id, license_plate=plate))
service_type = env["fleet.service.type"].create(
    {"name": "OU v19 service type", "category": "service"}
)
env["fleet.vehicle.log.services"].create(
    {
        "vehicle_id": env["fleet.vehicle"]
        .search([("license_plate", "=", "OU-CAR-PLAN")])
        .id,
        "service_type_id": service_type.id,
        "description": "OU v19 service",
        "date": "2025-03-04",
    }
)
# v19's "Planned for Change" filter, saved as a favorite
env["ir.filters"].create(
    {
        "name": "OU v19 planned for change",
        "model_id": "fleet.vehicle",
        "domain": "['|', '&', ('vehicle_type', '=', 'bike'), "
        "('plan_to_change_bike', '=', True), '&', ('vehicle_type', '=', 'car'), "
        "('plan_to_change_car', '=', True)]",
    }
)
env.cr.commit()
