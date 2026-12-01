"""Flask AI Service for Online Proctoring Phone Usage Detection."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import os
import ssl
import sys
from typing import Any, Dict, Tuple

from flask import Flask, Response, jsonify, redirect, request, send_file

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.openapi import OPENAPI_SPEC
from src.data.preprocess_data import (
    IMAGE_SIZE,
    decode_base64_image,
    decode_image_bytes,
    discover_dataset,
    load_image_bgr,
)
from src.features.feature_extraction import COLOR_DIM, HOG_DIM, LBP_DIM, TOTAL_FEATURE_DIM
from src.models.classification import (
    SAMPLES_DIR,
    ensure_demo_sample_images,
    get_engine,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB limit for batch images

SWAGGER_CORS_ORIGINS = {
    "http://localhost:5049",
    "http://127.0.0.1:5049",
    "https://localhost:7298",
    "https://127.0.0.1:7298",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5000",
    "http://127.0.0.1:5000",
}


@app.after_request
def add_swagger_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin in SWAGGER_CORS_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Max-Age"] = "600"
        response.headers.add("Vary", "Origin")
    return response


ONLINEPROCTOR_API_URL = os.getenv(
    "ONLINEPROCTOR_API_URL",
    "http://127.0.0.1:5049",
).rstrip("/")

_prediction_history: list[Dict[str, Any]] = []


def _save_memory_record(record: Dict[str, Any]) -> None:
    _prediction_history.insert(0, record)
    if len(_prediction_history) > 100:
        del _prediction_history[100:]


def _backend_ssl_context():
    if ONLINEPROCTOR_API_URL.startswith(("https://localhost", "https://127.0.0.1")):
        return ssl._create_unverified_context()
    return None


def _post_to_dotnet_backend(payload: Dict[str, Any]) -> Tuple[bool, str | None, Dict[str, Any] | None]:
    url = f"{ONLINEPROCTOR_API_URL}/api/PhoneDetections"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        ctx = _backend_ssl_context()
        resp = urlopen(req, timeout=2.5, context=ctx) if ctx else urlopen(req, timeout=2.5)
        with resp:
            raw = resp.read().decode("utf-8")
        data = json.loads(raw) if raw else {}
        return True, None, data
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            err_body = json.loads(raw)
            msg = err_body.get("message") or err_body.get("title") or f"HTTP {exc.code}"
        except json.JSONDecodeError:
            msg = raw or f"HTTP {exc.code}"
        return False, msg, None
    except URLError as exc:
        return (
            False,
            f"Chưa kết nối được .NET Backend ({ONLINEPROCTOR_API_URL}): {exc.reason}",
            None,
        )


def _extract_request_image_and_meta() -> Tuple[Any, Dict[str, Any]]:
    """Support both multipart/form-data file upload and application/json base64 webcam frames."""
    if request.files and "file" in request.files:
        uploaded = request.files["file"]
        if not uploaded or not uploaded.filename:
            raise ValueError("Chưa chọn tệp ảnh tải lên.")
        raw_bytes = uploaded.read()
        img_bgr = decode_image_bytes(raw_bytes)
        vis_raw = str(request.form.get("include_visuals", "true")).lower()
        meta = {
            "image_name": uploaded.filename,
            "student_code": (request.form.get("student_code") or "").strip() or None,
            "session_name": (request.form.get("session_name") or "").strip() or None,
            "source_type": (request.form.get("source_type") or "upload").strip() or "upload",
            "note": (request.form.get("note") or "").strip() or None,
            "include_visuals": vis_raw not in {"false", "0", "no"},
        }
        return img_bgr, meta

    payload = request.get_json(silent=True) or {}
    if "image_base64" in payload:
        img_bgr = decode_base64_image(payload["image_base64"])
        meta = {
            "image_name": str(payload.get("image_name") or "webcam_frame.jpg").strip(),
            "student_code": str(payload.get("student_code") or "").strip() or None,
            "session_name": str(payload.get("session_name") or "").strip() or None,
            "source_type": str(payload.get("source_type") or "webcam").strip() or "webcam",
            "note": str(payload.get("note") or "").strip() or None,
            "include_visuals": bool(payload.get("include_visuals", False)),
        }
        return img_bgr, meta

    raise ValueError(
        "Thiếu dữ liệu ảnh đầu vào. Hãy gửi multipart/form-data có trường 'file' hoặc JSON có 'image_base64'."
    )


def _persist_detection_record(result: Dict[str, Any], meta: Dict[str, Any], save_to_backend: bool) -> Dict[str, Any]:
    now_iso = datetime.now().isoformat(timespec="seconds")
    mem_item = {
        "image_name": meta.get("image_name"),
        "student_code": meta.get("student_code"),
        "session_name": meta.get("session_name"),
        "source_type": meta.get("source_type", "upload"),
        "predicted_class": result["predicted_class"],
        "predicted_label": result["predicted_label"],
        "status_label": result["status_label"],
        "phone_probability": result["phone_probability"],
        "confidence_score": result["confidence_score"],
        "algorithm": result["algorithm"],
        "processing_ms": result["processing_ms"],
        "detected_at": now_iso,
        "note": meta.get("note"),
    }
    _save_memory_record(mem_item)

    result["request_meta"] = {
        "image_name": meta.get("image_name"),
        "student_code": meta.get("student_code"),
        "session_name": meta.get("session_name"),
        "source_type": meta.get("source_type", "upload"),
        "note": meta.get("note"),
        "detected_at": now_iso,
    }

    if not save_to_backend:
        result["database_saved"] = False
        result["database_message"] = "Chế độ xem trước (không lưu vào cơ sở dữ liệu)."
        return result

    dotnet_payload = {
        "studentCode": meta.get("student_code"),
        "sessionName": meta.get("session_name"),
        "sourceType": meta.get("source_type") or "upload",
        "imageName": meta.get("image_name"),
        "predictedLabel": result["predicted_label"],
        "predictedClass": result["predicted_class"],
        "statusLabel": result["status_label"],
        "phoneProbability": result["phone_probability"],
        "confidenceScore": result["confidence_score"],
        "algorithm": result["algorithm"],
        "featureDimension": TOTAL_FEATURE_DIM,
        "processingMs": result["processing_ms"],
        "detectedAt": now_iso,
        "note": meta.get("note"),
    }
    ok, err_msg, created = _post_to_dotnet_backend(dotnet_payload)
    result["database_saved"] = ok
    result["database_record"] = created
    result["database_message"] = "Đã lưu lịch sử phát hiện thành công." if ok else err_msg
    return result


@app.route("/", methods=["GET"])
def index():
    return redirect("/swagger")


@app.route("/openapi.json", methods=["GET"])
def openapi_document():
    return jsonify(OPENAPI_SPEC)


@app.route("/swagger", methods=["GET"])
def standalone_swagger_ui():
    html = """<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>OnlineProctor Python AI Service — Swagger UI</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" />
</head>
<body style="margin:0;background:#fafafa">
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    window.ui = SwaggerUIBundle({
      url: '/openapi.json',
      dom_id: '#swagger-ui',
      deepLinking: true
    });
  </script>
</body>
</html>"""
    return Response(html, mimetype="text/html")


@app.route("/api/health", methods=["GET"])
def health():
    engine = get_engine()
    return jsonify(
        {
            "status": "ok",
            "service": "OnlineProctor Python AI Service",
            "model_ready": engine.is_trained,
            "model_mode": "trained_ml" if engine.is_trained else "demo_baseline",
            "winner_algorithm": engine.winner,
            "image_size": list(IMAGE_SIZE),
            "feature_dimensions": {
                "total": TOTAL_FEATURE_DIM,
                "hog": HOG_DIM,
                "lbp": LBP_DIM,
                "color_histogram": COLOR_DIM,
            },
            "backend_target": ONLINEPROCTOR_API_URL,
        }
    )


@app.route("/api/dataset-status", methods=["GET"])
def dataset_status():
    _, summary = discover_dataset(ROOT_DIR / "data" / "raw")
    samples = ensure_demo_sample_images()
    return jsonify(
        {
            "status": "success",
            "dataset": summary,
            "samples": samples,
            "expected_dataset": {
                "name": "Online Proctoring System",
                "approx_images": 9865,
                "raw_classes_count": 6,
                "binary_mapping": {
                    "phone (1)": "Các thư mục lớp có chứa từ khóa phone / mobile / using_phone",
                    "no_phone (0)": "Các lớp hành vi còn lại (normal, looking_left, looking_right, looking_up, no_person...)",
                },
            },
        }
    )


@app.route("/api/samples/<path:filename>/image", methods=["GET"])
def serve_sample_image(filename: str):
    ensure_demo_sample_images()
    safe_name = Path(filename).name
    target = SAMPLES_DIR / safe_name
    if not target.is_file():
        return jsonify({"status": "error", "message": f"Không tìm thấy ảnh mẫu: {safe_name}"}), 404
    return send_file(target, mimetype="image/jpeg")


@app.route("/api/predict-sample/<string:sample_id>", methods=["POST"])
def predict_sample(sample_id: str):
    samples = ensure_demo_sample_images()
    matched = next((s for s in samples if s["id"] == sample_id), None)
    if not matched:
        return jsonify({"status": "error", "message": f"Mã ảnh mẫu không tồn tại: {sample_id}"}), 404

    img_path = SAMPLES_DIR / matched["filename"]
    img_bgr = load_image_bgr(img_path)
    engine = get_engine()
    result = engine.predict_image(img_bgr, include_visuals=True)

    save_db = str(request.args.get("save_db", "false")).lower() in {"true", "1", "yes"}
    meta = {
        "image_name": matched["filename"],
        "student_code": "DEMO_SAMPLE",
        "session_name": "Thử nghiệm ảnh mẫu tích hợp",
        "source_type": "sample",
        "note": matched["label"],
    }
    _persist_detection_record(result, meta, save_to_backend=save_db)
    return jsonify(result)


@app.route("/api/predict-preview", methods=["POST"])
def predict_preview():
    try:
        img_bgr, meta = _extract_request_image_and_meta()
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    engine = get_engine()
    result = engine.predict_image(img_bgr, include_visuals=meta["include_visuals"])
    _persist_detection_record(result, meta, save_to_backend=False)
    return jsonify(result)


@app.route("/api/predict-image", methods=["POST"])
def predict_and_save():
    try:
        img_bgr, meta = _extract_request_image_and_meta()
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    engine = get_engine()
    result = engine.predict_image(img_bgr, include_visuals=meta["include_visuals"])
    _persist_detection_record(result, meta, save_to_backend=True)
    return jsonify(result)


@app.route("/api/predict-batch", methods=["POST"])
def predict_batch():
    uploaded_files = request.files.getlist("files")
    if not uploaded_files and "file" in request.files:
        uploaded_files = request.files.getlist("file")

    valid_uploads = [f for f in uploaded_files if f and f.filename]
    if not valid_uploads:
        return jsonify({"status": "error", "message": "Hãy chọn ít nhất 1 tệp ảnh để kiểm tra hàng loạt."}), 400

    engine = get_engine()
    items = []
    phone_count = 0

    for idx, up in enumerate(valid_uploads[:100], start=1):
        try:
            img_bgr = decode_image_bytes(up.read())
            pred = engine.predict_image(img_bgr, include_visuals=False)
            if pred["predicted_class"] == 1:
                phone_count += 1
            items.append(
                {
                    "index": idx,
                    "image_name": up.filename,
                    "predicted_class": pred["predicted_class"],
                    "predicted_label": pred["predicted_label"],
                    "status_label": pred["status_label"],
                    "phone_probability": pred["phone_probability"],
                    "confidence_score": pred["confidence_score"],
                    "algorithm": pred["algorithm"],
                    "processing_ms": pred["processing_ms"],
                    "comparisons": pred["comparisons"],
                }
            )
        except Exception as exc:
            items.append(
                {
                    "index": idx,
                    "image_name": up.filename,
                    "error": str(exc),
                }
            )

    valid_items = [x for x in items if "error" not in x]
    total_valid = len(valid_items)
    no_phone_count = total_valid - phone_count

    return jsonify(
        {
            "status": "success",
            "total_uploaded": len(valid_uploads[:100]),
            "valid_processed": total_valid,
            "model_mode": "trained_ml" if engine.is_trained else "demo_baseline",
            "summary": {
                "phone_detected_count": phone_count,
                "no_phone_count": no_phone_count,
                "phone_violation_rate_pct": round((phone_count / max(1, total_valid)) * 100.0, 2),
            },
            "items": items,
        }
    )


@app.route("/api/model-info", methods=["GET"])
def model_info():
    engine = get_engine()
    return jsonify(
        {
            "status": "success",
            "model_ready": engine.is_trained,
            "model_mode": "trained_ml" if engine.is_trained else "demo_baseline",
            "winner": engine.winner,
            "pipeline_spec": {
                "step_2_opencv": [
                    "Resize cố định 128x128 (INTER_AREA)",
                    "Chuyển ảnh đa cấp xám (Grayscale)",
                    "Cân bằng biểu đồ xám (Histogram Equalization)",
                    "Chuẩn hóa giá trị pixel về đoạn [0, 1]",
                ],
                "step_3_features": {
                    "hog_dim": HOG_DIM,
                    "lbp_dim": LBP_DIM,
                    "color_histogram_dim": COLOR_DIM,
                    "total_dim": TOTAL_FEATURE_DIM,
                },
                "step_4_split": "80% Train / 20% Test (Stratified, random_state=42)",
                "step_5_models": [
                    "01_knn_classifier (KNNClassifier)",
                    "02_svm_classifier (SVMClassifier - RBF)",
                    "03_logistic_regression (LogisticRegression - L2)",
                    "04_random_forest (RandomForestClassifier - Bagging)",
                ],
            },
            "metadata": engine.metadata,
            "algorithm_comparison": engine.comparison_report,
            "note": (
                "Đang sử dụng bộ 4 mô hình học máy đã huấn luyện."
                if engine.is_trained
                else "Đang ở chế độ Demo Baseline (trước khi nạp Dataset). Sau khi chép Online Proctoring System vào data/raw/ và chạy train_phone_model.py (hoặc các Notebook), hãy bấm 'Nạp lại mô hình (.pkl)'."
            ),
        }
    )


@app.route("/api/reload-model", methods=["POST"])
def reload_model():
    engine = get_engine()
    ready = engine.reload()
    return jsonify(
        {
            "status": "success",
            "model_ready": ready,
            "model_mode": "trained_ml" if ready else "demo_baseline",
            "winner": engine.winner,
            "message": (
                f"Đã nạp thành công gói 4 mô hình đã huấn luyện! Mô hình chính: {engine.winner}."
                if ready
                else "Chưa tìm thấy file .pkl đã huấn luyện trong models/classification/. Hệ thống tiếp tục chạy ở chế độ Demo Baseline."
            ),
        }
    )


@app.route("/api/predictions", methods=["GET"])
def list_memory_predictions():
    return jsonify(
        {
            "status": "success",
            "count": len(_prediction_history),
            "items": _prediction_history,
        }
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug_flag = os.getenv("FLASK_DEBUG", "1") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug_flag)
