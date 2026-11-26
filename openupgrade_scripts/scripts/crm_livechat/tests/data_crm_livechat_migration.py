import json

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
# a script that ends on a 'Create Lead & Forward' step, after a question
last = env["chatbot.script"].create({"title": "OU lead and forward last"})
Step.create(
    [
        {
            "chatbot_script_id": last.id,
            "sequence": 1,
            "message": "Hi",
            "step_type": "question_selection",
            "answer_ids": [(0, 0, {"name": "Go"})],
        },
        {
            "chatbot_script_id": last.id,
            "sequence": 2,
            "message": "Creating your lead",
            "step_type": "create_lead_and_forward",
        },
    ]
)
# scripts whose lead steps tie other steps, are in the welcome steps, or follow a
# question that may not have been asked: in 19.0 the bot skips a step after one with
# its sequence, and never runs the welcome steps


def make_script(title, specs):
    """specs: (key, sequence, message, step_type, answers, triggers) in order;
    triggers are keys of answers, as 'question_key.answer'"""
    script = env["chatbot.script"].create({"title": title})
    created = {}
    for key, sequence, message, step_type, answers, triggers in specs:
        vals = {
            "chatbot_script_id": script.id,
            "sequence": sequence,
            "message": message,
            "step_type": step_type,
        }
        if answers:
            vals["answer_ids"] = [(0, 0, {"name": name}) for name in answers]
        if triggers:
            vals["triggering_answer_ids"] = [
                (
                    6,
                    0,
                    [
                        next(a.id for a in created[k].answer_ids if a.name == n)
                        for k, n in (t.split(".") for t in triggers)
                    ],
                )
            ]
        created[key] = Step.create(vals)
    return script


TEXT, SELECT, LEAD = "text", "question_selection", "create_lead_and_forward"
# a sibling of the lead step on the same answer: 19.0 never runs the lead step
make_script(
    "OU walk tie shadowed",
    [
        ("hi", 1, "Hi", TEXT, None, None),
        ("q", 2, "Buy?", SELECT, ["Yes", "No"], None),
        ("sib", 3, "Sibling", TEXT, None, ["q.Yes"]),
        ("lead", 3, "Lead tie", LEAD, None, ["q.Yes"]),
        ("bye", 4, "Bye", TEXT, None, None),
    ],
)
# the sibling answers Yes only, the lead step Yes and Maybe: it runs on Maybe
make_script(
    "OU walk tie partial",
    [
        ("hi", 1, "Hi", TEXT, None, None),
        ("q", 2, "Buy?", SELECT, ["Yes", "Maybe", "No"], None),
        ("sib", 3, "Sibling", TEXT, None, ["q.Yes"]),
        ("lead", 3, "Lead tie", LEAD, None, ["q.Yes", "q.Maybe"]),
        ("bye", 4, "Bye", TEXT, None, None),
    ],
)
# a sibling that triggers on every answer
make_script(
    "OU walk tie open",
    [
        ("hi", 1, "Hi", TEXT, None, None),
        ("q", 2, "Buy?", SELECT, ["Yes", "No"], None),
        ("sib", 3, "Sibling", TEXT, None, None),
        ("lead", 3, "Lead tie", LEAD, None, ["q.Yes"]),
        ("bye", 4, "Bye", TEXT, None, None),
    ],
)
# the lead step ends the welcome steps: it is posted, not run
make_script(
    "OU walk welcome",
    [
        ("hi", 1, "Hi", TEXT, None, None),
        ("lead", 2, "Lead welcome", LEAD, None, None),
        ("bye", 3, "Bye", TEXT, None, None),
    ],
)
# the sibling follows a question asked on one branch only: when it was not asked, the
# sibling does not trigger and the lead step runs
make_script(
    "OU walk branch",
    [
        ("q1", 1, "Branch?", SELECT, ["A", "B", "C"], None),
        ("q2", 2, "Sub?", SELECT, ["X", "Y"], ["q1.A"]),
        ("sib", 3, "Sibling", TEXT, None, ["q2.X"]),
        ("lead", 3, "Lead branch", LEAD, None, None),
        ("bye", 4, "Bye", TEXT, None, None),
    ],
)
# a tied step after the lead step in id order, and a step after them
make_script(
    "OU walk tie later",
    [
        ("hi", 1, "Hi", TEXT, None, None),
        ("q", 2, "Buy?", SELECT, ["Yes", "No"], None),
        ("lead", 3, "Lead first", LEAD, None, ["q.Yes"]),
        ("later", 3, "Later", TEXT, None, ["q.Yes"]),
        ("bye", 4, "Bye", TEXT, None, None),
    ],
)
# two lead steps of one sequence on overlapping answers
make_script(
    "OU walk two leads",
    [
        ("hi", 1, "Hi", TEXT, None, None),
        ("q", 2, "Buy?", SELECT, ["Yes", "No"], None),
        ("one", 3, "Lead one", LEAD, None, ["q.Yes"]),
        ("two", 3, "Lead two", LEAD, None, ["q.Yes", "q.No"]),
        ("bye", 4, "Bye", TEXT, None, None),
    ],
)
# lead steps on two sequences of one script, the second after a tie
make_script(
    "OU walk two sequences",
    [
        ("hi", 1, "Hi", TEXT, None, None),
        ("q", 2, "Buy?", SELECT, ["Yes", "No"], None),
        ("one", 3, "Lead one", LEAD, None, ["q.Yes"]),
        ("mid", 4, "Middle", TEXT, None, None),
        ("sib", 5, "Sibling", TEXT, None, ["q.No"]),
        ("two", 5, "Lead two", LEAD, None, ["q.No"]),
        ("end", 6, "End", TEXT, None, None),
    ],
)


def walk(script, operator_found):
    """The labels of every path the bot takes in a script: the steps of the welcome
    messages, then each next step for each answer of a question. The operator
    found ends the path at a forward"""
    Answer = env["chatbot.script.answer"]
    paths = []

    def label(step):
        if step.step_type == LEAD:
            return f"LEAD:{step.message}"
        return str(step.message)

    def go(step, selected, path):
        if step.step_type == "question_selection":
            for answer in step.answer_ids:
                follow(step, selected | answer, path)
        else:
            follow(step, selected, path)

    def follow(step, selected, path):
        nxt = step._fetch_next_step(selected)
        if not nxt:
            paths.append(path)
            return
        path = path + [label(nxt)]
        if operator_found and nxt.step_type == LEAD:
            paths.append(path)
            return
        go(nxt, selected, path)

    welcome = script._get_welcome_steps()
    go(welcome[-1], Answer, [label(step) for step in welcome])
    return len(welcome), sorted(paths)


walks = {}
for script in env["chatbot.script"].search([("title", "like", "OU %")]):
    welcome_length, found = walk(script, True)
    _, carried_on = walk(script, False)
    walks[script.title] = {
        "welcome": welcome_length,
        "found": found,
        "carried_on": carried_on,
    }
env["ir.config_parameter"].set_param("ou_crm_livechat.walks", json.dumps(walks))
env.cr.commit()
