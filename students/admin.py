from django.contrib import admin
from .models import FamilyHousehold, PromotionHistory, Student


@admin.register(FamilyHousehold)
class FamilyHouseholdAdmin(admin.ModelAdmin):
    list_display = ("family_id", "father_guardian_name", "contact_number")
    search_fields = ("family_id", "father_guardian_name", "contact_number")
    actions = ["delete_selected_safely"]

    @admin.action(description="Delete selected families / households safely")
    def delete_selected_safely(self, request, queryset):
        from django.contrib import messages
        count = queryset.count()
        queryset.delete()
        self.message_user(
            request,
            f"Successfully deleted {count} family/household record(s).",
            messages.SUCCESS,
        )


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        "admission_no",
        "full_name",
        "father_name",
        "current_class",
        "current_section",
        "status",
    )
    list_filter = ("status", "current_class", "current_section", "gender")
    search_fields = ("admission_no", "full_name", "father_name", "contact_number")
    actions = ["delete_selected_safely"]

    def _batch_delete_and_reserial(self, queryset):
        from django.db import transaction
        from school.models import ClassLevel
        from .roll_utils import (
            ensure_class_roll_pattern,
            reserialize_class_students,
            suppress_auto_reserial,
        )

        affected_class_ids = list(
            queryset.filter(status="Active", current_class__isnull=False)
            .values_list("current_class_id", flat=True)
            .distinct()
        )
        affected_classes = list(ClassLevel.objects.filter(id__in=affected_class_ids))
        count = queryset.count()
        reserial_notes = []

        with transaction.atomic():
            with suppress_auto_reserial():
                for cl in affected_classes:
                    if cl.auto_reserial_on_delete:
                        ensure_class_roll_pattern(cl, save=True)
                queryset.delete()
                for cl in affected_classes:
                    if cl.auto_reserial_on_delete:
                        res = reserialize_class_students(cl, order_by="current", save_pattern=False)
                        if res["total_count"] > 0:
                            reserial_notes.append(f"{cl.name}: {res['first_roll']}–{res['last_roll']}")

        return count, reserial_notes

    def delete_queryset(self, request, queryset):
        self._batch_delete_and_reserial(queryset)

    @admin.action(description="Delete selected students (and auto-update class roll serials)")
    def delete_selected_safely(self, request, queryset):
        from django.contrib import messages
        count, reserial_notes = self._batch_delete_and_reserial(queryset)
        msg = f"Successfully deleted {count} student(s) and their associated records."
        if reserial_notes:
            msg += " Auto-updated serials — " + "; ".join(reserial_notes) + "."
        self.message_user(request, msg, messages.SUCCESS)


@admin.register(PromotionHistory)
class PromotionHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "from_class",
        "to_class",
        "from_section",
        "to_section",
        "session",
        "promotion_date",
    )
    list_filter = ("session", "from_class", "to_class")
