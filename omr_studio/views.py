import random
from datetime import datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from exams.models import Subject
from school.excel_utils import excel_download_response
from school.models import AcademicSession, ClassLevel, SchoolSetting, Section
from students.models import Student
from students.roll_utils import student_roll_sort_key

from .docx_generator import (
    build_omr_sheet_docx,
    build_question_bank_docx,
    build_question_paper_docx,
)
from .models import (
    EntryTestBatch,
    EntryTestCandidate,
    OMRSheetTemplate,
    PaperPortion,
    PaperQuestion,
    QuestionBankItem,
    QuestionPaper,
    TestingProfile,
)
from .pdf_generator import (
    build_answer_key_pdf,
    build_candidate_combined_pack_pdf,
    build_entry_test_attendance_pdf,
    build_entry_test_roll_slips_pdf,
    build_omr_sheet_pdf,
    build_paper_students_pack_pdf,
    build_question_bank_pdf,
    build_question_paper_pdf,
    compute_paper_autofit,
)
from .utils import (
    assign_batch_roll_numbers,
    build_entry_candidates_template_excel,
    build_question_bank_template_excel,
    export_entry_candidates_excel,
    export_question_bank_excel,
    export_question_bank_json,
    import_entry_candidates_excel,
    import_existing_school_students_to_batch,
    import_question_bank_excel,
    import_question_bank_json,
    parse_bulk_pasted_questions,
    preview_roll_numbers,
    seed_starter_question_bank,
)


def _get_branding():
    profile = TestingProfile.get_active()
    school_setting = SchoolSetting.objects.first()
    return profile, profile.get_effective_branding(school_setting)


def _pdf_response(buf, filename):
    resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{filename}"'
    return resp


def _pdf_download_response(buf, filename):
    resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def _docx_download_response(buf, filename):
    resp = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def _safe_date(val):
    if not val:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(val.strip(), fmt).date()
        except Exception:
            continue
    return None


# ==============================================================================
# 1. STUDIO HUB / DASHBOARD
# ==============================================================================

@login_required
def omr_studio_hub(request):
    profile, branding = _get_branding()
    papers = QuestionPaper.objects.select_related("class_level", "subject").annotate(q_total=Count("questions"))[:8]
    batches = EntryTestBatch.objects.select_related("target_class", "linked_paper").annotate(c_total=Count("candidates"))[:8]
    omr_templates = OMRSheetTemplate.objects.select_related("class_level", "subject")[:6]

    bank_total = QuestionBankItem.objects.filter(is_active=True).count()
    subject_breakdown = (
        QuestionBankItem.objects.filter(is_active=True)
        .values("subject__name", "custom_subject")
        .annotate(total=Count("id"))
        .order_by("-total")[:10]
    )

    context = {
        "profile": profile,
        "branding": branding,
        "papers": papers,
        "batches": batches,
        "omr_templates": omr_templates,
        "total_papers": QuestionPaper.objects.count(),
        "total_bank_questions": bank_total,
        "total_omr_templates": OMRSheetTemplate.objects.count(),
        "total_batches": EntryTestBatch.objects.count(),
        "total_candidates": EntryTestCandidate.objects.count(),
        "subject_breakdown": subject_breakdown,
    }
    return render(request, "omr_studio/hub.html", context)


# ==============================================================================
# 2. OMR BUBBLE SHEET STUDIO (Matches & extends bubble sheet setting.png)
# ==============================================================================

@login_required
def omr_sheet_builder(request):
    profile, branding = _get_branding()
    classes = ClassLevel.objects.all().order_by("id")
    subjects = Subject.objects.filter(is_active=True).order_by("order", "name")
    templates_list = OMRSheetTemplate.objects.select_related("class_level", "subject").all()
    entry_batches = EntryTestBatch.objects.annotate(c_total=Count("candidates")).order_by("-created_at")

    active_tpl = None
    tpl_id = request.GET.get("template")
    if tpl_id:
        active_tpl = OMRSheetTemplate.objects.filter(pk=tpl_id).first()

    default_class = classes.filter(name__icontains="8").first() or classes.first()
    context = {
        "profile": profile,
        "branding": branding,
        "classes": classes,
        "sections": Section.objects.select_related("class_level").all().order_by("class_level__id", "name"),
        "subjects": subjects,
        "templates_list": templates_list,
        "entry_batches": entry_batches,
        "active_tpl": active_tpl,
        "default_class": default_class,
        "question_presets": [25, 40, 50, 75, 100, 120, 150, 200],
    }
    return render(request, "omr_studio/omr_builder.html", context)


def _extract_omr_cfg_from_request(request):
    data = request.POST if request.method == "POST" else request.GET
    class_id = data.get("class_level")
    class_obj = ClassLevel.objects.filter(pk=class_id).first() if (class_id and str(class_id).isdigit()) else None
    custom_class = (data.get("custom_class") or "").strip()
    class_label = class_obj.name if class_obj else (custom_class or "Class 8th")

    subject_id = data.get("subject_id")
    subject_obj = Subject.objects.filter(pk=subject_id).first() if (subject_id and str(subject_id).isdigit()) else None
    custom_subject = (data.get("subject") or data.get("custom_subject") or "").strip()
    subject_label = custom_subject or (subject_obj.name if subject_obj else "General Science")

    try:
        num_q = max(5, min(200, int(data.get("num_questions") or 100)))
    except Exception:
        num_q = 100
    try:
        total_marks = max(1, int(data.get("total_marks") or num_q))
    except Exception:
        total_marks = num_q
    try:
        roll_digits = max(4, min(8, int(data.get("roll_grid_digits") or 6)))
    except Exception:
        roll_digits = 6

    exam_date = _safe_date(data.get("exam_date"))
    exam_date_str = exam_date.strftime("%d %b %Y") if exam_date else ""

    cfg = {
        "title": (data.get("title") or "OMR OBJECTIVE ANSWER SHEET").strip(),
        "class_obj": class_obj,
        "class_label": class_label,
        "custom_class": custom_class,
        "subject_obj": subject_obj,
        "subject_label": subject_label,
        "exam_date": exam_date,
        "exam_date_str": exam_date_str,
        "paper_set": (data.get("paper_set") or "Set A").strip(),
        "total_marks": total_marks,
        "num_questions": num_q,
        "bubble_option_mode": data.get("bubble_option_mode") or "6",
        "student_details_mode": data.get("student_details_mode") or "blank",
        "class_field_mode": data.get("class_field_mode") or "auto",
        "paper_size": data.get("paper_size") or "A4",
        "roll_grid_digits": roll_digits,
        "show_signatures": data.get("show_signatures", "1") not in ("0", "false", "False"),
        "show_qr_code": data.get("show_qr_code", "1") not in ("0", "false", "False"),
        "pre_shade_roll_bubbles": data.get("pre_shade_roll_bubbles") in ("1", "on", "true", "True"),
        "entry_batch_id": data.get("entry_batch_id") or "",
    }
    return cfg


@login_required
def omr_download_pdf(request):
    _, branding = _get_branding()
    cfg = _extract_omr_cfg_from_request(request)

    candidates = None
    mode = cfg["student_details_mode"]
    if mode == "entry_batch" and cfg["entry_batch_id"]:
        batch = EntryTestBatch.objects.filter(pk=cfg["entry_batch_id"]).first()
        if batch:
            candidates = [
                {
                    "full_name": c.full_name,
                    "father_name": c.father_name,
                    "roll_number": c.roll_number,
                    "class_label": c.class_label,
                    "paper_set": c.paper_set or cfg["paper_set"],
                    "room_hall": c.room_hall,
                    "seat_no": c.seat_no,
                }
                for c in batch.candidates.all().order_by("roll_number", "id")
            ]
    elif mode == "class_students" and cfg["class_obj"]:
        sq = Student.objects.filter(
            current_class=cfg["class_obj"], status="Active"
        ).select_related("current_section")
        sec_id = (request.POST if request.method == "POST" else request.GET).get("section_id")
        if sec_id and str(sec_id).isdigit():
            sq = sq.filter(current_section_id=int(sec_id))
        students = sorted(list(sq), key=student_roll_sort_key)
        candidates = [
            {
                "full_name": s.full_name,
                "father_name": s.father_name or "-",
                "roll_number": s.admission_no,
                "class_label": f"{cfg['class_obj'].name}" + (f" ({s.current_section.name})" if s.current_section else ""),
                "paper_set": cfg["paper_set"],
                "room_hall": s.current_section.name if s.current_section else "",
                "seat_no": "",
            }
            for s in students
        ]

    buf = build_omr_sheet_pdf(cfg, branding, candidates=candidates)
    fname = f"OMR_{slugify(cfg['class_label'])}_{slugify(cfg['subject_label'])}_{cfg['num_questions']}Qs.pdf"
    if request.GET.get("inline") == "1":
        return _pdf_response(buf, fname)
    return _pdf_download_response(buf, fname)


@login_required
def omr_download_docx(request):
    _, branding = _get_branding()
    cfg = _extract_omr_cfg_from_request(request)
    buf = build_omr_sheet_docx(cfg, branding)
    fname = f"OMR_{slugify(cfg['class_label'])}_{slugify(cfg['subject_label'])}_{cfg['num_questions']}Qs.docx"
    return _docx_download_response(buf, fname)


@login_required
@require_POST
def omr_save_template(request):
    cfg = _extract_omr_cfg_from_request(request)
    tpl_id = request.POST.get("template_id")
    if tpl_id and str(tpl_id).isdigit():
        tpl = get_object_or_404(OMRSheetTemplate, pk=tpl_id)
    else:
        tpl = OMRSheetTemplate()

    tpl.title = cfg["title"]
    tpl.class_level = cfg["class_obj"]
    tpl.custom_class = "" if cfg["class_obj"] else cfg["class_label"]
    tpl.subject = cfg["subject_obj"]
    tpl.custom_subject = cfg["subject_label"]
    tpl.exam_date = cfg["exam_date"]
    tpl.paper_set = cfg["paper_set"]
    tpl.total_marks = cfg["total_marks"]
    tpl.num_questions = cfg["num_questions"]
    tpl.bubble_option_mode = cfg["bubble_option_mode"]
    tpl.student_details_mode = cfg["student_details_mode"]
    tpl.class_field_mode = cfg["class_field_mode"]
    tpl.paper_size = cfg["paper_size"]
    tpl.roll_grid_digits = cfg["roll_grid_digits"]
    tpl.show_signatures = cfg["show_signatures"]
    tpl.show_qr_code = cfg["show_qr_code"]
    tpl.pre_shade_roll_bubbles = cfg["pre_shade_roll_bubbles"]
    tpl.save()

    messages.success(request, f"OMR Template '{tpl.title}' saved to database.")
    return redirect(f"{reverse('omr_sheet_builder')}?template={tpl.id}")


@login_required
@require_POST
def omr_delete_template(request, pk):
    tpl = get_object_or_404(OMRSheetTemplate, pk=pk)
    title = tpl.title
    tpl.delete()
    messages.info(request, f"Deleted OMR Template '{title}'.")
    return redirect("omr_sheet_builder")


# ==============================================================================
# 3. PAPER BUILDER & AUTO-FIT STUDIO (Matches & extends paper settings.png)
# ==============================================================================

@login_required
def paper_studio(request, pk=None):
    profile, branding = _get_branding()
    classes = ClassLevel.objects.all().order_by("id")
    subjects = Subject.objects.filter(is_active=True).order_by("order", "name")
    all_papers = QuestionPaper.objects.select_related("class_level", "subject").annotate(q_total=Count("questions"))

    if pk:
        paper = get_object_or_404(QuestionPaper, pk=pk)
    else:
        paper = all_papers.first()
        if not paper:
            default_cls = classes.filter(name__icontains="8").first() or classes.first()
            default_subj = subjects.filter(name__icontains="Science").first() or subjects.first()
            paper = QuestionPaper.objects.create(
                title="Mid-Term Objective Examination",
                class_level=default_cls,
                subject=default_subj,
                custom_subject=default_subj.name if default_subj else "General Science",
                paper_set="Set A",
                bubble_option_mode="4",
                columns=2,
            )

    questions = list(paper.questions.select_related("portion").order_by("order", "id"))
    portions = list(paper.portions.select_related("subject").annotate(q_total=Count("questions")).order_by("order", "id"))
    autofit = compute_paper_autofit(paper, questions)
    portion_summary = paper.get_portion_summary()

    # Bank summary for modal picker
    bank_subjects = (
        QuestionBankItem.objects.filter(is_active=True)
        .values("subject__id", "subject__name", "custom_subject")
        .annotate(total=Count("id"))
        .order_by("subject__name", "custom_subject")
    )
    bank_topics = list(
        QuestionBankItem.objects.filter(is_active=True)
        .exclude(portion_topic="")
        .values_list("portion_topic", flat=True)
        .distinct()
        .order_by("portion_topic")
    )

    context = {
        "profile": profile,
        "branding": branding,
        "paper": paper,
        "all_papers": all_papers,
        "questions": questions,
        "portions": portions,
        "portion_summary": portion_summary,
        "autofit": autofit,
        "classes": classes,
        "sections": Section.objects.select_related("class_level").all().order_by("class_level__id", "name"),
        "entry_batches": EntryTestBatch.objects.annotate(c_total=Count("candidates")).order_by("-created_at"),
        "subjects": subjects,
        "bank_subjects": bank_subjects,
        "bank_topics": bank_topics,
        "bank_total": QuestionBankItem.objects.filter(is_active=True).count(),
        "next_q_num": len(questions) + 1,
    }
    return render(request, "omr_studio/paper_studio.html", context)


@login_required
@require_POST
def paper_create(request):
    title = (request.POST.get("title") or "Objective Examination Paper").strip()
    cls_id = request.POST.get("class_level")
    cls_obj = ClassLevel.objects.filter(pk=cls_id).first() if (cls_id and str(cls_id).isdigit()) else None
    subj_id = request.POST.get("subject")
    subj_obj = Subject.objects.filter(pk=subj_id).first() if (subj_id and str(subj_id).isdigit()) else None
    custom_subj = (request.POST.get("custom_subject") or "").strip()
    if not custom_subj and subj_obj:
        custom_subj = subj_obj.name

    paper = QuestionPaper.objects.create(
        title=title,
        class_level=cls_obj,
        custom_class=(request.POST.get("custom_class") or "").strip(),
        subject=subj_obj,
        custom_subject=custom_subj or "Combined Subjects",
        paper_set=(request.POST.get("paper_set") or "Set A").strip(),
        exam_date=_safe_date(request.POST.get("exam_date")),
        time_allowed=(request.POST.get("time_allowed") or "60 Minutes").strip(),
        bubble_option_mode=request.POST.get("bubble_option_mode") or "4",
        is_entry_test=request.POST.get("is_entry_test") in ("1", "on", "true"),
        header_mode="entry_test" if request.POST.get("is_entry_test") in ("1", "on", "true") else "blank",
    )
    messages.success(request, f"Created new Question Paper: '{paper.title}'.")
    return redirect("paper_studio_detail", pk=paper.id)


@login_required
@require_POST
def paper_update_settings(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    if "title" in request.POST:
        paper.title = (request.POST.get("title") or paper.title).strip()
    if "class_level" in request.POST:
        cid = request.POST.get("class_level")
        paper.class_level = ClassLevel.objects.filter(pk=cid).first() if (cid and str(cid).isdigit()) else None
    if "custom_class" in request.POST:
        paper.custom_class = (request.POST.get("custom_class") or "").strip()
    if "subject" in request.POST:
        sid = request.POST.get("subject")
        paper.subject = Subject.objects.filter(pk=sid).first() if (sid and str(sid).isdigit()) else None
    if "custom_subject" in request.POST:
        paper.custom_subject = (request.POST.get("custom_subject") or "").strip()
    if "paper_set" in request.POST:
        paper.paper_set = (request.POST.get("paper_set") or "Set A").strip()
    if "exam_date" in request.POST:
        paper.exam_date = _safe_date(request.POST.get("exam_date"))
    if "time_allowed" in request.POST:
        paper.time_allowed = (request.POST.get("time_allowed") or "60 Minutes").strip()
    if "header_mode" in request.POST:
        paper.header_mode = request.POST.get("header_mode") or "blank"
    if "class_header_mode" in request.POST:
        paper.class_header_mode = request.POST.get("class_header_mode") or "auto"
    if "columns" in request.POST:
        try:
            paper.columns = int(request.POST.get("columns") or 2)
        except Exception:
            pass
    if "bubble_option_mode" in request.POST:
        paper.bubble_option_mode = request.POST.get("bubble_option_mode") or "4"
    if "paper_size" in request.POST:
        paper.paper_size = request.POST.get("paper_size") or "A4"
    if "instructions" in request.POST:
        paper.instructions = (request.POST.get("instructions") or "").strip()
    if "is_entry_test" in request.POST:
        paper.is_entry_test = request.POST.get("is_entry_test") in ("1", "on", "true")
    paper.save()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"ok": True})
    messages.success(request, "Paper settings updated.")
    return redirect("paper_studio_detail", pk=paper.id)


@login_required
@require_POST
def paper_delete(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    title = paper.title
    paper.delete()
    messages.info(request, f"Deleted paper '{title}'.")
    return redirect("paper_studio")


@login_required
@require_POST
def paper_add_portion(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    title = (request.POST.get("portion_title") or "").strip()
    subj_id = request.POST.get("portion_subject")
    subj_obj = Subject.objects.filter(pk=subj_id).first() if (subj_id and str(subj_id).isdigit()) else None
    if not title and subj_obj:
        title = f"Portion: {subj_obj.name}"
    if not title:
        messages.warning(request, "Please enter a portion title or choose a subject.")
        return redirect("paper_studio_detail", pk=paper.id)

    next_order = (paper.portions.count() or 0) + 1
    PaperPortion.objects.create(
        paper=paper,
        title=title,
        subject=subj_obj,
        instructions=(request.POST.get("portion_instructions") or "").strip(),
        order=next_order,
    )
    messages.success(request, f"Added portion '{title}'.")
    return redirect("paper_studio_detail", pk=paper.id)


@login_required
@require_POST
def paper_delete_portion(request, pk, portion_id):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    portion = get_object_or_404(PaperPortion, pk=portion_id, paper=paper)
    title = portion.title
    portion.delete()
    messages.info(request, f"Removed portion '{title}' (questions kept in paper).")
    return redirect("paper_studio_detail", pk=paper.id)


@login_required
@require_POST
def paper_add_question(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    statement = (request.POST.get("statement") or "").strip()
    if not statement:
        messages.warning(request, "Question statement cannot be empty.")
        return redirect("paper_studio_detail", pk=paper.id)

    q_type = request.POST.get("question_type") or "mcq"
    correct = (request.POST.get("correct_answer") or "").strip()
    try:
        marks = Decimal(request.POST.get("marks") or "1.0")
    except Exception:
        marks = Decimal("1.0")

    portion_id = request.POST.get("portion_id")
    portion = PaperPortion.objects.filter(pk=portion_id, paper=paper).first() if (portion_id and str(portion_id).isdigit()) else None

    opt_a = (request.POST.get("option_a") or "").strip()
    opt_b = (request.POST.get("option_b") or "").strip()
    opt_c = (request.POST.get("option_c") or "").strip()
    opt_d = (request.POST.get("option_d") or "").strip()
    inc_none = request.POST.get("include_none") in ("1", "on", "true")
    inc_all = request.POST.get("include_all") in ("1", "on", "true")
    save_to_bank = request.POST.get("save_to_bank") in ("1", "on", "true")

    bank_item = None
    if save_to_bank:
        bank_subj = portion.subject if (portion and portion.subject) else paper.subject
        bank_item = QuestionBankItem.objects.create(
            subject=bank_subj,
            custom_subject="" if bank_subj else (portion.title if portion else paper.subject_label),
            class_level=paper.class_level,
            custom_class="" if paper.class_level else paper.custom_class,
            portion_topic=portion.title if portion else "",
            question_type=q_type,
            statement=statement,
            option_a=opt_a,
            option_b=opt_b,
            option_c=opt_c,
            option_d=opt_d,
            include_none=inc_none,
            include_all=inc_all,
            correct_answer=correct,
            marks=marks,
        )

    edit_qid = request.POST.get("edit_question_id")
    if edit_qid and str(edit_qid).isdigit():
        pq = get_object_or_404(PaperQuestion, pk=edit_qid, paper=paper)
        pq.portion = portion
        pq.question_type = q_type
        pq.statement = statement
        pq.option_a = opt_a
        pq.option_b = opt_b
        pq.option_c = opt_c
        pq.option_d = opt_d
        pq.include_none = inc_none
        pq.include_all = inc_all
        pq.correct_answer = correct
        pq.marks = marks
        pq.save()
        messages.success(request, "Question updated.")
    else:
        next_order = (paper.questions.count() or 0) + 1
        PaperQuestion.objects.create(
            paper=paper,
            portion=portion,
            bank_item=bank_item,
            order=next_order,
            question_type=q_type,
            statement=statement,
            option_a=opt_a,
            option_b=opt_b,
            option_c=opt_c,
            option_d=opt_d,
            include_none=inc_none,
            include_all=inc_all,
            correct_answer=correct,
            marks=marks,
        )
        messages.success(request, f"Question #{next_order} added to paper." + (" Also saved to Question Data Bank." if save_to_bank else ""))

    return redirect("paper_studio_detail", pk=paper.id)


@login_required
@require_POST
def paper_bulk_paste(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    raw_text = request.POST.get("bulk_text") or ""
    portion_id = request.POST.get("portion_id")
    portion = PaperPortion.objects.filter(pk=portion_id, paper=paper).first() if (portion_id and str(portion_id).isdigit()) else None
    save_to_bank = request.POST.get("save_to_bank") in ("1", "on", "true")

    parsed = parse_bulk_pasted_questions(raw_text)
    if not parsed:
        messages.warning(request, "No valid questions were detected in the pasted text.")
        return redirect("paper_studio_detail", pk=paper.id)

    next_order = (paper.questions.count() or 0) + 1
    for item in parsed:
        bank_item = None
        if save_to_bank:
            bank_subj = portion.subject if (portion and portion.subject) else paper.subject
            bank_item = QuestionBankItem.objects.create(
                subject=bank_subj,
                custom_subject="" if bank_subj else (portion.title if portion else paper.subject_label),
                class_level=paper.class_level,
                custom_class="" if paper.class_level else paper.custom_class,
                portion_topic=portion.title if portion else "",
                **item,
            )
        PaperQuestion.objects.create(
            paper=paper,
            portion=portion,
            bank_item=bank_item,
            order=next_order,
            **item,
        )
        next_order += 1

    messages.success(request, f"Bulk-added {len(parsed)} questions to '{paper.title}'.")
    return redirect("paper_studio_detail", pk=paper.id)


@login_required
@require_POST
def paper_pull_from_bank(request, pk):
    """
    Pulls questions from Question Data Bank into the paper — either by explicit checkbox IDs
    OR by Auto-Pick Random N questions filtered by Subject / Class / Difficulty / Topic!
    """
    paper = get_object_or_404(QuestionPaper, pk=pk)
    portion_id = request.POST.get("portion_id")
    portion = PaperPortion.objects.filter(pk=portion_id, paper=paper).first() if (portion_id and str(portion_id).isdigit()) else None
    create_portion = request.POST.get("auto_create_portion") in ("1", "on", "true")

    mode = request.POST.get("pull_mode") or "random"
    selected_items = []

    if mode == "manual":
        ids = [int(i) for i in request.POST.getlist("bank_ids") if str(i).isdigit()]
        selected_items = list(QuestionBankItem.objects.filter(id__in=ids))
    else:
        qs = QuestionBankItem.objects.filter(is_active=True)
        subj_id = request.POST.get("filter_subject")
        subj_obj = None
        if subj_id and str(subj_id).isdigit():
            subj_obj = Subject.objects.filter(pk=subj_id).first()
            qs = qs.filter(subject_id=subj_id)
        elif subj_id and subj_id.startswith("custom:"):
            qs = qs.filter(custom_subject=subj_id.replace("custom:", "", 1))

        cls_id = request.POST.get("filter_class")
        if cls_id and str(cls_id).isdigit():
            qs = qs.filter(Q(class_level_id=cls_id) | Q(class_level__isnull=True))

        diff = request.POST.get("filter_difficulty")
        if diff in ("easy", "medium", "hard"):
            qs = qs.filter(difficulty=diff)

        topic = (request.POST.get("filter_topic") or "").strip()
        if topic:
            qs = qs.filter(portion_topic__icontains=topic)

        # Exclude questions already in this paper
        existing_bank_ids = list(paper.questions.exclude(bank_item__isnull=True).values_list("bank_item_id", flat=True))
        if existing_bank_ids:
            qs = qs.exclude(id__in=existing_bank_ids)

        try:
            count = max(1, min(100, int(request.POST.get("pick_count") or 10)))
        except Exception:
            count = 10

        pool = list(qs)
        random.shuffle(pool)
        selected_items = pool[:count]

        if selected_items and not portion and create_portion:
            p_label = subj_obj.name if subj_obj else (selected_items[0].subject_label)
            if topic:
                p_label = f"{p_label} — {topic}"
            portion = PaperPortion.objects.create(
                paper=paper,
                title=f"Portion: {p_label}",
                subject=subj_obj or selected_items[0].subject,
                order=paper.portions.count() + 1,
            )

    if not selected_items:
        messages.warning(request, "No matching unused questions found in the Question Data Bank for those filters.")
        return redirect("paper_studio_detail", pk=paper.id)

    next_order = (paper.questions.count() or 0) + 1
    for item in selected_items:
        PaperQuestion.objects.create(
            paper=paper,
            portion=portion,
            bank_item=item,
            order=next_order,
            question_type=item.question_type,
            statement=item.statement,
            option_a=item.option_a,
            option_b=item.option_b,
            option_c=item.option_c,
            option_d=item.option_d,
            include_none=item.include_none,
            include_all=item.include_all,
            correct_answer=item.correct_answer,
            marks=item.marks,
        )
        next_order += 1

    messages.success(request, f"Pulled {len(selected_items)} question(s) from the Question Data Bank into '{paper.title}'.")
    return redirect("paper_studio_detail", pk=paper.id)


@login_required
def api_bank_search(request):
    """JSON endpoint for browsing/picking Question Data Bank items inside Paper Studio modal."""
    qs = QuestionBankItem.objects.filter(is_active=True).select_related("subject", "class_level")
    subj = request.GET.get("subject")
    if subj and str(subj).isdigit():
        qs = qs.filter(subject_id=subj)
    cls_id = request.GET.get("class_level")
    if cls_id and str(cls_id).isdigit():
        qs = qs.filter(class_level_id=cls_id)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(statement__icontains=q) | Q(portion_topic__icontains=q) | Q(custom_subject__icontains=q))
    items = []
    for it in qs[:80]:
        items.append({
            "id": it.id,
            "subject": it.subject_label,
            "class_label": it.class_label,
            "portion_topic": it.portion_topic,
            "difficulty": it.difficulty,
            "statement": it.statement,
            "correct_answer": it.correct_answer,
            "marks": float(it.marks),
        })
    return JsonResponse({"items": items})


@login_required
@require_POST
def paper_shuffle_questions(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    keep_portions = request.POST.get("keep_portions", "1") == "1"
    questions = list(paper.questions.all().order_by("order", "id"))
    if keep_portions and paper.portions.exists():
        # Shuffle within each portion so subject grouping stays clean!
        by_portion = {}
        for q in questions:
            by_portion.setdefault(q.portion_id, []).append(q)
        reordered = []
        for p in paper.portions.all().order_by("order", "id"):
            grp = by_portion.pop(p.id, [])
            random.shuffle(grp)
            reordered.extend(grp)
        for grp in by_portion.values():
            random.shuffle(grp)
            reordered.extend(grp)
        questions = reordered
    else:
        random.shuffle(questions)

    for idx, q in enumerate(questions, 1):
        q.order = idx
    PaperQuestion.objects.bulk_update(questions, ["order"])
    messages.success(request, "Question order shuffled successfully.")
    return redirect("paper_studio_detail", pk=paper.id)


@login_required
@require_POST
def paper_clone_set(request, pk):
    """Clones a Question Paper into a new Paper Set (e.g. Set B / Set C / Set D) with shuffled questions."""
    src = get_object_or_404(QuestionPaper, pk=pk)
    new_set = (request.POST.get("new_set") or "Set B").strip()
    shuffle = request.POST.get("shuffle", "1") == "1"

    with transaction.atomic():
        clone = QuestionPaper.objects.create(
            title=src.title,
            class_level=src.class_level,
            custom_class=src.custom_class,
            subject=src.subject,
            custom_subject=src.custom_subject,
            paper_set=new_set,
            exam_date=src.exam_date,
            time_allowed=src.time_allowed,
            header_mode=src.header_mode,
            class_header_mode=src.class_header_mode,
            paper_size=src.paper_size,
            columns=src.columns,
            bubble_option_mode=src.bubble_option_mode,
            roll_grid_digits=src.roll_grid_digits,
            instructions=src.instructions,
            is_entry_test=src.is_entry_test,
        )
        portion_map = {}
        for p in src.portions.all().order_by("order", "id"):
            np = PaperPortion.objects.create(
                paper=clone,
                title=p.title,
                subject=p.subject,
                instructions=p.instructions,
                order=p.order,
            )
            portion_map[p.id] = np

        qs = list(src.questions.all().order_by("order", "id"))
        if shuffle:
            by_p = {}
            for q in qs:
                by_p.setdefault(q.portion_id, []).append(q)
            ordered = []
            for pid, grp in by_p.items():
                random.shuffle(grp)
                ordered.extend(grp)
            qs = ordered

        for idx, q in enumerate(qs, 1):
            PaperQuestion.objects.create(
                paper=clone,
                portion=portion_map.get(q.portion_id),
                bank_item=q.bank_item,
                order=idx,
                question_type=q.question_type,
                statement=q.statement,
                option_a=q.option_a,
                option_b=q.option_b,
                option_c=q.option_c,
                option_d=q.option_d,
                include_none=q.include_none,
                include_all=q.include_all,
                correct_answer=q.correct_answer,
                marks=q.marks,
            )

    messages.success(request, f"Created '{clone.title} — {new_set}' with {len(qs)} questions.")
    return redirect("paper_studio_detail", pk=clone.id)


@login_required
@require_POST
def paper_question_action(request, pk, q_id):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    q = get_object_or_404(PaperQuestion, pk=q_id, paper=paper)
    action = request.POST.get("action")
    if action == "delete":
        q.delete()
        # Re-normalize order
        for idx, rem in enumerate(paper.questions.all().order_by("order", "id"), 1):
            if rem.order != idx:
                rem.order = idx
                rem.save(update_fields=["order"])
        messages.info(request, "Question removed from paper.")
    elif action in ("up", "down"):
        all_qs = list(paper.questions.all().order_by("order", "id"))
        pos = next((i for i, item in enumerate(all_qs) if item.id == q.id), None)
        if pos is not None:
            swap = pos - 1 if action == "up" else pos + 1
            if 0 <= swap < len(all_qs):
                all_qs[pos], all_qs[swap] = all_qs[swap], all_qs[pos]
                for idx, item in enumerate(all_qs, 1):
                    item.order = idx
                PaperQuestion.objects.bulk_update(all_qs, ["order"])
    return redirect("paper_studio_detail", pk=paper.id)


# Paper Export Endpoints (5 buttons from paper settings.png + Answer Key!)
@login_required
def paper_download_pdf(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    _, branding = _get_branding()
    include_answers = request.GET.get("answers") == "1"
    buf = build_question_paper_pdf(paper, branding, include_answers=include_answers, append_omr=False)
    fname = f"Paper_{slugify(paper.title)}_{slugify(paper.paper_set)}.pdf"
    return _pdf_download_response(buf, fname)


@login_required
def paper_download_docx(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    _, branding = _get_branding()
    include_answers = request.GET.get("answers") == "1"
    buf = build_question_paper_docx(paper, branding, include_answers=include_answers)
    fname = f"Paper_{slugify(paper.title)}_{slugify(paper.paper_set)}.docx"
    return _docx_download_response(buf, fname)


@login_required
def paper_download_omr_pdf(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    _, branding = _get_branding()
    q_count = max(10, paper.question_count)
    omr_cfg = {
        "title": f"OMR ANSWER SHEET — {paper.title}",
        "class_label": paper.class_label,
        "subject_label": paper.subject_label,
        "paper_set": paper.paper_set,
        "total_marks": paper.total_marks_computed or q_count,
        "num_questions": q_count,
        "bubble_option_mode": paper.bubble_option_mode or "4",
        "roll_grid_digits": paper.roll_grid_digits or 6,
        "class_field_mode": paper.class_header_mode or "auto",
        "paper_size": paper.paper_size or "A4",
        "exam_date_str": paper.exam_date.strftime("%d %b %Y") if paper.exam_date else "",
        "show_signatures": True,
        "show_qr_code": False,
    }
    buf = build_omr_sheet_pdf(omr_cfg, branding)
    fname = f"OMR_{slugify(paper.title)}_{slugify(paper.paper_set)}.pdf"
    return _pdf_download_response(buf, fname)


@login_required
def paper_download_omr_docx(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    _, branding = _get_branding()
    q_count = max(10, paper.question_count)
    omr_cfg = {
        "title": f"OMR ANSWER SHEET — {paper.title}",
        "class_label": paper.class_label,
        "subject_label": paper.subject_label,
        "paper_set": paper.paper_set,
        "total_marks": paper.total_marks_computed or q_count,
        "num_questions": q_count,
        "bubble_option_mode": paper.bubble_option_mode or "4",
        "roll_grid_digits": paper.roll_grid_digits or 6,
        "class_field_mode": paper.class_header_mode or "auto",
        "paper_size": paper.paper_size or "A4",
        "exam_date_str": paper.exam_date.strftime("%d %b %Y") if paper.exam_date else "",
    }
    buf = build_omr_sheet_docx(omr_cfg, branding)
    fname = f"OMR_{slugify(paper.title)}_{slugify(paper.paper_set)}.docx"
    return _docx_download_response(buf, fname)


@login_required
def paper_download_combined_pdf(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    _, branding = _get_branding()
    buf = build_question_paper_pdf(paper, branding, include_answers=False, append_omr=True)
    fname = f"Combined_Paper_OMR_{slugify(paper.title)}_{slugify(paper.paper_set)}.pdf"
    return _pdf_download_response(buf, fname)


@login_required
def paper_download_answer_key_pdf(request, pk):
    paper = get_object_or_404(QuestionPaper, pk=pk)
    _, branding = _get_branding()
    buf = build_answer_key_pdf(paper, branding)
    fname = f"AnswerKey_{slugify(paper.title)}_{slugify(paper.paper_set)}.pdf"
    return _pdf_download_response(buf, fname)


@login_required
def paper_download_for_students_pdf(request, pk):
    """
    1-Click Generator from Paper Studio for Existing School Students (by Class/Section)
    OR any Test Batch: outputs Personalized OMR Sheets PDF or Combined Paper + OMR PDF!
    """
    paper = get_object_or_404(QuestionPaper, pk=pk)
    _, branding = _get_branding()
    source = request.GET.get("source") or "class"
    include_paper = request.GET.get("include_paper") == "1"
    pre_shade = request.GET.get("pre_shade") == "1"

    candidate_dicts = []
    label_slug = "students"

    if source == "batch":
        bid = request.GET.get("batch_id")
        batch = get_object_or_404(EntryTestBatch, pk=bid)
        label_slug = slugify(batch.name)
        for c in batch.candidates.select_related("applying_class").order_by("roll_number", "id"):
            candidate_dicts.append({
                "full_name": c.full_name,
                "father_name": c.father_name,
                "roll_number": c.roll_number,
                "class_label": c.class_label,
                "paper_set": c.paper_set or paper.paper_set,
                "room_hall": c.room_hall,
                "seat_no": c.seat_no,
            })
    else:
        cid = request.GET.get("class_id") or (paper.class_level_id or "")
        cls_obj = get_object_or_404(ClassLevel, pk=cid)
        label_slug = slugify(cls_obj.name)
        sq = Student.objects.filter(current_class=cls_obj, status="Active").select_related("current_section")
        sec_id = request.GET.get("section_id")
        if sec_id and str(sec_id).isdigit():
            sq = sq.filter(current_section_id=int(sec_id))
        students = sorted(list(sq), key=student_roll_sort_key)
        sets_rotate = request.GET.get("rotate_sets") == "1"
        sets_list = ["Set A", "Set B", "Set C", "Set D"]
        for idx, s in enumerate(students):
            candidate_dicts.append({
                "full_name": s.full_name,
                "father_name": s.father_name or "-",
                "roll_number": s.admission_no,
                "class_label": f"{cls_obj.name}" + (f" ({s.current_section.name})" if s.current_section else ""),
                "paper_set": sets_list[idx % len(sets_list)] if sets_rotate else paper.paper_set,
                "room_hall": s.current_section.name if s.current_section else "",
                "seat_no": f"S-{idx + 1:02d}",
            })

    if not candidate_dicts:
        messages.warning(request, "No active students found for the selected class/batch.")
        return redirect("paper_studio_detail", pk=paper.id)

    buf = build_paper_students_pack_pdf(
        paper,
        candidate_dicts,
        branding,
        include_paper_each=include_paper,
        pre_shade_roll=pre_shade,
    )
    prefix = "Combined_Paper_OMR" if include_paper else "Personalized_OMR"
    fname = f"{prefix}_{slugify(paper.title)}_{label_slug}.pdf"
    return _pdf_download_response(buf, fname)


# ==============================================================================
# 4. MASTER QUESTION DATA BANK (ALL SUBJECTS + IMPORT / EXPORT + PDF / DOCX)
# ==============================================================================

def _filter_question_bank(request):
    qs = QuestionBankItem.objects.filter(is_active=True).select_related("subject", "class_level")
    subj = request.GET.get("subject")
    if subj:
        if str(subj).isdigit():
            qs = qs.filter(subject_id=subj)
        elif subj.startswith("custom:"):
            qs = qs.filter(custom_subject=subj.replace("custom:", "", 1))
    cls_id = request.GET.get("class_level")
    if cls_id and str(cls_id).isdigit():
        qs = qs.filter(class_level_id=cls_id)
    diff = request.GET.get("difficulty")
    if diff in ("easy", "medium", "hard"):
        qs = qs.filter(difficulty=diff)
    qtype = request.GET.get("question_type")
    if qtype in ("mcq", "tf", "fill", "short"):
        qs = qs.filter(question_type=qtype)
    topic = (request.GET.get("topic") or "").strip()
    if topic:
        qs = qs.filter(portion_topic__icontains=topic)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(statement__icontains=q)
            | Q(portion_topic__icontains=q)
            | Q(option_a__icontains=q)
            | Q(option_b__icontains=q)
            | Q(custom_subject__icontains=q)
        )
    return qs


@login_required
def question_bank_list(request):
    profile, branding = _get_branding()
    items = _filter_question_bank(request)
    classes = ClassLevel.objects.all().order_by("id")
    subjects = Subject.objects.filter(is_active=True).order_by("order", "name")

    subject_stats = (
        QuestionBankItem.objects.filter(is_active=True)
        .values("subject__id", "subject__name", "custom_subject")
        .annotate(total=Count("id"))
        .order_by("-total")
    )
    papers = QuestionPaper.objects.all().order_by("-updated_at")[:15]

    context = {
        "profile": profile,
        "branding": branding,
        "items": items[:300],
        "filtered_count": items.count(),
        "total_bank_count": QuestionBankItem.objects.filter(is_active=True).count(),
        "classes": classes,
        "subjects": subjects,
        "subject_stats": subject_stats,
        "papers": papers,
        "filters": {
            "subject": request.GET.get("subject", ""),
            "class_level": request.GET.get("class_level", ""),
            "difficulty": request.GET.get("difficulty", ""),
            "question_type": request.GET.get("question_type", ""),
            "topic": request.GET.get("topic", ""),
            "q": request.GET.get("q", ""),
        },
    }
    return render(request, "omr_studio/question_bank.html", context)


@login_required
@require_POST
def question_bank_save(request):
    item_id = request.POST.get("item_id")
    item = get_object_or_404(QuestionBankItem, pk=item_id) if (item_id and str(item_id).isdigit()) else QuestionBankItem()

    stmt = (request.POST.get("statement") or "").strip()
    if not stmt:
        messages.warning(request, "Question statement is required.")
        return redirect("question_bank_list")

    sid = request.POST.get("subject")
    item.subject = Subject.objects.filter(pk=sid).first() if (sid and str(sid).isdigit()) else None
    item.custom_subject = (request.POST.get("custom_subject") or "").strip()
    cid = request.POST.get("class_level")
    item.class_level = ClassLevel.objects.filter(pk=cid).first() if (cid and str(cid).isdigit()) else None
    item.custom_class = (request.POST.get("custom_class") or "").strip()
    item.portion_topic = (request.POST.get("portion_topic") or "").strip()
    item.question_type = request.POST.get("question_type") or "mcq"
    item.difficulty = request.POST.get("difficulty") or "medium"
    item.statement = stmt
    item.option_a = (request.POST.get("option_a") or "").strip()
    item.option_b = (request.POST.get("option_b") or "").strip()
    item.option_c = (request.POST.get("option_c") or "").strip()
    item.option_d = (request.POST.get("option_d") or "").strip()
    item.include_none = request.POST.get("include_none") in ("1", "on", "true")
    item.include_all = request.POST.get("include_all") in ("1", "on", "true")
    item.correct_answer = (request.POST.get("correct_answer") or "").strip()
    try:
        item.marks = Decimal(request.POST.get("marks") or "1.0")
    except Exception:
        item.marks = Decimal("1.0")
    item.save()

    messages.success(request, "Question saved to Master Question Data Bank.")
    return redirect("question_bank_list")


@login_required
@require_POST
def question_bank_bulk_paste(request):
    raw_text = request.POST.get("bulk_text") or ""
    sid = request.POST.get("subject")
    subj_obj = Subject.objects.filter(pk=sid).first() if (sid and str(sid).isdigit()) else None
    custom_subj = (request.POST.get("custom_subject") or "").strip()
    cid = request.POST.get("class_level")
    cls_obj = ClassLevel.objects.filter(pk=cid).first() if (cid and str(cid).isdigit()) else None
    topic = (request.POST.get("portion_topic") or "").strip()
    diff = request.POST.get("difficulty") or "medium"

    parsed = parse_bulk_pasted_questions(raw_text)
    if not parsed:
        messages.warning(request, "Could not detect any questions from pasted text.")
        return redirect("question_bank_list")

    for row in parsed:
        QuestionBankItem.objects.create(
            subject=subj_obj,
            custom_subject="" if subj_obj else (custom_subj or "General"),
            class_level=cls_obj,
            portion_topic=topic,
            difficulty=diff,
            **row,
        )
    messages.success(request, f"Imported {len(parsed)} pasted questions into the Question Data Bank.")
    return redirect("question_bank_list")


@login_required
@require_POST
def question_bank_delete(request, pk):
    item = get_object_or_404(QuestionBankItem, pk=pk)
    item.delete()
    messages.info(request, "Question deleted from Data Bank.")
    return redirect("question_bank_list")


@login_required
@require_POST
def question_bank_seed_starter(request):
    default_cls = ClassLevel.objects.filter(name__icontains="6").first()
    created = seed_starter_question_bank(default_class_level=default_cls)
    if created:
        messages.success(request, f"Loaded {created} curated sample questions across English, Mathematics, General Science, Islamyat, General Knowledge & Computer Science!")
    else:
        messages.info(request, "All starter sample questions are already in your Question Data Bank.")
    return redirect("question_bank_list")


@login_required
def question_bank_template_excel(request):
    _, branding = _get_branding()
    buf = build_question_bank_template_excel(school_name=branding["name"])
    return excel_download_response(buf, "Question_Data_Bank_Template.xlsx")


@login_required
@require_POST
def question_bank_import(request):
    f = request.FILES.get("import_file")
    if not f:
        messages.warning(request, "Please select an Excel (.xlsx) or JSON (.json) file to import.")
        return redirect("question_bank_list")
    fname = (f.name or "").lower()
    try:
        if fname.endswith(".json"):
            created, skipped = import_question_bank_json(f.read())
        else:
            created, skipped = import_question_bank_excel(f)
        messages.success(request, f"Import complete: {created} question(s) added to database ({skipped} skipped).")
    except Exception as exc:
        messages.error(request, f"Failed to import file: {exc}")
    return redirect("question_bank_list")


@login_required
def question_bank_export(request):
    _, branding = _get_branding()
    fmt = (request.GET.get("format") or "excel").lower()
    items = list(_filter_question_bank(request))
    include_answers = request.GET.get("answers", "1") != "0"

    if fmt == "json":
        payload = export_question_bank_json(items)
        resp = HttpResponse(payload, content_type="application/json; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="Question_Data_Bank.json"'
        return resp
    if fmt == "pdf":
        buf = build_question_bank_pdf(items, branding, title="Question Data Bank", include_answers=include_answers)
        return _pdf_download_response(buf, "Question_Data_Bank.pdf")
    if fmt == "docx":
        buf = build_question_bank_docx(items, branding, title="Question Data Bank", include_answers=include_answers)
        return _docx_download_response(buf, "Question_Data_Bank.docx")

    buf = export_question_bank_excel(items, school_name=branding["name"])
    return excel_download_response(buf, "Question_Data_Bank.xlsx")


@login_required
@require_POST
def question_bank_create_paper(request):
    """Creates a brand-new QuestionPaper directly from checked/selected Question Data Bank items grouped by Subject!"""
    ids = [int(i) for i in request.POST.getlist("selected_ids") if str(i).isdigit()]
    if not ids:
        messages.warning(request, "Please select at least one question to generate a paper.")
        return redirect("question_bank_list")

    items = list(QuestionBankItem.objects.filter(id__in=ids).select_related("subject", "class_level"))
    title = (request.POST.get("paper_title") or "Entry Test / Assessment Paper").strip()
    cid = request.POST.get("paper_class")
    cls_obj = ClassLevel.objects.filter(pk=cid).first() if (cid and str(cid).isdigit()) else (items[0].class_level if items else None)

    with transaction.atomic():
        paper = QuestionPaper.objects.create(
            title=title,
            class_level=cls_obj,
            custom_subject="Combined Subjects" if len({i.subject_label for i in items}) > 1 else items[0].subject_label,
            paper_set=(request.POST.get("paper_set") or "Set A").strip(),
            is_entry_test=request.POST.get("is_entry_test") in ("1", "on", "true"),
            header_mode="entry_test" if request.POST.get("is_entry_test") in ("1", "on", "true") else "blank",
            columns=2,
        )
        # Group by subject into Portions automatically!
        by_subj = {}
        for it in items:
            by_subj.setdefault(it.subject_label, []).append(it)

        q_order = 1
        for p_idx, (subj_lbl, grp) in enumerate(by_subj.items(), 1):
            portion = None
            if len(by_subj) > 1:
                portion = PaperPortion.objects.create(
                    paper=paper,
                    title=f"Portion {p_idx}: {subj_lbl}",
                    subject=grp[0].subject,
                    order=p_idx,
                )
            for it in grp:
                PaperQuestion.objects.create(
                    paper=paper,
                    portion=portion,
                    bank_item=it,
                    order=q_order,
                    question_type=it.question_type,
                    statement=it.statement,
                    option_a=it.option_a,
                    option_b=it.option_b,
                    option_c=it.option_c,
                    option_d=it.option_d,
                    include_none=it.include_none,
                    include_all=it.include_all,
                    correct_answer=it.correct_answer,
                    marks=it.marks,
                )
                q_order += 1

    messages.success(request, f"Created Paper '{paper.title}' with {len(items)} questions across {len(by_subj)} subject portion(s)!")
    return redirect("paper_studio_detail", pk=paper.id)


# ==============================================================================
# 5. ENTRY TEST CANDIDATES, EXCEL UPLOAD, ROLL NUMBER ENGINE & SLIPS/OMR
# ==============================================================================

@login_required
def entry_test_manager(request, batch_id=None):
    profile, branding = _get_branding()
    classes = ClassLevel.objects.all().order_by("id")
    sessions = AcademicSession.objects.all().order_by("-start_date")
    papers = QuestionPaper.objects.all().order_by("-updated_at")
    batches = EntryTestBatch.objects.select_related("target_class", "linked_paper").annotate(c_total=Count("candidates"))

    active_batch = None
    if batch_id:
        active_batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    else:
        active_batch = batches.first()

    candidates = []
    class_filter = request.GET.get("class_level", "")
    hall_filter = request.GET.get("hall", "")
    q_search = (request.GET.get("q") or "").strip()
    halls_list = []

    if active_batch:
        cqs = active_batch.candidates.select_related("applying_class").all()
        halls_list = list(cqs.exclude(room_hall="").values_list("room_hall", flat=True).distinct().order_by("room_hall"))
        if class_filter and str(class_filter).isdigit():
            cqs = cqs.filter(applying_class_id=class_filter)
        if hall_filter:
            cqs = cqs.filter(room_hall=hall_filter)
        if q_search:
            cqs = cqs.filter(
                Q(full_name__icontains=q_search)
                | Q(father_name__icontains=q_search)
                | Q(roll_number__icontains=q_search)
                | Q(b_form_cnic__icontains=q_search)
                | Q(phone__icontains=q_search)
            )
        candidates = list(cqs.order_by("roll_number", "id"))

    roll_preview = []
    if active_batch:
        roll_preview = preview_roll_numbers(
            active_batch.roll_mode,
            active_batch.roll_prefix,
            active_batch.roll_digit_length,
            active_batch.roll_start_number,
            active_batch.roll_random_min,
            active_batch.roll_random_max,
            active_batch.roll_suffix,
            count=5,
        )

    class_student_counts = list(
        ClassLevel.objects.annotate(
            active_students=Count("students", filter=Q(students__status="Active"))
        ).order_by("id")
    )
    sections = Section.objects.select_related("class_level").all().order_by("class_level__id", "name")
    existing_count = sum(1 for c in candidates if c.source_type == "existing")
    new_count = sum(1 for c in candidates if c.source_type != "existing")

    context = {
        "profile": profile,
        "branding": branding,
        "classes": classes,
        "class_student_counts": class_student_counts,
        "sections": sections,
        "sessions": sessions,
        "papers": papers,
        "batches": batches,
        "active_batch": active_batch,
        "candidates": candidates,
        "existing_count": existing_count,
        "new_count": new_count,
        "halls_list": halls_list,
        "roll_preview": roll_preview,
        "class_filter": class_filter,
        "hall_filter": hall_filter,
        "q_search": q_search,
    }
    return render(request, "omr_studio/entry_test_manager.html", context)


@login_required
@require_POST
def entry_batch_save(request):
    batch_id = request.POST.get("batch_id")
    batch = get_object_or_404(EntryTestBatch, pk=batch_id) if (batch_id and str(batch_id).isdigit()) else EntryTestBatch()

    batch.name = (request.POST.get("name") or "Admission Entry Test").strip()
    batch.batch_type = request.POST.get("batch_type") or "entry_test"
    sid = request.POST.get("session")
    batch.session = AcademicSession.objects.filter(pk=sid).first() if (sid and str(sid).isdigit()) else AcademicSession.objects.filter(is_active=True).first()
    cid = request.POST.get("target_class")
    batch.target_class = ClassLevel.objects.filter(pk=cid).first() if (cid and str(cid).isdigit()) else None
    batch.custom_class_label = (request.POST.get("custom_class_label") or "").strip()
    pid = request.POST.get("linked_paper")
    batch.linked_paper = QuestionPaper.objects.filter(pk=pid).first() if (pid and str(pid).isdigit()) else None

    batch.test_date = _safe_date(request.POST.get("test_date"))
    batch.reporting_time = (request.POST.get("reporting_time") or "08:30 AM").strip()
    batch.test_time = (request.POST.get("test_time") or "09:00 AM - 10:30 AM").strip()
    batch.test_venue = (request.POST.get("test_venue") or "Main Campus Examination Hall").strip()

    batch.roll_mode = request.POST.get("roll_mode") or "sequential"
    batch.roll_prefix = (request.POST.get("roll_prefix") or "").strip()
    batch.roll_suffix = (request.POST.get("roll_suffix") or "").strip()
    try:
        batch.roll_digit_length = max(4, min(8, int(request.POST.get("roll_digit_length") or 6)))
    except Exception:
        batch.roll_digit_length = 6
    try:
        batch.roll_start_number = max(1, int(request.POST.get("roll_start_number") or 600001))
    except Exception:
        batch.roll_start_number = 600001
    try:
        batch.roll_random_min = max(1, int(request.POST.get("roll_random_min") or 600001))
    except Exception:
        batch.roll_random_min = 600001
    try:
        batch.roll_random_max = max(batch.roll_random_min + 100, int(request.POST.get("roll_random_max") or 699999))
    except Exception:
        batch.roll_random_max = 699999
    try:
        batch.room_capacity = max(5, int(request.POST.get("room_capacity") or 30))
    except Exception:
        batch.room_capacity = 30
    try:
        batch.omr_num_questions = max(5, min(200, int(request.POST.get("omr_num_questions") or 100)))
    except Exception:
        batch.omr_num_questions = 100
    batch.omr_bubble_mode = request.POST.get("omr_bubble_mode") or "4"
    batch.default_booklet_sets = (request.POST.get("default_booklet_sets") or "Set A,Set B,Set C,Set D").strip()
    batch.save()

    # Optional immediate pull of Existing School Students right when creating a Monthly/Class Test batch!
    if request.POST.get("pull_existing_now") in ("1", "on", "true") and batch.target_class_id:
        roll_strat = request.POST.get("existing_roll_strategy") or "keep_school"
        added, _ = import_existing_school_students_to_batch(
            batch,
            class_ids=[batch.target_class_id],
            roll_strategy=roll_strat,
            assign_halls=True,
            assign_sets=True,
        )
        messages.success(request, f"Created '{batch.name}' and loaded {added} existing student(s) from {batch.target_class.name}!")
    else:
        messages.success(request, f"Saved Test Batch '{batch.name}'.")
    return redirect("entry_test_batch", batch_id=batch.id)


@login_required
@require_POST
def entry_candidates_pull_school_students(request, batch_id):
    """Pulls Existing Enrolled School Students from one or more Classes/Sections into a Test Batch."""
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    class_ids = request.POST.getlist("class_ids")
    section_id = request.POST.get("section_id")
    roll_strategy = request.POST.get("roll_strategy") or "keep_school"
    assign_halls = request.POST.get("assign_halls", "1") in ("1", "on", "true")
    assign_sets = request.POST.get("assign_sets", "1") in ("1", "on", "true")

    if not class_ids:
        messages.warning(request, "Please select at least one School Class to load existing students.")
        return redirect("entry_test_batch", batch_id=batch.id)

    added, skipped = import_existing_school_students_to_batch(
        batch,
        class_ids=class_ids,
        section_id=section_id,
        roll_strategy=roll_strategy,
        assign_halls=assign_halls,
        assign_sets=assign_sets,
    )
    if added:
        roll_note = "kept their existing school roll numbers" if roll_strategy == "keep_school" else "assigned fresh test roll numbers"
        messages.success(request, f"Loaded {added} existing school student(s) into '{batch.name}' ({roll_note}; {skipped} already present).")
    else:
        messages.info(request, f"No new students added ({skipped} already in this test batch or class has 0 active students).")
    return redirect("entry_test_batch", batch_id=batch.id)


@login_required
@require_POST
def entry_batch_delete(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    name = batch.name
    batch.delete()
    messages.info(request, f"Deleted Entry Test Batch '{name}'.")
    return redirect("entry_test_manager")


@login_required
@require_POST
def entry_batch_generate_rolls(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    batch.roll_mode = request.POST.get("roll_mode") or batch.roll_mode
    batch.roll_prefix = (request.POST.get("roll_prefix") or "").strip()
    batch.roll_suffix = (request.POST.get("roll_suffix") or "").strip()
    try:
        batch.roll_digit_length = max(4, min(8, int(request.POST.get("roll_digit_length") or batch.roll_digit_length)))
    except Exception:
        pass
    try:
        batch.roll_start_number = max(1, int(request.POST.get("roll_start_number") or batch.roll_start_number))
    except Exception:
        pass
    try:
        batch.roll_random_min = max(1, int(request.POST.get("roll_random_min") or batch.roll_random_min))
    except Exception:
        pass
    try:
        batch.roll_random_max = max(batch.roll_random_min + 100, int(request.POST.get("roll_random_max") or batch.roll_random_max))
    except Exception:
        pass
    try:
        batch.room_capacity = max(5, int(request.POST.get("room_capacity") or batch.room_capacity))
    except Exception:
        pass
    if request.POST.get("default_booklet_sets"):
        batch.default_booklet_sets = request.POST.get("default_booklet_sets").strip()
    batch.save()

    overwrite = request.POST.get("overwrite_existing") in ("1", "on", "true")
    assign_halls = request.POST.get("assign_halls", "1") in ("1", "on", "true")
    assign_sets = request.POST.get("assign_sets", "1") in ("1", "on", "true")
    sort_by = request.POST.get("sort_by") or "name"

    updated = assign_batch_roll_numbers(
        batch,
        overwrite_existing=overwrite,
        assign_halls=assign_halls,
        assign_sets=assign_sets,
        sort_by=sort_by,
    )
    mode_lbl = "Random Unique" if batch.roll_mode == "random" else "Auto-Sequential"
    messages.success(request, f"Assigned {mode_lbl} Roll Numbers, Halls & Booklet Sets for {updated} candidate(s)!")
    return redirect("entry_test_batch", batch_id=batch.id)


@login_required
def entry_candidates_template_excel(request, batch_id=None):
    _, branding = _get_branding()
    default_class = "Class 6"
    if batch_id:
        b = EntryTestBatch.objects.filter(pk=batch_id).first()
        if b:
            default_class = b.class_label
    buf = build_entry_candidates_template_excel(default_class=default_class, school_name=branding["name"])
    return excel_download_response(buf, "Entry_Test_Candidates_Upload_Template.xlsx")


@login_required
@require_POST
def entry_candidates_upload_excel(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    f = request.FILES.get("excel_file")
    if not f:
        messages.warning(request, "Please choose an Excel (.xlsx) file to upload.")
        return redirect("entry_test_batch", batch_id=batch.id)
    auto_assign = request.POST.get("auto_assign_rolls", "1") in ("1", "on", "true")
    try:
        created, skipped = import_entry_candidates_excel(batch, f, auto_assign_rolls=auto_assign)
        messages.success(request, f"Uploaded {created} Entry Test Candidate(s) into '{batch.name}' ({skipped} skipped).")
    except Exception as exc:
        messages.error(request, f"Excel upload failed: {exc}")
    return redirect("entry_test_batch", batch_id=batch.id)


@login_required
def entry_candidates_export_excel(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    _, branding = _get_branding()
    candidates = list(batch.candidates.select_related("applying_class").order_by("roll_number", "id"))
    buf = export_entry_candidates_excel(batch, candidates, school_name=branding["name"])
    return excel_download_response(buf, f"Entry_Test_Candidates_{slugify(batch.name)}.xlsx")


@login_required
@require_POST
def entry_candidate_save(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    cand_id = request.POST.get("candidate_id")
    cand = get_object_or_404(EntryTestCandidate, pk=cand_id, batch=batch) if (cand_id and str(cand_id).isdigit()) else EntryTestCandidate(batch=batch)

    cand.full_name = (request.POST.get("full_name") or "").strip()
    cand.father_name = (request.POST.get("father_name") or "-").strip()
    if not cand.full_name:
        messages.warning(request, "Candidate full name is required.")
        return redirect("entry_test_batch", batch_id=batch.id)

    cid = request.POST.get("applying_class")
    cand.applying_class = ClassLevel.objects.filter(pk=cid).first() if (cid and str(cid).isdigit()) else batch.target_class
    cand.custom_class_name = (request.POST.get("custom_class_name") or "").strip()
    cand.gender = request.POST.get("gender") or "Male"
    cand.date_of_birth = _safe_date(request.POST.get("date_of_birth"))
    cand.b_form_cnic = (request.POST.get("b_form_cnic") or "").strip()
    cand.phone = (request.POST.get("phone") or "").strip()
    cand.previous_school = (request.POST.get("previous_school") or "").strip()
    cand.address = (request.POST.get("address") or "").strip()
    if request.POST.get("roll_number") is not None:
        cand.roll_number = (request.POST.get("roll_number") or "").strip()
    if request.POST.get("paper_set"):
        cand.paper_set = request.POST.get("paper_set").strip()
    if request.POST.get("room_hall"):
        cand.room_hall = request.POST.get("room_hall").strip()
    if request.POST.get("seat_no"):
        cand.seat_no = request.POST.get("seat_no").strip()
    if request.POST.get("status"):
        cand.status = request.POST.get("status")
    marks_raw = (request.POST.get("obtained_marks") or "").strip()
    if marks_raw:
        try:
            cand.obtained_marks = Decimal(marks_raw)
        except Exception:
            pass
    if request.FILES.get("photo"):
        cand.photo = request.FILES["photo"]
    cand.save()

    if not cand.roll_number:
        assign_batch_roll_numbers(batch, overwrite_existing=False, assign_halls=True, assign_sets=True)

    messages.success(request, f"Saved Entry Test Candidate '{cand.full_name}'.")
    return redirect("entry_test_batch", batch_id=batch.id)


@login_required
@require_POST
def entry_candidate_delete(request, batch_id, cand_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    cand = get_object_or_404(EntryTestCandidate, pk=cand_id, batch=batch)
    name = cand.full_name
    cand.delete()
    messages.info(request, f"Removed candidate '{name}'.")
    return redirect("entry_test_batch", batch_id=batch.id)


@login_required
def entry_batch_roll_slips_pdf(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    _, branding = _get_branding()
    cqs = batch.candidates.select_related("applying_class").order_by("roll_number", "id")
    cand_id = request.GET.get("candidate_id")
    if cand_id and str(cand_id).isdigit():
        cqs = cqs.filter(pk=cand_id)
    hall = request.GET.get("hall")
    if hall:
        cqs = cqs.filter(room_hall=hall)
    candidates = list(cqs)
    if not candidates:
        messages.warning(request, "No candidates found to print Roll Number Slips.")
        return redirect("entry_test_batch", batch_id=batch.id)

    per_page = 1 if request.GET.get("per_page") == "1" or len(candidates) == 1 else 2
    buf = build_entry_test_roll_slips_pdf(batch, candidates, branding, slips_per_page=per_page)
    fname = f"Entry_Test_Roll_Slips_{slugify(batch.name)}.pdf"
    return _pdf_download_response(buf, fname)


@login_required
def entry_batch_omr_sheets_pdf(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    _, branding = _get_branding()
    cqs = batch.candidates.select_related("applying_class").order_by("roll_number", "id")
    cand_id = request.GET.get("candidate_id")
    if cand_id and str(cand_id).isdigit():
        cqs = cqs.filter(pk=cand_id)
    candidates = list(cqs)
    if not candidates:
        messages.warning(request, "No candidates found to generate Personalized OMR Sheets.")
        return redirect("entry_test_batch", batch_id=batch.id)

    pre_shade = request.GET.get("pre_shade") == "1"
    omr_num_q = batch.linked_paper.question_count if (batch.linked_paper and batch.linked_paper.question_count >= 5) else batch.omr_num_questions
    omr_cfg = {
        "title": f"ENTRY TEST OMR ANSWER SHEET — {batch.name}",
        "class_label": batch.class_label,
        "subject_label": batch.linked_paper.subject_label if batch.linked_paper else batch.name,
        "paper_set": "Set A",
        "total_marks": batch.linked_paper.total_marks_computed if batch.linked_paper else omr_num_q,
        "num_questions": max(5, omr_num_q or 100),
        "bubble_option_mode": batch.omr_bubble_mode or "4",
        "roll_grid_digits": batch.roll_digit_length or 6,
        "class_field_mode": "auto",
        "paper_size": "A4",
        "exam_date_str": batch.test_date.strftime("%d %b %Y") if batch.test_date else "",
        "show_signatures": True,
        "show_qr_code": True,
        "pre_shade_roll_bubbles": pre_shade,
    }
    cand_dicts = [
        {
            "full_name": c.full_name,
            "father_name": c.father_name,
            "roll_number": c.roll_number,
            "class_label": c.class_label,
            "paper_set": c.paper_set or "Set A",
            "room_hall": c.room_hall,
            "seat_no": c.seat_no,
        }
        for c in candidates
    ]
    buf = build_omr_sheet_pdf(omr_cfg, branding, candidates=cand_dicts)
    fname = f"Entry_Test_OMR_Sheets_{slugify(batch.name)}.pdf"
    return _pdf_download_response(buf, fname)


@login_required
def entry_batch_combined_pack_pdf(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    _, branding = _get_branding()
    cqs = batch.candidates.select_related("applying_class").order_by("roll_number", "id")
    cand_id = request.GET.get("candidate_id")
    if cand_id and str(cand_id).isdigit():
        cqs = cqs.filter(pk=cand_id)
    candidates = list(cqs)
    if not candidates:
        messages.warning(request, "No candidates found for Combined Slip + OMR Pack.")
        return redirect("entry_test_batch", batch_id=batch.id)

    pre_shade = request.GET.get("pre_shade") == "1"
    buf = build_candidate_combined_pack_pdf(batch, candidates, branding, pre_shade_roll=pre_shade)
    fname = f"Combined_Slip_OMR_Pack_{slugify(batch.name)}.pdf"
    return _pdf_download_response(buf, fname)


@login_required
def entry_batch_attendance_pdf(request, batch_id):
    batch = get_object_or_404(EntryTestBatch, pk=batch_id)
    _, branding = _get_branding()
    candidates = list(batch.candidates.select_related("applying_class").order_by("room_hall", "seat_no", "roll_number"))
    if not candidates:
        messages.warning(request, "No candidates found for Attendance Sheet.")
        return redirect("entry_test_batch", batch_id=batch.id)
    buf = build_entry_test_attendance_pdf(batch, candidates, branding)
    fname = f"Hall_Attendance_Seating_{slugify(batch.name)}.pdf"
    return _pdf_download_response(buf, fname)


# ==============================================================================
# 6. TESTING AGENCY / SCHOOL BRANDING PROFILE SETTINGS
# ==============================================================================

@login_required
def testing_profile_settings(request):
    profile, branding = _get_branding()
    school_setting = SchoolSetting.objects.first()

    if request.method == "POST":
        if request.POST.get("action") == "reset_to_school":
            profile.organization_name = ""
            profile.address_line = ""
            profile.contact_line = ""
            profile.logo = None
            profile.secondary_logo = None
            profile.use_school_defaults = True
            profile.save()
            messages.success(request, "Branding synced back to active School Profile defaults.")
            return redirect("testing_profile_settings")

        profile.organization_name = (request.POST.get("organization_name") or "").strip()
        profile.subtitle = (request.POST.get("subtitle") or "").strip()
        profile.address_line = (request.POST.get("address_line") or "").strip()
        profile.contact_line = (request.POST.get("contact_line") or "").strip()
        profile.controller_title = (request.POST.get("controller_title") or "Controller of Examinations").strip()
        profile.principal_title = (request.POST.get("principal_title") or "Principal / Director").strip()
        profile.accent_color = request.POST.get("accent_color") or "#142d4c"
        profile.watermark_text = (request.POST.get("watermark_text") or "").strip()
        profile.default_omr_instructions = (request.POST.get("default_omr_instructions") or "").strip()
        profile.default_slip_instructions = (request.POST.get("default_slip_instructions") or "").strip()
        if request.FILES.get("logo"):
            profile.logo = request.FILES["logo"]
        if request.FILES.get("secondary_logo"):
            profile.secondary_logo = request.FILES["secondary_logo"]
        if request.POST.get("clear_logo") == "1":
            profile.logo = None
        if request.POST.get("clear_secondary_logo") == "1":
            profile.secondary_logo = None
        profile.save()
        messages.success(request, "Testing Agency & School Branding Profile saved successfully!")
        return redirect("testing_profile_settings")

    context = {
        "profile": profile,
        "branding": branding,
        "school_setting": school_setting,
        "accent_choices": TestingProfile.ACCENT_CHOICES,
    }
    return render(request, "omr_studio/branding_settings.html", context)
