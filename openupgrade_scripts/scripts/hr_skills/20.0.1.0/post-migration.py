# Copyright Odoo Community Association (OCA)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade, openupgrade_merge_records


def _resume_line_certificate_filename(env):
    """`certificate_filename` is gone: 20.0 names the download of a certificate after
    the resume line. Keep the uploaded file name on the attachment holding it."""
    legacy = openupgrade.get_legacy_name("certificate_filename")
    openupgrade.logged_query(
        env.cr,
        f"""
        UPDATE ir_attachment a
        SET name = l.{legacy}
        FROM hr_resume_line l
        WHERE a.res_model = 'hr.resume.line'
            AND a.res_field = 'certificate_file'
            AND a.res_id = l.id
            AND l.{legacy} IS NOT NULL
        """,
    )


def _upload_certification_activity_type(env):
    """20.0 schedules missing certifications with the generic upload type of mail:
    move the activities of the removed (noupdate) type of hr_skills there. In SQL, as
    the ORM would recompute the summary of the activities from the new type."""
    old_type = env.ref(
        "hr_skills.mail_activity_data_upload_certification", raise_if_not_found=False
    )
    new_type = env.ref(
        "mail.mail_activity_data_upload_document", raise_if_not_found=False
    )
    if old_type and new_type:
        # a SQL merge leaves the many2one defaults on the removed type dangling
        openupgrade.logged_query(
            env.cr,
            """
            UPDATE ir_default d
            SET json_value = %(new)s
            FROM ir_model_fields f
            WHERE d.field_id = f.id
                AND f.ttype = 'many2one'
                AND f.relation = 'mail.activity.type'
                AND d.json_value = %(old)s
            """,
            {"old": str(old_type.id), "new": str(new_type.id)},
        )
        openupgrade_merge_records.merge_records(
            env,
            "mail.activity.type",
            [old_type.id],
            new_type.id,
            method="sql",
            delete=True,
        )


@openupgrade.migrate()
def migrate(env, version):
    _resume_line_certificate_filename(env)
    _upload_certification_activity_type(env)
    openupgrade.delete_records_safely_by_xml_id(
        env, ["hr_skills.mail_activity_data_upload_certification"]
    )
