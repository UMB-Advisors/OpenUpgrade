env = locals().get("env")

# a published content with its v19 publication date
slide = env["slide.slide"].search(
    [("is_published", "=", True), ("is_category", "=", False)], order="id", limit=1
)
slide.name = "OU slide published"

# two members that completed their course: one through a completed content,
# one without any
member_a, member_b = env["slide.channel.partner"].search(
    [("member_status", "in", ("joined", "ongoing"))], order="id", limit=2
)
content = member_a.channel_id.slide_ids.filtered(lambda s: not s.is_category)[:1]
if not env["slide.slide.partner"].search(
    [("slide_id", "=", content.id), ("partner_id", "=", member_a.partner_id.id)]
):
    env["slide.slide.partner"].create(
        {"slide_id": content.id, "partner_id": member_a.partner_id.id}
    )
env.flush_all()
env.cr.execute(
    "UPDATE slide_slide SET date_published = '2020-04-05 06:07:08' WHERE id = %s",
    (slide.id,),
)
for member, date in ((member_a, "2020-03-01"), (member_b, "2020-03-02")):
    env.cr.execute(
        """
        UPDATE slide_channel_partner
        SET member_status = 'completed', write_date = %s WHERE id = %s
        """,
        (date, member.id),
    )
    env.cr.execute(
        """
        UPDATE slide_slide_partner sp SET write_date = '2020-02-01', completed = %s
        FROM slide_slide s
        WHERE s.id = sp.slide_id AND s.channel_id = %s AND sp.partner_id = %s
        """,
        (member == member_a, member.channel_id.id, member.partner_id.id),
    )
env.cr.execute(
    """
    INSERT INTO ir_config_parameter (key, value)
    VALUES ('ou_website_slides_members', %s)
    """,
    (f"{member_a.id},{member_b.id}",),
)
env.cr.commit()
