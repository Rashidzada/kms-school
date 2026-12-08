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


class AutoRollSerialTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            username="roll_admin", password="password123", email="roll@test.com"
        )
        self.client = Client()
        self.client.force_login(self.user)

        self.session = AcademicSession.objects.create(
            name="2025-2026",
            start_date=date(2025, 4, 1),
            end_date=date(2026, 3, 31),
            is_active=True,
        )
        self.class1 = ClassLevel.objects.create(
            name="Class 1",
            level="Primary",
            monthly_fee=Decimal("1000.00"),
            roll_start_number=100,
            auto_reserial_on_delete=True,
        )
        self.sec1 = Section.objects.create(name="A", class_level=self.class1)

        self.nursery = ClassLevel.objects.create(
            name="Nursery",
            level="KG",
            monthly_fee=Decimal("800.00"),
            roll_start_number=1,
            roll_zero_pad=2,
            auto_reserial_on_delete=True,
        )
        self.sec_n = Section.objects.create(name="A", class_level=self.nursery)

    def _make_students(self, class_level, section, rolls, names=None):
        created = []
        for idx, roll in enumerate(rolls):
            name = names[idx] if names else f"Student {roll}"
            created.append(
                Student.objects.create(
                    admission_no=str(roll),
                    full_name=name,
                    father_name=f"Father {roll}",
                    current_class=class_level,
                    current_section=section,
                    status="Active",
                )
            )
        return created

    def test_delete_middle_roll_number_auto_shifts_rest(self):
        """Deleting roll 111 from 100..115 shifts 112..115 -> 111..114 with no gap."""
        students = self._make_students(self.class1, self.sec1, range(100, 116))
        s111 = next(s for s in students if s.admission_no == "111")
        s112 = next(s for s in students if s.admission_no == "112")
        s115 = next(s for s in students if s.admission_no == "115")

        resp = self.client.post(
            reverse("student_delete", kwargs={"pk": s111.pk}),
            {"next": reverse("student_list")},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)

        remaining_rolls = [
            s.admission_no
            for s in sorted(
                Student.objects.filter(current_class=self.class1, status="Active"),
                key=lambda x: int(x.admission_no),
            )
        ]
        self.assertEqual(remaining_rolls, [str(n) for n in range(100, 115)])

        s112.refresh_from_db()
        s115.refresh_from_db()
        self.assertEqual(s112.admission_no, "111")
        self.assertEqual(s115.admission_no, "114")

    def test_delete_first_student_preserves_start_number(self):
        """Deleting the very first student (100) shifts 101..104 -> 100..103."""
        students = self._make_students(self.class1, self.sec1, range(100, 105))
        s100 = students[0]
        s101 = students[1]

        # Test direct ORM delete (signal path, e.g. Django Admin)
        s100.delete()

        s101.refresh_from_db()
        self.assertEqual(s101.admission_no, "100")
        rolls = sorted(
            Student.objects.filter(current_class=self.class1).values_list("admission_no", flat=True),
            key=int,
        )
        self.assertEqual(rolls, ["100", "101", "102", "103"])

    def test_delete_preserves_zero_padding_pattern(self):
        """Deleting '03' from Nursery '01'..'05' keeps 2-digit padding: '01'..'04'."""
        students = self._make_students(self.nursery, self.sec_n, ["01", "02", "03", "04", "05"])
        students[2].delete()

        rolls = list(
            Student.objects.filter(current_class=self.nursery)
            .order_by("admission_no")
            .values_list("admission_no", flat=True)
        )
        self.assertEqual(rolls, ["01", "02", "03", "04"])

    def test_custom_pattern_and_auto_reserial_on_delete(self):
        """Client can set a custom pattern (prefix, start, zero_pad, suffix) and auto-serial follows it."""
        students = self._make_students(
            self.class1,
            self.sec1,
            ["100", "101", "102", "103"],
            names=["Zaid", "Ali", "Bilal", "Hamza"],
        )

        # Apply custom pattern KMS-0500-A sorted alphabetically
        resp = self.client.post(
            reverse("update_class_roll_serial"),
            {
                "class_id": self.class1.id,
                "roll_prefix": "KMS-",
                "roll_start_number": "500",
                "roll_zero_pad": "4",
                "roll_suffix": "-A",
                "order_by": "name",
                "auto_reserial_on_delete": "1",
                "next": reverse("student_list"),
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)

        ordered = list(
            Student.objects.filter(current_class=self.class1)
            .order_by("admission_no")
            .values_list("admission_no", "full_name")
        )
        self.assertEqual(
            ordered,
            [
                ("KMS-0500-A", "Ali"),
                ("KMS-0501-A", "Bilal"),
                ("KMS-0502-A", "Hamza"),
                ("KMS-0503-A", "Zaid"),
            ],
        )

        # Delete Bilal (KMS-0501-A) -> Hamza becomes KMS-0501-A, Zaid becomes KMS-0502-A
        bilal = Student.objects.get(full_name="Bilal")
        bilal.delete()

        after_delete = list(
            Student.objects.filter(current_class=self.class1)
            .order_by("admission_no")
            .values_list("admission_no", "full_name")
        )
        self.assertEqual(
            after_delete,
            [
                ("KMS-0500-A", "Ali"),
                ("KMS-0501-A", "Hamza"),
                ("KMS-0502-A", "Zaid"),
            ],
        )

        # New admission with blank admission_no automatically gets KMS-0503-A
        new_stu = Student.objects.create(
            admission_no="",
            full_name="Usman",
            father_name="Khan",
            current_class=self.class1,
            current_section=self.sec1,
            status="Active",
        )
        self.assertEqual(new_stu.admission_no, "KMS-0503-A")

    def test_bulk_delete_auto_reserializes_multiple_classes(self):
        c1_students = self._make_students(self.class1, self.sec1, range(100, 106))
        n_students = self._make_students(self.nursery, self.sec_n, ["01", "02", "03", "04"])

        resp = self.client.post(
            reverse("student_bulk_delete"),
            {
                "student_ids": [c1_students[1].id, c1_students[3].id, n_students[1].id],
                "next": reverse("student_list"),
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)

        c1_rolls = sorted(
            Student.objects.filter(current_class=self.class1).values_list("admission_no", flat=True),
            key=int,
        )
        n_rolls = sorted(
            Student.objects.filter(current_class=self.nursery).values_list("admission_no", flat=True)
        )
        self.assertEqual(c1_rolls, ["100", "101", "102", "103"])
        self.assertEqual(n_rolls, ["01", "02", "03"])

    def test_disable_auto_reserial_option(self):
        """When auto_reserial_on_delete is toggled OFF, deleting does not re-number automatically."""
        students = self._make_students(self.class1, self.sec1, range(100, 104))
        self.client.post(
            reverse("update_class_roll_serial"),
            {
                "class_id": self.class1.id,
                "roll_prefix": "",
                "roll_start_number": "100",
                "roll_zero_pad": "0",
                "roll_suffix": "",
                "order_by": "current",
                # auto_reserial_on_delete omitted -> OFF
                "next": reverse("student_list"),
            },
        )
        self.class1.refresh_from_db()
        self.assertFalse(self.class1.auto_reserial_on_delete)

        students[1].delete()  # delete 101
        rolls = sorted(
            Student.objects.filter(current_class=self.class1).values_list("admission_no", flat=True),
            key=int,
        )
        self.assertEqual(rolls, ["100", "102", "103"])

    def test_pages_render_with_roll_serial_ui(self):
        self._make_students(self.class1, self.sec1, range(100, 103))
        for url in [reverse("student_list"), reverse("class_list"), reverse("roll_number_slips")]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, "roll_start_number")

    def test_admin_delete_actions_auto_reserial_without_integrity_error(self):
        """Deleting from /admin/students/student/ (both actions) re-serializes cleanly."""
        students = self._make_students(self.nursery, self.sec_n, [f"{i:02d}" for i in range(1, 20)])
        admin_url = reverse("admin:students_student_changelist")

        # Action 1: custom delete_selected_safely on roll 13
        s13 = next(s for s in students if s.admission_no == "13")
        resp = self.client.post(
            admin_url,
            {
                "action": "delete_selected_safely",
                "_selected_action": [str(s13.pk)],
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        rolls = sorted(
            Student.objects.filter(current_class=self.nursery).values_list("admission_no", flat=True),
            key=int,
        )
        self.assertEqual(rolls, [f"{i:02d}" for i in range(1, 19)])

        # Action 2: built-in Django delete_selected (post=yes) on roll 05 and 10
        s05 = Student.objects.get(current_class=self.nursery, admission_no="05")
        s10 = Student.objects.get(current_class=self.nursery, admission_no="10")
        resp2 = self.client.post(
            admin_url,
            {
                "action": "delete_selected",
                "_selected_action": [str(s05.pk), str(s10.pk)],
                "post": "yes",
            },
            follow=True,
        )
        self.assertEqual(resp2.status_code, 200)
        rolls2 = sorted(
            Student.objects.filter(current_class=self.nursery).values_list("admission_no", flat=True),
            key=int,
        )
        self.assertEqual(rolls2, [f"{i:02d}" for i in range(1, 17)])
