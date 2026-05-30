import os
import cv2
import torch
import joblib
import numpy as np
from PIL import Image
from ultralytics import YOLO
import torchvision.models as models
import torchvision.transforms as transforms

# Đã bỏ import google genai nếu không cần thiết

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YOLO_PATH = r"D:\Project\ImgNga\ProjectRB\rubberBand\core\model\best.onnx"
ML_PATH = r"D:\Project\ImgNga\ProjectRB\rubberBand\core\model\resnet_xgb.pkl"

# =========================
# GEMINI CONFIG (ĐÃ TẮT BỎ)
# =========================
# Gắn rỗng để hệ thống mặc định chạy báo cáo Local (Offline)
GEMINI_KEY = "AIzaSyCCYIgCbBl0FPN6P8SIaiTqlnWiIpT-fio"
gemini_client = None

# =========================
# MODELS
# =========================
yolo = YOLO(YOLO_PATH, task="detect") if os.path.exists(YOLO_PATH) else None
ml_model = joblib.load(ML_PATH) if os.path.exists(ML_PATH) else None

device = "cuda" if torch.cuda.is_available() else "cpu"
resnet = models.resnet50(weights="DEFAULT")
resnet = torch.nn.Sequential(*list(resnet.children())[:-1])
resnet.eval()
resnet.to(device)

transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor()
])

LABEL_MAP = {0: "loi", 1: "thieu", 2: "tot"}


# =========================
# PROCESS FRAME
# =========================
def process_frame(frame):
    logs = []
    if frame is None or yolo is None:
        return frame, logs

    results = yolo(frame, verbose=False)[0]
    if results.boxes is None:
        return frame, logs

    for box in results.boxes:
        conf = float(box.conf.cpu().item())
        if conf < 0.3:
            continue

        cls = int(box.cls.cpu().item())
        x1, y1, x2, y2 = map(int, box.xyxy[0].cpu().numpy())
        h, w, _ = frame.shape
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)

        crop = frame[y1:y2, x1:x2]
        if crop.size == 0: continue

        img_pil = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        img_t = transform(img_pil).unsqueeze(0).to(device)

        with torch.no_grad():
            feature = resnet(img_t).cpu().numpy().flatten()

        if ml_model is not None:
            proba = ml_model.predict_proba([feature])[0]
            pred = int(np.argmax(proba))
            score = float(np.max(proba) * 100)
        else:
            pred = 2
            score = conf * 100

        label_yolo = LABEL_MAP.get(cls, "unknown")
        label_ml = LABEL_MAP.get(pred, "unknown")

        is_error = label_ml != "tot"
        color = (0, 0, 255) if is_error else (0, 255, 0)
        text = f"{label_ml} {score:.1f}%"

        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, text, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        logs.append({
            "yolo": label_yolo,
            "ml": label_ml,
            "confidence": round(score, 2)
        })

    return frame, logs


# =========================
# OFFLINE REPORT (Thay thế Gemini)
# =========================
def get_gemini_analysis(logs):
    """
    Tự động sinh báo cáo chi tiết mà KHÔNG CẦN dùng API Gemini.
    """
    total = len(logs)
    if total == 0:
        return "✅ HỆ THỐNG QA: Không phát hiện đối tượng nào trên băng chuyền."

    bad_logs = [x for x in logs if x["ml"] != "tot"]
    bad_count = len(bad_logs)

    status = "🔴 THẤT BẠI (FAIL)" if bad_count > 0 else "🟢 ĐẠT YÊU CẦU (PASS)"
    defect_rate = round((bad_count / total) * 100, 2)

    # Thống kê chi tiết loại lỗi
    loi_count = len([x for x in bad_logs if x["ml"] == "loi"])
    thieu_count = len([x for x in bad_logs if x["ml"] == "thieu"])

    report = f"=== BÁO CÁO KIỂM ĐỊNH CHẤT LƯỢNG ===\n"
    report += f"1. Trạng thái tổng quan: {status}\n"
    report += f"2. Tổng số đối tượng quét: {total} mẫu\n"
    report += f"3. Tỷ lệ khuyết tật: {defect_rate}%\n"

    if bad_count > 0:
        report += f"\n--- PHÂN TÍCH CHI TIẾT LỖI ---\n"
        report += f"- Lỗi kết cấu/bề mặt: {loi_count} điểm\n"
        report += f"- Thiếu thành phần: {thieu_count} điểm\n"
        report += f"\n⚠️ KHUYẾN NGHỊ: Cần kiểm tra lại cụm máy dập/cắt và loại bỏ mẫu khuyết tật khỏi băng chuyền ngay lập tức."
    else:
        report += f"\n✅ Lô hàng đạt chuẩn chất lượng. Tiếp tục duy trì dây chuyền hiện tại."

    return report