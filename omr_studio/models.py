import os
from decimal import Decimal
from django.conf import settings
from django.db import models


DEFAULT_OMR_INSTRUCTIONS = (
    "Use BLACK or BLUE ballpoint pen only. Fill the entire bubble completely. "
    "Do NOT tick, cross, or half-fill bubbles. Erasing, cutting, or filling multiple bubbles "
    "for the same question will invalidate your answer."
)

DEFAULT_SLIP_INSTRUCTIONS = (
    "1. Candidate MUST bring this original Roll Number Slip along with original B-Form / School ID on test day.\n"
    "2. Report at the Examination Center at least 30 minutes before the scheduled start time.\n"
    "3. Bring a black/blue ballpoint pen and clipboard. Pencils are NOT allowed on the OMR Bubble Sheet.\n"
    "4. Mobile phones, smart watches, calculators, and electronic devices are strictly prohibited inside the hall.\n"
    "5. Carefully write and shade your Roll Number and Paper Set Code on the OMR Answer Sheet.\n"
    "6. Any unfair means or misconduct will result in immediate cancellation of the candidate's paper."
)


class TestingProfile(models.Model):
    """
    Configurable School / Testing Agency Branding Profile used across all OMR Sheets,
    Question Papers, Combined Booklets, Entry Test Roll Number Slips, and Attendance Sheets.
    Auto-inherits live SchoolSetting (Name, Logo, Address, Contact) unless overridden.
    """
    ACCENT_CHOICES = [
        ("#142d4c", "Classic Institutional Navy"),
        ("#1e3a8a", "Testing Agency Royal Blue"),
        ("#065f46", "Academic Emerald Green"),
        ("#7f1d1d", "Board Crimson Maroon"),
        ("#1e293b", "Executive Charcoal Slate"),
    ]

    use_school_defaults = models.BooleanField(
        default=True,
        help_text="Automatically sync Name, Logo, Address & Contact from School Profile whenever blank",
    )
    organization_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Leave blank to use School Profile Name, or enter custom School / Testing Agency Name",
    )
    subtitle = models.CharField(
        max_length=255,
        blank=True,
        default="Excellence in Education | Examination & Entry Test Wing",
        help_text="Subtitle / tagline printed below organization name",
    )
    address_line = models.CharField(max_length=300, blank=True, default="")
    contact_line = models.CharField(max_length=150, blank=True, default="")
    logo = models.ImageField(upload_to="omr_branding/", blank=True, null=True)
    secondary_logo = models.ImageField(
        upload_to="omr_branding/",
        blank=True,
        null=True,
        help_text="Optional right-side Testing Wing / Board emblem",
    )
    controller_title = models.CharField(max_length=120, default="Controller of Examinations")
    principal_title = models.CharField(max_length=120, default="Principal / Director")
    accent_color = models.CharField(max_length=20, choices=ACCENT_CHOICES, default="#142d4c")
    watermark_text = models.CharField(
        max_length=120,
        blank=True,
        default="",
        help_text="Optional faint diagonal watermark on printed papers & slips (e.g. CONFIDENTIAL or School Code)",
    )
    default_omr_instructions = models.TextField(default=DEFAULT_OMR_INSTRUCTIONS)
    default_slip_instructions = models.TextField(default=DEFAULT_SLIP_INSTRUCTIONS)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Testing & OMR Branding Profile"
        verbose_name_plural = "Testing & OMR Branding Profiles"

    def __str__(self):
        return self.organization_name or "Default School Testing Profile"

    @classmethod
    def get_active(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create()
        return obj

    def get_effective_branding(self, school_setting=None):
        """
        Resolves active organization name, tagline, address, contact, and logo file path / URL.
        Always falls back cleanly to SchoolSetting so changing School Profile updates everything.
        """
        if school_setting is None:
            from school.models import SchoolSetting
            school_setting = SchoolSetting.objects.first()

        name = (self.organization_name or "").strip()
        if not name and school_setting:
            name = school_setting.name
        if not name:
            name = "MODEL PUBLIC HIGH SCHOOL"

        address = (self.address_line or "").strip()
        if not address and school_setting:
            address = school_setting.address
        contact = (self.contact_line or "").strip()
        if not contact and school_setting:
            contact = school_setting.contact

        subtitle = (self.subtitle or "").strip()
        if not subtitle:
            if school_setting and school_setting.tagline:
                subtitle = school_setting.tagline
            else:
                subtitle = "Excellence in Education | Examination & Testing Wing"

        logo_path = None
        logo_url = None
        if self.logo and getattr(self.logo, "name", ""):
            try:
                if os.path.exists(self.logo.path):
                    logo_path = self.logo.path
                    logo_url = self.logo.url
            except Exception:
                pass
        if not logo_path and school_setting and school_setting.logo and getattr(school_setting.logo, "name", ""):
            try:
                if os.path.exists(school_setting.logo.path):
                    logo_path = school_setting.logo.path
                    logo_url = school_setting.logo.url
            except Exception:
                pass
        if not logo_path:
            static_logo = os.path.join(settings.BASE_DIR, "static", "dist", "img", "logo.png")
            if os.path.exists(static_logo):
                logo_path = static_logo
                logo_url = f"{settings.STATIC_URL}dist/img/logo.png"

        sec_logo_path = None
        sec_logo_url = None
        if self.secondary_logo and getattr(self.secondary_logo, "name", ""):
            try:
                if os.path.exists(self.secondary_logo.path):
                    sec_logo_path = self.secondary_logo.path
                    sec_logo_url = self.secondary_logo.url
            except Exception:
                pass

        return {
            "name": name,
            "subtitle": subtitle,
            "address": address,
            "contact": contact,
            "logo_path": logo_path,
            "logo_url": logo_url,
            "secondary_logo_path": sec_logo_path,
            "secondary_logo_url": sec_logo_url,
            "accent_color": self.accent_color or "#142d4c",
            "controller_title": self.controller_title or "Controller of Examinations",
            "principal_title": self.principal_title or "Principal / Director",
            "watermark_text": (self.watermark_text or "").strip(),
            "omr_instructions": self.default_omr_instructions or DEFAULT_OMR_INSTRUCTIONS,
            "slip_instructions": self.default_slip_instructions or DEFAULT_SLIP_INSTRUCTIONS,
        }


class QuestionBankItem(models.Model):
    """
    Central Multi-Subject Question Data Bank stored in PostgreSQL.
    Supports filtering by Subject, Class/Grade, Portion/Chapter, Question Type, and Difficulty,
    plus full Excel/CSV/JSON Import & Export and PDF/DOCX Question Bank generation.
    """
    QUESTION_TYPE_CHOICES = [
        ("mcq", "Standard MCQ"),
        ("tf", "True / False"),
        ("fill", "Fill in the Blank"),
        ("short", "Short Question"),
    ]
    DIFFICULTY_CHOICES = [
        ("easy", "Easy"),
        ("medium", "Medium"),
        ("hard", "Hard"),
    ]
    ANSWER_CHOICES = [
        ("", "-- Not Set --"),
        ("A", "Option A"),
        ("B", "Option B"),
        ("C", "Option C"),
        ("D", "Option D"),
        ("E", "Option E"),
        ("N", "None of them (N)"),
        ("All", "All of them (All)"),
        ("T", "True"),
        ("F", "False"),
    ]

    subject = models.ForeignKey(
        "exams.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_questions",
    )
    custom_subject = models.CharField(
        max_length=120,
        blank=True,
        default="",
        help_text="Used if subject is not in master list",
    )
    class_level = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_questions",
    )
    custom_class = models.CharField(
        max_length=80,
        blank=True,
        default="",
        help_text="Optional custom grade label e.g. Grade 6 Entry Test",
    )
    portion_topic = models.CharField(
        max_length=150,
        blank=True,
        default="",
        help_text="Portion, Unit, or Chapter tag (e.g. Grammar, Algebra, Force & Motion)",
    )
    question_type = models.CharField(max_length=20, choices=QUESTION_TYPE_CHOICES, default="mcq")
    difficulty = models.CharField(max_length=15, choices=DIFFICULTY_CHOICES, default="medium")
    statement = models.TextField()
    option_a = models.CharField(max_length=300, blank=True, default="")
    option_b = models.CharField(max_length=300, blank=True, default="")
    option_c = models.CharField(max_length=300, blank=True, default="")
    option_d = models.CharField(max_length=300, blank=True, default="")
    include_none = models.BooleanField(default=False, help_text="Include 'None of them' option")
    include_all = models.BooleanField(default=False, help_text="Include 'All of them' option")
    correct_answer = models.CharField(max_length=15, choices=ANSWER_CHOICES, blank=True, default="")
    marks = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal("1.0"))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "id"]
        verbose_name = "Question Bank Item"
        verbose_name_plural = "Question Data Bank"

    @property
    def subject_label(self):
        if self.subject:
            return self.subject.name
        return self.custom_subject or "General"

    @property
    def class_label(self):
        if self.class_level:
            return self.class_level.name
        return self.custom_class or "All Classes"

    def get_options_list(self):
        """Returns list of (label, text) tuples for rendering in papers/previews."""
        if self.question_type == "tf":
            return [("T", "True"), ("F", "False")]
        if self.question_type in ("fill", "short"):
            return []
        opts = []
        if self.option_a:
            opts.append(("A", self.option_a))
        if self.option_b:
            opts.append(("B", self.option_b))
        if self.option_c:
            opts.append(("C", self.option_c))
        if self.option_d:
            opts.append(("D", self.option_d))
        if self.include_none:
            opts.append(("N", "None of them"))
        if self.include_all:
            opts.append(("All", "All of them"))
        return opts

    def __str__(self):
        short_q = (self.statement[:60] + "...") if len(self.statement) > 60 else self.statement
        return f"[{self.subject_label} | {self.class_label}] {short_q}"


class OMRSheetTemplate(models.Model):
    """
    Saved OMR Bubble Sheet Studio configuration (matches & extends OMR Bubble Sheet Studio).
    """
    BUBBLE_MODE_CHOICES = [
        ("4", "A, B, C, D (4 Options)"),
        ("5", "A, B, C, D, E (5 Options)"),
        ("6", "A, B, C, D, None & All (6 Options)"),
        ("tf", "True / False (T, F)"),
    ]
    STUDENT_MODE_CHOICES = [
        ("blank", "Blank Writable Fields (Student writes Name, Father, Roll No)"),
        ("entry_batch", "Auto-Fill from Entry Test Batch Candidates"),
        ("class_students", "Auto-Fill from Enrolled Class Students"),
    ]
    CLASS_FIELD_CHOICES = [
        ("auto", "Auto-Print Selected Class"),
        ("blank", "Leave Class Blank (Writable)"),
    ]
    PAPER_SIZE_CHOICES = [
        ("A4", "A4 (210 x 297 mm)"),
        ("Legal", "Legal (216 x 356 mm)"),
        ("Letter", "Letter (216 x 279 mm)"),
    ]

    title = models.CharField(max_length=200, default="OMR OBJECTIVE ANSWER SHEET")
    class_level = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="omr_templates",
    )
    custom_class = models.CharField(max_length=100, blank=True, default="")
    subject = models.ForeignKey(
        "exams.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="omr_templates",
    )
    custom_subject = models.CharField(max_length=150, blank=True, default="General Science")
    exam_date = models.DateField(null=True, blank=True)
    paper_set = models.CharField(max_length=30, default="Set A")
    total_marks = models.PositiveIntegerField(default=100)
    num_questions = models.PositiveIntegerField(default=100)
    bubble_option_mode = models.CharField(max_length=10, choices=BUBBLE_MODE_CHOICES, default="6")
    student_details_mode = models.CharField(max_length=25, choices=STUDENT_MODE_CHOICES, default="blank")
    class_field_mode = models.CharField(max_length=15, choices=CLASS_FIELD_CHOICES, default="auto")
    paper_size = models.CharField(max_length=15, choices=PAPER_SIZE_CHOICES, default="A4")
    roll_grid_digits = models.PositiveSmallIntegerField(default=6)
    show_booklet_bubbles = models.BooleanField(default=True)
    show_signatures = models.BooleanField(default=True)
    show_qr_code = models.BooleanField(default=True)
    pre_shade_roll_bubbles = models.BooleanField(default=False)
    portion_ranges_json = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "OMR Sheet Template"
        verbose_name_plural = "OMR Sheet Templates"

    @property
    def class_label(self):
        if self.class_level:
            return self.class_level.name
        return self.custom_class or "All Classes"

    @property
    def subject_label(self):
        if self.subject:
            return self.subject.name
        return self.custom_subject or "General"

    def get_bubble_labels(self):
        mapping = {
            "4": ["A", "B", "C", "D"],
            "5": ["A", "B", "C", "D", "E"],
            "6": ["A", "B", "C", "D", "N", "All"],
            "tf": ["T", "F"],
        }
        return mapping.get(self.bubble_option_mode, ["A", "B", "C", "D"])

    def __str__(self):
        return f"{self.title} ({self.class_label} - {self.subject_label} | {self.num_questions} Qs)"


class QuestionPaper(models.Model):
    """
    A Printable Objective / Mixed Question Paper with Auto-Fit Layout (Front Only / Both Sides),
    Subject Portions, Paper PDF/DOCX, matching OMR PDF/DOCX, and Combined Paper + OMR PDF.
    """
    HEADER_MODE_CHOICES = [
        ("blank", "Blank Writable Student Header"),
        ("entry_test", "Official Entry Test Header (Roll No, Center, Set)"),
        ("compact", "Compact Single-Line Header"),
    ]
    CLASS_HEADER_CHOICES = [
        ("auto", "Class: Auto-Filled"),
        ("blank", "Class: Blank Writable"),
    ]

    title = models.CharField(max_length=200, default="Mid-Term Objective Examination")
    class_level = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="question_papers",
    )
    custom_class = models.CharField(max_length=100, blank=True, default="")
    subject = models.ForeignKey(
        "exams.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="question_papers",
    )
    custom_subject = models.CharField(max_length=150, blank=True, default="General Science")
    paper_set = models.CharField(max_length=30, default="Set A")
    exam_date = models.DateField(null=True, blank=True)
    time_allowed = models.CharField(max_length=60, default="60 Minutes")
    header_mode = models.CharField(max_length=20, choices=HEADER_MODE_CHOICES, default="blank")
    class_header_mode = models.CharField(max_length=15, choices=CLASS_HEADER_CHOICES, default="auto")
    paper_size = models.CharField(max_length=15, default="A4")
    columns = models.PositiveSmallIntegerField(
        default=2,
        help_text="0 = Auto-Fit, 1 = Single Column, 2 = Two Columns",
    )
    bubble_option_mode = models.CharField(
        max_length=10,
        choices=OMRSheetTemplate.BUBBLE_MODE_CHOICES,
        default="4",
    )
    roll_grid_digits = models.PositiveSmallIntegerField(default=6)
    instructions = models.TextField(
        blank=True,
        default="Attempt all questions. Choose the best option and fill the corresponding bubble completely on the OMR Answer Sheet.",
    )
    is_entry_test = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Question Paper"
        verbose_name_plural = "Question Papers"

    @property
    def class_label(self):
        if self.class_level:
            return self.class_level.name
        return self.custom_class or "General"

    @property
    def subject_label(self):
        if self.subject:
            return self.subject.name
        return self.custom_subject or "Combined Subjects"

    @property
    def question_count(self):
        return self.questions.count()

    @property
    def total_marks_computed(self):
        total = sum((q.marks for q in self.questions.all()), Decimal("0.0"))
        return int(total) if total == int(total) else float(total)

    def get_portion_summary(self):
        """
        Returns portion-wise question count & marks breakdown (for Paper Preview,
        OMR section headers, and Entry Test Roll Number Slips).
        """
        summary = []
        portions = list(self.portions.all().order_by("order", "id"))
        if portions:
            for p in portions:
                qs = list(p.questions.all().order_by("order", "id"))
                if qs:
                    marks = sum((q.marks for q in qs), Decimal("0.0"))
                    summary.append({
                        "id": p.id,
                        "title": p.title,
                        "subject": p.subject.name if p.subject else p.title,
                        "count": len(qs),
                        "marks": int(marks) if marks == int(marks) else float(marks),
                    })
            unassigned = list(self.questions.filter(portion__isnull=True).order_by("order", "id"))
            if unassigned:
                marks = sum((q.marks for q in unassigned), Decimal("0.0"))
                summary.append({
                    "id": None,
                    "title": "General Questions",
                    "subject": self.subject_label,
                    "count": len(unassigned),
                    "marks": int(marks) if marks == int(marks) else float(marks),
                })
        else:
            qs = list(self.questions.all())
            if qs:
                marks = sum((q.marks for q in qs), Decimal("0.0"))
                summary.append({
                    "id": None,
                    "title": self.subject_label,
                    "subject": self.subject_label,
                    "count": len(qs),
                    "marks": int(marks) if marks == int(marks) else float(marks),
                })
        return summary

    def __str__(self):
        return f"{self.title} - {self.class_label} ({self.subject_label}, {self.paper_set})"


class PaperPortion(models.Model):
    """
    Subject / Section Portion inside a Question Paper (e.g. Portion 1: English,
    Portion 2: Mathematics, Portion 3: General Science, Portion 4: Islamiat/GK).
    """
    paper = models.ForeignKey(QuestionPaper, on_delete=models.CASCADE, related_name="portions")
    title = models.CharField(max_length=150)
    subject = models.ForeignKey(
        "exams.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    instructions = models.CharField(max_length=255, blank=True, default="")
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Paper Portion"
        verbose_name_plural = "Paper Portions"

    def __str__(self):
        return f"{self.paper.title} :: {self.title}"


class PaperQuestion(models.Model):
    """
    An individual question placed in a QuestionPaper (either manually authored,
    bulk-pasted, or pulled from the Question Data Bank).
    """
    paper = models.ForeignKey(QuestionPaper, on_delete=models.CASCADE, related_name="questions")
    portion = models.ForeignKey(
        PaperPortion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="questions",
    )
    bank_item = models.ForeignKey(
        QuestionBankItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paper_usages",
    )
    order = models.PositiveIntegerField(default=1)
    question_type = models.CharField(
        max_length=20,
        choices=QuestionBankItem.QUESTION_TYPE_CHOICES,
        default="mcq",
    )
    statement = models.TextField()
    option_a = models.CharField(max_length=300, blank=True, default="")
    option_b = models.CharField(max_length=300, blank=True, default="")
    option_c = models.CharField(max_length=300, blank=True, default="")
    option_d = models.CharField(max_length=300, blank=True, default="")
    include_none = models.BooleanField(default=False)
    include_all = models.BooleanField(default=False)
    correct_answer = models.CharField(
        max_length=15,
        choices=QuestionBankItem.ANSWER_CHOICES,
        blank=True,
        default="",
    )
    marks = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal("1.0"))

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Paper Question"
        verbose_name_plural = "Paper Questions"

    def get_options_list(self):
        if self.question_type == "tf":
            return [("T", "True"), ("F", "False")]
        if self.question_type in ("fill", "short"):
            return []
        opts = []
        if self.option_a:
            opts.append(("A", self.option_a))
        if self.option_b:
            opts.append(("B", self.option_b))
        if self.option_c:
            opts.append(("C", self.option_c))
        if self.option_d:
            opts.append(("D", self.option_d))
        if self.include_none:
            opts.append(("N", "None of them"))
        if self.include_all:
            opts.append(("All", "All of them"))
        return opts

    def __str__(self):
        return f"Q{self.order}: {self.statement[:55]}"


class EntryTestBatch(models.Model):
    """
    Represents an Admission / Scholarship Entry Test Drive for any class (e.g. Grade 6 Entry Test)
    or multi-class entry test, with configurable Sequential or Random Roll Number generation,
    Hall/Room allocation, Paper Set rotation, Roll Number Slips, and Personalized OMR Sheets.
    """
    BATCH_TYPE_CHOICES = [
        ("entry_test", "New Admission / Entry Test"),
        ("monthly_test", "Monthly / Weekly Class Test (Existing School Students)"),
        ("term_exam", "Mid-Term / Annual Exam (Existing School Students)"),
        ("scholarship", "Scholarship / Open Test (Existing + New Students)"),
    ]
    ROLL_MODE_CHOICES = [
        ("sequential", "Auto-Sequential Pattern (e.g. 600001, 600002...)"),
        ("random", "Random Unique Roll Numbers (Shuffled)"),
    ]

    name = models.CharField(max_length=200, help_text="e.g. Admission Entry Test 2026 - Class 6th or Monthly Test - Class 8")
    batch_type = models.CharField(
        max_length=20,
        choices=BATCH_TYPE_CHOICES,
        default="entry_test",
        help_text="Choose whether this test is for New Entry Test Applicants, Existing School Students, or Both",
    )
    session = models.ForeignKey(
        "school.AcademicSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entry_test_batches",
    )
    target_class = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entry_test_batches",
        help_text="Default target class (candidates can also specify individual classes)",
    )
    custom_class_label = models.CharField(max_length=100, blank=True, default="")
    linked_paper = models.ForeignKey(
        QuestionPaper,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entry_batches",
        help_text="Optional linked Question Paper to auto-show portions & marks on Roll Number Slips",
    )
    test_date = models.DateField(null=True, blank=True)
    reporting_time = models.CharField(max_length=40, default="08:30 AM")
    test_time = models.CharField(max_length=60, default="09:00 AM - 10:30 AM")
    test_venue = models.CharField(max_length=255, blank=True, default="Main Campus Examination Hall")

    # Roll Number Pattern & Randomization Engine
    roll_mode = models.CharField(max_length=20, choices=ROLL_MODE_CHOICES, default="sequential")
    roll_prefix = models.CharField(
        max_length=20,
        blank=True,
        default="",
        help_text="Optional prefix (keep numeric like '60' or empty for pure OMR-bubble roll numbers)",
    )
    roll_digit_length = models.PositiveSmallIntegerField(
        default=6,
        help_text="Standard OMR roll number length (4 to 8 digits; 6 digits is testing-agency standard)",
    )
    roll_start_number = models.PositiveIntegerField(
        default=600001,
        help_text="Starting number for Sequential mode (e.g. 600001 for Grade 6)",
    )
    roll_random_min = models.PositiveIntegerField(default=600001)
    roll_random_max = models.PositiveIntegerField(default=699999)
    roll_suffix = models.CharField(max_length=20, blank=True, default="")

    room_capacity = models.PositiveSmallIntegerField(default=30)
    omr_num_questions = models.PositiveIntegerField(default=100)
    omr_bubble_mode = models.CharField(
        max_length=10,
        choices=OMRSheetTemplate.BUBBLE_MODE_CHOICES,
        default="4",
    )
    default_booklet_sets = models.CharField(
        max_length=80,
        default="Set A,Set B,Set C,Set D",
        help_text="Comma-separated booklet sets / colors to rotate across seats",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Entry Test Batch"
        verbose_name_plural = "Entry Test Batches"

    @property
    def class_label(self):
        if self.target_class:
            return self.target_class.name
        return self.custom_class_label or "Multi-Class"

    @property
    def candidate_count(self):
        return self.candidates.count()

    def get_booklet_sets_list(self):
        parts = [s.strip() for s in (self.default_booklet_sets or "Set A").split(",") if s.strip()]
        return parts or ["Set A"]

    def __str__(self):
        return f"{self.name} ({self.class_label})"


class EntryTestCandidate(models.Model):
    """
    Individual Entry Test Candidate uploaded via Excel or added manually.
    Stored cleanly in PostgreSQL without altering enrolled school students until admitted.
    """
    STATUS_CHOICES = [
        ("registered", "Registered"),
        ("appeared", "Appeared"),
        ("passed", "Passed / Qualified"),
        ("admitted", "Admitted to School"),
        ("absent", "Absent"),
    ]
    SOURCE_CHOICES = [
        ("new", "New / Entry Test Applicant"),
        ("existing", "Existing School Student"),
    ]

    batch = models.ForeignKey(EntryTestBatch, on_delete=models.CASCADE, related_name="candidates")
    enrolled_student = models.ForeignKey(
        "students.Student",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="test_candidacies",
        help_text="Linked existing enrolled student from School Directory (when pulled from school classes)",
    )
    source_type = models.CharField(max_length=15, choices=SOURCE_CHOICES, default="new")
    roll_number = models.CharField(max_length=40, blank=True, default="", db_index=True)
    full_name = models.CharField(max_length=150)
    father_name = models.CharField(max_length=150)
    applying_class = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entry_test_candidates",
    )
    custom_class_name = models.CharField(max_length=80, blank=True, default="")
    gender = models.CharField(max_length=15, default="Male")
    date_of_birth = models.DateField(null=True, blank=True)
    b_form_cnic = models.CharField(max_length=40, blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    previous_school = models.CharField(max_length=200, blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="")
    photo = models.ImageField(upload_to="entry_test_photos/", blank=True, null=True)
    paper_set = models.CharField(max_length=30, blank=True, default="Set A")
    room_hall = models.CharField(max_length=60, blank=True, default="Hall 01")
    seat_no = models.CharField(max_length=20, blank=True, default="")
    obtained_marks = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="registered")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["roll_number", "id"]
        verbose_name = "Entry Test Candidate"
        verbose_name_plural = "Entry Test Candidates"

    @property
    def class_label(self):
        if self.applying_class:
            return self.applying_class.name
        if self.custom_class_name:
            return self.custom_class_name
        return self.batch.class_label

    @property
    def numeric_roll_digits(self):
        """Extracts pure digits from roll_number for OMR bubble grid."""
        return "".join(ch for ch in (self.roll_number or "") if ch.isdigit())

    def __str__(self):
        return f"{self.roll_number or 'UNASSIGNED'} - {self.full_name} ({self.class_label})"
