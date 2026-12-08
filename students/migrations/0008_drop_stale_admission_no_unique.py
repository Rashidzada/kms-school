from django.db import migrations


def drop_stale_admission_no_unique(apps, schema_editor):
    """
    Removes any leftover UNIQUE constraint/index on students_student.admission_no
    that may persist from older database dumps (Student.admission_no is non-unique
    since migration 0003 so classes can freely use custom roll number patterns).
    """
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cur:
        cur.execute(
            'ALTER TABLE "students_student" DROP CONSTRAINT IF EXISTS "students_student_admission_no_key";'
        )
        cur.execute(
            'DROP INDEX IF EXISTS "students_student_admission_no_key";'
        )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0007_student_custom_monthly_fee_student_is_fee_free"),
    ]

    operations = [
        migrations.RunPython(drop_stale_admission_no_unique, noop_reverse),
    ]
