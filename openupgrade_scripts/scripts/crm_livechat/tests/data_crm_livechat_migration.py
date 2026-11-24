env = locals().get("env")

# a script with a 'Create Lead & Forward' step on one answer, and a step after it
script = env["chatbot.script"].create({"title": "OU lead and forward bot"})
Step = env["chatbot.script.step"]
Step.create(
    {
        "chatbot_script_id": script.id,
        "sequence": 1,
        "message": "Hi",
        "step_type": "text",
    }
)
question = Step.create(
    {
        "chatbot_script_id": script.id,
        "sequence": 2,
        "message": "Buy?",
        "step_type": "question_selection",
        "answer_ids": [(0, 0, {"name": "Yes"}), (0, 0, {"name": "No"})],
    }
)
yes = question.answer_ids.filtered(lambda a: a.name == "Yes")
expertise = env["im_livechat.expertise"].create({"name": "OU sales expertise"})
Step.create(
    {
        "chatbot_script_id": script.id,
        "sequence": 3,
        "message": "Creating your lead",
        "step_type": "create_lead_and_forward",
        "triggering_answer_ids": [(6, 0, yes.ids)],
        "operator_expertise_ids": [(6, 0, expertise.ids)],
        "crm_team_id": env.ref("sales_team.team_sales_department").id,
    }
)
Step.create(
    {
        "chatbot_script_id": script.id,
        "sequence": 4,
        "message": "Bye",
        "step_type": "text",
    }
)
# a script that ends on a 'Create Lead & Forward' step
last = env["chatbot.script"].create({"title": "OU lead and forward last"})
Step.create(
    [
        {
            "chatbot_script_id": last.id,
            "sequence": 1,
            "message": "Hi",
            "step_type": "text",
        },
        {
            "chatbot_script_id": last.id,
            "sequence": 2,
            "message": "Creating your lead",
            "step_type": "create_lead_and_forward",
        },
    ]
)
env.cr.commit()
