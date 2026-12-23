from decimal import Decimal
from django.db import models
from django.urls import reverse


def calculate_grade(percentage, passing_pct=30.0):
    """
    Standard Pakistani / KP Board School Grading System with configurable passing percentage threshold.
    """
    if percentage is None:
        return "-"
    try:
        pct = float(percentage)
        pass_thresh = float(passing_pct) if passing_pct is not None else 30.0
    except (ValueError, TypeError):
        return "-"
    if pct >= 80.0:
        return "A+"
    elif pct >= 70.0:
        return "A"
    elif pct >= 60.0:
        return "B"
    elif pct >= 50.0:
        return "C"
    elif pct >= 40.0:
        return "D"
    elif pct >= pass_thresh:
        return "E"
    else:
        return "Fail"


def get_position_suffix(position):
    """
    Converts 1 -> 1st, 2 -> 2nd, 3 -> 3rd, etc.
    """
    if not position:
        return "-"
    pos = int(position)
    if 10 <= pos % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(pos % 10, "th")
    return f"{pos}{suffix}"


class Exam(models.Model):
    """
    Represents an Examination term (e.g. First Term Examination 2026, Annual Examination 2026).
    """
    name = models.CharField(max_length=150, help_text="e.g. First Term Examination 2026")
    session = models.ForeignKey(
        "school.AcademicSession",
        on_delete=models.CASCADE,
        related_name="exams",
    )
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_active", "-created_at"]
        verbose_name = "Examination"
        verbose_name_plural = "Examinations"

    def __str__(self):
        return f"{self.name} ({self.session.name if self.session else ''})"


class Subject(models.Model):
    """
    Master list of subjects taught across all grades.
    """
    name = models.CharField(max_length=100, unique=True, help_text="e.g. English, Mathematics, Biology")
    code = models.CharField(max_length=20, blank=True, help_text="Short name for result header e.g. Eng, Maths, Bio, M.quran")
    order = models.IntegerField(default=0, help_text="Display sequence order")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Subject"
        verbose_name_plural = "Subjects"

    def __str__(self):
        return self.name

    @property
    def short_name(self):
        return self.code if self.code else self.name


class ClassSubject(models.Model):
    """
    Maps which subjects belong to which class, with default maximum & passing marks.
    Allows flexibly increasing or decreasing subjects per class.
    """
    class_level = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.CASCADE,
        related_name="class_subjects",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="class_subjects",
    )
    total_marks = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        default=100.0,
        help_text="Maximum marks for this paper in this class (e.g. 75, 50, 100)",
    )
    passing_marks = models.DecimalField(
        max_digits=5,
        decimal_places=1,
        default=33.0,
        help_text="Passing threshold marks (e.g. 25, 17, 33)",
    )
    order = models.IntegerField(default=0, help_text="Column display order in result sheet")

    class Meta:
        unique_together = ("class_level", "subject")
        ordering = ["order", "subject__order", "subject__name"]
        verbose_name = "Class Subject"
        verbose_name_plural = "Class Subjects"

    def __str__(self):
        return f"{self.class_level.name} - {self.subject.short_name} ({int(self.total_marks) if self.total_marks % 1 == 0 else self.total_marks})"

    @property
    def header_label(self):
        """Returns header formatted as seen in official result sheets: e.g. Eng (75)"""
        m = int(self.total_marks) if self.total_marks % 1 == 0 else self.total_marks
        return f"{self.subject.short_name} ({m})"


class ExamMark(models.Model):
    """
    Stores obtained marks for a student in a specific subject of an examination.
    """
    exam = models.ForeignKey(
        Exam,
        on_delete=models.CASCADE,
        related_name="marks",
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.CASCADE,
        related_name="exam_marks",
    )
    class_level = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.CASCADE,
        related_name="exam_marks",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="exam_marks",
    )
    total_marks = models.DecimalField(max_digits=5, decimal_places=1, default=100.0)
    obtained_marks = models.DecimalField(max_digits=5, decimal_places=1, default=0.0)
    is_absent = models.BooleanField(default=False)
    remarks = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("exam", "student", "subject")
        ordering = ["student__admission_no", "subject__order"]
        verbose_name = "Exam Mark"
        verbose_name_plural = "Exam Marks"

    def __str__(self):
        if self.is_absent:
            return f"{self.student.full_name} - {self.subject.short_name}: Absent"
        return f"{self.student.full_name} - {self.subject.short_name}: {self.obtained_marks}/{self.total_marks}"

    @property
    def percentage(self):
        if self.is_absent or self.total_marks <= 0:
            return 0.0
        return round((float(self.obtained_marks) / float(self.total_marks)) * 100, 1)

    @property
    def display_score(self):
        if self.is_absent:
            return "A"
        return int(self.obtained_marks) if self.obtained_marks % 1 == 0 else self.obtained_marks


class ExamDateSheet(models.Model):
    """
    Stores the examination date (and optional timing) for each subject of a class
    in a specific Exam term. Once updated for a class, it applies to all students
    of that class across bulk and individual Roll Number Slips.
    """
    exam = models.ForeignKey(
        Exam,
        on_delete=models.CASCADE,
        related_name="datesheets",
    )
    class_level = models.ForeignKey(
        "school.ClassLevel",
        on_delete=models.CASCADE,
        related_name="exam_datesheets",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="exam_datesheets",
    )
    exam_date = models.DateField(null=True, blank=True)
    exam_time = models.CharField(
        max_length=50,
        blank=True,
        help_text="Optional timing e.g. 09:00 AM - 12:00 PM",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("exam", "class_level", "subject")
        ordering = ["exam_date", "subject__order", "subject__name"]
        verbose_name = "Exam Date Sheet Entry"
        verbose_name_plural = "Exam Date Sheet Entries"

    def __str__(self):
        date_str = self.exam_date.strftime("%d %b %Y (%a)") if self.exam_date else "TBA"
        return f"{self.exam.name} | {self.class_level.name} - {self.subject.short_name}: {date_str}"


class JuniorExamPaper(models.Model):
    """
    Editable single-page printable examination worksheet for KG & Nursery (and future junior classes).
    Stores structured question blocks (text/blanks, alphabet/number grids, Urdu writing lines,
    picture counting/addition with clipart or uploaded images, and custom image blocks) per Exam.
    """
    DIRECTION_CHOICES = [
        ("ltr", "Left-to-Right (English / Math)"),
        ("rtl", "Right-to-Left (Urdu)"),
    ]

    exam = models.ForeignKey(
        Exam,
        on_delete=models.CASCADE,
        related_name="junior_papers",
    )
    class_code = models.CharField(
        max_length=20,
        default="KG",
        db_index=True,
        help_text="Short class key e.g. KG, NUR",
    )
    class_display = models.CharField(
        max_length=50,
        default="K-G",
        help_text="Display name printed on paper e.g. K-G, Nursery",
    )
    paper_key = models.CharField(
        max_length=50,
        help_text="Unique paper key per exam & class e.g. math, english, urdu",
    )
    subject_name = models.CharField(max_length=100, help_text="e.g. Mathematics, English, Urdu")
    direction = models.CharField(max_length=3, choices=DIRECTION_CHOICES, default="ltr")
    school_header = models.CharField(max_length=255, blank=True, default="")
    paper_subtitle = models.CharField(max_length=255, blank=True, default="")
    time_allowed = models.CharField(max_length=60, default="1 Hour")
    total_marks = models.PositiveIntegerField(default=100)
    footer_text = models.CharField(max_length=120, blank=True, default="(GOOD LUCK)")
    show_logo = models.BooleanField(default=True)
    questions_json = models.JSONField(default=list, blank=True)
    order = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("exam", "class_code", "paper_key")
        ordering = ["order", "id"]
        verbose_name = "KG & Nursery Exam Paper"
        verbose_name_plural = "KG & Nursery Exam Papers"

    def __str__(self):
        return f"{self.exam.name} | {self.class_display} - {self.subject_name}"


class JuniorPaperImage(models.Model):
    """
    Uploaded image library for KG & Nursery exam worksheets (counting pictures, diagrams, etc.).
    Images uploaded from the computer are saved in media and reusable across any exam paper.
    """
    title = models.CharField(max_length=120, blank=True, default="")
    image = models.ImageField(upload_to="junior_paper_images/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "Junior Exam Paper Image"
        verbose_name_plural = "Junior Exam Paper Images"

    def __str__(self):
        return self.title or self.image.name

