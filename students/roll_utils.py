import re
import threading
from collections import Counter
from contextlib import contextmanager

from django.db import transaction


_state = threading.local()


def is_auto_reserial_suppressed():
    return getattr(_state, "suppress_depth", 0) > 0


@contextmanager
def suppress_auto_reserial():
    """
    Temporarily disables signal-driven auto-reserialization (e.g. during batched bulk deletes
    or full-class deletes where the caller runs a single reserialize pass afterward).
    """
    depth = getattr(_state, "suppress_depth", 0)
    _state.suppress_depth = depth + 1
    try:
        yield
    finally:
        _state.suppress_depth = max(0, getattr(_state, "suppress_depth", 1) - 1)


def parse_roll_components(value):
    """
    Parses a roll / admission number string into (prefix, number, pad_width, suffix)
    by splitting on the last contiguous run of digits.
    Examples:
        '01'       -> ('', 1, 2, '')
        '101'      -> ('', 101, 0, '')
        'KMS-005'  -> ('KMS-', 5, 3, '')
        'C1-100-A' -> ('C1-', 100, 0, '-A')
    Returns None if there are no digits.
    """
    s = (value or "").strip()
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


def format_roll_number(number, prefix="", zero_pad=0, suffix=""):
    """
    Formats a serial integer using prefix, optional zero-padding width, and suffix.
    """
    pad = max(0, int(zero_pad or 0))
    num = int(number)
    num_str = f"{num:0{pad}d}" if pad > 1 else str(num)
    return f"{prefix or ''}{num_str}{suffix or ''}"


def student_roll_sort_key(student):
    """
    Natural sort key for students within a class so '01' < '02' < ... < '99' < '100',
    and 'KMS-99' < 'KMS-100'.
    """
    parsed = parse_roll_components(getattr(student, "admission_no", ""))
    if parsed is not None:
        prefix, num, _, suffix = parsed
        return (0, prefix.lower(), num, suffix.lower(), student.id or 0)
    return (1, (getattr(student, "admission_no", "") or "").lower(), 0, "", student.id or 0)


def infer_class_roll_pattern(class_level, exclude_student_ids=None):
    """
    Inspects active students in `class_level` and infers (prefix, start_number, zero_pad, suffix).
    Returns None if no numeric student roll numbers exist in this class.
    """
    from students.models import Student

    qs = Student.objects.filter(current_class=class_level, status="Active")
    if exclude_student_ids:
        qs = qs.exclude(id__in=exclude_student_ids)

    adms = list(qs.values_list("admission_no", flat=True))
    parsed = [p for p in (parse_roll_components(a) for a in adms) if p is not None]
    if not parsed:
        return None

    affixes = Counter((p[0], p[3]) for p in parsed)
    prefix, suffix = affixes.most_common(1)[0][0]
    matching = [p for p in parsed if p[0] == prefix and p[3] == suffix]
    start_num = min(p[1] for p in matching)
    zero_pad = max((p[2] for p in matching), default=0)
    return prefix[:20], start_num, zero_pad, suffix[:20]


def ensure_class_roll_pattern(class_level, save=True):
    """
    Ensures `class_level` has a roll_start_number (and prefix/pad/suffix) populated.
    If not explicitly configured yet, infers it from current active students before any deletion.
    Returns (prefix, start_number, zero_pad, suffix).
    """
    if class_level.roll_start_number is not None:
        return (
            class_level.roll_prefix or "",
            int(class_level.roll_start_number),
            int(class_level.roll_zero_pad or 0),
            class_level.roll_suffix or "",
        )

    inferred = infer_class_roll_pattern(class_level)
    if inferred is not None:
        prefix, start_num, zero_pad, suffix = inferred
    else:
        prefix, start_num, zero_pad, suffix = (
            class_level.roll_prefix or "",
            1,
            int(class_level.roll_zero_pad or 0),
            class_level.roll_suffix or "",
        )

    if save and class_level.pk:
        class_level.roll_prefix = prefix
        class_level.roll_start_number = start_num
        class_level.roll_zero_pad = zero_pad
        class_level.roll_suffix = suffix
        class_level.save(
            update_fields=[
                "roll_prefix",
                "roll_start_number",
                "roll_zero_pad",
                "roll_suffix",
            ]
        )
    return prefix, start_num, zero_pad, suffix


def get_next_roll_number_for_class(class_level):
    """
    Computes the next continuous roll / admission number for a newly admitted student
    in `class_level` based on the class's configured (or inferred) serial pattern.
    Returns None if the class has neither a configured pattern nor any active students.
    """
    from school.models import ClassLevel
    from students.models import Student

    if class_level is None:
        return None
    if getattr(class_level, "pk", None):
        fresh = ClassLevel.objects.filter(pk=class_level.pk).first()
        if fresh is not None:
            class_level = fresh

    has_explicit = class_level.roll_start_number is not None
    active_adms = list(
        Student.objects.filter(current_class=class_level, status="Active").values_list(
            "admission_no", flat=True
        )
    )
    if not has_explicit and not active_adms:
        return None

    prefix, start_num, zero_pad, suffix = ensure_class_roll_pattern(class_level, save=False)

    parsed_nums = []
    for a in active_adms:
        p = parse_roll_components(a)
        if p is not None and p[0] == prefix and p[3] == suffix:
            parsed_nums.append(p[1])

    next_num = (max(parsed_nums) + 1) if parsed_nums else start_num
    return format_roll_number(next_num, prefix=prefix, zero_pad=zero_pad, suffix=suffix)


def reserialize_class_students(
    class_level,
    prefix=None,
    start_number=None,
    zero_pad=None,
    suffix=None,
    order_by="current",
    save_pattern=False,
    auto_reserial_on_delete=None,
):
    """
    Atomically re-numbers all Active students in `class_level` into a gap-free
    continuous serial starting from `start_number` with optional `prefix`, `zero_pad`, and `suffix`.

    order_by:
        - 'current': preserves existing natural roll/serial order (default)
        - 'name': alphabetical by full_name, then father_name, then id
        - 'id': by admission_date, then id (registration order)

    Returns a summary dict:
        {
            'class_level': class_level,
            'total_count': int,
            'updated_count': int,
            'first_roll': str,
            'last_roll': str,
            'pattern_preview': str,
        }
    """
    from students.models import Student

    with transaction.atomic():
        cur_prefix, cur_start, cur_pad, cur_suffix = ensure_class_roll_pattern(
            class_level, save=False
        )

        eff_prefix = cur_prefix if prefix is None else (prefix or "").strip()[:20]
        eff_start = cur_start if start_number is None else max(0, int(start_number))
        eff_pad = cur_pad if zero_pad is None else max(0, min(10, int(zero_pad)))
        eff_suffix = cur_suffix if suffix is None else (suffix or "").strip()[:20]

        if save_pattern and class_level.pk:
            class_level.roll_prefix = eff_prefix
            class_level.roll_start_number = eff_start
            class_level.roll_zero_pad = eff_pad
            class_level.roll_suffix = eff_suffix
            update_fields = [
                "roll_prefix",
                "roll_start_number",
                "roll_zero_pad",
                "roll_suffix",
            ]
            if auto_reserial_on_delete is not None:
                class_level.auto_reserial_on_delete = bool(auto_reserial_on_delete)
                update_fields.append("auto_reserial_on_delete")
            class_level.save(update_fields=update_fields)

        active_students = list(
            Student.objects.filter(current_class=class_level, status="Active")
        )

        if order_by == "name":
            active_students.sort(
                key=lambda s: (
                    (s.full_name or "").strip().lower(),
                    (s.father_name or "").strip().lower(),
                    s.id or 0,
                )
            )
        elif order_by == "id":
            active_students.sort(
                key=lambda s: (
                    s.admission_date.isoformat() if s.admission_date else "",
                    s.id or 0,
                )
            )
        else:
            active_students.sort(key=student_roll_sort_key)

        to_update = []
        target_rolls = {}
        first_roll = ""
        last_roll = ""
        for idx, stu in enumerate(active_students):
            new_roll = format_roll_number(
                eff_start + idx,
                prefix=eff_prefix,
                zero_pad=eff_pad,
                suffix=eff_suffix,
            )
            if idx == 0:
                first_roll = new_roll
            last_roll = new_roll
            if stu.admission_no != new_roll:
                target_rolls[stu.id] = new_roll
                to_update.append(stu)

        if to_update:
            # Two-phase update avoids row-by-row UNIQUE constraint collisions
            # if any legacy database still has a unique index on admission_no.
            for stu in to_update:
                stu.admission_no = f"__TMP_ROLL_{stu.id}__"
            Student.objects.bulk_update(to_update, ["admission_no"])

            for stu in to_update:
                stu.admission_no = target_rolls[stu.id]
            Student.objects.bulk_update(to_update, ["admission_no"])

        return {
            "class_level": class_level,
            "total_count": len(active_students),
            "updated_count": len(to_update),
            "first_roll": first_roll,
            "last_roll": last_roll,
            "pattern_preview": (
                f"{format_roll_number(eff_start, eff_prefix, eff_pad, eff_suffix)}, "
                f"{format_roll_number(eff_start + 1, eff_prefix, eff_pad, eff_suffix)}, "
                f"{format_roll_number(eff_start + 2, eff_prefix, eff_pad, eff_suffix)}..."
            ),
        }
