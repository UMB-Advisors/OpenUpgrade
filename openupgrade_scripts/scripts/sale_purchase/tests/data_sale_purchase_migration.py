env = locals().get("env")
vendor = env["res.partner"].create({"name": "OpenUpgrade v20 subcontractor"})
for name, values in (
    ("OpenUpgrade v20 subcontracted", {}),
    ("OpenUpgrade v20 subcontracted project", {"service_tracking": "project_only"}),
    ("OpenUpgrade v20 not subcontracted", {"service_to_purchase": False}),
):
    env["product.template"].create(
        {
            "name": name,
            "type": "service",
            "seller_ids": [(0, 0, {"partner_id": vendor.id})],
            "service_to_purchase": True,
            **values,
        }
    )
# subcontracted only through the ir.default fallback of a second company: no key for
# that company in the jsonb column. Every other template gets an explicit false for
# it, so the rest of the database keeps reading false there.
company = env["res.company"].create({"name": "OpenUpgrade v20 subcontracting company"})
by_default = env["product.template"].create(
    {
        "name": "OpenUpgrade v20 subcontracted by default",
        "type": "service",
        "seller_ids": [(0, 0, {"partner_id": vendor.id})],
    }
)
env.cr.execute(
    """
    UPDATE product_template
    SET service_to_purchase = COALESCE(service_to_purchase, '{}'::jsonb)
        || jsonb_build_object(%(company)s::text, FALSE)
    WHERE id != %(template)s;
    UPDATE product_template
    SET service_to_purchase = NULLIF(service_to_purchase - %(company)s::text, '{}')
    WHERE id = %(template)s
    """,
    {"company": company.id, "template": by_default.id},
)
env["ir.default"].set(
    "product.template", "service_to_purchase", True, company_id=company.id
)
env.invalidate_all()
# what v19 reads: the fallback in the second company, the key in the first
assert by_default.with_company(company).service_to_purchase
assert not by_default.service_to_purchase
not_subcontracted = env["product.template"].search(
    [("name", "=", "OpenUpgrade v20 not subcontracted")]
)
assert not not_subcontracted.with_company(company).service_to_purchase
env.cr.commit()
