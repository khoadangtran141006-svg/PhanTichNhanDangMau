# Sơ đồ luồng API — Python Flask AI Service (Port `5000`)

Tài liệu mô tả luồng xử lý chi tiết của từng endpoint trong `app/app.py` (kết hợp `src/inference/predict.py`, `src/data/clean_data.py`, `src/features/feature_extraction.py`).

- **Swagger UI độc lập:** `http://127.0.0.1:5000/swagger`
- **OpenAPI Spec:** `http://127.0.0.1:5000/openapi.json`
- **Target .NET Backend:** `SPAMGUARD_API_URL` (mặc định `http://127.0.0.1:5049`)

---

## 1. `GET /`, `GET /swagger`, `GET /openapi.json` — Tài liệu API & Swagger UI

```mermaid
flowchart TD
    A["Client gửi GET / hoặc /swagger hoặc /openapi.json"] --> B{"Đường dẫn là gì?"}
    B -- "/" --> C["Redirect HTTP 302 sang /swagger"]
    B -- "/openapi.json" --> D["Trả về JSON OPENAPI_SPEC (app/openapi.py)"]
    B -- "/swagger" --> E["Trả về HTML nhúng SwaggerUIBundle trỏ tới /openapi.json"]
```

---

## 2. `GET /api/health` — Kiểm tra trạng thái dịch vụ & mô hình

```mermaid
flowchart TD
    A["Client gửi GET /api/health"] --> B["Gọi get_inference_state() đọc _CACHE"]
    B --> C{"_CACHE đã load chưa?"}
    C -- "Chưa" --> D["Chạy reload_inference_models() nạp .pkl vào RAM"]
    C -- "Rồi" --> E["Lấy state hiện tại trong RAM"]
    D --> E
    E --> F["Kiểm tra file *.csv trong data/raw/"]
    F --> G["Trả về JSON 200 OK (status, model_ready, model_mode, winner, available_models, dataset_present, backend_target)"]
```

---

## 3. `GET /api/samples` — Lấy danh sách email mẫu (Spam / Ham)

```mermaid
flowchart TD
    A["Client gửi GET /api/samples"] --> B["Đọc hằng số PRESET_EMAILS trong app/app.py"]
    B --> C["Trả về JSON 200 OK (status: success, presets: [...])"]
```

---

## 4. `POST /api/predict-preview` — Phân loại nhanh (Không lưu Database)

```mermaid
flowchart TD
    A["Client gửi POST /api/predict-preview (sender, subject, body, model_name)"] --> B["Parse JSON payload"]
    B --> C{"subject và body đều rỗng?"}
    C -- "Có" --> D["Trả về 400 Bad Request"]
    C -- "Không" --> E["Gọi predict_email(text, model_name, subject, sender)"]
    E --> F["Làm sạch văn bản (clean_email_text) & trích xuất tín hiệu (extract_email_signal_stats)"]
    F --> G{"model_ready = True?"}
    G -- "Có" --> H["Biến đổi TF-IDF + dự đoán bằng 3 mô hình (.pkl): Naive Bayes, SVM, Logistic Regression"]
    G -- "Chưa" --> I["Chạy _demo_baseline_probabilities() dựa trên từ khóa & tín hiệu"]
    H --> J["Lưu bản ghi vào _prediction_history (RAM, tối đa 500 bản ghi)"]
    I --> J
    J --> K["Gán database_saved = False (chế độ kiểm tra nhanh)"]
    K --> L["Trả về JSON 200 OK kèm nhãn, xác suất, risk_level, top TF-IDF terms"]
```

---

## 5. `POST /api/predict-email` — Phân loại Email & Lưu vào .NET Backend / SQL Server

```mermaid
sequenceDiagram
    actor Client as Frontend / Swagger / Postman
    participant Flask as Python Flask (:5000)
    participant Predict as src/inference/predict.py
    participant DotNet as .NET SpamGuard.Api (:5049)

    Client->>Flask: POST /api/predict-email (sender, subject, body, model_name, note)
    alt subject & body đều rỗng
        Flask-->>Client: 400 Bad Request
    else Hợp lệ
        Flask->>Predict: predict_email(text, model_name, subject, sender)
        Predict-->>Flask: Kết quả dự đoán (predicted_label, spam_probability, algorithm, processing_ms...)
        Flask->>Flask: Lưu vào _prediction_history (RAM)
        Flask->>DotNet: POST /api/SpamPredictions (JSON payload)
        alt .NET Backend phản hồi 2xx
            DotNet-->>Flask: 201 Created (database_record)
            Flask-->>Client: 200 OK (database_saved: true, database_record)
        else Lỗi kết nối / HTTP lỗi
            DotNet-->>Flask: Error / Timeout
            Flask-->>Client: 200 OK (database_saved: false, database_message: chi tiết lỗi)
        end
    end
```

---

## 6. `POST /api/predict-batch` — Quét hàng loạt từ tệp CSV

```mermaid
flowchart TD
    A["Client gửi POST /api/predict-batch (multipart/form-data: file)"] --> B{"Có file hợp lệ trong request.files?"}
    B -- "Không" --> C["Trả về 400 Bad Request"]
    B -- "Có" --> D["Lưu tạm file .csv bằng tempfile"]
    D --> E["Gọi load_and_clean_dataset(tmp_path, deduplicate=False)"]
    E --> F{"Đọc & chuẩn hóa cột thành công?"}
    F -- "Lỗi" --> G["Xóa file tạm & trả về 400 Bad Request"]
    F -- "Thành công" --> H["Xóa file tạm (finally)"]
    H --> I["Gọi predict_batch_dataframe(df, model_name='auto', max_rows=10000)"]
    I --> J["Tính summary (total_rows, spam_count, ham_count, spam_rate_pct)"]
    J --> K["Trả về JSON 200 OK (filename, summary, items)"]
```

---

## 7. `GET /api/model-info` — Xem thông tin & bảng đối sánh 3 mô hình

```mermaid
flowchart TD
    A["Client gửi GET /api/model-info"] --> B["Gọi get_inference_state() lấy metadata & algorithm_comparison"]
    B --> C["Liệt kê danh sách file *.csv trong data/raw/"]
    C --> D["Trả về JSON 200 OK (model_ready, model_mode, winner, available_models, raw_csv_files, metadata, algorithm_comparison)"]
```

---

## 8. `POST /api/reload-model` — Nạp nóng lại TF-IDF & Mô hình (.pkl)

```mermaid
flowchart TD
    A["Client gửi POST /api/reload-model"] --> B["Gọi reload_inference_models()"]
    B --> C["Nạp tfidf_vectorizer.pkl từ models/classification/tfidf_vectorizer/"]
    C --> D["Nạp 3 model .pkl + metrics.json (naive_bayes, svm, logistic_regression)"]
    D --> E["Đọc model_metadata.json & algorithm_comparison.json"]
    E --> F["Cập nhật _CACHE trong RAM & xác định winner"]
    F --> G["Trả về JSON 200 OK (model_ready, model_mode, winner, available_models, message)"]
```

---

## 9. `GET /api/predictions` — Lấy lịch sử dự đoán lưu tạm trong RAM

```mermaid
flowchart TD
    A["Client gửi GET /api/predictions"] --> B["Đọc danh sách _prediction_history trong RAM (tối đa 500 bản ghi gần nhất)"]
    B --> C["Trả về JSON 200 OK (status: success, count, items)"]
```
