from odoo import fields

env = locals().get("env")

website = env.ref("website.default_website")
company = website.company_id


def page(name, url, arch="<p>OU</p>", site=website, **values):
    view = env["ir.ui.view"].create(
        {
            "name": name,
            "type": "qweb",
            "key": f"website.ou_{url.strip('/').replace('-', '_')}",
            "website_id": site.id,
            "arch": f'<t t-name="ou"><t t-call="website.layout">'
            f'<div id="wrap">{arch}</div></t></t>',
        }
    )
    return env["website.page"].create(
        {"url": url, "view_id": view.id, "website_id": site.id, **values}
    )


# publication: scheduled, published in the past, connected only
page(
    "OU future page",
    "/ou-future",
    is_published=True,
    date_publish=fields.Datetime.add(fields.Datetime.now(), days=30),
)
page(
    "OU past page",
    "/ou-past",
    is_published=True,
    date_publish=fields.Datetime.to_datetime("2025-01-01 12:00:00"),
)
connected = page("OU connected page", "/ou-connected", is_published=True)
connected.view_id.visibility = "connected"
public = page("OU public page", "/ou-public", is_published=True)
env.cr.execute(
    "UPDATE ir_ui_view SET visibility = '' WHERE id = %s", (public.view_id.id,)
)
protected = page("OU password page", "/ou-password", is_published=True)
protected.view_id.write(
    {"visibility": "password", "visibility_password_display": "ou-not-a-secret"}
)
restricted = page("OU group page", "/ou-group", is_published=True)
restricted.view_id.write(
    {
        "visibility": "restricted_group",
        "group_ids": [(6, 0, [env.ref("base.group_system").id])],
    }
)

# a menu that is not a page keeps its link
env["website.menu"].create(
    {
        "name": "OU external menu",
        "url": "https://example.com/ou",
        "parent_id": website.menu_id.id,
        "website_id": website.id,
    }
)

# rewrites without url_from (404) or without redirect_type
env["website.rewrite"].create(
    {"name": "OU rewrite 404", "redirect_type": "404", "url_from": False}
)
untyped = env["website.rewrite"].create(
    {"name": "OU rewrite untyped", "url_from": "/ou-old", "url_to": "/ou-new"}
)
env.cr.execute(
    "UPDATE website_rewrite SET redirect_type = NULL WHERE id = %s", (untyped.id,)
)

# social links: one the company lacks, one that differs; a view linking the route,
# also with a query, from an absolute url and to a longer path
company.write({"social_github": False, "social_twitter": "https://x.com/ou-company"})
website.write(
    {
        "social_github": "https://github.com/ou-website?tab=repos&q=ou",
        "social_twitter": "https://x.com/ou-website",
        "social_linkedin": "https://www.linkedin.com/company/ou",
        "social_tiktok": False,
    }
)
page(
    "OU social page",
    "/ou-social",
    arch='<a href="/website/social/github">g</a><a href="/website/social/tiktok">t</a>'
    '<a href="/website/social/github/?ref=ou#top">q</a>'
    '<a href="https://example.com/website/social/github">a</a>'
    '<a href="/website/social/facebook-icon">f</a>',
    is_published=True,
)
# a second website: X differs, LinkedIn agrees, no GitHub or TikTok; a view of no
# website renders on both
website2 = env["website"].search([("id", "!=", website.id)], limit=1) or env[
    "website"
].create({"name": "OU website 2"})
website2.write(
    {
        "social_twitter": "https://x.com/ou-website-2",
        "social_linkedin": "https://www.linkedin.com/company/ou",
        "social_github": False,
        "social_tiktok": False,
    }
)
page(
    "OU shared social page",
    "/ou-social-shared",
    arch='<a href="/website/social/twitter">x</a>'
    '<a href="/website/social/linkedin">l</a>'
    '<a href="/website/social/github">g</a><a href="/website/social/tiktok">t</a>',
    site=env["website"],
    is_published=True,
)
# a mega menu copied from the snippet, which linked the route
env["website.menu"].create(
    {
        "name": "OU mega menu",
        "url": "#",
        "parent_id": website.menu_id.id,
        "website_id": website.id,
        "mega_menu_content": '<section><a href="/website/social/github">g</a>'
        "</section>",
    }
)

# the cookies bar creates the /cookie-policy page
website.cookies_bar = True

env.cr.commit()
