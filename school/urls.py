from django.urls import path
from . import mobile_views, timetable_views, views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("excel-hub/", views.excel_data_hub, name="excel_data_hub"),
    path("backup/", views.download_db_backup, name="download_db_backup"),
    path("backup/master-excel/", views.download_master_excel_backup, name="download_master_excel_backup"),
    path("backup/restore/", views.restore_full_database, name="restore_full_database"),
    path("backup/api/check-network/", views.api_check_backup_network, name="api_check_backup_network"),
    path("backup/api/run-email-backup/", views.api_run_email_backup, name="api_run_email_backup"),
    path("settings/", views.school_settings, name="school_settings"),
    path("sessions/", views.session_list, name="session_list"),
    path("classes/", views.class_list, name="class_list"),
    path("classes/export-excel/", views.export_classes_excel, name="export_classes_excel"),
    path("classes/download-template/", views.download_class_template, name="download_class_template"),
    path("classes/import-excel/", views.import_classes_excel, name="import_classes_excel"),
    path("sections/add/", views.section_create, name="section_create"),
    path("sections/<int:pk>/update-teacher/", views.section_update_teacher, name="section_update_teacher"),

    # Software License & Subscription Management (Vendor / Developer Portal)
    path("license/expired/", views.license_expired, name="license_expired"),
    path("license/portal/", views.license_developer_portal, name="license_developer_portal"),

    # School & Teacher Timetable Management (Landscape Print & Conflict Detection)
    path("timetable/", timetable_views.timetable_dashboard, name="timetable_dashboard"),
    path("timetable/print/", timetable_views.timetable_print_view, name="timetable_print_view"),
    path("timetable/api/update-cell/", timetable_views.api_update_timetable_cell, name="api_update_timetable_cell"),
    path("timetable/reset-default/", timetable_views.api_reset_default_timetable, name="api_reset_default_timetable"),

    # Mobile Wi-Fi LAN Connect & Mobile Camera Photo Studio
    path("mobile-connect/", mobile_views.mobile_lan_connect, name="mobile_lan_connect"),
    path("mobile-connect/download-apk/", mobile_views.download_mobile_apk, name="download_mobile_apk"),
    path("mobile-photos/", mobile_views.mobile_photo_studio, name="mobile_photo_studio"),
    path("mobile-photos/upload/", mobile_views.api_mobile_upload_photo, name="api_mobile_upload_photo"),
    path("api/mobile/ping/", mobile_views.api_mobile_ping, name="api_mobile_ping"),
]

