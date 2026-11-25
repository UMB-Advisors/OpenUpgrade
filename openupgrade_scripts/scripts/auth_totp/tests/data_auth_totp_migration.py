import base64
import secrets

env = locals().get("env")
user = env["res.users"].create(
    {
        "name": "OU v19 2FA user",
        "login": "ou_v19_totp_user",
        "password": "ou-v19-Totp-pass-1",
        "group_ids": [(6, 0, [env.ref("base.group_user").id])],
    }
)
secret = base64.b32encode(secrets.token_bytes(20)).decode()
user.sudo().totp_secret = secret
key = env["res.users.apikeys"].with_user(user).sudo()._generate("rpc", "OU v19", None)
# throwaway test database only: the v20 test needs the plain values to log in
env["ir.config_parameter"].sudo().set_param("openupgrade_test.totp_secret", secret)
env["ir.config_parameter"].sudo().set_param("openupgrade_test.api_key", key)
env.cr.commit()
