# Hệ thống nhận diện điện thoại trong tiết học

Ứng dụng gồm giao diện web tĩnh và API FastAPI. YOLO đề xuất vị trí điện thoại, CNN xác nhận; PhoneTracker giữ trạng thái phát hiện tối đa 1,5 giây khi mất khung hình. Hệ thống không nhận diện hoặc theo dõi từng người.

## Cấu trúc

- `backend/`: FastAPI, SQLAlchemy/SQLite, pipeline YOLO + PhoneDetector, runtime theo phiên.
- `frontend/`: HTML/CSS/JavaScript thuần, không cần build.
- `postman/ClassroomPhone.postman_collection.json`: request kiểm tra API.
- `legacy_desktop/`: ứng dụng desktop cũ, không thuộc luồng web.

## Chạy trên Windows

Cần Python 3.11 và PowerShell. Tại thư mục gốc, chạy backend:

```powershell
.\run_backend.ps1
```

Script tạo `backend/.venv`, cài `backend/requirements.txt` rồi khởi động Uvicorn ở `http://localhost:8000`. Tải model YOLO/CNN có thể khiến lần phân tích đầu tiên chậm.

Trong PowerShell thứ hai, chạy frontend:

```powershell
.\run_frontend.ps1
```

Mở `http://localhost:5500`, chọn **Bắt đầu** và cho phép dùng camera. Swagger ở `http://localhost:8000/docs`; tình trạng dịch vụ ở `http://localhost:8000/health`.

Để chạy API mà không nạp AI khi phát triển giao diện/API:

```powershell
$env:VISION_ENABLED = "false"
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

## API

Tất cả endpoint nghiệp vụ dùng prefix `/api/v1`; `/health` giữ nguyên.

| Method | Endpoint | Chức năng |
| --- | --- | --- |
| `GET` | `/health` | Trạng thái API, database, AI |
| `POST` | `/api/v1/sessions` | Tạo phiên, không cần request body |
| `GET` | `/api/v1/sessions` | Liệt kê phiên mới nhất trước, chỉ gồm ID và giờ bắt đầu/kết thúc |
| `POST` | `/api/v1/sessions/{id}/end` | Kết thúc phiên; trả `409` nếu phiên đã kết thúc |
| `DELETE` | `/api/v1/sessions/{id}` | Xóa phiên |
| `POST` | `/api/v1/sessions/{id}/analyze` | Phân tích một ảnh multipart với field `file` |

Kết quả phân tích gồm `phones`, `phone_count`, `phone_detected`, `phone_events`, `frames_processed`, `runtime_seconds`, `average_fps` và `processing_ms`. Ảnh chỉ được đọc để xử lý trong bộ nhớ; không ghi ảnh ra đĩa hoặc database. Runtime và các bộ đếm chỉ tồn tại trong bộ nhớ của tiến trình.

## Database

Schema mới có bảng `sessions` với các cột `id`, `status`, `started_at`, `ended_at`. SQLAlchemy `create_all` không tự chuyển đổi bảng cũ. Nếu trước đây đã chạy ứng dụng, hãy dừng backend và xóa `backend/focus_monitor.db` một lần trước khi khởi động phiên bản này. File database được `.gitignore` bỏ qua.

## Quyền riêng tư

Hệ thống không yêu cầu tên, mã sinh viên, tên môn học/bài thi; không nhận diện khuôn mặt, hướng nhìn hoặc hướng đầu; không tính điểm tập trung cá nhân. Hệ thống chỉ phân tích điện thoại trong khung hình, không lưu ảnh/khung hình, không định danh hay theo dõi cá nhân. Database chỉ lưu ID phiên, trạng thái và thời điểm bắt đầu/kết thúc.
