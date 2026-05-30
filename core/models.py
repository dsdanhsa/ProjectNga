from django.db import models
from django.contrib.auth.models import User


class DetectionResult(models.Model):
    STATUS_CHOICES = (
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
    )
    FILE_TYPE_CHOICES = (
        ("image", "Image"),
        ("video", "Video")
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    original_file = models.FileField(upload_to="uploads/%Y/%m/%d/")
    processed_file = models.FileField(upload_to="results/%Y/%m/%d/", null=True, blank=True)
    file_type = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES)

    label_yolo = models.CharField(max_length=100, default="None")
    label_ml = models.CharField(max_length=100, default="None")
    confidence = models.FloatField(default=0)

    total_objects = models.IntegerField(default=0)
    total_errors = models.IntegerField(default=0)
    final_status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="PASS")

    gemini_result = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.final_status} ({self.created_at.strftime('%d/%m/%Y')})"