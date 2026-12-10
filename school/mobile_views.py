import base64
import io
import os
import socket
import subprocess

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import ClassLevel, SchoolSetting


def _generate_qr_base64(data: str) -> str:
    """Return a crisp base64-encoded PNG QR code for the given string."""
    try:
        import qrcode

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=3,
        )
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0f2442", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("ascii")
    except Exception:
        return ""


def get_local_lan_ips():
    """
    Detect active local IPv4 addresses on this machine, preferring Wi-Fi adapters first
    so mobile phones on the same Wi-Fi LAN connect effortlessly.
    Returns list of dicts: [{"ip": "192.168.100.7", "label": "Wi-Fi", "primary": True}, ...]
    """
    results = []
    seen = set()

    # 1. Windows PowerShell adapter detection (accurately identifies Wi-Fi vs Ethernet)
    if os.name == "nt":
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                (
                    "Get-NetIPAddress -AddressFamily IPv4 | "
                    "Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | "
                    "ForEach-Object { \"$($_.InterfaceAlias)|$($_.IPAddress)\" }"
                ),
            ]
            out = subprocess.check_output(cmd, text=True, timeout=3, stderr=subprocess.DEVNULL)
            for line in out.splitlines():
                if "|" not in line:
                    continue
                alias, ip = [p.strip() for p in line.split("|", 1)]
                if not ip or ip in seen or ip.startswith("127.") or ip.startswith("169.254."):
                    continue
                # Skip virtual adapters (WSL, Hyper-V, VirtualBox, Docker)
                lower_alias = alias.lower()
                if any(v in lower_alias for v in ("vethernet", "wsl", "virtual", "vmware", "loopback", "docker")):
                    continue
                seen.add(ip)
                is_wifi = any(w in lower_alias for w in ("wi-fi", "wifi", "wireless", "wlan"))
                results.append({"ip": ip, "label": alias, "is_wifi": is_wifi})
        except Exception:
            pass

    # 2. Cross-platform UDP route probe fallback
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.3)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and ip not in seen and not ip.startswith("127.") and not ip.startswith("169.254."):
            seen.add(ip)
            results.append({"ip": ip, "label": "Primary Network", "is_wifi": True})
    except Exception:
        pass

    # 3. Hostname addrinfo fallback
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and ip not in seen and not ip.startswith("127.") and not ip.startswith("169.254."):
                seen.add(ip)
                results.append({"ip": ip, "label": "Local Network", "is_wifi": False})
    except Exception:
        pass

    # Sort Wi-Fi interfaces first
    results.sort(key=lambda item: (0 if item["is_wifi"] else 1, item["label"]))
    for idx, item in enumerate(results):
        item["primary"] = idx == 0
    return results


def _find_mobile_apk_path():
    """Return absolute path to the built Android APK if present."""
    candidates = [
        os.path.join(settings.BASE_DIR, "Mobile_App_Android", "School_Management_SMS.apk"),
        os.path.join(settings.BASE_DIR, "kms_mobile_app", "release", "School_Management_SMS.apk"),
        os.path.join(settings.BASE_DIR, "kms_mobile_app", "release", "KMS_Mobile_App.apk"),
        os.path.join(
            settings.BASE_DIR,
            "kms_mobile_app",
            "build",
            "app",
            "outputs",
            "flutter-apk",
            "app-release.apk",
        ),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def api_mobile_ping(request):
    """
    Lightweight discovery & health-check endpoint used by the KMS Android Flutter App
    to verify connectivity and auto-find the School PC on the same Wi-Fi LAN.
    """
    school_setting = SchoolSetting.objects.first()
    port = request.get_port() or "8000"
    ips = get_local_lan_ips()
    lan_urls = [f"http://{item['ip']}:{port}" for item in ips]

    resp = JsonResponse(
        {
            "status": "ok",
            "app": "kms_school_management",
            "school_name": school_setting.name if school_setting else "KMS School Management System",
            "short_name": school_setting.short_name if school_setting else "KMS",
            "tagline": school_setting.tagline if school_setting else "",
            "lan_urls": lan_urls,
            "photo_studio_path": "/mobile-photos/",
            "server_time": timezone.localtime(timezone.now()).isoformat(),
        }
    )
    resp["Access-Control-Allow-Origin"] = "*"
    return resp


def download_mobile_apk(request):
    """Serve the ready-to-install School Management System (SMS) Android APK over Wi-Fi LAN."""
    apk_path = _find_mobile_apk_path()
    if not apk_path:
        raise Http404("Android APK not built yet.")
    return FileResponse(
        open(apk_path, "rb"),
        as_attachment=True,
        filename="School_Management_SMS.apk",
        content_type="application/vnd.android.package-archive",
    )


@login_required
def mobile_lan_connect(request):
    """
    Mobile Wi-Fi LAN Connection Hub:
    Displays the PC's Wi-Fi URL, scannable QR code, Android APK direct download over Wi-Fi,
    and quick link to the Mobile Camera Photo Studio.
    """
    port = request.get_port() or "8000"
    lan_ips = get_local_lan_ips()
    for item in lan_ips:
        item["url"] = f"http://{item['ip']}:{port}/"
        item["photo_url"] = f"http://{item['ip']}:{port}/mobile-photos/"

    primary_url = lan_ips[0]["url"] if lan_ips else f"http://127.0.0.1:{port}/"
    portal_qr = _generate_qr_base64(primary_url)

    apk_path = _find_mobile_apk_path()
    apk_available = apk_path is not None
    apk_size_mb = round(os.path.getsize(apk_path) / (1024 * 1024), 2) if apk_available else 0
    apk_download_url = (
        f"http://{lan_ips[0]['ip']}:{port}/mobile-connect/download-apk/"
        if lan_ips
        else f"http://127.0.0.1:{port}/mobile-connect/download-apk/"
    )
    apk_qr = _generate_qr_base64(apk_download_url) if apk_available else ""

    return render(
        request,
        "school/mobile_connect.html",
        {
            "lan_ips": lan_ips,
            "primary_url": primary_url,
            "portal_qr": portal_qr,
            "apk_available": apk_available,
            "apk_size_mb": apk_size_mb,
            "apk_download_url": apk_download_url,
            "apk_qr": apk_qr,
            "port": port,
        },
    )


@login_required
def mobile_photo_studio(request):
    """
    Touch-friendly Mobile Photo Capture & Upload Studio:
    Allows the owner/staff on a mobile phone (via Flutter App or mobile browser) to
    search Students or Teachers, snap photos with the mobile camera or pick from files,
    and save them straight into the Django database & media folder.
    """
    from students.models import Student
    from teachers.models import Teacher

    tab = request.GET.get("tab", "students").strip().lower()
    if tab not in ("students", "teachers", "school"):
        tab = "students"

    q = request.GET.get("q", "").strip()
    class_id = request.GET.get("class_id", "").strip()
    missing_only = request.GET.get("missing_only", "") == "1"

    total_students = Student.objects.filter(status="Active").count()
    students_with_photo = (
        Student.objects.filter(status="Active")
        .exclude(profile_picture="")
        .exclude(profile_picture__isnull=True)
        .count()
    )
    total_teachers = Teacher.objects.filter(status="Active").count()
    teachers_with_photo = (
        Teacher.objects.filter(status="Active")
        .exclude(profile_picture="")
        .exclude(profile_picture__isnull=True)
        .count()
    )

    classes = ClassLevel.objects.all().order_by("id")
    page_obj = None

    if tab == "students":
        qs = (
            Student.objects.filter(status="Active")
            .select_related("current_class", "current_section")
            .order_by("current_class__id", "admission_no", "full_name")
        )
        if class_id.isdigit():
            qs = qs.filter(current_class_id=int(class_id))
        if q:
            qs = qs.filter(
                Q(full_name__icontains=q)
                | Q(admission_no__icontains=q)
                | Q(father_name__icontains=q)
                | Q(contact_number__icontains=q)
            )
        if missing_only:
            qs = qs.filter(Q(profile_picture="") | Q(profile_picture__isnull=True))
        paginator = Paginator(qs, 40)
        page_obj = paginator.get_page(request.GET.get("page"))

    elif tab == "teachers":
        qs = Teacher.objects.filter(status="Active").order_by("teacher_id", "full_name")
        if q:
            qs = qs.filter(
                Q(full_name__icontains=q)
                | Q(teacher_id__icontains=q)
                | Q(designation__icontains=q)
                | Q(contact_number__icontains=q)
            )
        if missing_only:
            qs = qs.filter(Q(profile_picture="") | Q(profile_picture__isnull=True))
        paginator = Paginator(qs, 40)
        page_obj = paginator.get_page(request.GET.get("page"))

    school_setting = SchoolSetting.objects.first()

    return render(
        request,
        "school/mobile_photo_studio.html",
        {
            "tab": tab,
            "q": q,
            "class_id": class_id,
            "missing_only": missing_only,
            "classes": classes,
            "page_obj": page_obj,
            "school_setting": school_setting,
            "total_students": total_students,
            "students_with_photo": students_with_photo,
            "total_teachers": total_teachers,
            "teachers_with_photo": teachers_with_photo,
        },
    )


def _optimize_uploaded_image(uploaded_file, max_side=1200):
    """
    Validate, auto-rotate using EXIF orientation (critical for mobile cameras),
    resize large photos cleanly, and return optimized JPEG bytes.
    """
    from PIL import Image, ImageOps

    uploaded_file.seek(0)
    with Image.open(uploaded_file) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")

        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=88, optimize=True)
        return out.getvalue()


@login_required
@require_POST
def api_mobile_upload_photo(request):
    """
    Save a photo taken from mobile camera or uploaded from mobile gallery/files
    directly into the normal Student / Teacher / SchoolSetting model and media folder.
    """
    from students.models import Student
    from teachers.models import Teacher

    entity_type = request.POST.get("entity_type", "").strip().lower()
    entity_id = request.POST.get("entity_id", "").strip()
    uploaded = request.FILES.get("photo")

    if not uploaded:
        return JsonResponse({"success": False, "error": "No photo file received."}, status=400)

    try:
        image_bytes = _optimize_uploaded_image(uploaded)
    except Exception as exc:
        return JsonResponse(
            {"success": False, "error": f"Invalid image file: {exc}"}, status=400
        )

    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")

    if entity_type == "student":
        student = get_object_or_404(Student, pk=entity_id)
        safe_roll = "".join(ch for ch in (student.admission_no or str(student.pk)) if ch.isalnum() or ch in ("-", "_"))
        filename = f"student_{safe_roll}_{timestamp}.jpg"
        student.profile_picture.save(filename, ContentFile(image_bytes), save=True)
        return JsonResponse(
            {
                "success": True,
                "photo_url": student.profile_picture.url,
                "name": student.full_name,
                "message": f"Photo saved for student {student.full_name}.",
            }
        )

    if entity_type == "teacher":
        teacher = get_object_or_404(Teacher, pk=entity_id)
        safe_id = "".join(ch for ch in (teacher.teacher_id or str(teacher.pk)) if ch.isalnum() or ch in ("-", "_"))
        filename = f"teacher_{safe_id}_{timestamp}.jpg"
        teacher.profile_picture.save(filename, ContentFile(image_bytes), save=True)
        return JsonResponse(
            {
                "success": True,
                "photo_url": teacher.profile_picture.url,
                "name": teacher.full_name,
                "message": f"Photo saved for teacher {teacher.full_name}.",
            }
        )

    if entity_type == "school_logo":
        school_setting = SchoolSetting.objects.first()
        if not school_setting:
            school_setting = SchoolSetting.objects.create(name="School Management System")
        filename = f"school_logo_{timestamp}.jpg"
        school_setting.logo.save(filename, ContentFile(image_bytes), save=True)
        return JsonResponse(
            {
                "success": True,
                "photo_url": school_setting.logo.url,
                "name": school_setting.name,
                "message": "School logo updated successfully.",
            }
        )

    return JsonResponse({"success": False, "error": "Unknown entity type."}, status=400)
