from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.conf import settings

import os
import cv2
import mimetypes
import uuid

from .models import DetectionResult
from .utils import process_frame, get_gemini_analysis

# ==========================================
# 1. MODULE ĐĂNG NHẬP / ĐĂNG KÝ
# ==========================================
def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Đăng ký thành công!")
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'core/register.html', {'form': form})

def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    next_url = request.GET.get('next') or request.POST.get('next')

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = authenticate(username=form.cleaned_data.get('username'), password=form.cleaned_data.get('password'))
            if user is not None:
                login(request, user)
                if next_url and next_url != 'None':
                    return redirect(next_url)
                return redirect('home')
        else:
            messages.error(request, "Sai tài khoản hoặc mật khẩu.")
    else:
        form = AuthenticationForm()
    return render(request, 'core/login.html', {'form': form, 'next_url': next_url})

def logout_view(request):
    logout(request)
    return redirect('login')

# ==========================================
# 2. MODULE DASHBOARD
# ==========================================
@login_required
def home(request):
    history = DetectionResult.objects.filter(user=request.user).order_by("-created_at")
    context = {
        "history": history[:20],
        "total_scan": history.count(),
        "total_fail": history.filter(final_status="FAIL").count(),
        "total_pass": history.filter(final_status="PASS").count()
    }
    return render(request, "core/home.html", context)

# ==========================================
# 3. MODULE AI DETECT
# ==========================================
@login_required
def ai_detect_page(request):
    return render(request, "core/ai_detect.html")

@login_required
def ai_detect_api(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "Yêu cầu POST"})

    file = request.FILES.get("file")
    if not file:
        return JsonResponse({"status": "error", "message": "Vui lòng đính kèm file"})

    mime_type, _ = mimetypes.guess_type(file.name)
    is_video = mime_type and mime_type.startswith("video")

    temp_dir = os.path.join(settings.MEDIA_ROOT, "temp")
    results_dir = os.path.join(settings.MEDIA_ROOT, "results")
    os.makedirs(temp_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)

    # Đã fix lỗi khoảng trắng trong tên file
    safe_filename = f"{uuid.uuid4().hex[:8]}_{file.name.replace(' ', '_')}"
    temp_path = os.path.join(temp_dir, safe_filename)

    with open(temp_path, "wb+") as destination:
        for chunk in file.chunks():
            destination.write(chunk)

    base_name = os.path.splitext(safe_filename)[0]
    output_name = f"detected_{base_name}.webm" if is_video else f"detected_{safe_filename}"
    output_relative_path = f"results/{output_name}"
    output_full_path = os.path.join(results_dir, output_name)

    all_logs = []

    try:
        if not is_video:
            frame = cv2.imread(temp_path)
            processed_frame, logs = process_frame(frame)
            all_logs.extend(logs)
            cv2.imwrite(output_full_path, processed_frame)
        else:
            cap = cv2.VideoCapture(temp_path)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            fps = 25 if fps <= 0 or fps != fps else fps

            fourcc = cv2.VideoWriter_fourcc(*'vp80')
            out = cv2.VideoWriter(output_full_path, fourcc, fps, (width, height))

            while True:
                ret, frame = cap.read()
                if not ret: break
                processed_frame, logs = process_frame(frame)
                all_logs.extend(logs)
                out.write(processed_frame)

            cap.release()
            out.release()
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    analysis = get_gemini_analysis(all_logs)
    total_objects = len(all_logs)
    total_errors = len([x for x in all_logs if x["ml"] != "tot"])
    final_status = "FAIL" if total_errors > 0 else "PASS"
    best_log = all_logs[0] if all_logs else {}

    result = DetectionResult.objects.create(
        user=request.user,
        original_file=file,
        processed_file=output_relative_path,
        file_type="video" if is_video else "image",
        label_yolo=best_log.get("yolo", "none"),
        label_ml=best_log.get("ml", "none"),
        confidence=best_log.get("confidence", 0),
        total_objects=total_objects,
        total_errors=total_errors,
        final_status=final_status,
        gemini_result=analysis
    )

    return JsonResponse({
        "status": "success",
        "file_url": result.processed_file.url,
        "analysis": analysis,
        "is_video": is_video,
        "final_status": final_status,
        "total_errors": total_errors,
        "total_objects": total_objects
    })