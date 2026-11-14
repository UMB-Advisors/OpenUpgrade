env = locals().get("env")
service = env["iap.service"].create(
    {
        "name": "OU v19 test service",
        "technical_name": "ou_v19_test_service",
        "description": "OU v19 test service",
        "unit_name": "Credits",
        "integer_balance": False,
    }
)
env["iap.account"].create(
    {"service_id": service.id, "name": "OU v19 account", "balance": "123.4567 Credits"}
)
env.cr.commit()
