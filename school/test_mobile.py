import io
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from school.models import AcademicSession, ClassLevel, SchoolSetting, Section
from students.models import Student
from teachers.models import Teacher


def _make_test_jpeg_bytes(color=(30, 120, 210)):
    img = Image.new("RGB", (400, 400), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class MobileLanAndPhotoStudioTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_superuser("testadmin", "admin@kms.local", "pass12345")
        SchoolSetting.objects.create(name="Kohisar Model School & College", short_name="KMS")
        AcademicSession.objects.create(
            name="2026-2027",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
            is_active=True,
        )
        self.cls = ClassLevel.objects.create(name="Class 10", monthly_fee=2500)
        self.sec = Section.objects.create(name="A", class_level=self.cls)
        self.student = Student.objects.create(
            full_name="Ali Khan",
            father_name="Tariq Khan",
            current_class=self.cls,
            current_section=self.sec,
            status="Active",
        )
        self.teacher = Teacher.objects.create(
            full_name="Ustad Ahmed",
            designation="Senior Teacher",
            status="Active",
        )

    def test_mobile_ping_endpoint_public(self):
        resp = self.client.get(reverse("api_mobile_ping"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["app"], "kms_school_management")
        self.assertIn("Kohisar", data["school_name"])

    def test_mobile_connect_and_photo_studio_pages(self):
        self.client.force_login(self.user)
        resp_connect = self.client.get(reverse("mobile_lan_connect"))
        self.assertEqual(resp_connect.status_code, 200)
        self.assertContains(resp_connect, "Mobile Wi-Fi LAN Connect")

        resp_students = self.client.get(reverse("mobile_photo_studio") + "?tab=students")
        self.assertEqual(resp_students.status_code, 200)
        self.assertContains(resp_students, "Ali Khan")

        resp_teachers = self.client.get(reverse("mobile_photo_studio") + "?tab=teachers")
        self.assertEqual(resp_teachers.status_code, 200)
        self.assertContains(resp_teachers, "Ustad Ahmed")

    def test_mobile_photo_upload_saves_student_and_teacher(self):
        self.client.force_login(self.user)

        student_file = SimpleUploadedFile(
            "camera_student.jpg", _make_test_jpeg_bytes((20, 90, 180)), content_type="image/jpeg"
        )
        resp_s = self.client.post(
            reverse("api_mobile_upload_photo"),
            {
                "entity_type": "student",
                "entity_id": str(self.student.pk),
                "photo": student_file,
            },
        )
        self.assertEqual(resp_s.status_code, 200)
        self.assertTrue(resp_s.json()["success"])
        self.student.refresh_from_db()
        self.assertTrue(bool(self.student.profile_picture))
        self.student.profile_picture.delete(save=False)

        teacher_file = SimpleUploadedFile(
            "camera_teacher.jpg", _make_test_jpeg_bytes((15, 160, 90)), content_type="image/jpeg"
        )
        resp_t = self.client.post(
            reverse("api_mobile_upload_photo"),
            {
                "entity_type": "teacher",
                "entity_id": str(self.teacher.pk),
                "photo": teacher_file,
            },
        )
        self.assertEqual(resp_t.status_code, 200)
        self.assertTrue(resp_t.json()["success"])
        self.teacher.refresh_from_db()
        self.assertTrue(bool(self.teacher.profile_picture))
        self.teacher.profile_picture.delete(save=False)
