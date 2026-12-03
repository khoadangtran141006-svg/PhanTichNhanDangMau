# Sơ đồ luồng API — ASP.NET Core 10 Backend (`SpamGuard.Api`, Port `5049`)

Tài liệu mô tả luồng xử lý của toàn bộ các endpoint trong kiến trúc 4 lớp (`SpamGuard.Api` → `SpamGuard.Application` → `SpamGuard.Infrastructure` → `SpamGuard.Domain`).

- **Swagger UI Kép (.NET + Python AI):** `http://127.0.0.1:5049/swagger`
- **Cơ chế lưu trữ:** SQL Server (qua Dapper) với cơ chế tự động fallback sang file JSON cục bộ `predictions_local.json` khi SQL Server chưa kết nối được (`SqlException`).

---

## Nhóm 1: `SpamPredictionsController` (`/api/SpamPredictions`)

### 1. `GET /api/SpamPredictions` — Lấy danh sách lịch sử phân loại (có tìm kiếm & lọc nhãn)

```mermaid
flowchart TD
    A["Client gửi GET /api/SpamPredictions?search=...&label=..."] --> B["SpamPredictionsController.GetAll(search, label)"]
    B --> C["SpamPredictionService.GetAllAsync(search, label)"]
    C --> D["SpamPredictionRepository.GetAllAsync()"]
    D --> E{"Kết nối SQL Server thành công?"}
    E -- "Có" --> F["Truy vấn SELECT ... FROM SpamPredictions WHERE ... ORDER BY PredictionId DESC (Dapper)"]
    E -- "SqlException" --> G["Fallback: Đọc predictions_local.json & lọc bằng LINQ trên RAM"]
    F --> H["Map sang IReadOnlyList<SpamPredictionResponse>"]
    G --> H
    H --> I["Trả về 200 OK (JSON array)"]
    D -- "DbException khác" --> J["Trả về 503 Service Unavailable"]
```

### 2. `GET /api/SpamPredictions/stats` — Thống kê tổng hợp Spam / Ham

```mermaid
flowchart TD
    A["Client gửi GET /api/SpamPredictions/stats"] --> B["SpamPredictionsController.GetStats()"]
    B --> C["SpamPredictionService.GetStatsAsync()"]
    C --> D["Gọi _repository.GetAllAsync() (SQL Server hoặc JSON fallback)"]
    D --> E["Tính TotalPredictions, SpamCount, HamCount, SpamRatePct, AverageConfidence"]
    E --> F["Trả về 200 OK (SpamPredictionStatsResponse)"]
    D -- "DbException" --> G["Trả về 503 Service Unavailable"]
```

### 3. `GET /api/SpamPredictions/{id}` — Xem chi tiết bản ghi theo ID

```mermaid
flowchart TD
    A["Client gửi GET /api/SpamPredictions/{id}"] --> B["SpamPredictionsController.GetById(id)"]
    B --> C["SpamPredictionService.GetByIdAsync(id) -> Repository"]
    C --> D{"Tìm thấy bản ghi (SQL Server hoặc JSON fallback)?"}
    D -- "Không (null)" --> E["Trả về 404 Not Found"]
    D -- "Có" --> F["Map sang SpamPredictionResponse & trả về 200 OK"]
    C -- "DbException" --> G["Trả về 503 Service Unavailable"]
```

### 4. `POST /api/SpamPredictions` — Tạo & lưu bản ghi phân loại mới

```mermaid
flowchart TD
    A["Client / Python AI gửi POST /api/SpamPredictions (CreateSpamPredictionRequest)"] --> B["SpamPredictionsController.Create(request)"]
    B --> C["SpamPredictionService.CreateAsync(request)"]
    C --> D{"BodyPreview và Subject đều rỗng?"}
    D -- "Có" --> E["Ném ArgumentException -> 400 Bad Request"]
    D -- "Không" --> F["Chuẩn hóa PredictedLabel ('spam'/'ham'), PredictedClass (1/0), Clamp xác suất [0..1], gán CreatedAt"]
    F --> G["SpamPredictionRepository.CreateAsync(entity)"]
    G --> H{"SQL Server khả dụng?"}
    H -- "Có" --> I["INSERT INTO SpamPredictions ... OUTPUT INSERTED.PredictionId"]
    H -- "SqlException" --> J["Fallback: Sinh PredictionId mới & ghi vào predictions_local.json"]
    I --> K["Trả về 201 CreatedAtAction (GetById)"]
    J --> K
    G -- "DbException khác" --> L["Trả về 503 Service Unavailable"]
```

### 5. `DELETE /api/SpamPredictions/{id}` — Xóa bản ghi phân loại

```mermaid
flowchart TD
    A["Client gửi DELETE /api/SpamPredictions/{id}"] --> B["SpamPredictionsController.Delete(id)"]
    B --> C["SpamPredictionService.DeleteAsync(id) -> Repository"]
    C --> D{"Xóa thành công (SQL Server hoặc JSON fallback)?"}
    D -- "Không tìm thấy (false)" --> E["Trả về 404 Not Found"]
    D -- "Thành công (true)" --> F["Trả về 200 OK (Xóa bản ghi thành công)"]
    C -- "DbException" --> G["Trả về 503 Service Unavailable"]
```

---

## Nhóm 2: `PythonApiProxyController` (`/python-api/...`) — Reverse Proxy & Swagger Kép

### 6. `GET /python-api/openapi.json` — Tích hợp OpenAPI của Python vào Swagger .NET

```mermaid
sequenceDiagram
    actor SwaggerUI as Swagger UI (.NET :5049)
    participant Proxy as PythonApiProxyController
    participant Flask as Python Flask (:5000)

    SwaggerUI->>Proxy: GET /python-api/openapi.json
    Proxy->>Flask: GET /openapi.json
    alt Thành công & JSON hợp lệ
        Flask-->>Proxy: OpenAPI JSON gốc
        Proxy->>Proxy: Ghi đè servers = [{"url": "/python-api"}]
        Proxy-->>SwaggerUI: 200 OK (application/json)
    else JSON không hợp lệ
        Proxy-->>SwaggerUI: 502 Bad Gateway
    else Python AI không phản hồi
        Proxy-->>SwaggerUI: 503 Service Unavailable
    end
```

### 7. Chuyển tiếp 8 Endpoint Python AI qua `/python-api/api/*`

Áp dụng cho:
- `GET /python-api/api/health`
- `GET /python-api/api/samples`
- `GET /python-api/api/model-info`
- `GET /python-api/api/predictions`
- `POST /python-api/api/reload-model`
- `POST /python-api/api/predict-preview`
- `POST /python-api/api/predict-email`
- `POST /python-api/api/predict-batch`

```mermaid
flowchart TD
    A["Client / Frontend / Swagger gửi request tới /python-api/api/*"] --> B["PythonApiProxyController nhận request + QueryString + Content-Type + Body"]
    B --> C["Tạo HttpRequestMessage chuyển tiếp tới Python Flask (http://127.0.0.1:5000/api/*)"]
    C --> D{"Python Flask phản hồi?"}
    D -- "Có" --> E["Giữ nguyên StatusCode, Content-Type & ByteArray trả về cho Client"]
    D -- "HttpRequestException (không kết nối được)" --> F["Trả về 503 Service Unavailable (Unable to reach the Python AI service)"]
```
