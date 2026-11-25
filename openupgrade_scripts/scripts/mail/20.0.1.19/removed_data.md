# mail 20.0.1.19: data this migration removes on purpose

For tools that compare a 19.0 database with its migrated 20.0 copy (row counts, record
ids). Everything listed under `removed` is deleted by design; anything else missing is a
defect.

`pre-migration-chat-member-indices.py` merges v19 chats that have the same members (v20
adds a unique index on `discuss_channel.member_indices` for chats). In each group the
keeper is the most recently active chat (`last_interest_dt DESC NULLS LAST, id DESC`);
the other chats of the group (set **D**) are merged into it with
`openupgradelib.openupgrade_merge_records.merge_records(method="sql")` and deleted.
Before the merge the script deletes the member rows of D: they are the same people as
the keeper's members and would clash with them on the member unique indexes.

Set **F** is the followers of D that `merge_records` drops instead of moving: a partner
who already follows the keeper, or a chat merged before (lower in the keeper order),
keeps that row; the duplicate row is deleted. Chats rarely have followers, so F is
usually empty.

Chats without any member are not merged and nothing is deleted for them: they become
`group` channels with no `member_indices`.

`moved` lists what `merge_records` re-points from D to the keeper. Those rows keep their
id. The res_model/res_id list is what `get_many2one_references()` returned on a
production database copy (it depends on the installed modules); the foreign keys are
those found on a fresh 19.0 database with mail, calendar, mass_mailing, project, rating,
sms, hr, mail_bot_hr, hr_homeworking_calendar, resource_mail and website_mail.
`discuss_channel_res_groups_rel` and `discuss_channel_hr_department_rel` are also
re-pointed; they only hold rows for `channel` type channels (auto-subscription), so not
for chats. A pair the keeper already has would be dropped there as a duplicate.

```yaml
# predicate columns refer to the 19.0 (source) row
sets:
  D:
    source_sql: >-
      WITH tokens AS (
        SELECT DISTINCT channel_id, 0 AS kind, partner_id AS record_id,
          'p' || partner_id AS token
        FROM discuss_channel_member WHERE partner_id IS NOT NULL
        UNION ALL
        SELECT DISTINCT channel_id, 1, guest_id, 'g' || guest_id
        FROM discuss_channel_member WHERE guest_id IS NOT NULL
      ), indices AS (
        SELECT channel_id,
          string_agg(token, ',' ORDER BY kind, record_id) AS member_indices
        FROM tokens GROUP BY channel_id
      ), duplicates AS (
        SELECT array_agg(c.id ORDER BY c.last_interest_dt DESC NULLS LAST, c.id DESC)
          AS ids
        FROM discuss_channel c JOIN indices i ON i.channel_id = c.id
        WHERE c.channel_type = 'chat'
        GROUP BY i.member_indices HAVING count(*) > 1
      ) SELECT unnest(ids[2:]) AS id FROM duplicates
  F:
    source_sql: >-
      WITH tokens AS (
        SELECT DISTINCT channel_id, 0 AS kind, partner_id AS record_id,
          'p' || partner_id AS token
        FROM discuss_channel_member WHERE partner_id IS NOT NULL
        UNION ALL
        SELECT DISTINCT channel_id, 1, guest_id, 'g' || guest_id
        FROM discuss_channel_member WHERE guest_id IS NOT NULL
      ), indices AS (
        SELECT channel_id,
          string_agg(token, ',' ORDER BY kind, record_id) AS member_indices
        FROM tokens GROUP BY channel_id
      ), ranked AS (
        SELECT c.id, i.member_indices AS grp,
          row_number() OVER (PARTITION BY i.member_indices
            ORDER BY c.last_interest_dt DESC NULLS LAST, c.id DESC) AS rank,
          count(*) OVER (PARTITION BY i.member_indices) AS size
        FROM discuss_channel c JOIN indices i ON i.channel_id = c.id
        WHERE c.channel_type = 'chat'
      ), followers AS (
        SELECT f.id, r.rank,
          min(r.rank) OVER (PARTITION BY r.grp, f.partner_id) AS first_rank
        FROM mail_followers f
        JOIN ranked r ON f.res_model = 'discuss.channel' AND f.res_id = r.id
        WHERE r.size > 1
      ) SELECT id FROM followers WHERE rank > first_rank
removed:
  - table: discuss_channel
    where: "id IN D"
    reason:
      duplicate chat merged into the most recently active chat with the same members
      (mail 20.0.1.19 pre-migration-chat-member-indices, merge_records)
  - table: discuss_channel_member
    where: "channel_id IN D"
    reason:
      members of a merged duplicate chat; the same partners/guests are members of the
      keeper (deleted before the merge, they would clash with the keeper's rows on
      discuss_channel_member_partner_unique / _guest_unique)
  - table: discuss_channel_rtc_session
    where: "channel_id IN D"
    reason:
      call session of a member of a merged duplicate chat (FK channel_member_id ON
      DELETE CASCADE)
  - table: ir_model_data
    where: "model = 'discuss.channel' AND res_id IN D"
    reason:
      xmlid of a merged duplicate chat (merge_records deletes the source records'
      ir.model.data instead of moving it)
  - table: mail_followers
    where: "id IN F"
    reason:
      follower of a merged duplicate chat whose partner already follows the keeper (or a
      chat merged before it); merge_records keeps one row per partner
moved:
  - table: mail_message
    where: "model = 'discuss.channel' AND res_id IN D"
    reason: res_id re-pointed to the keeper
  - table: ir_attachment
    where: "res_model = 'discuss.channel' AND res_id IN D"
    reason: res_id re-pointed to the keeper
  - table: mail_followers
    where: "res_model = 'discuss.channel' AND res_id IN D AND id NOT IN F"
    reason: res_id re-pointed to the keeper
  - table: mail_activity
    where: "res_model = 'discuss.channel' AND res_id IN D"
    reason: res_id re-pointed to the keeper
  - table: mail_scheduled_message
    where: "model = 'discuss.channel' AND res_id IN D"
    reason: res_id re-pointed to the keeper
  - table: calendar_event
    where: "res_model = 'discuss.channel' AND res_id IN D"
    reason: res_id re-pointed to the keeper
  - table: calendar_event
    where: "videocall_channel_id IN D"
    reason: foreign key re-pointed to the keeper
  - table: rating_rating
    where: "res_model = 'discuss.channel' AND res_id IN D"
    reason: res_id re-pointed to the keeper
  - table: rating_rating
    where: "parent_res_model = 'discuss.channel' AND parent_res_id IN D"
    reason: parent_res_id re-pointed to the keeper
  - table: mailing_trace
    where: "model = 'discuss.channel' AND res_id IN D"
    reason: res_id re-pointed to the keeper
  - table: discuss_call_history
    where: "channel_id IN D"
    reason: foreign key re-pointed to the keeper
  - table: discuss_channel
    where: "parent_channel_id IN D"
    reason: foreign key re-pointed to the keeper
```

Any stored reference field holding `discuss.channel,<id in D>` is also rewritten to the
keeper (`_change_reference_refs_sql`).
