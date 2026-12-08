from django.db.models.signals import post_delete, pre_delete
from django.dispatch import receiver

from school.models import ClassLevel
from .models import Student
from .roll_utils import (
    ensure_class_roll_pattern,
    is_auto_reserial_suppressed,
    reserialize_class_students,
)


@receiver(pre_delete, sender=Student)
def capture_class_pattern_before_student_delete(sender, instance, **kwargs):
    """
    Before deleting an Active student, capture and persist the class's starting serial pattern
    if not already configured, so deleting the very first student still preserves the start number.
    """
    if is_auto_reserial_suppressed():
        return
    if instance.status != "Active" or not instance.current_class_id:
        return
    class_level = ClassLevel.objects.filter(pk=instance.current_class_id).first()
    if class_level and class_level.auto_reserial_on_delete and class_level.roll_start_number is None:
        ensure_class_roll_pattern(class_level, save=True)


@receiver(post_delete, sender=Student)
def auto_reserial_class_after_student_delete(sender, instance, **kwargs):
    """
    Whenever an Active student is deleted from anywhere in the portal (or admin),
    automatically re-serialize the remaining Active students in that student's class
    so there are zero gaps in the roll number sequence.
    """
    if is_auto_reserial_suppressed():
        return
    if instance.status != "Active" or not instance.current_class_id:
        return
    class_level = ClassLevel.objects.filter(pk=instance.current_class_id).first()
    if class_level and class_level.auto_reserial_on_delete:
        reserialize_class_students(class_level, order_by="current", save_pattern=False)
