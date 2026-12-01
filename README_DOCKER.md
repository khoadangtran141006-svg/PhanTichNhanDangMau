# Docker Setup cho OnlineProctor ML (Nhánh NDDT)

Tài liệu hướng dẫn triển khai toàn bộ 4 dịch vụ của hệ thống **Phát hiện sử dụng điện thoại khi học Online** bằng Docker Compose:

- **React 19 / Vite Frontend:** `http://localhost:5173`
- **ASP.NET Core 10 API & Swagger Kép:** `http://localhost:5049/swagger`
- **Python Flask AI Service & OpenAPI:** `http://localhost:5000/swagger`
- **SQL Server 2022:** `localhost,14330` (ánh xạ sang cổng container `1433`)

## Cấu trúc các tệp Docker trong dự án

- `docker-compose.yml` — Điều phối 4 container (`sqlserver`, `backend`, `python-api`, `frontend`)
- `.dockerignore` — Loại bỏ cache, `.venv`, `node_modules`, `bin/obj` khi build image
- `.env.docker.example` — Mẫu cấu hình mật khẩu `MSSQL_SA_PASSWORD` và cổng SQL Server
- `Backend/Dockerfile` — Multi-stage build `.NET 10 SDK` $\rightarrow$ `aspnet:10.0`
- `app/Dockerfile` — Container dịch vụ Python AI (`OpenCV`, `scikit-learn`, `Flask`)
- `frontend/Dockerfile` — Container giao diện React 19 + Vite

## Hướng dẫn khởi chạy bằng Docker Compose

1. Bật **Docker Desktop** (WSL 2 backend).
2. Tại thư mục gốc dự án, tạo tệp `.env` từ mẫu:
   ```powershell
   Copy-Item .env.docker.example .env
   ```
3. Khởi dựng và chạy ngầm cả 4 dịch vụ:
   ```powershell
   docker compose up --build -d
   ```
4. Kiểm tra trạng thái container:
   ```powershell
   docker compose ps
   docker compose logs --tail=80
   ```
5. Mở trình duyệt:
   - Giao diện Web: `http://localhost:5173`
   - Swagger UI Kép (.NET 10 + Python AI): `http://localhost:5049/swagger`
   - Swagger độc lập Python AI: `http://localhost:5000/swagger`

## Dừng / Đặt lại hệ thống

- Dừng các container nhưng giữ nguyên dữ liệu SQL Server:
  ```powershell
  docker compose down
  ```
- Xóa cả container và volume dữ liệu SQL Server:
  ```powershell
  docker compose down -v
  ```
