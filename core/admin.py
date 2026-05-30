from django.contrib import admin
from .models import DetectionResult
@admin.register(DetectionResult)
class DetectionResultAdmin(admin.ModelAdmin):
    list_display = ('user', 'file_type', 'final_status', 'total_errors', 'confidence', 'created_at')
    list_filter = ('final_status', 'file_type', 'created_at')
    search_fields = ('user__username', 'gemini_result')