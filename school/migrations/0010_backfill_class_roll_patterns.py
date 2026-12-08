import re
from collections import Counter
from django.db import migrations


def _parse_roll(val):
    s = (val or "").strip()
    if not s:
        return None
    matches = list(re.finditer(r"\d+", s))
    if not matches:
        return None
    m = matches[-1]
    prefix = s[: m.start()]
    num_str = m.group(0)
    suffix = s[m.end() :]
    pad_width = len(num_str) if (len(num_str) > 1 and num_str.startswith("0")) else 0
    return prefix, int(num_str), pad_width, suffix


def backfill_class_roll_patterns(apps, schema_editor):
    ClassLevel = apps.get_model("school", "ClassLevel")
    Student = apps.get_model("students", "Student")

    for cl in ClassLevel.objects.all():
        if cl.roll_start_number is not None:
            continue
        adms = list(
            Student.objects.filter(current_class_id=cl.id, status="Active").values_list(
                "admission_no", flat=True
            )
        )
        parsed = [p for p in (_parse_roll(a) for a in adms) if p is not None]
        if not parsed:
            continue

        affixes = Counter((p[0], p[3]) for p in parsed)
        prefix, suffix = affixes.most_common(1)[0][0]
        matching = [p for p in parsed if p[0] == prefix and p[3] == suffix]
        start_num = min(p[1] for p in matching)
        zero_pad = max((p[2] for p in matching), default=0)

        cl.roll_prefix = prefix[:20]
        cl.roll_start_number = start_num
        cl.roll_zero_pad = zero_pad
        cl.roll_suffix = suffix[:20]
        cl.auto_reserial_on_delete = True
        cl.save(
            update_fields=[
                "roll_prefix",
                "roll_start_number",
                "roll_zero_pad",
                "roll_suffix",
                "auto_reserial_on_delete",
            ]
        )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("school", "0009_classlevel_roll_serial_pattern"),
        ("students", "0007_student_custom_monthly_fee_student_is_fee_free"),
    ]

    operations = [
        migrations.RunPython(backfill_class_roll_patterns, noop_reverse),
    ]
