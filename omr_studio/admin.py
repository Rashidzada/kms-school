from django.contrib import admin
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


@admin.register(TestingProfile)
class TestingProfileAdmin(admin.ModelAdmin):
    list_display = ("organization_name", "subtitle", "accent_color", "use_school_defaults", "updated_at")


@admin.register(QuestionBankItem)
class QuestionBankItemAdmin(admin.ModelAdmin):
    list_display = ("id", "subject_label", "class_label", "portion_topic", "question_type", "difficulty", "correct_answer", "marks")
    list_filter = ("subject", "class_level", "question_type", "difficulty", "is_active")
    search_fields = ("statement", "portion_topic", "custom_subject", "option_a", "option_b")


@admin.register(OMRSheetTemplate)
class OMRSheetTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "class_label", "subject_label", "num_questions", "bubble_option_mode", "paper_size", "updated_at")
    list_filter = ("paper_size", "bubble_option_mode", "class_level")


class PaperPortionInline(admin.TabularInline):
    model = PaperPortion
    extra = 0


class PaperQuestionInline(admin.TabularInline):
    model = PaperQuestion
    extra = 0


@admin.register(QuestionPaper)
class QuestionPaperAdmin(admin.ModelAdmin):
    list_display = ("title", "class_label", "subject_label", "paper_set", "question_count", "is_entry_test", "updated_at")
    list_filter = ("class_level", "is_entry_test", "paper_set")
    inlines = [PaperPortionInline, PaperQuestionInline]


class EntryTestCandidateInline(admin.TabularInline):
    model = EntryTestCandidate
    extra = 0
    fields = ("roll_number", "full_name", "father_name", "applying_class", "paper_set", "room_hall", "seat_no", "status")


@admin.register(EntryTestBatch)
class EntryTestBatchAdmin(admin.ModelAdmin):
    list_display = ("name", "batch_type", "class_label", "test_date", "roll_mode", "roll_digit_length", "candidate_count", "is_active")
    list_filter = ("batch_type", "roll_mode", "target_class", "is_active")
    inlines = [EntryTestCandidateInline]


@admin.register(EntryTestCandidate)
class EntryTestCandidateAdmin(admin.ModelAdmin):
    list_display = ("roll_number", "full_name", "father_name", "source_type", "class_label", "batch", "paper_set", "room_hall", "seat_no", "status")
    list_filter = ("source_type", "batch", "applying_class", "paper_set", "room_hall", "status")
    search_fields = ("roll_number", "full_name", "father_name", "b_form_cnic", "phone")
