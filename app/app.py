"""Flask AI Service for Smartphone Price Prediction."""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import os
import ssl
import sys
import tempfile

from flask import Flask, Response, jsonify, redirect, request

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.openapi import OPENAPI_SPEC
from src.data.clean_data import (
    SUPPORTED_BRANDS,
    SUPPORTED_PROCESSORS,
    load_and_clean_dataset,
)
from src.models.regression import USD_TO_VND_RATE, get_engine

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB CSV limit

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


MOBILEPRICE_API_URL = os.getenv(
    "MOBILEPRICE_API_URL",
    "http://127.0.0.1:5049",
).rstrip("/")

PRESET_PHONES = [
    {
        "id": "iphone-16-pro-max",
        "label": "Apple iPhone 16 Pro Max (256GB)",
        "spec": {
            "brand": "Apple",
            "model_name": "iPhone 16 Pro Max 256GB",
            "processor_brand": "Apple Bionic",
            "ram_gb": 8,
            "storage_gb": 256,
            "battery_mah": 4685,
            "screen_inches": 6.9,
            "back_cam_mp": 48,
            "front_cam_mp": 12,
            "weight_g": 227,
            "launched_year": 2024,
            "note": "Mẫu tham chiếu Flagship iOS",
        },
    },
    {
        "id": "galaxy-s24-ultra",
        "label": "Samsung Galaxy S24 Ultra (256GB)",
        "spec": {
            "brand": "Samsung",
            "model_name": "Galaxy S24 Ultra 256GB",
            "processor_brand": "Snapdragon",
            "ram_gb": 12,
            "storage_gb": 256,
            "battery_mah": 5000,
            "screen_inches": 6.8,
            "back_cam_mp": 200,
            "front_cam_mp": 12,
            "weight_g": 232,
            "launched_year": 2024,
            "note": "Mẫu tham chiếu Flagship Android",
        },
    },
    {
        "id": "xiaomi-14t-pro",
        "label": "Xiaomi 14T Pro (512GB)",
        "spec": {
            "brand": "Xiaomi",
            "model_name": "Xiaomi 14T Pro 512GB",
            "processor_brand": "Dimensity",
            "ram_gb": 12,
            "storage_gb": 512,
            "battery_mah": 5000,
            "screen_inches": 6.67,
            "back_cam_mp": 50,
            "front_cam_mp": 32,
            "weight_g": 209,
            "launched_year": 2024,
            "note": "Mẫu tham chiếu Cận cao cấp",
        },
    },
    {
        "id": "oppo-reno-12",
        "label": "Oppo Reno 12 5G (256GB)",
        "spec": {
            "brand": "Oppo",
            "model_name": "Oppo Reno 12 256GB",
            "processor_brand": "Dimensity",
            "ram_gb": 12,
            "storage_gb": 256,
            "battery_mah": 5000,
            "screen_inches": 6.7,
            "back_cam_mp": 50,
            "front_cam_mp": 32,
            "weight_g": 177,
            "launched_year": 2024,
            "note": "Mẫu tham chiếu Tầm trung",
        },
    },
    {
        "id": "galaxy-a15",
        "label": "Samsung Galaxy A15 (128GB)",
        "spec": {
            "brand": "Samsung",
            "model_name": "Galaxy A15 128GB",
            "processor_brand": "Helio",
            "ram_gb": 6,
            "storage_gb": 128,
            "battery_mah": 5000,
            "screen_inches": 6.5,
            "back_cam_mp": 50,
            "front_cam_mp": 13,
            "weight_g": 200,
            "launched_year": 2024,
            "note": "Mẫu tham chiếu Giá rẻ",
        },
    },
]

_prediction_history = []


def _save_memory_record(record: dict) -> None:
    _prediction_history.insert(0, record)
    if len(_prediction_history) > 100:
        del _prediction_history[100:]


def _backend_ssl_context():
    if MOBILEPRICE_API_URL.startswith(("https://localhost", "https://127.0.0.1")):
        return ssl._create_unverified_context()
    return None


def _post_to_dotnet_backend(payload: dict) -> tuple[bool, str | None, dict | None]:
    url = f"{MOBILEPRICE_API_URL}/api/PricePredictions"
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
            f"Chưa kết nối được .NET Backend ({MOBILEPRICE_API_URL}): {exc.reason}",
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
  <title>MobilePrice Python AI Service — Swagger UI</title>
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
            "service": "MobilePrice Python AI Service",
            "model_ready": engine.is_trained,
            "model_mode": "trained_ml" if engine.is_trained else "demo_baseline",
            "usd_to_vnd_rate": USD_TO_VND_RATE,
            "backend_target": MOBILEPRICE_API_URL,
        }
    )


@app.route("/api/options", methods=["GET"])
def get_options():
    return jsonify(
        {
            "status": "success",
            "brands": SUPPORTED_BRANDS,
            "processor_brands": SUPPORTED_PROCESSORS,
            "ram_options": [2, 3, 4, 6, 8, 12, 16, 24],
            "storage_options": [32, 64, 128, 256, 512, 1024],
            "year_options": [2019, 2020, 2021, 2022, 2023, 2024, 2025],
            "usd_to_vnd_rate": USD_TO_VND_RATE,
            "presets": PRESET_PHONES,
        }
    )


@app.route("/api/model-info", methods=["GET"])
def get_model_info():
    engine = get_engine()
    return jsonify(
        {
            "status": "success",
            "model_ready": engine.is_trained,
            "model_mode": "trained_ml" if engine.is_trained else "demo_baseline",
            "metadata": engine.metadata,
            "algorithm_comparison": engine.comparison_report,
            "note": (
                "Đang sử dụng mô hình đã huấn luyện từ dataset."
                if engine.is_trained
                else "Chưa có file trọng số huấn luyện (.pkl). Hệ thống đang chạy bộ ước lượng Demo Baseline để kiểm thử giao diện và API; hãy bỏ CSV vào data/raw/ và chạy Jupyter Notebook hoặc python train_price_model.py."
            ),
        }
    )


@app.route("/api/reload-model", methods=["POST"])
def reload_model():
    engine = get_engine()
    loaded = engine.reload()
    return jsonify(
        {
            "status": "success",
            "model_ready": loaded,
            "model_mode": "trained_ml" if loaded else "demo_baseline",
            "message": (
                "Đã nạp thành công mô hình huấn luyện mới!"
                if loaded
                else "Chưa tìm thấy file models/regression/price_models_bundle.pkl; tiếp tục dùng chế độ Demo Baseline."
            ),
        }
    )


def _extract_json_body() -> tuple[dict | None, tuple | None]:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, (
            jsonify(
                {
                    "status": "error",
                    "message": "Request body phải là JSON hợp lệ chứa thông số cấu hình điện thoại.",
                }
            ),
            400,
        )
    if not str(payload.get("brand") or "").strip():
        return None, (
            jsonify({"status": "error", "message": "Trường 'brand' (Hãng sản xuất) là bắt buộc."}),
            400,
        )
    return payload, None


@app.route("/api/predict-preview", methods=["POST"])
def predict_preview():
    payload, err = _extract_json_body()
    if err:
        return err

    result = get_engine().predict_one(payload)
    return jsonify({"status": "success", **result})


@app.route("/api/predict-price", methods=["POST"])
def predict_price():
    payload, err = _extract_json_body()
    if err:
        return err

    result = get_engine().predict_one(payload)
    spec = result["spec"]
    now_iso = datetime.now().isoformat(timespec="seconds")

    dotnet_payload = {
        "brand": spec["brand"],
        "modelName": spec["model_name"],
        "processorBrand": spec["processor_brand"],
        "ramGb": spec["ram_gb"],
        "storageGb": spec["storage_gb"],
        "batteryMah": spec["battery_mah"],
        "screenInches": spec["screen_inches"],
        "backCamMp": spec["back_cam_mp"],
        "frontCamMp": spec["front_cam_mp"],
        "weightG": spec["weight_g"],
        "launchedYear": spec["launched_year"],
        "predictedPriceUsd": result["predicted_price_usd"],
        "predictedPriceVnd": result["predicted_price_vnd"],
        "minPriceUsd": result["price_range_usd"]["min"],
        "maxPriceUsd": result["price_range_usd"]["max"],
        "segmentCode": result["segment_code"],
        "segmentLabel": result["segment_label"],
        "algorithm": result["algorithm"],
        "confidenceScore": result["confidence_score"],
        "predictedAt": now_iso,
        "note": spec["note"],
    }

    db_saved, db_msg, db_record = _post_to_dotnet_backend(dotnet_payload)

    memory_item = {
        "predictionId": (db_record or {}).get("predictionId", len(_prediction_history) + 1),
        **dotnet_payload,
        "database_saved": db_saved,
    }
    _save_memory_record(memory_item)

    return jsonify(
        {
            "status": "success",
            **result,
            "database_saved": db_saved,
            "database_message": db_msg,
            "saved_record": db_record,
        }
    )


@app.route("/api/predict-batch", methods=["POST"])
def predict_batch():
    uploaded = request.files.get("file")
    if uploaded is None or not uploaded.filename:
        return (
            jsonify({"status": "error", "message": "Vui lòng chọn một file .csv trong trường 'file'."}),
            400,
        )

    raw_bytes = uploaded.read()
    if not raw_bytes:
        return jsonify({"status": "error", "message": "File CSV rỗng."}), 400

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            tmp.write(raw_bytes)
            tmp_path = Path(tmp.name)

        cleaned_df = load_and_clean_dataset(tmp_path)
    except Exception as exc:
        return jsonify({"status": "error", "message": f"Không đọc được file CSV: {exc}"}), 400
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    if cleaned_df.empty:
        return jsonify({"status": "error", "message": "Không có dòng dữ liệu hợp lệ nào trong file CSV."}), 400

    limit_df = cleaned_df.head(500)
    engine = get_engine()
    items = []
    for idx, row in limit_df.iterrows():
        row_dict = row.to_dict()
        pred = engine.predict_one(row_dict)
        actual_usd = (
            round(float(row_dict["price_usd"]), 2)
            if "price_usd" in row_dict and row_dict["price_usd"] is not None
            else None
        )
        items.append(
            {
                "row_index": int(idx) + 1,
                "brand": pred["spec"]["brand"],
                "model_name": row_dict.get("model_name") or pred["spec"]["model_name"],
                "processor_brand": pred["spec"]["processor_brand"],
                "ram_gb": pred["spec"]["ram_gb"],
                "storage_gb": pred["spec"]["storage_gb"],
                "battery_mah": pred["spec"]["battery_mah"],
                "screen_inches": pred["spec"]["screen_inches"],
                "launched_year": pred["spec"]["launched_year"],
                "actual_price_usd": actual_usd,
                "predicted_price_usd": pred["predicted_price_usd"],
                "predicted_price_vnd": pred["predicted_price_vnd"],
                "segment_code": pred["segment_code"],
                "segment_label": pred["segment_label"],
                "algorithm": pred["algorithm_label"],
            }
        )

    prices = [x["predicted_price_usd"] for x in items]
    return jsonify(
        {
            "status": "success",
            "filename": uploaded.filename,
            "total_rows": len(items),
            "model_mode": "trained_ml" if engine.is_trained else "demo_baseline",
            "summary": {
                "min_price_usd": round(min(prices), 2),
                "max_price_usd": round(max(prices), 2),
                "avg_price_usd": round(sum(prices) / len(prices), 2),
            },
            "items": items,
        }
    )


@app.route("/api/predictions", methods=["GET"])
def get_memory_predictions():
    return jsonify({"status": "success", "predictions": _prediction_history})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("FLASK_DEBUG", "0") == "1")
