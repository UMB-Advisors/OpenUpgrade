# resource 20.0.1.1: data this migration removes on purpose

For tools that compare a 19.0 database with its migrated 20.0 copy (row counts, record
ids). Everything below is removed by design; anything else missing is a defect.

`pre-migration.py` deletes the v19 break attendances (`day_period = 'lunch'`).

- 20.0 has no break value: `resource.calendar.attendance.day_period` is the computed
  selection morning / afternoon / full_day
  (`resource/models/resource_calendar_attendance.py:35-38`, compute at `:306-316`), and
  `resource.calendar._attendance_intervals_batch` (`resource_calendar.py:317`) counts
  every attendance as working time. A break is the gap between the morning and afternoon
  attendances. A v19 break row kept as is would become an hour of work.
- No working time is lost. In 19.0 a break row has `duration_hours = 0`
  (`resource_calendar_attendance.py:80`) and `_attendance_intervals_batch` leaves it out
  of the working intervals unless called with `lunch=True` (`resource_calendar.py:338`).
  The morning and afternoon rows around it are kept, so the gap stays where the break
  was.
- The only 19.0 reader of break rows as such is `hr_attendance` (`lunch=True`, to deduct
  the scheduled break from worked hours, `hr_attendance/models/hr_attendance.py:193`).
  20.0 `hr_attendance` replaces that with an explicit `break_duration` on each
  attendance (`hr_attendance/models/hr_attendance.py:86`, `:196-206`). That is a 20.0
  behaviour change, not data loss from this script.
- No foreign key references `resource_calendar_attendance` (fresh 19.0 database with
  mail, calendar, mass_mailing, project, rating, sms, hr, mail_bot_hr,
  hr_homeworking_calendar, resource_mail and website_mail), so nothing else goes with
  the rows. Standard and demo data create break rows inline, without xmlids.

Line numbers are for the odoo:20.0 image
`sha256:8bcae4c1f895683ee851e19dd3e7d999e81e770defe9015bc9dad8bbf10f2b0d` and the
odoo:19.0-20260630 image.

```yaml
# predicate columns refer to the 19.0 (source) row
sets: {}
removed:
  - table: resource_calendar_attendance
    where: "day_period = 'lunch'"
    reason:
      v19 break attendance; 20.0 day_period has no 'lunch' value
      (resource_calendar_attendance.py:35-38) and models the break as the gap between
      attendances; the row had duration_hours 0 and was never working time, so no
      working time is lost
```
