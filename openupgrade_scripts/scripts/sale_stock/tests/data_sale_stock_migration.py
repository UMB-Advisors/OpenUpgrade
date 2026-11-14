env = locals().get("env")
# 0.4 days would become 0 with a plain cast to integer
env.company.security_lead = 0.4
env.cr.commit()
