import json
import os
import uuid
import mimetypes
from datetime import datetime

import cv2
from django.utils.timezone import localtime
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import DetectionResult
from .utils import detect_image, detect_video, get_gemini_analysis


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def _save_upload(file) -> str:
    temp_dir = os.path.join(settings.MEDIA_ROOT, "temp")
    os.makedirs(temp_dir, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:8]}_{file.name.replace(' ', '_')}"
    path = os.path.join(temp_dir, safe_name)
    with open(path, "wb+") as f:
        for chunk in file.chunks():
            f.write(chunk)
    return path


def _ensure_results_dir() -> str:
    results_dir = os.path.join(settings.MEDIA_ROOT, "results")
    os.makedirs(results_dir, exist_ok=True)
    return results_dir


def _build_detection_result(request, file, output_relative: str,
                             file_type: str, all_logs: list) -> DetectionResult:
    analysis      = get_gemini_analysis(all_logs)
    total_objects = len(all_logs)
    total_errors  = sum(1 for x in all_logs if x["ml"] != "tot")
    final_status  = "FAIL" if total_errors > 0 else "PASS"
    best_log      = all_logs[0] if all_logs else {}

    return DetectionResult.objects.create(
        user           = request.user,
        original_file  = file,
        processed_file = output_relative,
        file_type      = file_type,
        label_yolo     = best_log.get("yolo",       "none"),
        label_ml       = best_log.get("ml",          "none"),
        confidence     = best_log.get("confidence",  0),
        total_objects  = total_objects,
        total_errors   = total_errors,
        final_status   = final_status,
        gemini_result  = analysis,
    )


# ─────────────────────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────────────────────
def register_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        messages.success(request, "Registration successful!")
        return redirect("home")
    return render(request, "core/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    next_url = request.GET.get("next") or request.POST.get("next")
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = authenticate(
            username=form.cleaned_data["username"],
            password=form.cleaned_data["password"],
        )
        if user:
            login(request, user)
            return redirect(next_url if next_url and next_url != "None" else "home")
        messages.error(request, "Invalid username or password.")
    return render(request, "core/login.html", {"form": form, "next_url": next_url})


def logout_view(request):
    logout(request)
    return redirect("login")


# ─────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────
@login_required
def home(request):
    history = DetectionResult.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "core/home.html", {
        "history":    history[:20],
        "total_scan": history.count(),
        "total_fail": history.filter(final_status="FAIL").count(),
        "total_pass": history.filter(final_status="PASS").count(),
    })


# ─────────────────────────────────────────────────────────────
# AI DETECT – page
# ─────────────────────────────────────────────────────────────
@login_required
def ai_detect_page(request):
    return render(request, "core/ai_detect.html")


# ─────────────────────────────────────────────────────────────
# AI DETECT – IMAGE API
# ─────────────────────────────────────────────────────────────
@login_required
@require_POST
def ai_detect_image_api(request):
    file = request.FILES.get("file")
    if not file:
        return JsonResponse({"status": "error", "message": "Please attach an image file."}, status=400)

    mime_type, _ = mimetypes.guess_type(file.name)
    if not (mime_type and mime_type.startswith("image")):
        return JsonResponse({"status": "error", "message": "File is not an image."}, status=400)

    temp_path   = _save_upload(file)
    results_dir = _ensure_results_dir()
    base_name   = os.path.splitext(os.path.basename(temp_path))[0]
    output_name = f"detected_{base_name}.jpg"
    output_full = os.path.join(results_dir, output_name)
    output_rel  = f"results/{output_name}"

    try:
        all_logs = detect_image(temp_path, output_full)
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=500)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    result = _build_detection_result(request, file, output_rel, "image", all_logs)

    return JsonResponse({
        "status":        "success",
        "file_url":      result.processed_file.url,
        "analysis":      result.gemini_result,
        "is_video":      False,
        "final_status":  result.final_status,
        "total_objects": result.total_objects,
        "total_errors":  result.total_errors,
    })


# ─────────────────────────────────────────────────────────────
# AI DETECT – VIDEO API
# ─────────────────────────────────────────────────────────────
@login_required
@require_POST
def ai_detect_video_api(request):
    file = request.FILES.get("file")
    if not file:
        return JsonResponse({"status": "error", "message": "Please attach a video file."}, status=400)

    mime_type, _ = mimetypes.guess_type(file.name)
    if not (mime_type and mime_type.startswith("video")):
        return JsonResponse({"status": "error", "message": "File is not a video."}, status=400)

    try:
        sample_every = max(1, int(request.POST.get("sample_every", 1)))
    except (ValueError, TypeError):
        sample_every = 1

    temp_path   = _save_upload(file)
    results_dir = _ensure_results_dir()
    base_name   = os.path.splitext(os.path.basename(temp_path))[0]
    output_name = f"detected_{base_name}.webm"
    output_full = os.path.join(results_dir, output_name)
    output_rel  = f"results/{output_name}"

    try:
        all_logs = detect_video(temp_path, output_full, sample_every=sample_every)
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=500)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    result = _build_detection_result(request, file, output_rel, "video", all_logs)

    return JsonResponse({
        "status":        "success",
        "file_url":      result.processed_file.url,
        "analysis":      result.gemini_result,
        "is_video":      True,
        "final_status":  result.final_status,
        "total_objects": result.total_objects,
        "total_errors":  result.total_errors,
        "total_frames":  max((log.get("frame", 0) for log in all_logs), default=0) + 1,
    })


# ─────────────────────────────────────────────────────────────
# AI DETECT – UNIFIED API
# ─────────────────────────────────────────────────────────────
@login_required
@require_POST
def ai_detect_api(request):
    file = request.FILES.get("file")
    if not file:
        return JsonResponse({"status": "error", "message": "Please attach a file."}, status=400)

    mime_type, _ = mimetypes.guess_type(file.name)
    if mime_type and mime_type.startswith("video"):
        return ai_detect_video_api(request)
    return ai_detect_image_api(request)


# ─────────────────────────────────────────────────────────────
# EXPORT EXCEL
# ─────────────────────────────────────────────────────────────
@login_required
@require_POST
def export_excel_api(request):
    """
    POST /api/export-excel/
    Body JSON: { "ids": ["1", "2", ...] }
    Trả về file .xlsx chứa dữ liệu các DetectionResult được chọn.
    """
    try:
        payload = json.loads(request.body)
        ids     = payload.get("ids", [])
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({"status": "error", "message": "Invalid JSON body."}, status=400)

    if not ids:
        return JsonResponse({"status": "error", "message": "ID list is empty."}, status=400)

    records = DetectionResult.objects.filter(
        id__in=ids,
        user=request.user,
    ).order_by("created_at")

    if not records.exists():
        return JsonResponse({"status": "error", "message": "No matching records found."}, status=404)

    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        from io import BytesIO

        wb  = openpyxl.Workbook()
        ws  = wb.active
        ws.title = "QA Detail"

        # ── Style helpers ──────────────────────────────────────────────
        ORANGE      = "E67E22"
        DARK        = "2C2C2C"
        GREEN_TEXT  = "27AE60"
        RED_TEXT    = "E74C3C"
        GREEN_BG    = "E8FFF0"
        RED_BG      = "FFF0F0"
        GREY_BG     = "F5F5F5"
        WHITE       = "FFFFFF"

        thin = Side(style="thin", color="CCCCCC")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        def hdr_font(size=11):
            return Font(name="Arial", bold=True, color=WHITE, size=size)

        def body_font(bold=False, color="333333", size=10):
            return Font(name="Arial", bold=bold, color=color, size=size)

        def fill(hex_color):
            return PatternFill(patternType="solid", fgColor=hex_color)

        def align(h="center", wrap=False):
            return Alignment(horizontal=h, vertical="center", wrap_text=wrap)

        def apply_border(cell):
            cell.border = border

        # ── Title block (rows 1-3) ─────────────────────────────────────
        now = datetime.now()
        TOTAL_COLS = 10

        ws.merge_cells(f"A1:{get_column_letter(TOTAL_COLS)}1")
        t = ws["A1"]
        t.value     = "NGA RUBBER AI — Quality Assurance Inspection Report"
        t.font      = Font(name="Arial", bold=True, size=16, color=ORANGE)
        t.alignment = align("center")
        t.fill      = fill("1A1A1A")
        ws.row_dimensions[1].height = 32

        ws.merge_cells(f"A2:{get_column_letter(TOTAL_COLS)}2")
        s = ws["A2"]
        s.value     = (
            f"Generated: {now.strftime('%H:%M:%S  %d/%m/%Y')}   |   "
            f"User: {request.user.username}   |   "
            f"Records exported: {records.count()}"
        )
        s.font      = Font(name="Arial", italic=True, size=10, color="AAAAAA")
        s.alignment = align("center")
        s.fill      = fill("111111")
        ws.row_dimensions[2].height = 18

        ws.merge_cells(f"A3:{get_column_letter(TOTAL_COLS)}3")
        ws.row_dimensions[3].height = 8

        # ── Column headers (row 4) ─────────────────────────────────────
        headers = [
            ("Product ID",      10),
            ("Format",           9),
            ("QA Result",       12),
            ("YOLO Label",      18),
            ("ML Label",        18),
            ("Confidence (%)",  16),
            ("Objects",         10),
            ("Defects",         10),
            ("Defect Rate (%)", 16),
            ("Scan Time",       22),
        ]

        for col_i, (label, width) in enumerate(headers, start=1):
            cell = ws.cell(row=4, column=col_i, value=label)
            cell.font      = hdr_font()
            cell.fill      = fill(DARK)
            cell.alignment = align("center")
            cell.border    = border
            ws.column_dimensions[get_column_letter(col_i)].width = width

        ws.row_dimensions[4].height = 22

        # ── Data rows ─────────────────────────────────────────────────
        for row_i, rec in enumerate(records, start=5):
            is_pass    = rec.final_status == "PASS"
            row_bg     = GREEN_BG if is_pass else RED_BG
            status_clr = GREEN_TEXT if is_pass else RED_TEXT

            row_data = [
                f"#{rec.product_id}",
                rec.file_type.upper(),
                rec.final_status,
                rec.label_yolo,
                rec.label_ml,
                rec.confidence,
                rec.total_objects,
                rec.total_errors,
                rec.defect_rate,
                localtime(rec.created_at).strftime("%H:%M:%S  %d/%m/%Y"),
            ]

            for col_i, val in enumerate(row_data, start=1):
                cell = ws.cell(row=row_i, column=col_i, value=val)
                cell.fill      = fill(row_bg)
                cell.border    = border
                cell.alignment = align("center")

                if col_i == 1:
                    cell.font = body_font(bold=True, color=ORANGE)
                elif col_i == 3:
                    cell.font = body_font(bold=True, color=status_clr)
                else:
                    cell.font = body_font()

            ws.row_dimensions[row_i].height = 18

        # ── Freeze panes below header ──────────────────────────────────
        ws.freeze_panes = "A5"

        # ── Auto-filter on header row ──────────────────────────────────
        ws.auto_filter.ref = f"A4:{get_column_letter(TOTAL_COLS)}{4 + records.count()}"

        # ════════════════════════════════════════════════════════════════
        # SHEET 2 — SUMMARY
        # ════════════════════════════════════════════════════════════════
        ws2 = wb.create_sheet("Summary")

        total_pass = sum(1 for r in records if r.final_status == "PASS")
        total_fail = sum(1 for r in records if r.final_status == "FAIL")
        total_obj  = sum(r.total_objects for r in records)
        total_err  = sum(r.total_errors  for r in records)
        defect_pct = round(total_err / total_obj * 100, 2) if total_obj else 0

        # Title
        ws2.merge_cells("A1:B1")
        t2 = ws2["A1"]
        t2.value     = "QA Summary"
        t2.font      = Font(name="Arial", bold=True, size=14, color=ORANGE)
        t2.alignment = align("center")
        t2.fill      = fill("1A1A1A")
        ws2.row_dimensions[1].height = 28

        # Header
        for col_i, label in enumerate(["Metric", "Value"], start=1):
            c = ws2.cell(row=2, column=col_i, value=label)
            c.font      = hdr_font()
            c.fill      = fill(ORANGE)
            c.alignment = align("center")
            c.border    = border

        ws2.column_dimensions["A"].width = 32
        ws2.column_dimensions["B"].width = 20
        ws2.row_dimensions[2].height = 20

        summary_rows = [
            ("Total Records Exported", records.count()),
            ("PASS",                   total_pass),
            ("FAIL",                   total_fail),
            ("Total Objects Detected", total_obj),
            ("Total Defects Found",    total_err),
            ("Overall Defect Rate",    f"{defect_pct}%"),
            ("Report Generated",       now.strftime("%H:%M:%S  %d/%m/%Y")),
            ("Exported By",            request.user.username),
        ]

        for r_i, (label, val) in enumerate(summary_rows, start=3):
            bg = GREY_BG if r_i % 2 == 0 else WHITE
            for col_i, cell_val in enumerate([label, val], start=1):
                c = ws2.cell(row=r_i, column=col_i, value=cell_val)
                c.font      = body_font(bold=(col_i == 1))
                c.fill      = fill(bg)
                c.alignment = align("left" if col_i == 1 else "center")
                c.border    = border
            ws2.row_dimensions[r_i].height = 18

        # ── Build and stream ───────────────────────────────────────────
        buffer = BytesIO()
        wb.save(buffer)
        xlsx_bytes = buffer.getvalue()
        buffer.close()

    except ImportError:
        return JsonResponse(
            {"status": "error",
             "message": "openpyxl is not installed. Run: pip install openpyxl"},
            status=500,
        )
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=500)

    timestamp = now.strftime("%Y%m%d_%H%M%S")
    file_name = f"QA_Report_{timestamp}.xlsx"
    response  = HttpResponse(
        xlsx_bytes,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{file_name}"'
    return response