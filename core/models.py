from django.db import models
from django.contrib.auth.models import User
from django.utils.timezone import localtime


class DetectionResult(models.Model):
    STATUS_CHOICES = (
        ("PASS", "PASS"),
        ("FAIL", "FAIL"),
    )
    FILE_TYPE_CHOICES = (
        ("image", "Image"),
        ("video", "Video"),
    )

    # Product ID tự tăng riêng biệt (khác với PK của Django)
    product_id = models.PositiveIntegerField(
        unique=True,
        editable=False,
        null=True,
        blank=True
    )

    user           = models.ForeignKey(User, on_delete=models.CASCADE, related_name="detections")
    original_file  = models.FileField(upload_to="uploads/%Y/%m/%d/")
    processed_file = models.FileField(upload_to="results/%Y/%m/%d/", null=True, blank=True)
    file_type      = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES)

    label_yolo  = models.CharField(max_length=100, default="none")
    label_ml    = models.CharField(max_length=100, default="none")
    confidence  = models.FloatField(default=0)

    total_objects = models.IntegerField(default=0)
    total_errors  = models.IntegerField(default=0)
    final_status  = models.CharField(max_length=10, choices=STATUS_CHOICES, default="PASS")

    gemini_result = models.TextField(blank=True)
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name        = "Detection Result"
        verbose_name_plural = "Detection Results"

    def save(self, *args, **kwargs):
        if not self.product_id:
            last = DetectionResult.objects.order_by("-product_id").first()
            self.product_id = (last.product_id + 1) if last and last.product_id else 1
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"[{self.product_id}] {self.user.username} | {self.file_type.upper()} | "
            f"{self.final_status} | {localtime(self.created_at).strftime('%d/%m/%Y %H:%M')}"
        )

    @property
    def defect_rate(self) -> float:
        if self.total_objects == 0:
            return 0.0
        return round(self.total_errors / self.total_objects * 100, 2)