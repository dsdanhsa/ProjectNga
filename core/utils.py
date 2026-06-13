import os
import cv2
import torch
import joblib
import numpy as np
from PIL import Image
from ultralytics import YOLO
import torchvision.models as models
import torchvision.transforms as transforms

# ==================================================
# PATHS & CONFIG
# ==================================================
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YOLO_PATH = os.path.join(BASE_DIR, "core", "model", "best.onnx")
ML_PATH   = os.path.join(BASE_DIR, "core", "model", "resnet_xgb.pkl")

LABEL_MAP = {0: "surface_defect", 1: "missing_part", 2: "qualified"}
CONFIDENCE_THRESHOLD = 0.3

# ==================================================
# LOAD MODELS (singleton – chỉ load 1 lần khi start)
# ==================================================
yolo     = YOLO(YOLO_PATH, task="detect") if os.path.exists(YOLO_PATH) else None
ml_model = joblib.load(ML_PATH)           if os.path.exists(ML_PATH)   else None

device = "cuda" if torch.cuda.is_available() else "cpu"

resnet = models.resnet50(weights="DEFAULT")
resnet = torch.nn.Sequential(*list(resnet.children())[:-1])
resnet.eval()
resnet.to(device)

transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
])


# ==================================================
# CORE: xử lý 1 frame → trả về frame đã vẽ + logs
# ==================================================
def process_frame(frame: np.ndarray) -> tuple[np.ndarray, list[dict]]:
    """
    Nhận 1 BGR frame, chạy YOLO detect + ResNet-XGB classify.
    Trả về (frame đã annotate, danh sách log từng object).
    """
    logs: list[dict] = []

    if frame is None or yolo is None:
        return frame, logs

    results = yolo(frame, verbose=False)[0]
    if results.boxes is None:
        return frame, logs

    h, w = frame.shape[:2]

    for box in results.boxes:
        conf = float(box.conf.cpu().item())
        if conf < CONFIDENCE_THRESHOLD:
            continue

        cls = int(box.cls.cpu().item())
        x1, y1, x2, y2 = map(int, box.xyxy[0].cpu().numpy())
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)

        crop = frame[y1:y2, x1:x2]
        if crop.size == 0:
            continue

        # Trích đặc trưng ResNet-50
        img_pil = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        img_t   = transform(img_pil).unsqueeze(0).to(device)
        with torch.no_grad():
            feature = resnet(img_t).cpu().numpy().flatten()

        # Phân loại XGBoost
        if ml_model is not None:
            proba = ml_model.predict_proba([feature])[0]
            pred  = int(np.argmax(proba))
            score = float(np.max(proba) * 100)
        else:
            pred  = cls
            score = conf * 100

        label_yolo = LABEL_MAP.get(cls,  "unknown")
        label_ml   = LABEL_MAP.get(pred, "unknown")

        is_error = (label_ml != "tot")
        color    = (0, 0, 255) if is_error else (0, 255, 0)
        text     = f"{label_ml} {score:.1f}%"

        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, text, (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        logs.append({
            "yolo":       label_yolo,
            "ml":         label_ml,
            "confidence": round(score, 2),
            "bbox":       [x1, y1, x2, y2],
        })

    return frame, logs


# ==================================================
# DETECT ẢNH – đọc file ảnh, xử lý, ghi kết quả
# ==================================================
def detect_image(input_path: str, output_path: str) -> list[dict]:
    """
    Xử lý 1 file ảnh.
    Ghi ảnh đã annotate ra output_path.
    Trả về danh sách logs.
    """
    frame = cv2.imread(input_path)
    if frame is None:
        raise ValueError(f"Unable to read image: {input_path}")

    processed, logs = process_frame(frame)
    cv2.imwrite(output_path, processed)
    return logs


# ==================================================
# DETECT VIDEO – đọc video, xử lý từng frame, ghi .webm
# ==================================================
def detect_video(input_path: str, output_path: str,
                 sample_every: int = 1) -> list[dict]:
    """
    Xử lý 1 file video frame-by-frame.
    sample_every: chỉ ghi log mỗi N frame (giảm spam log với video dài).
    Ghi video đã annotate ra output_path (WebM/VP8).
    Trả về toàn bộ logs gộp.
    """
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise ValueError(f"Failed to open video: {input_path}")

    width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps    = cap.get(cv2.CAP_PROP_FPS)
    fps    = 25.0 if (fps <= 0 or fps != fps) else fps   # NaN guard

    fourcc = cv2.VideoWriter_fourcc(*"vp80")
    writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    all_logs: list[dict] = []
    frame_idx = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            processed, logs = process_frame(frame)
            writer.write(processed)

            if frame_idx % sample_every == 0:
                for log in logs:
                    log["frame"] = frame_idx     # đính kèm số frame
                all_logs.extend(logs)

            frame_idx += 1
    finally:
        cap.release()
        writer.release()

    return all_logs


# ==================================================
# REPORT – sinh báo cáo offline (không cần Gemini)
# ==================================================
def get_gemini_analysis(logs: list[dict]) -> str:
    """
    Sinh báo cáo kiểm định chất lượng từ danh sách logs.
    Hoàn toàn offline, không gọi bất kỳ API nào.
    """
    total = len(logs)
    if total == 0:
        return "✅ QA SYSTEM: No object was detected."

    bad_logs    = [x for x in logs if x["ml"] != "tot"]
    bad_count   = len(bad_logs)
    loi_count   = sum(1 for x in bad_logs if x["ml"] == "loi")
    thieu_count = sum(1 for x in bad_logs if x["ml"] == "thieu")
    defect_rate = round(bad_count / total * 100, 2)
    avg_conf    = round(sum(x["confidence"] for x in logs) / total, 2)

    status = "🔴 FAILED INSPECTION" if bad_count > 0 else "🟢 PASSED INSPECTION"

    report = "=== AI QUALITY ASSESSMENT REPORT ===\n"
    report += f"1. Inspection Status      : {status}\n"
    report += f"2. Detected Samples       : {total}\n"
    report += f"3. Defect Percentage      : {defect_rate}%\n"
    report += f"4. Mean Confidence Score  : {avg_conf}%\n"

    if bad_count > 0:
        report += "\n--- DETAILED DEFECT ANALYSIS ---\n"
        report += f"  • Surface / Structural Defects : {loi_count} instances\n"
        report += f"  • Missing Components           : {thieu_count} instances\n"
        report += (
            "\n⚠️ RECOMMENDATION: Inspect the stamping/cutting assembly for "
            "potential malfunctions. Remove all defective samples from the "
            "production conveyor immediately."
        )
    else:
        report += (
            "\n✅ QUALITY STATUS: Batch passed inspection. "
            "Current production line performance is within acceptable limits."
        )

    return report