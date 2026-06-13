from django.urls import path
from . import views

urlpatterns = [
    # ── Auth ────────────────────────────────────────────────
    path("login/",    views.login_view,    name="login"),
    path("logout/",   views.logout_view,   name="logout"),
    path("register/", views.register_view, name="register"),

    # ── Dashboard ───────────────────────────────────────────
    path("", views.home, name="home"),

    # ── AI Detect UI ────────────────────────────────────────
    path("ai-detect/", views.ai_detect_page, name="ai_detect_page"),

    # ── AI Detect APIs ──────────────────────────────────────
    path("api/detect/image/", views.ai_detect_image_api, name="ai_detect_image_api"),
    path("api/detect/video/", views.ai_detect_video_api, name="ai_detect_video_api"),
    path("api/detect/",       views.ai_detect_api,       name="ai_detect_api"),

    # ── Export Excel ─────────────────────────────────────────
    path("api/export-excel/", views.export_excel_api, name="export_excel_api"),
]