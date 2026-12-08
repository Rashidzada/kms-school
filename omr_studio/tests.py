import io
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from exams.models import Subject
from school.models import AcademicSession, ClassLevel, SchoolSetting, Section
from students.models import Student

from .models import (
    EntryTestBatch,
    EntryTestCandidate,
    PaperPortion,
    QuestionBankItem,
    QuestionPaper,
    TestingProfile,
)
from .utils import (
    assign_batch_roll_numbers,
    build_entry_candidates_template_excel,
    build_question_bank_template_excel,
    parse_bulk_pasted_questions,
    seed_starter_question_bank,
)


class OMRStudioEndToEndTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_superuser("admin_test", "admin@test.local", "Pass1234!")
        self.client = Client()
        self.client.force_login(self.user)

        self.school = SchoolSetting.objects.create(
            name="Kohisar Model School & College",
            address="Qalagay, Swat, KP",
            contact="+92 344 9631323",
        )
        self.cls6 = ClassLevel.objects.create(name="Class 6", level="Middle")
        self.cls8 = ClassLevel.objects.create(name="Class 8", level="Middle")
        self.subj_eng = Subject.objects.create(name="English", code="Eng", order=1)
        self.subj_sci = Subject.objects.create(name="General Science", code="G.Sci", order=2)

    def test_hub_and_branding_pages(self):
        r = self.client.get(reverse("omr_studio_hub"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "OMR, Paper Builder &amp; Entry Test Studio")

        r2 = self.client.get(reverse("testing_profile_settings"))
        self.assertEqual(r2.status_code, 200)

        # Save custom branding
        r3 = self.client.post(
            reverse("testing_profile_settings"),
            {
                "organization_name": "KMS TESTING AGENCY",
                "subtitle": "Merit Based Entry Test Wing",
                "controller_title": "Controller of Testing",
                "accent_color": "#065f46",
                "watermark_text": "KMS TEST",
                "default_omr_instructions": "Fill bubbles fully.",
                "default_slip_instructions": "1. Bring original slip.",
            },
        )
        self.assertEqual(r3.status_code, 302)
        prof = TestingProfile.get_active()
        self.assertEqual(prof.organization_name, "KMS TESTING AGENCY")

    def test_omr_studio_pdf_and_docx_exports(self):
        r = self.client.get(reverse("omr_sheet_builder"))
        self.assertEqual(r.status_code, 200)

        payload = {
            "class_level": self.cls8.id,
            "subject": "General Science",
            "title": "OMR OBJECTIVE ANSWER SHEET",
            "paper_set": "Set A",
            "total_marks": 100,
            "num_questions": 100,
            "bubble_option_mode": "6",
            "student_details_mode": "blank",
            "class_field_mode": "auto",
            "paper_size": "A4",
            "roll_grid_digits": 6,
        }
        # Save template
        rs = self.client.post(reverse("omr_save_template"), payload)
        self.assertEqual(rs.status_code, 302)

        # Download PDF
        r_pdf = self.client.post(reverse("omr_download_pdf"), payload)
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf["Content-Type"], "application/pdf")
        self.assertTrue(r_pdf.content.startswith(b"%PDF"))

        # Download DOCX
        r_docx = self.client.post(reverse("omr_download_docx"), payload)
        self.assertEqual(r_docx.status_code, 200)
        self.assertIn("wordprocessingml", r_docx["Content-Type"])
        self.assertTrue(r_docx.content.startswith(b"PK"))

    def test_question_bank_import_export_and_paper_creation(self):
        # Seed starter bank
        created = seed_starter_question_bank(default_class_level=self.cls6)
        self.assertGreaterEqual(created, 20)

        # Test Excel template download + upload import
        tpl_buf = build_question_bank_template_excel()
        up_file = SimpleUploadedFile("bank.xlsx", tpl_buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        r_imp = self.client.post(reverse("question_bank_import"), {"import_file": up_file})
        self.assertEqual(r_imp.status_code, 302)
        self.assertEqual(QuestionBankItem.objects.count(), created + 4)

        # Export all 4 formats
        for fmt, sig in (("excel", b"PK"), ("json", b"{"), ("pdf", b"%PDF"), ("docx", b"PK")):
            r_exp = self.client.get(reverse("question_bank_export") + f"?format={fmt}")
            self.assertEqual(r_exp.status_code, 200)
            self.assertTrue(r_exp.content.startswith(sig), f"Failed signature for {fmt}")

        # Create multi-portion paper directly from selected bank questions
        ids = list(QuestionBankItem.objects.values_list("id", flat=True)[:12])
        r_cp = self.client.post(
            reverse("question_bank_create_paper"),
            {"selected_ids": ids, "paper_title": "Grade 6 Entry Test 2026", "paper_class": self.cls6.id, "is_entry_test": "1"},
        )
        self.assertEqual(r_cp.status_code, 302)
        paper = QuestionPaper.objects.get(title="Grade 6 Entry Test 2026")
        self.assertEqual(paper.questions.count(), 12)

        # Test all 6 paper download buttons (Paper PDF, Paper DOCX, OMR PDF, OMR DOCX, Combined PDF, Answer Key PDF)
        for url_name, sig in (
            ("paper_download_pdf", b"%PDF"),
            ("paper_download_docx", b"PK"),
            ("paper_download_omr_pdf", b"%PDF"),
            ("paper_download_omr_docx", b"PK"),
            ("paper_download_combined_pdf", b"%PDF"),
            ("paper_download_answer_key_pdf", b"%PDF"),
        ):
            resp = self.client.get(reverse(url_name, args=[paper.id]))
            self.assertEqual(resp.status_code, 200, f"Failed {url_name}")
            self.assertTrue(resp.content.startswith(sig), f"Bad magic bytes for {url_name}")

        # Test Bulk Paste parser
        parsed = parse_bulk_pasted_questions(
            "1. Sun rises in the?\nA) West  B) East  C) North  D) South\nAns: B\n\n"
            "2. 2 + 2 = ?\nA) 3\nB) 4\nC) 5\nD) 6\nAns: B"
        )
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["correct_answer"], "B")
        self.assertEqual(parsed[1]["option_b"], "4")

    def test_entry_test_excel_upload_roll_generator_and_slips_pdf(self):
        paper = QuestionPaper.objects.create(title="Class 6 Entry Test", class_level=self.cls6, is_entry_test=True)
        p1 = PaperPortion.objects.create(paper=paper, title="Portion A: English", subject=self.subj_eng, order=1)
        paper.questions.create(portion=p1, order=1, statement="Plural of child?", option_a="Childs", option_b="Children", correct_answer="B")

        batch = EntryTestBatch.objects.create(
            name="Admission Entry Test 2026 - Class 6",
            target_class=self.cls6,
            linked_paper=paper,
            roll_mode="sequential",
            roll_digit_length=6,
            roll_start_number=600001,
        )

        # Upload Excel candidates using template
        tpl_buf = build_entry_candidates_template_excel(default_class="Class 6")
        up = SimpleUploadedFile("cands.xlsx", tpl_buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        r_up = self.client.post(
            reverse("entry_candidates_upload_excel", args=[batch.id]),
            {"excel_file": up, "auto_assign_rolls": "1"},
        )
        self.assertEqual(r_up.status_code, 302)
        cands = list(batch.candidates.all().order_by("roll_number"))
        self.assertEqual(len(cands), 3)
        self.assertEqual(cands[0].roll_number, "600001")
        self.assertEqual(cands[1].roll_number, "600002")

        # Switch to Random Unique Roll Numbers & regenerate
        r_gen = self.client.post(
            reverse("entry_batch_generate_rolls", args=[batch.id]),
            {
                "roll_mode": "random",
                "roll_digit_length": "6",
                "roll_random_min": "600001",
                "roll_random_max": "699999",
                "room_capacity": "2",
                "default_booklet_sets": "Set A,Set B",
                "overwrite_existing": "1",
                "assign_halls": "1",
                "assign_sets": "1",
            },
        )
        self.assertEqual(r_gen.status_code, 302)
        rolls = list(batch.candidates.values_list("roll_number", flat=True))
        self.assertEqual(len(set(rolls)), 3)
        for rn in rolls:
            self.assertEqual(len(rn), 6)

        # Test all printable Entry Test PDFs & Excel export
        for url_name, sig in (
            ("entry_batch_roll_slips_pdf", b"%PDF"),
            ("entry_batch_omr_sheets_pdf", b"%PDF"),
            ("entry_batch_combined_pack_pdf", b"%PDF"),
            ("entry_batch_attendance_pdf", b"%PDF"),
            ("entry_candidates_export_excel", b"PK"),
        ):
            resp = self.client.get(reverse(url_name, args=[batch.id]))
            self.assertEqual(resp.status_code, 200, f"Failed {url_name}")
            self.assertTrue(resp.content.startswith(sig), f"Bad magic bytes for {url_name}")

    def test_existing_school_students_monthly_test_and_class_omr(self):
        sec_a = Section.objects.create(class_level=self.cls8, name="A")
        Student.objects.create(
            admission_no="801",
            full_name="Bilal Ahmad",
            father_name="Tariq Ahmad",
            current_class=self.cls8,
            current_section=sec_a,
            status="Active",
        )
        Student.objects.create(
            admission_no="802",
            full_name="Zainab Khan",
            father_name="Kamran Khan",
            current_class=self.cls8,
            current_section=sec_a,
            status="Active",
        )

        # 1. Create Monthly Test batch and auto-pull existing students of Class 8 keeping school roll numbers
        r_save = self.client.post(
            reverse("entry_batch_save"),
            {
                "name": "December Monthly Test - Class 8",
                "batch_type": "monthly_test",
                "target_class": self.cls8.id,
                "pull_existing_now": "1",
                "existing_roll_strategy": "keep_school",
                "roll_mode": "sequential",
                "roll_digit_length": "6",
                "omr_num_questions": "50",
                "omr_bubble_mode": "4",
            },
        )
        self.assertEqual(r_save.status_code, 302)
        batch = EntryTestBatch.objects.get(name="December Monthly Test - Class 8")
        cands = list(batch.candidates.order_by("roll_number"))
        self.assertEqual(len(cands), 2)
        self.assertEqual(cands[0].roll_number, "801")
        self.assertEqual(cands[0].source_type, "existing")

        # Pulling same class again should NOT create duplicates
        r_dup = self.client.post(
            reverse("entry_candidates_pull_school_students", args=[batch.id]),
            {"class_ids": [self.cls8.id], "roll_strategy": "keep_school"},
        )
        self.assertEqual(r_dup.status_code, 302)
        self.assertEqual(batch.candidates.count(), 2)

        # Download Monthly Test Roll Slips & Personalized OMR PDFs
        r_slips = self.client.get(reverse("entry_batch_roll_slips_pdf", args=[batch.id]))
        self.assertEqual(r_slips.status_code, 200)
        self.assertTrue(r_slips.content.startswith(b"%PDF"))

        # 2. Paper Studio 1-click Personalized OMR & Combined Paper+OMR for Existing School Class
        paper = QuestionPaper.objects.create(title="Class 8 Monthly Science Test", class_level=self.cls8)
        paper.questions.create(order=1, statement="Unit of force?", option_a="Joule", option_b="Newton", correct_answer="B")

        r_p_omr = self.client.get(
            reverse("paper_download_for_students_pdf", args=[paper.id]) + f"?source=class&class_id={self.cls8.id}&include_paper=0&pre_shade=1"
        )
        self.assertEqual(r_p_omr.status_code, 200)
        self.assertTrue(r_p_omr.content.startswith(b"%PDF"))

        r_p_comb = self.client.get(
            reverse("paper_download_for_students_pdf", args=[paper.id]) + f"?source=class&class_id={self.cls8.id}&include_paper=1"
        )
        self.assertEqual(r_p_comb.status_code, 200)
        self.assertTrue(r_p_comb.content.startswith(b"%PDF"))

        # 3. OMR Studio auto-fill from Existing Class Students
        r_omr_cls = self.client.post(
            reverse("omr_download_pdf"),
            {
                "class_level": self.cls8.id,
                "subject": "General Science",
                "title": "MONTHLY OMR SHEET",
                "num_questions": 50,
                "bubble_option_mode": "4",
                "student_details_mode": "class_students",
                "section_id": sec_a.id,
            },
        )
        self.assertEqual(r_omr_cls.status_code, 200)
        self.assertTrue(r_omr_cls.content.startswith(b"%PDF"))
