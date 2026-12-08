"""
Utilities for OMR, Paper & Entry Test Studio:
- Smart Roll Number Generation (Sequential Standard Pattern OR Random Unique Shuffled)
- Automatic Hall/Room & Seat Allocation + Anti-Cheating Booklet Set Rotation
- Excel (.xlsx) & JSON Import/Export for Question Data Bank
- Excel (.xlsx) Template & Upload Import/Export for Entry Test Candidates
- Bulk Plain-Text MCQ Paste Parser
- Starter Demo Question Bank Seeder (optional 1-click showcase)
"""
import json
import random
import re
from datetime import datetime
from decimal import Decimal

from openpyxl import load_workbook

from exams.models import Subject
from school.excel_utils import clean_adm_no, create_styled_workbook, resolve_class_level

from .models import EntryTestCandidate, QuestionBankItem


# ==============================================================================
# ROLL NUMBER & HALL/SEAT ALLOCATION ENGINE
# ==============================================================================

def preview_roll_numbers(mode, prefix, digit_length, start_number, random_min, random_max, suffix, count=5):
    """Returns sample preview roll numbers for live UI feedback."""
    digit_length = max(3, min(10, int(digit_length or 6)))
    prefix = (prefix or "").strip()
    suffix = (suffix or "").strip()
    samples = []

    if mode == "random":
        lo = max(1, int(random_min or 100000))
        hi = max(lo + count + 5, int(random_max or (10 ** digit_length - 1)))
        rng = random.Random(42)
        nums = rng.sample(range(lo, hi + 1), min(count, hi - lo + 1))
        for n in nums:
            samples.append(f"{prefix}{str(n).zfill(digit_length)}{suffix}")
    else:
        st = max(1, int(start_number or 1))
        for i in range(count):
            n = st + i
            samples.append(f"{prefix}{str(n).zfill(digit_length)}{suffix}")
    return samples


def assign_batch_roll_numbers(batch, overwrite_existing=False, assign_halls=True, assign_sets=True, sort_by="name"):
    """
    Generates & saves Roll Numbers (Sequential or Random Unique) + Hall/Room/Seat + Paper Sets
    for candidates in an EntryTestBatch.
    """
    qs = batch.candidates.all()
    if sort_by == "name":
        candidates = list(qs.order_by("full_name", "id"))
    elif sort_by == "class":
        candidates = list(qs.order_by("applying_class__id", "custom_class_name", "full_name", "id"))
    else:
        candidates = list(qs.order_by("id"))

    if not candidates:
        return 0

    digit_len = max(3, min(10, int(batch.roll_digit_length or 6)))
    prefix = (batch.roll_prefix or "").strip()
    suffix = (batch.roll_suffix or "").strip()

    existing_rolls = set()
    targets = []
    for c in candidates:
        if overwrite_existing or not (c.roll_number or "").strip():
            targets.append(c)
        else:
            existing_rolls.add(c.roll_number.strip())

    # Generate roll numbers for targets
    if targets:
        if batch.roll_mode == "random":
            lo = max(1, int(batch.roll_random_min or (10 ** (digit_len - 1))))
            hi = int(batch.roll_random_max or (10 ** digit_len - 1))
            if hi < lo + len(targets) + len(existing_rolls) + 10:
                hi = lo + max(1000, len(targets) * 10)
            generated = []
            attempts = 0
            max_attempts = max(5000, len(targets) * 40)
            while len(generated) < len(targets) and attempts < max_attempts:
                attempts += 1
                num = random.randint(lo, hi)
                cand_roll = f"{prefix}{str(num).zfill(digit_len)}{suffix}"
                if cand_roll not in existing_rolls:
                    existing_rolls.add(cand_roll)
                    generated.append(cand_roll)
            # Fallback sequential if range was somehow exhausted
            fallback_n = lo
            while len(generated) < len(targets):
                cand_roll = f"{prefix}{str(fallback_n).zfill(digit_len)}{suffix}"
                fallback_n += 1
                if cand_roll not in existing_rolls:
                    existing_rolls.add(cand_roll)
                    generated.append(cand_roll)
            for cand, roll_str in zip(targets, generated):
                cand.roll_number = roll_str
        else:
            cur_num = max(1, int(batch.roll_start_number or 1))
            for cand in targets:
                while True:
                    cand_roll = f"{prefix}{str(cur_num).zfill(digit_len)}{suffix}"
                    cur_num += 1
                    if cand_roll not in existing_rolls:
                        existing_rolls.add(cand_roll)
                        cand.roll_number = cand_roll
                        break

    # Hall/Room + Seat + Booklet Set allocation
    room_cap = max(5, int(batch.room_capacity or 30))
    sets_list = batch.get_booklet_sets_list()
    for idx, cand in enumerate(candidates):
        if assign_halls:
            hall_no = (idx // room_cap) + 1
            seat_in_hall = (idx % room_cap) + 1
            cand.room_hall = f"Hall {hall_no:02d}"
            cand.seat_no = f"S-{seat_in_hall:02d}"
        if assign_sets:
            cand.paper_set = sets_list[idx % len(sets_list)]

    EntryTestCandidate.objects.bulk_update(
        candidates, ["roll_number", "room_hall", "seat_no", "paper_set"]
    )
    return len(candidates)


# ==============================================================================
# BULK PASTE MCQ PARSER
# ==============================================================================

def parse_bulk_pasted_questions(raw_text):
    """
    Parses multi-line plain text MCQs pasted by teachers, supporting flexible formats:
      1. What is the capital of Pakistan?
      A) Lahore   B) Islamabad   C) Karachi   D) Peshawar
      Ans: B
    OR line-by-line options (A., (A), A), a)).
    Returns a list of dicts ready to save into PaperQuestion or QuestionBankItem.
    """
    text = (raw_text or "").replace("\r\n", "\n").strip()
    if not text:
        return []

    # Split into candidate blocks by blank lines or numbered question starts
    lines = text.split("\n")
    blocks = []
    cur = []
    q_start_re = re.compile(r"^\s*(?:Q\.?\s*\d+|\d+\s*[\.\)])\s+", re.IGNORECASE)

    for ln in lines:
        s = ln.strip()
        if not s:
            if cur:
                blocks.append(cur)
                cur = []
            continue
        if q_start_re.match(s) and cur:
            blocks.append(cur)
            cur = [s]
        else:
            cur.append(s)
    if cur:
        blocks.append(cur)

    parsed = []
    ans_re = re.compile(r"^\s*(?:ans(?:wer)?|key|correct)\s*[:\-=]\s*([A-EN]|All|True|False|T|F)\b", re.IGNORECASE)
    opt_line_re = re.compile(r"^\s*\(?([A-Da-d])\)?[\.\):\-]\s*(.+)$")
    inline_opt_re = re.compile(r"(?:^|\s)\(?([A-Da-d])\)?[\.\)]\s+")

    for blk in blocks:
        stmt_parts = []
        opts = {"A": "", "B": "", "C": "", "D": ""}
        correct = ""
        include_none = False
        include_all = False

        for ln in blk:
            m_ans = ans_re.match(ln)
            if m_ans:
                val = m_ans.group(1).strip().upper()
                if val == "TRUE":
                    val = "T"
                elif val == "FALSE":
                    val = "F"
                elif val == "ALL":
                    val = "All"
                correct = val
                continue

            # Check if line has multiple inline options like "A) Gold  B) Iron  C) Diamond  D) Quartz"
            inline_matches = list(inline_opt_re.finditer(ln))
            if len(inline_matches) >= 2:
                for i, m in enumerate(inline_matches):
                    key = m.group(1).upper()
                    start_pos = m.end()
                    end_pos = inline_matches[i + 1].start() if i + 1 < len(inline_matches) else len(ln)
                    val_txt = ln[start_pos:end_pos].strip()
                    if key in opts:
                        opts[key] = val_txt
                continue

            m_opt = opt_line_re.match(ln)
            if m_opt:
                key = m_opt.group(1).upper()
                val_txt = m_opt.group(2).strip()
                opts[key] = val_txt
                continue

            if "none of them" in ln.lower() or "none of the above" in ln.lower():
                include_none = True
                continue
            if "all of them" in ln.lower() or "all of the above" in ln.lower():
                include_all = True
                continue

            # Strip leading Q1. / 1.
            clean_stmt = q_start_re.sub("", ln).strip()
            stmt_parts.append(clean_stmt)

        statement = " ".join(stmt_parts).strip()
        if not statement:
            continue

        q_type = "mcq"
        if not any(opts.values()):
            q_type = "tf" if correct in ("T", "F") else "short"

        parsed.append({
            "question_type": q_type,
            "statement": statement,
            "option_a": opts["A"],
            "option_b": opts["B"],
            "option_c": opts["C"],
            "option_d": opts["D"],
            "include_none": include_none,
            "include_all": include_all,
            "correct_answer": correct,
            "marks": Decimal("1.0"),
        })
    return parsed


# ==============================================================================
# EXCEL & JSON IMPORT / EXPORT — QUESTION DATA BANK
# ==============================================================================

QUESTION_BANK_HEADERS = [
    "Subject",
    "Class / Grade",
    "Portion / Topic",
    "Question Type (mcq/tf/fill/short)",
    "Difficulty (easy/medium/hard)",
    "Question Statement",
    "Option A",
    "Option B",
    "Option C",
    "Option D",
    "Include None (Yes/No)",
    "Include All (Yes/No)",
    "Correct Answer (A/B/C/D/N/All/T/F)",
    "Marks",
]


def export_question_bank_excel(items, school_name="School Management System"):
    rows = []
    for it in items:
        rows.append([
            it.subject_label,
            it.class_label,
            it.portion_topic,
            it.question_type,
            it.difficulty,
            it.statement,
            it.option_a,
            it.option_b,
            it.option_c,
            it.option_d,
            "Yes" if it.include_none else "No",
            "Yes" if it.include_all else "No",
            it.correct_answer,
            float(it.marks),
        ])
    return create_styled_workbook("Question Data Bank", QUESTION_BANK_HEADERS, rows, school_name=school_name)


def build_question_bank_template_excel(school_name="School Management System"):
    sample_rows = [
        ["General Science", "Class 6", "Matter & Materials", "mcq", "easy", "What is the hardest naturally occurring substance on Earth?", "Gold", "Iron", "Diamond", "Quartz", "No", "No", "C", 1],
        ["Mathematics", "Class 6", "Basic Arithmetic", "mcq", "medium", "What is the value of 15% of 200?", "20", "25", "30", "35", "No", "No", "C", 1],
        ["English", "Class 6", "Grammar", "mcq", "easy", "Choose the correct plural of the word 'Child':", "Childs", "Children", "Childes", "Childrens", "No", "No", "B", 1],
        ["General Knowledge", "All Classes", "Pakistan Affairs", "mcq", "easy", "Which city is the capital of Pakistan?", "Karachi", "Lahore", "Islamabad", "Peshawar", "No", "No", "C", 1],
    ]
    return create_styled_workbook("Question Bank Template", QUESTION_BANK_HEADERS, sample_rows, school_name=school_name)


def _find_header_row(ws, keywords):
    """Finds the actual column header row (skips single-cell merged banner rows)."""
    for row_idx in range(1, min(8, ws.max_row + 1)):
        vals = [str(ws.cell(row=row_idx, column=c).value or "").strip().lower() for c in range(1, ws.max_column + 1)]
        non_empty = [v for v in vals if v]
        if len(non_empty) < 2:
            continue
        matched_cols = sum(1 for v in non_empty if any(k in v for k in keywords))
        if matched_cols >= 2:
            return row_idx, vals
    return 2 if ws.max_row >= 2 else 1, [
        str(ws.cell(row=2 if ws.max_row >= 2 else 1, column=c).value or "").strip().lower()
        for c in range(1, ws.max_column + 1)
    ]


def import_question_bank_excel(file_obj):
    wb = load_workbook(file_obj, data_only=True)
    ws = wb.active
    hdr_row, hdrs = _find_header_row(ws, ["question", "statement", "option a"])

    def col_idx(*names):
        for i, h in enumerate(hdrs):
            for n in names:
                if n in h:
                    return i
        return None

    c_subj = col_idx("subject")
    c_cls = col_idx("class", "grade")
    c_port = col_idx("portion", "topic", "chapter", "unit")
    c_type = col_idx("type")
    c_diff = col_idx("difficulty", "level")
    c_stmt = col_idx("statement", "question")
    c_oa = col_idx("option a", "opt a", "(a)")
    c_ob = col_idx("option b", "opt b", "(b)")
    c_oc = col_idx("option c", "opt c", "(c)")
    c_od = col_idx("option d", "opt d", "(d)")
    c_none = col_idx("none")
    c_all = col_idx("include all")
    c_ans = col_idx("correct", "answer", "key")
    c_marks = col_idx("marks", "score")

    subjects_by_lower = {s.name.strip().lower(): s for s in Subject.objects.all()}

    created = 0
    skipped = 0

    for r in range(hdr_row + 1, ws.max_row + 1):
        vals = [ws.cell(row=r, column=c).value for c in range(1, ws.max_column + 1)]
        def get_s(idx):
            if idx is None or idx >= len(vals) or vals[idx] is None:
                return ""
            return str(vals[idx]).strip()

        stmt = get_s(c_stmt)
        if not stmt:
            skipped += 1
            continue

        subj_txt = get_s(c_subj)
        subj_obj = subjects_by_lower.get(subj_txt.lower()) if subj_txt else None
        cls_txt = get_s(c_cls)
        cls_obj = resolve_class_level(cls_txt) if cls_txt and cls_txt.lower() != "all classes" else None

        q_type = (get_s(c_type) or "mcq").lower()
        if q_type not in ("mcq", "tf", "fill", "short"):
            q_type = "mcq"
        diff = (get_s(c_diff) or "medium").lower()
        if diff not in ("easy", "medium", "hard"):
            diff = "medium"

        ans = get_s(c_ans).upper()
        if ans == "ALL":
            ans = "All"
        elif ans == "TRUE":
            ans = "T"
        elif ans == "FALSE":
            ans = "F"
        if ans not in ("", "A", "B", "C", "D", "E", "N", "All", "T", "F"):
            ans = ""

        try:
            marks_val = Decimal(get_s(c_marks) or "1.0")
        except Exception:
            marks_val = Decimal("1.0")

        QuestionBankItem.objects.create(
            subject=subj_obj,
            custom_subject="" if subj_obj else (subj_txt or "General"),
            class_level=cls_obj,
            custom_class="" if cls_obj else cls_txt,
            portion_topic=get_s(c_port),
            question_type=q_type,
            difficulty=diff,
            statement=stmt,
            option_a=get_s(c_oa),
            option_b=get_s(c_ob),
            option_c=get_s(c_oc),
            option_d=get_s(c_od),
            include_none=get_s(c_none).lower() in ("yes", "true", "1", "y"),
            include_all=get_s(c_all).lower() in ("yes", "true", "1", "y"),
            correct_answer=ans,
            marks=marks_val,
        )
        created += 1
    return created, skipped


def export_question_bank_json(items):
    data = []
    for it in items:
        data.append({
            "subject": it.subject_label,
            "class_level": it.class_label,
            "portion_topic": it.portion_topic,
            "question_type": it.question_type,
            "difficulty": it.difficulty,
            "statement": it.statement,
            "option_a": it.option_a,
            "option_b": it.option_b,
            "option_c": it.option_c,
            "option_d": it.option_d,
            "include_none": it.include_none,
            "include_all": it.include_all,
            "correct_answer": it.correct_answer,
            "marks": float(it.marks),
        })
    return json.dumps({"version": "1.0", "count": len(data), "questions": data}, indent=2, ensure_ascii=False)


def import_question_bank_json(raw_bytes):
    payload = json.loads(raw_bytes.decode("utf-8"))
    rows = payload.get("questions", payload) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        return 0, 0
    subjects_by_lower = {s.name.strip().lower(): s for s in Subject.objects.all()}
    created, skipped = 0, 0
    for row in rows:
        stmt = (row.get("statement") or "").strip()
        if not stmt:
            skipped += 1
            continue
        subj_txt = (row.get("subject") or "").strip()
        subj_obj = subjects_by_lower.get(subj_txt.lower()) if subj_txt else None
        cls_txt = (row.get("class_level") or "").strip()
        cls_obj = resolve_class_level(cls_txt) if cls_txt and cls_txt.lower() != "all classes" else None
        QuestionBankItem.objects.create(
            subject=subj_obj,
            custom_subject="" if subj_obj else (subj_txt or "General"),
            class_level=cls_obj,
            custom_class="" if cls_obj else cls_txt,
            portion_topic=(row.get("portion_topic") or "").strip(),
            question_type=row.get("question_type") or "mcq",
            difficulty=row.get("difficulty") or "medium",
            statement=stmt,
            option_a=row.get("option_a") or "",
            option_b=row.get("option_b") or "",
            option_c=row.get("option_c") or "",
            option_d=row.get("option_d") or "",
            include_none=bool(row.get("include_none", False)),
            include_all=bool(row.get("include_all", False)),
            correct_answer=row.get("correct_answer") or "",
            marks=Decimal(str(row.get("marks", "1.0"))),
        )
        created += 1
    return created, skipped


# ==============================================================================
# EXCEL IMPORT / EXPORT — ENTRY TEST CANDIDATES
# ==============================================================================

CANDIDATE_EXCEL_HEADERS = [
    "Candidate Name",
    "Father Name",
    "Applying Class",
    "Gender (Male/Female)",
    "Date of Birth (YYYY-MM-DD)",
    "B-Form / CNIC",
    "Phone / Mobile",
    "Previous School",
    "Address",
    "Roll Number (Optional - Leave blank for Auto)",
]


def build_entry_candidates_template_excel(default_class="Class 6", school_name="School Management System"):
    sample_rows = [
        ["Muhammad Umar Khan", "Abdul Rahman", default_class, "Male", "2014-04-12", "15602-1234567-1", "0300-1234567", "Al-Falah Public School", "Mingora, Swat", ""],
        ["Aisha Bibi", "Muhammad Sadiq", default_class, "Female", "2014-08-22", "15602-7654321-2", "0345-7654321", "City Grammar School", "Kabal, Swat", ""],
        ["Hamza Ali Shah", "Farman Ali", default_class, "Male", "2014-01-19", "15602-9988776-3", "0312-9988776", "Bright Future Academy", "Qalagay, Swat", ""],
    ]
    return create_styled_workbook("Entry Test Candidates Template", CANDIDATE_EXCEL_HEADERS, sample_rows, school_name=school_name)


def export_entry_candidates_excel(batch, candidates, school_name="School Management System"):
    headers = [
        "Sr#",
        "Roll Number",
        "Candidate Name",
        "Father Name",
        "Applying Class",
        "Gender",
        "B-Form / CNIC",
        "Phone",
        "Previous School",
        "Hall / Room",
        "Seat No",
        "Booklet Set",
        "Marks",
        "Status",
    ]
    rows = []
    for idx, c in enumerate(candidates, 1):
        rows.append([
            idx,
            c.roll_number or "",
            c.full_name,
            c.father_name,
            c.class_label,
            c.gender,
            c.b_form_cnic,
            c.phone,
            c.previous_school,
            c.room_hall,
            c.seat_no,
            c.paper_set,
            float(c.obtained_marks) if c.obtained_marks is not None else "",
            c.get_status_display(),
        ])
    return create_styled_workbook(f"Entry Test - {batch.name[:20]}", headers, rows, school_name=school_name)


def _parse_dob(val):
    if val is None or val == "":
        return None
    if hasattr(val, "date"):
        return val.date()
    if hasattr(val, "year"):
        return val
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            continue
    return None


def import_entry_candidates_excel(batch, file_obj, auto_assign_rolls=True):
    """
    Imports new Entry Test Candidates from an uploaded Excel (.xlsx) workbook into `batch`.
    Automatically resolves Applying Class against school.ClassLevel and optionally generates
    Roll Numbers, Hall/Room, Seat, and Booklet Set immediately.
    """
    wb = load_workbook(file_obj, data_only=True)
    ws = wb.active
    hdr_row, hdrs = _find_header_row(ws, ["candidate", "student", "father", "name"])

    def col_idx(*names):
        for i, h in enumerate(hdrs):
            for n in names:
                if n in h:
                    return i
        return None

    c_name = col_idx("candidate name", "student name", "full name", "name")
    c_father = col_idx("father", "guardian", "f/name", "s/o", "d/o")
    c_class = col_idx("applying class", "class", "grade")
    c_gender = col_idx("gender", "sex")
    c_dob = col_idx("dob", "birth")
    c_cnic = col_idx("b-form", "bform", "cnic", "form b")
    c_phone = col_idx("phone", "mobile", "contact", "cell")
    c_prev = col_idx("previous school", "prev school", "school")
    c_addr = col_idx("address", "village", "city")
    c_roll = col_idx("roll")

    # Guard against c_name matching "father name" if columns were reordered
    if c_name is not None and c_father is not None and c_name == c_father:
        for i, h in enumerate(hdrs):
            if "name" in h and "father" not in h:
                c_name = i
                break

    created = 0
    skipped = 0

    for r in range(hdr_row + 1, ws.max_row + 1):
        vals = [ws.cell(row=r, column=c).value for c in range(1, ws.max_column + 1)]
        def get_v(idx):
            if idx is None or idx >= len(vals) or vals[idx] is None:
                return ""
            return str(vals[idx]).strip()

        full_name = get_v(c_name)
        if not full_name or full_name.lower() in ("candidate name", "student name", "name"):
            skipped += 1
            continue

        father_name = get_v(c_father) or "-"
        cls_txt = get_v(c_class)
        cls_obj = resolve_class_level(cls_txt) if cls_txt else batch.target_class
        gender = get_v(c_gender) or "Male"
        if gender.lower().startswith("f"):
            gender = "Female"
        else:
            gender = "Male"

        raw_dob = vals[c_dob] if (c_dob is not None and c_dob < len(vals)) else None
        roll_no = clean_adm_no(vals[c_roll]) if (c_roll is not None and c_roll < len(vals)) else ""

        EntryTestCandidate.objects.create(
            batch=batch,
            roll_number=roll_no,
            full_name=full_name,
            father_name=father_name,
            applying_class=cls_obj,
            custom_class_name="" if cls_obj else (cls_txt or batch.custom_class_label),
            gender=gender,
            date_of_birth=_parse_dob(raw_dob),
            b_form_cnic=get_v(c_cnic),
            phone=get_v(c_phone),
            previous_school=get_v(c_prev),
            address=get_v(c_addr),
        )
        created += 1

    if created and auto_assign_rolls:
        assign_batch_roll_numbers(batch, overwrite_existing=False, assign_halls=True, assign_sets=True)

    return created, skipped


def import_existing_school_students_to_batch(
    batch,
    class_ids,
    section_id=None,
    roll_strategy="keep_school",
    assign_halls=True,
    assign_sets=True,
):
    """
    Pulls active Existing School Students from students.Student into an EntryTestBatch
    (for Monthly Tests, Weekly Tests, Term Exams, or Open Scholarship Tests).
    - Prevents duplicates via enrolled_student FK.
    - roll_strategy='keep_school': preserves each student's existing school admission_no/roll number.
    - roll_strategy='auto_batch': generates new Sequential or Random test roll numbers using batch settings.
    """
    from students.models import Student
    from students.roll_utils import student_roll_sort_key

    qs = Student.objects.filter(status="Active").select_related("current_class", "current_section")
    clean_class_ids = [int(cid) for cid in (class_ids or []) if str(cid).isdigit()]
    if clean_class_ids:
        qs = qs.filter(current_class_id__in=clean_class_ids)
    if section_id and str(section_id).isdigit():
        qs = qs.filter(current_section_id=int(section_id))

    students = sorted(list(qs), key=lambda s: (s.current_class_id or 0, student_roll_sort_key(s)))
    existing_student_ids = set(
        batch.candidates.exclude(enrolled_student__isnull=True).values_list("enrolled_student_id", flat=True)
    )

    added = 0
    skipped = 0
    for s in students:
        if s.id in existing_student_ids:
            skipped += 1
            continue
        sec_label = f" ({s.current_section.name})" if s.current_section else ""
        EntryTestCandidate.objects.create(
            batch=batch,
            enrolled_student=s,
            source_type="existing",
            roll_number=(s.admission_no or "").strip() if roll_strategy == "keep_school" else "",
            full_name=s.full_name,
            father_name=s.father_name or "-",
            applying_class=s.current_class,
            custom_class_name=f"{s.current_class.name}{sec_label}" if s.current_class else "",
            gender=s.gender or "Male",
            date_of_birth=s.dob,
            phone=s.contact_number or "",
            previous_school="Current School Student",
            address=(s.residence or "")[:250],
        )
        added += 1

    if added:
        assign_batch_roll_numbers(
            batch,
            overwrite_existing=(roll_strategy == "auto_batch"),
            assign_halls=assign_halls,
            assign_sets=assign_sets,
            sort_by="id",
        )
    return added, skipped


# ==============================================================================
# OPTIONAL 1-CLICK STARTER QUESTION BANK SEEDER (FOR EASY SHOWCASE & TESTING)
# ==============================================================================

STARTER_BANK_QUESTIONS = [
    # English
    ("English", "Grammar", "easy", "Choose the correct plural of the noun 'Child':", "Childs", "Children", "Childes", "Childrens", "B"),
    ("English", "Grammar", "easy", "Which word is an adjective in the sentence: 'The tall boy ran quickly'?", "boy", "ran", "tall", "quickly", "C"),
    ("English", "Tenses", "medium", "She _____ to school every morning at 7:30 AM.", "go", "goes", "going", "gone", "B"),
    ("English", "Vocabulary", "easy", "What is the antonym (opposite) of 'Ancient'?", "Old", "Historic", "Modern", "Early", "C"),
    ("English", "Prepositions", "medium", "The book is lying _____ the table.", "on", "at", "into", "between", "A"),
    ("English", "Grammar", "medium", "Identify the correct passive voice of: 'Ali wrote a letter.'", "A letter is written by Ali.", "A letter was written by Ali.", "A letter were written by Ali.", "A letter has written by Ali.", "B"),
    # Mathematics
    ("Mathematics", "Arithmetic", "easy", "What is the value of 15% of 200?", "20", "25", "30", "35", "C"),
    ("Mathematics", "Fractions", "medium", "Which of the following fractions is equivalent to 3/4?", "6/10", "9/12", "12/20", "15/24", "B"),
    ("Mathematics", "Geometry", "easy", "The sum of the interior angles of a triangle is always:", "90 degrees", "180 degrees", "270 degrees", "360 degrees", "B"),
    ("Mathematics", "Algebra", "medium", "If 3x + 5 = 20, what is the value of x?", "3", "4", "5", "6", "C"),
    ("Mathematics", "Number System", "easy", "Which of the following is the smallest prime number?", "0", "1", "2", "3", "C"),
    ("Mathematics", "Mensuration", "medium", "What is the area of a rectangle with length 12 cm and width 7 cm?", "38 sq cm", "74 sq cm", "84 sq cm", "96 sq cm", "C"),
    # General Science
    ("General Science", "Materials", "easy", "What is the hardest naturally occurring substance on Earth?", "Gold", "Iron", "Diamond", "Quartz", "C"),
    ("General Science", "Simple Machines", "easy", "Which simple machine is used to raise a flag up a flagpole?", "Wedge", "Pulley", "Screw", "Inclined plane", "B"),
    ("General Science", "Heat & Energy", "easy", "Why are cooking pans usually fitted with wooden or plastic handles?", "They look attractive", "They are good conductors", "They are thermal insulators", "They increase weight", "C"),
    ("General Science", "Energy Resources", "easy", "Which of the following is a renewable source of energy?", "Coal", "Natural gas", "Solar energy", "Petroleum", "C"),
    ("General Science", "Human Biology", "medium", "Which blood cells help the body fight infections and diseases?", "Red blood cells", "White blood cells", "Platelets", "Plasma", "B"),
    ("General Science", "Plants", "easy", "Plants prepare their own food through the process called:", "Respiration", "Transpiration", "Photosynthesis", "Digestion", "C"),
    # Islamyat
    ("Islamyat", "Pillars of Islam", "easy", "How many basic pillars of Islam are there?", "Three", "Four", "Five", "Six", "C"),
    ("Islamyat", "Holy Quran", "easy", "How many Surahs are there in the Holy Quran?", "110", "112", "114", "116", "C"),
    ("Islamyat", "Seerah", "easy", "In which city was the Holy Prophet Hazrat Muhammad (SAW) born?", "Madinah", "Makkah", "Taif", "Jerusalem", "B"),
    ("Islamyat", "Islamic History", "medium", "Who was the first Caliph of Islam?", "Hazrat Umar (RA)", "Hazrat Usman (RA)", "Hazrat Abu Bakr (RA)", "Hazrat Ali (RA)", "C"),
    # General Knowledge / Pakistan Studies
    ("General Knowledge", "Pakistan Affairs", "easy", "Which city is the capital of Pakistan?", "Karachi", "Lahore", "Islamabad", "Peshawar", "C"),
    ("General Knowledge", "Geography", "easy", "Which is the highest mountain peak in Pakistan?", "Nanga Parbat", "K2 (Mount Godwin-Austen)", "Tirich Mir", "Rakaposhi", "B"),
    ("General Knowledge", "National Symbols", "easy", "What is the national language of Pakistan?", "Punjabi", "Pashto", "Urdu", "Sindhi", "C"),
    ("General Knowledge", "History", "easy", "Pakistan came into existence on:", "23rd March 1940", "14th August 1947", "11th September 1948", "6th September 1965", "B"),
    # Computer Science
    ("Computer Science", "Fundamentals", "easy", "Which component is known as the 'Brain of the Computer'?", "Monitor", "Keyboard", "CPU", "Printer", "C"),
    ("Computer Science", "Memory", "medium", "RAM stands for:", "Read Access Memory", "Random Access Memory", "Rapid Action Module", "Run All Memory", "B"),
]


def seed_starter_question_bank(default_class_level=None):
    """Seeds curated sample MCQs across 6 core subjects without duplicating existing statements."""
    subjects_by_lower = {s.name.strip().lower(): s for s in Subject.objects.all()}
    existing_stmts = set(QuestionBankItem.objects.values_list("statement", flat=True))
    created = 0
    for subj_name, topic, diff, stmt, oa, ob, oc, od, ans in STARTER_BANK_QUESTIONS:
        if stmt in existing_stmts:
            continue
        subj_obj = subjects_by_lower.get(subj_name.lower())
        QuestionBankItem.objects.create(
            subject=subj_obj,
            custom_subject="" if subj_obj else subj_name,
            class_level=default_class_level,
            custom_class="" if default_class_level else "Class 6 – 8",
            portion_topic=topic,
            question_type="mcq",
            difficulty=diff,
            statement=stmt,
            option_a=oa,
            option_b=ob,
            option_c=oc,
            option_d=od,
            correct_answer=ans,
            marks=Decimal("1.0"),
        )
        created += 1
    return created
