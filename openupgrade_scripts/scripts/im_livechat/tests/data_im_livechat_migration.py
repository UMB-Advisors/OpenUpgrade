env = locals().get("env")

# a chat waiting for the customer (state removed in v20)
channel = env["discuss.channel"].search(
    [("channel_type", "=", "livechat"), ("livechat_status", "=", "in_progress")],
    limit=1,
)
channel.write({"name": "OU livechat waiting", "livechat_status": "waiting"})

# chats looking for help: date them, v20 wants the date they asked for help
env.flush_all()
env.cr.execute(
    """
    UPDATE discuss_channel SET write_date = '2020-01-02 03:04:05'
    WHERE livechat_status = 'need_help'
    """
)

# a v19 source with the name of the new v20 chatbot source
env["utm.source"].create({"name": "Chatbot"})
env.cr.commit()
