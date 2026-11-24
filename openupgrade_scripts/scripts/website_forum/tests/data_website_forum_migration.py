env = locals().get("env")

question = env["forum.post"].search([("parent_id", "=", False)], order="id", limit=1)
answer = env["forum.post"].search([("parent_id", "!=", False)], order="id", limit=1)
demo = env.ref("base.user_demo")
outsider = env["res.partner"].create({"name": "OU forum outsider"})

# comments: by the admin, by the demo user's partner, by a partner without user
question.with_user(env.ref("base.user_admin")).message_post(
    body="OU comment admin", message_type="comment", subtype_xmlid="mail.mt_comment"
)
question.message_post(
    body="OU comment demo",
    message_type="comment",
    subtype_xmlid="mail.mt_comment",
    author_id=demo.partner_id.id,
)
answer.message_post(
    body="OU comment outsider",
    message_type="email",
    subtype_xmlid="mail.mt_comment",
    author_id=outsider.id,
)

# internal: a log note, and a comment flagged internal
question.message_post(
    body="OU internal note", message_type="comment", subtype_xmlid="mail.mt_note"
)
question.message_post(
    body="OU internal comment",
    message_type="comment",
    subtype_xmlid="mail.mt_comment",
    is_internal=True,
)

# followers of a post and of a tag
question.message_subscribe(partner_ids=outsider.ids)
tag = env["forum.tag"].search([], order="id", limit=1)
tag.message_subscribe(partner_ids=demo.partner_id.ids)

# an edited question, dated
question.write({"content": "<p>OU edited question</p>"})
env.flush_all()
env.cr.execute(
    """
    UPDATE mail_message SET date = '2020-05-06 09:10:11'
    WHERE model = 'forum.post' AND res_id = %s AND subtype_id = %s
    """,
    (question.id, env.ref("website_forum.mt_question_edit").id),
)
env.cr.commit()
