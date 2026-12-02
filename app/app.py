"""Flask AI Service for Email Spam / Ham Classification (SpamGuard ML)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import os
import ssl
import sys
import tempfile
from typing import Any, Dict, Tuple

from flask import Flask, Response, jsonify, redirect, request

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.openapi import OPENAPI_SPEC
from src.data.clean_data import load_and_clean_dataset
from src.inference.predict import (
    get_inference_state,
    predict_email,
    reload_inference_models,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB CSV limit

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


SPAMGUARD_API_URL = os.getenv(
    "SPAMGUARD_API_URL",
    "http://127.0.0.1:5049",
).rstrip("/")

PRESET_EMAILS = [
    {
        "id": "spam-lottery",
        "label": "🚨 Spam: Thông báo trúng thưởng tiền mặt khẩn cấp",
        "expected": "spam",
        "email": {
            "sender": "winner-notice@global-prize-claim.biz",
            "subject": "URGENT! Congratulations you have WON $5,000 FREE Cash!",
            "body": "Dear lucky user, your email was selected in our international lottery! Click http://claim-free-cash-now.biz immediately to verify your account and receive your $5,000 bonus reward within 24 hours!",
            "note": "Mẫu thư rác lừa đảo trúng thưởng",
        },
    },
    {
        "id": "spam-phishing-bank",
        "label": "🚨 Spam: Giả mạo ngân hàng yêu cầu xác minh mật khẩu",
        "expected": "spam",
        "email": {
            "sender": "security-alert@verify-account-login.net",
            "subject": "URGENT SECURITY ALERT: Your bank account will be suspended!",
            "body": "We detected unusual login activity on your account. Please click http://verify-account-247.com immediately to verify your password and OTP code, and claim your $200 FREE cashback bonus today!",
            "note": "Mẫu Phishing đánh cắp tài khoản",
        },
    },
    {
        "id": "ham-university",
        "label": "✅ Ham: Thông báo lịch bảo vệ đồ án môn học",
        "expected": "ham",
        "email": {
            "sender": "khoacntt@sgu.edu.vn",
            "subject": "Schedule for Pattern Recognition Final Project Presentation",
            "body": "Dear student teams, the final project presentation will take place at 08:00 AM this Friday in room C.302. Please submit your final report in advance and double-check your live demo on your laptop.",
            "note": "Mẫu email học vụ hợp lệ",
        },
    },
    {
        "id": "ham-project-meeting",
        "label": "✅ Ham: Biên bản họp nhóm tiến độ dự án tuần này",
        "expected": "ham",
        "email": {
            "sender": "teammate@company.vn",
            "subject": "Weekly sync notes & API deployment checklist",
            "body": "Hi team, attached are the notes from our Tuesday standup. Please review the pull request on branch Letter and run the unit tests before tomorrow afternoon's code review.",
            "note": "Mẫu email trao đổi công việc hợp lệ",
        },
    },
]

_prediction_history: list[Dict[str, Any]] = []


def _save_memory_record(record: Dict[str, Any]) -> None:
    _prediction_history.insert(0, record)
    if len(_prediction_history) > 100:
        del _prediction_history[100:]


def _backend_ssl_context():
    if SPAMGUARD_API_URL.startswith(("https://localhost", "https://127.0.0.1")):
        return ssl._create_unverified_context()
    return None


def _post_to_dotnet_backend(payload: Dict[str, Any]) -> Tuple[bool, str | None, Dict[str, Any] | None]:
    url = f"{SPAMGUARD_API_URL}/api/SpamPredictions"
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
            f"Chưa kết nối được .NET Backend ({SPAMGUARD_API_URL}): {exc.reason}",
            None,
        )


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
  <title>SpamGuard Python AI Service — Swagger UI</title>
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
    state = get_inference_state()
    raw_csv_exists = any((ROOT_DIR / "data" / "raw").glob("*.csv"))
    return jsonify(
        {
            "status": "ok",
            "service": "SpamGuard Python AI Service",
            "dataset_present": raw_csv_exists,
            "model_ready": state["model_ready"],
            "model_mode": state["model_mode"],
            "winner": state["winner"],
            "available_models": state["available_models"],
            "backend_target": SPAMGUARD_API_URL,
        }
    )


@app.route("/api/samples", methods=["GET"])
def get_samples():
    return jsonify({"status": "success", "presets": PRESET_EMAILS})


def _handle_single_prediction(save_to_backend: bool):
    payload = request.get_json(silent=True) or {}
    sender = str(payload.get("sender") or "").strip()
    subject = str(payload.get("subject") or "").strip()
    body = str(payload.get("body") or payload.get("text") or "").strip()
    model_name = str(payload.get("model_name") or "auto").strip()
    note = str(payload.get("note") or "").strip() or None

    if not subject and not body:
        return jsonify({"status": "error", "message": "Vui lòng nhập tiêu đề hoặc nội dung email."}), 400

    # Gọi trực tiếp hàm predict_email() tập trung từ src/inference/predict.py
    try:
        result = predict_email(
            text=body,
            model_name=model_name,
            subject=subject,
            sender=sender,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    now_iso = datetime.now().isoformat(timespec="seconds")
    snippet = (body or subject)[:180]
    mem_record = {
        "sender": sender or None,
        "subject": subject or None,
        "body_preview": snippet,
        "predicted_class": result["predicted_class"],
        "predicted_label": result["predicted_label"],
        "spam_probability": result["spam_probability"],
        "confidence_score": result["confidence_score"],
        "risk_code": result["risk_code"],
        "risk_label": result["risk_label"],
        "algorithm": result["algorithm"],
        "model_used": result["model_used"],
        "predicted_at": now_iso,
        "note": note,
    }
    _save_memory_record(mem_record)

    if not save_to_backend:
        result["database_saved"] = False
        result["database_message"] = "Chế độ kiểm tra nhanh (không lưu cơ sở dữ liệu)."
        return jsonify(result)

    dotnet_payload = {
        "sender": sender or None,
        "subject": subject or None,
        "bodyPreview": snippet,
        "predictedLabel": result["predicted_label"],
        "predictedClass": result["predicted_class"],
        "spamProbability": result["spam_probability"],
        "confidenceScore": result["confidence_score"],
        "riskCode": result["risk_code"],
        "riskLabel": result["risk_label"],
        "algorithm": result["algorithm"],
        "processingMs": result["processing_ms"],
        "predictedAt": now_iso,
        "note": note,
    }
    ok, err_msg, created = _post_to_dotnet_backend(dotnet_payload)
    result["database_saved"] = ok
    result["database_record"] = created
    result["database_message"] = "Đã lưu lịch sử phân loại vào cơ sở dữ liệu." if ok else err_msg
    return jsonify(result)


@app.route("/api/predict-preview", methods=["POST"])
def predict_preview():
    return _handle_single_prediction(save_to_backend=False)


@app.route("/api/predict-email", methods=["POST"])
def predict_and_save():
    return _handle_single_prediction(save_to_backend=True)


@app.route("/api/predict-batch", methods=["POST"])
def predict_batch():
    if "file" not in request.files or not request.files["file"].filename:
        return jsonify({"status": "error", "message": "Hãy tải lên tệp CSV chứa danh sách email."}), 400

    uploaded = request.files["file"]
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            uploaded.save(tmp.name)
            tmp_path = Path(tmp.name)
        df = load_and_clean_dataset(tmp_path)
    except Exception as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    state = get_inference_state()
    items = []
    spam_cnt = 0
    subset = df.head(300)

    for idx, row in subset.iterrows():
        pred = predict_email(text=str(row["raw_text"]), model_name="auto")
        if pred["is_spam"]:
            spam_cnt += 1
        actual_lbl = str(row["label"]) if "label" in row and row["label"] in {"spam", "ham"} else None
        items.append(
            {
                "row_index": int(idx) + 1,
                "text_preview": str(row["raw_text"])[:140],
                "actual_label": actual_lbl,
                "predicted_label": pred["predicted_label"],
                "predicted_class": pred["predicted_class"],
                "spam_probability": pred["spam_probability"],
                "confidence_score": pred["confidence_score"],
                "risk_label": pred["risk_label"],
                "algorithm": pred["algorithm"],
                "model_used": pred["model_used"],
            }
        )

    total = len(items)
    return jsonify(
        {
            "status": "success",
            "filename": uploaded.filename,
            "total_rows": total,
            "model_mode": state["model_mode"],
            "summary": {
                "spam_count": spam_cnt,
                "ham_count": total - spam_cnt,
                "spam_rate_pct": round((spam_cnt / max(1, total)) * 100.0, 2),
            },
            "items": items,
        }
    )


@app.route("/api/model-info", methods=["GET"])
def model_info():
    state = get_inference_state()
    raw_files = [p.name for p in sorted((ROOT_DIR / "data" / "raw").glob("*.csv"))]
    return jsonify(
        {
            "status": "success",
            "model_ready": state["model_ready"],
            "model_mode": state["model_mode"],
            "winner": state["winner"],
            "available_models": state["available_models"],
            "raw_csv_files": raw_files,
            "metadata": state["metadata"],
            "algorithm_comparison": state["algorithm_comparison"],
            "note": (
                "Đang sử dụng bộ TF-IDF & 3 mô hình đã huấn luyện từ data/processed/train.csv."
                if state["model_ready"]
                else "Đang chạy chế độ Demo Baseline. Hãy đặt spam_email.csv vào data/raw/, chạy Notebook 00..04 (hoặc python train_spam_model.py) rồi bấm 'Nạp lại mô hình (.pkl)'."
            ),
        }
    )


@app.route("/api/reload-model", methods=["POST"])
def reload_model():
    state = reload_inference_models()
    return jsonify(
        {
            "status": "success",
            "model_ready": state["model_ready"],
            "model_mode": state["model_mode"],
            "winner": state["winner"],
            "available_models": state["available_models"],
            "message": (
                f"Đã nạp lại bộ TF-IDF và các mô hình thành công! Mô hình chính: {state['winner']}."
                if state["model_ready"]
                else "Chưa tìm thấy trọng số .pkl đã huấn luyện trong models/classification/. Hệ thống tiếp tục ở chế độ Demo Baseline."
            ),
        }
    )


@app.route("/api/predictions", methods=["GET"])
def list_memory_predictions():
    return jsonify({"status": "success", "count": len(_prediction_history), "items": _prediction_history})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug_flag = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug_flag, use_reloader=False)
