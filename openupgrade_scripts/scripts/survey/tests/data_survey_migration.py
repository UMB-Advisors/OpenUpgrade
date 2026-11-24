env = locals().get("env")

# one survey per v19 certification layout
layouts = [
    "modern_purple",
    "modern_blue",
    "modern_gold",
    "classic_purple",
    "classic_blue",
    "classic_gold",
]
for layout in layouts:
    env["survey.survey"].create(
        {
            "title": f"OU survey {layout}",
            "certification": True,
            "certification_report_layout": layout,
        }
    )
env.cr.commit()
