env = locals().get("env")
for name, hours, moment in [
    ("OU v19 supplier 1.5 pm", 1.5, "pm"),
    ("OU v19 supplier 12 pm", 12.0, "pm"),
    ("OU v19 supplier 12 am", 12.0, "am"),
    ("OU v19 supplier 9 am", 9.0, "am"),
]:
    env["lunch.supplier"].create(
        {
            # the name is the vendor's
            "partner_id": env["res.partner"].create({"name": name}).id,
            "automatic_email_time": hours,
            "moment": moment,
        }
    )
for name, hours, moment in [
    ("OU v19 alert 2 pm", 2.0, "pm"),
    ("OU v19 alert 10 am", 10.0, "am"),
]:
    env["lunch.alert"].create(
        {
            "name": name,
            "message": "<p>OU v19</p>",
            "mode": "chat",
            "notification_time": hours,
            "notification_moment": moment,
        }
    )
env.cr.commit()
