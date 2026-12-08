from django.urls import path
from . import views

urlpatterns = [
    # Hub / Dashboard
    path("", views.omr_studio_hub, name="omr_studio_hub"),

    # OMR Bubble Sheet Studio
    path("omr-builder/", views.omr_sheet_builder, name="omr_sheet_builder"),
    path("omr-builder/download-pdf/", views.omr_download_pdf, name="omr_download_pdf"),
    path("omr-builder/download-docx/", views.omr_download_docx, name="omr_download_docx"),
    path("omr-builder/save/", views.omr_save_template, name="omr_save_template"),
    path("omr-builder/delete/<int:pk>/", views.omr_delete_template, name="omr_delete_template"),

    # Paper Builder & Auto-Fit Studio
    path("papers/", views.paper_studio, name="paper_studio"),
    path("papers/create/", views.paper_create, name="paper_create"),
    path("papers/<int:pk>/", views.paper_studio, name="paper_studio_detail"),
    path("papers/<int:pk>/settings/", views.paper_update_settings, name="paper_update_settings"),
    path("papers/<int:pk>/delete/", views.paper_delete, name="paper_delete"),
    path("papers/<int:pk>/portions/add/", views.paper_add_portion, name="paper_add_portion"),
    path("papers/<int:pk>/portions/<int:portion_id>/delete/", views.paper_delete_portion, name="paper_delete_portion"),
    path("papers/<int:pk>/questions/add/", views.paper_add_question, name="paper_add_question"),
    path("papers/<int:pk>/questions/bulk-paste/", views.paper_bulk_paste, name="paper_bulk_paste"),
    path("papers/<int:pk>/questions/pull-bank/", views.paper_pull_from_bank, name="paper_pull_from_bank"),
    path("papers/<int:pk>/questions/shuffle/", views.paper_shuffle_questions, name="paper_shuffle_questions"),
    path("papers/<int:pk>/clone-set/", views.paper_clone_set, name="paper_clone_set"),
    path("papers/<int:pk>/questions/<int:q_id>/action/", views.paper_question_action, name="paper_question_action"),

    # Paper Export Buttons (PDF, DOCX, OMR PDF, OMR DOCX, Combined Paper+OMR PDF, Answer Key)
    path("papers/<int:pk>/download/paper-pdf/", views.paper_download_pdf, name="paper_download_pdf"),
    path("papers/<int:pk>/download/paper-docx/", views.paper_download_docx, name="paper_download_docx"),
    path("papers/<int:pk>/download/omr-pdf/", views.paper_download_omr_pdf, name="paper_download_omr_pdf"),
    path("papers/<int:pk>/download/omr-docx/", views.paper_download_omr_docx, name="paper_download_omr_docx"),
    path("papers/<int:pk>/download/combined-pdf/", views.paper_download_combined_pdf, name="paper_download_combined_pdf"),
    path("papers/<int:pk>/download/answer-key/", views.paper_download_answer_key_pdf, name="paper_download_answer_key_pdf"),
    path("papers/<int:pk>/download/students-pack/", views.paper_download_for_students_pdf, name="paper_download_for_students_pdf"),

    # Question Data Bank
    path("question-bank/", views.question_bank_list, name="question_bank_list"),
    path("question-bank/api/search/", views.api_bank_search, name="api_bank_search"),
    path("question-bank/save/", views.question_bank_save, name="question_bank_save"),
    path("question-bank/bulk-paste/", views.question_bank_bulk_paste, name="question_bank_bulk_paste"),
    path("question-bank/delete/<int:pk>/", views.question_bank_delete, name="question_bank_delete"),
    path("question-bank/seed-starter/", views.question_bank_seed_starter, name="question_bank_seed_starter"),
    path("question-bank/template-excel/", views.question_bank_template_excel, name="question_bank_template_excel"),
    path("question-bank/import/", views.question_bank_import, name="question_bank_import"),
    path("question-bank/export/", views.question_bank_export, name="question_bank_export"),
    path("question-bank/create-paper/", views.question_bank_create_paper, name="question_bank_create_paper"),

    # Entry Test Candidates, Excel Upload, Roll Number Engine & Slips
    path("entry-test/", views.entry_test_manager, name="entry_test_manager"),
    path("entry-test/batch/save/", views.entry_batch_save, name="entry_batch_save"),
    path("entry-test/template-excel/", views.entry_candidates_template_excel, name="entry_candidates_template_excel"),
    path("entry-test/<int:batch_id>/", views.entry_test_manager, name="entry_test_batch"),
    path("entry-test/<int:batch_id>/delete/", views.entry_batch_delete, name="entry_batch_delete"),
    path("entry-test/<int:batch_id>/generate-rolls/", views.entry_batch_generate_rolls, name="entry_batch_generate_rolls"),
    path("entry-test/<int:batch_id>/template-excel/", views.entry_candidates_template_excel, name="entry_candidates_template_excel_batch"),
    path("entry-test/<int:batch_id>/upload-excel/", views.entry_candidates_upload_excel, name="entry_candidates_upload_excel"),
    path("entry-test/<int:batch_id>/pull-school-students/", views.entry_candidates_pull_school_students, name="entry_candidates_pull_school_students"),
    path("entry-test/<int:batch_id>/export-excel/", views.entry_candidates_export_excel, name="entry_candidates_export_excel"),
    path("entry-test/<int:batch_id>/candidate/save/", views.entry_candidate_save, name="entry_candidate_save"),
    path("entry-test/<int:batch_id>/candidate/<int:cand_id>/delete/", views.entry_candidate_delete, name="entry_candidate_delete"),
    path("entry-test/<int:batch_id>/pdf/roll-slips/", views.entry_batch_roll_slips_pdf, name="entry_batch_roll_slips_pdf"),
    path("entry-test/<int:batch_id>/pdf/omr-sheets/", views.entry_batch_omr_sheets_pdf, name="entry_batch_omr_sheets_pdf"),
    path("entry-test/<int:batch_id>/pdf/combined-pack/", views.entry_batch_combined_pack_pdf, name="entry_batch_combined_pack_pdf"),
    path("entry-test/<int:batch_id>/pdf/attendance/", views.entry_batch_attendance_pdf, name="entry_batch_attendance_pdf"),

    # Testing / School Branding Profile
    path("branding/", views.testing_profile_settings, name="testing_profile_settings"),
]
