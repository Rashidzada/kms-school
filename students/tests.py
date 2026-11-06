from datetime import date
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.urls import reverse

from school.models import AcademicSession, ClassLevel, Section
from students.models import Student, FamilyHousehold
from finance.models import StudentFeeLedger, StudentFeeMonthEntry
from finance.utils import initialize_ledger_months


class StudentUpdateTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            username="admin_test", password="password123", email="admin@test.com"
        )
        self.client = Client()
        self.client.force_login(self.user)

        self.session = AcademicSession.objects.create(
            name="2025-2026",
            start_date=date(2025, 4, 1),
            end_date=date(2026, 3, 31),
            is_active=True,
        )
        self.class_level = ClassLevel.objects.create(name="Class 5", monthly_fee=Decimal("1500.00"))
        self.section = Section.objects.create(name="Section A", class_level=self.class_level)

        self.student = Student.objects.create(
            admission_no="1001",
            admission_date=date(2025, 4, 1),
            full_name="Ahmad Khan",
            father_name="Tariq Khan",
            dob=date(2015, 6, 15),
            gender="Male",
            residence="Qalagay Swat",
            contact_number="03001234567",
            current_class=self.class_level,
            current_section=self.section,
            status="Active",
        )

        # Create ledger with months
        self.ledger = StudentFeeLedger.objects.create(
            student=self.student, academic_session=self.session
        )
        initialize_ledger_months(self.ledger, self.student, self.class_level.monthly_fee)

    def test_update_student_dob_and_name(self):
        """Test updating DOB, full_name, and other fields without error."""
        url = reverse("student_update", kwargs={"pk": self.student.pk})
        post_data = {
            "admission_no": "1001",
            "admission_date": "2025-04-01",
            "full_name": "Ahmad Tariq Khan",
            "father_name": "Tariq Khan",
            "dob": "2016-08-20",  # Changed DOB
            "gender": "Male",
            "residence": "Mingora Swat",
            "contact_number": "03009876543",
            "current_class": self.class_level.pk,
            "current_section": self.section.pk,
            "status": "Active",
            "custom_monthly_fee": "",
            "remarks": "Updated information",
        }
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)  # Redirects to student_detail

        self.student.refresh_from_db()
        self.assertEqual(self.student.full_name, "Ahmad Tariq Khan")
        self.assertEqual(self.student.dob, date(2016, 8, 20))
        self.assertEqual(self.student.contact_number, "03009876543")
        self.assertEqual(self.student.residence, "Mingora Swat")

    def test_update_student_with_custom_fee(self):
        """Test updating student to custom fee and check ledger sync."""
        url = reverse("student_update", kwargs={"pk": self.student.pk})
        post_data = {
            "admission_no": "1001",
            "admission_date": "2025-04-01",
            "full_name": "Ahmad Khan",
            "father_name": "Tariq Khan",
            "dob": "2015-06-15",
            "gender": "Male",
            "current_class": self.class_level.pk,
            "current_section": self.section.pk,
            "status": "Active",
            "custom_monthly_fee": "1200.00",
        }
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)

        self.student.refresh_from_db()
        self.assertEqual(self.student.custom_monthly_fee, Decimal("1200.00"))

        # Verify unpaid entries in ledger got updated
        entry = self.ledger.monthly_entries.first()
        self.assertEqual(entry.monthly_fee, Decimal("1200.00"))

    def test_update_student_status_to_inactive(self):
        """Test updating student status to Inactive."""
        url = reverse("student_update", kwargs={"pk": self.student.pk})
        post_data = {
            "admission_no": "1001",
            "admission_date": "2025-04-01",
            "full_name": "Ahmad Khan",
            "father_name": "Tariq Khan",
            "dob": "2015-06-15",
            "gender": "Male",
            "current_class": self.class_level.pk,
            "current_section": self.section.pk,
            "status": "Inactive",
        }
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)

        self.student.refresh_from_db()
        self.assertEqual(self.student.status, "Inactive")
        self.assertIsNotNone(self.student.inactive_date)
