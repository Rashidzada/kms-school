from datetime import date
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from school.models import AcademicSession, ClassLevel, SchoolSetting, Section
from students.models import Student

from .models import ClassSubject, Exam, ExamDateSheet, Subject


class ExamDateSheetRollSlipTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="tester", password="password123")
        self.client.force_login(self.user)

        SchoolSetting.objects.create(name="Test School")
        self.session = AcademicSession.objects.create(
            name="2025-2026",
            start_date=date(2025, 4, 1),
            end_date=date(2026, 3, 31),
            is_active=True,
        )
        self.exam = Exam.objects.create(
            name="Second Term Exam",
            session=self.session,
            is_active=True,
        )

        self.class1 = ClassLevel.objects.create(name="Class 1", level="Primary")
        self.class2 = ClassLevel.objects.create(name="Class 2", level="Primary")
        self.sec1 = Section.objects.create(class_level=self.class1, name="A")
        self.sec2 = Section.objects.create(class_level=self.class2, name="A")

        self.sub_eng = Subject.objects.create(name="English", code="Eng", order=1)
        self.sub_urdu = Subject.objects.create(name="Urdu", code="Urdu", order=2)

        ClassSubject.objects.create(class_level=self.class1, subject=self.sub_eng, total_marks=50, order=1)
        ClassSubject.objects.create(class_level=self.class1, subject=self.sub_urdu, total_marks=50, order=2)
        ClassSubject.objects.create(class_level=self.class2, subject=self.sub_eng, total_marks=50, order=1)

        self.s1 = Student.objects.create(
            admission_no="101",
            full_name="Abubakar Khan",
            father_name="Muhamm Zeb",
            current_class=self.class1,
            current_section=self.sec1,
            status="Active",
        )
        self.s2 = Student.objects.create(
            admission_no="102",
            full_name="Bilal Ahmad",
            father_name="Tariq Khan",
            current_class=self.class1,
            current_section=self.sec1,
            status="Active",
        )
        self.s3 = Student.objects.create(
            admission_no="201",
            full_name="Zainab Bibi",
            father_name="Rahim Gul",
            current_class=self.class2,
            current_section=self.sec2,
            status="Active",
        )

    def test_save_datesheet_updates_all_same_class_students(self):
        # Initially unscheduled -> shows "As per Date Sheet"
        resp_before = self.client.get(reverse("roll_number_slips"), {"exam_id": self.exam.id, "class_id": self.class1.id})
        self.assertEqual(resp_before.status_code, 200)
        self.assertContains(resp_before, "As per Date Sheet")

        # Save Date Sheet for Class 1
        post_resp = self.client.post(
            reverse("save_exam_datesheet"),
            {
                "exam_id": self.exam.id,
                "ds_class_id": self.class1.id,
                "class_id": str(self.class1.id),
                f"exam_date_{self.sub_eng.id}": "2026-12-10",
                f"exam_time_{self.sub_eng.id}": "09:00 AM - 12:00 PM",
                f"exam_date_{self.sub_urdu.id}": "2026-12-12",
                f"exam_time_{self.sub_urdu.id}": "",
            },
            follow=True,
        )
        self.assertEqual(post_resp.status_code, 200)
        self.assertEqual(ExamDateSheet.objects.filter(exam=self.exam, class_level=self.class1).count(), 2)

        # Verify both Class 1 students show the updated dates & days on bulk slips
        html = post_resp.content.decode("utf-8")
        self.assertEqual(html.count("10 Dec 2026 (Thu)"), 4)  # 2 in slip headers (datesheet_span) + 2 in subject rows
        self.assertEqual(html.count("12 Dec 2026 (Sat)"), 4)
        self.assertIn("09:00 AM - 12:00 PM", html)

        # Verify single student slip for s2 (Class 1) also shows updated dates
        single_resp = self.client.get(reverse("student_roll_number_slip_exam", args=[self.s2.id, self.exam.id]))
        self.assertEqual(single_resp.status_code, 200)
        self.assertContains(single_resp, "10 Dec 2026 (Thu)")
        self.assertContains(single_resp, "12 Dec 2026 (Sat)")

        # Verify Class 2 student is unaffected unless apply_all_classes is checked
        s3_resp = self.client.get(reverse("student_roll_number_slip_exam", args=[self.s3.id, self.exam.id]))
        self.assertContains(s3_resp, "As per Date Sheet")
        self.assertNotContains(s3_resp, "10 Dec 2026 (Thu)")

    def test_apply_all_classes_and_clear_datesheet(self):
        # Save with apply_all_classes=1
        self.client.post(
            reverse("save_exam_datesheet"),
            {
                "exam_id": self.exam.id,
                "ds_class_id": self.class1.id,
                "apply_all_classes": "1",
                f"exam_date_{self.sub_eng.id}": "2026-12-14",
                f"exam_date_{self.sub_urdu.id}": "",
            },
        )
        s3_resp = self.client.get(reverse("student_roll_number_slip_exam", args=[self.s3.id, self.exam.id]))
        self.assertContains(s3_resp, "14 Dec 2026 (Mon)")

        # Clear Class 1 dates
        self.client.post(
            reverse("save_exam_datesheet"),
            {
                "exam_id": self.exam.id,
                "ds_class_id": self.class1.id,
                f"exam_date_{self.sub_eng.id}": "",
                f"exam_date_{self.sub_urdu.id}": "",
            },
        )
        self.assertEqual(ExamDateSheet.objects.filter(exam=self.exam, class_level=self.class1).count(), 0)
        s1_resp = self.client.get(reverse("student_roll_number_slip_exam", args=[self.s1.id, self.exam.id]))
        self.assertContains(s1_resp, "As per Date Sheet")

    def test_print_exam_datesheet_landscape_modes(self):
        ExamDateSheet.objects.create(
            exam=self.exam,
            class_level=self.class1,
            subject=self.sub_eng,
            exam_date=date(2026, 12, 10),
            exam_time="09:00 AM - 12:00 PM",
        )
        ExamDateSheet.objects.create(
            exam=self.exam,
            class_level=self.class2,
            subject=self.sub_eng,
            exam_date=date(2026, 12, 10),
            exam_time="09:00 AM - 12:00 PM",
        )

        # Single class 1-page landscape
        r_cls = self.client.get(reverse("print_exam_datesheet"), {"exam_id": self.exam.id, "mode": "class", "class_id": self.class1.id})
        self.assertEqual(r_cls.status_code, 200)
        self.assertContains(r_cls, "size: A4 landscape;")
        self.assertContains(r_cls, "EXAMINATION DATE SHEET")
        self.assertContains(r_cls, "Class 1")
        self.assertContains(r_cls, "10 Dec 2026")
        self.assertContains(r_cls, "Thursday")

        # School master matrix landscape
        r_sch = self.client.get(reverse("print_exam_datesheet"), {"exam_id": self.exam.id, "mode": "school", "wing": "all"})
        self.assertEqual(r_sch.status_code, 200)
        self.assertContains(r_sch, "Full School Master Examination Date Sheet")
        self.assertContains(r_sch, "Standard Examination Timing: 09:00 AM - 12:00 PM")

        # All classes individual 1-page-per-class landscape
        r_all = self.client.get(reverse("print_exam_datesheet"), {"exam_id": self.exam.id, "mode": "all_classes"})
        self.assertEqual(r_all.status_code, 200)
        self.assertContains(r_all, "page-break-after-sheet")

    def test_reorder_swap_and_replace_subjects_from_datesheet_and_subject_manage(self):
        sub_math = Subject.objects.create(name="Mathematics", code="Maths", order=3)

        # Reorder Urdu above English, replace Urdu's marks, and add Math at bottom via save_exam_datesheet
        resp = self.client.post(
            reverse("save_exam_datesheet"),
            {
                "exam_id": self.exam.id,
                "ds_class_id": self.class1.id,
                "class_id": str(self.class1.id),
                "row_subject_id": [str(self.sub_urdu.id), str(self.sub_eng.id), str(sub_math.id)],
                "row_total_marks": ["75", "50", "100"],
                "row_exam_date": ["2026-12-10", "2026-12-11", "2026-12-12"],
                "row_exam_time": ["", "", ""],
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        ordered = list(
            ClassSubject.objects.filter(class_level=self.class1).order_by("order").values_list("subject_id", "order", "total_marks")
        )
        self.assertEqual(ordered[0][0], self.sub_urdu.id)
        self.assertEqual(ordered[0][1], 1)
        self.assertEqual(float(ordered[0][2]), 75.0)
        self.assertEqual(ordered[1][0], self.sub_eng.id)
        self.assertEqual(ordered[1][1], 2)
        self.assertEqual(ordered[2][0], sub_math.id)
        self.assertEqual(ordered[2][1], 3)

        # Reorder via subject_manage (move Math to top)
        sm_resp = self.client.post(
            f"{reverse('subject_manage')}?class_id={self.class1.id}",
            {
                "action": "save_class_subjects_order",
                "row_subject_id": [str(sub_math.id), str(self.sub_eng.id), str(self.sub_urdu.id)],
                "row_total_marks": ["100", "50", "75"],
                "row_passing_marks": ["33", "17", "25"],
            },
            follow=True,
        )
        self.assertEqual(sm_resp.status_code, 200)
        reordered = list(
            ClassSubject.objects.filter(class_level=self.class1).order_by("order").values_list("subject_id", flat=True)
        )
        self.assertEqual(reordered, [sub_math.id, self.sub_eng.id, self.sub_urdu.id])
