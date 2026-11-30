# MobilePrice ML — Hệ thống Dự đoán Giá Điện thoại Thông minh

Ứng dụng dự đoán giá khởi điểm điện thoại thông minh (USD & VNĐ) dựa trên thông số kỹ thuật phần cứng, được xây dựng theo kiến trúc 3 tầng dịch vụ: **React 19 + TypeScript + Vite**, **ASP.NET Core 10 Clean Architecture (Swagger Gateway + Dapper + SQL Server)** và **Python Flask AI Service + Jupyter Notebook**.

## Chức năng chính

- **Dự đoán giá theo cấu hình đơn lẻ:** Nhập thông số phần cứng (Hãng, Dòng Chip, RAM, ROM, Pin, Màn hình, Camera trước/sau, Trọng lượng, Năm ra mắt) hoặc chọn nhanh mẫu máy tham chiếu.
- **Đối chiếu đồng thời 4 thuật toán Hồi quy:** Hiển thị song song kết quả của **Random Forest**, **Gradient Boosting**, **Ridge Regression** và **Linear Regression** kèm phân khúc giá (`Giá rẻ`, `Tầm trung`, `Cận cao cấp`, `Flagship`).
- **Dự đoán hàng loạt bằng file CSV:** Hỗ trợ kéo thả trực tiếp định dạng `Mobiles Dataset (2025).csv` trên Kaggle và xuất báo cáo CSV.
- **Nhật ký & Thống kê SQL Server:** Lưu trữ, tìm kiếm, lọc theo phân khúc và xuất CSV lịch sử dự đoán thông qua ASP.NET Core 10 + Dapper.
- **Swagger UI kép & Chế độ chờ Dataset (`Demo Baseline`):** Toàn bộ giao diện và API hoạt động ngay lập tức trước khi nạp dataset; khi có file CSV huấn luyện, chỉ cần chạy Notebook và bấm **Nạp lại mô hình** ngay trên Web.

## Công nghệ sử dụng

| Thành phần | Công nghệ | Nhiệm vụ |
|---|---|---|
| Giao diện (Frontend) | React 19, TypeScript, Vite, Tailwind CSS v4 | Nhập cấu hình, upload CSV hàng loạt, biểu đồ thống kê, nhật ký |
| Dịch vụ AI | Python, Flask, scikit-learn, pandas, joblib | Tiền xử lý, Feature Engineering, dự đoán hồi quy & OpenAPI 3.0 |
| API nghiệp vụ & Swagger | ASP.NET Core 10, Clean Architecture, Dapper, Swashbuckle | Quản lý lịch sử dự đoán và gộp tài liệu Swagger (.NET + Python) |
| Cơ sở dữ liệu | Microsoft SQL Server (`MobilePrice`) | Bảng `dbo.PricePredictions` (tự động tạo khi kết nối LocalDB/SQLEXPRESS) |
| Huấn luyện & Thực nghiệm | Jupyter Notebook (`notebooks/`), `train_price_model.py` | EDA, làm sạch dữ liệu chuỗi, 5-Fold Cross-Validation |

## Kiến trúc hệ thống

```text
Trình duyệt (React 19 + Vite — cổng 5173)
  ├─ /python-api/* ──► Python Flask AI Service (cổng 5000)
  │                      1. Chuẩn hóa thông số & tạo đặc trưng tổ hợp (Feature Engineering)
  │                      2. Suy luận trên 4 mô hình Hồi quy (hoặc Demo Baseline nếu chưa nạp CSV)
  │                      3. Trả giá USD/VNĐ, khoảng giá tham khảo, phân khúc & bảng so sánh
  │                              │
  │                              └─ POST /api/PricePredictions ─► ASP.NET Core 10 API (cổng 5049)
  └─ /backend-api/* ────────────────────────────────────────────►   ├─ Swagger UI kép (/swagger)
                                                                    └─ Dapper ─► SQL Server (MobilePrice)
```

## Hướng dẫn khởi chạy nhanh (Trước cả khi nạp Dataset)

### Cách 1: Chạy tự động bằng 1 lệnh PowerShell
```powershell
.\run_price_system.ps1
```

### Cách 2: Chạy từng dịch vụ riêng biệt

1. **Dịch vụ Python AI (cổng 5000):**
   ```powershell
   pip install -r requirements.txt
   python app\app.py
   ```
   Swagger độc lập của Python: `http://127.0.0.1:5000/swagger`

2. **Backend .NET 10 & Swagger kép (cổng 5049):**
   ```powershell
   dotnet run --project Backend\src\MobilePrice.Api --launch-profile http
   ```
   Swagger UI tích hợp (.NET + Python AI): `http://127.0.0.1:5049/swagger`

3. **Giao diện React Vite (cổng 5173):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Mở trình duyệt tại: `http://localhost:5173`

## Quy trình nạp Dataset Kaggle & Huấn luyện sau (Mỗi thuật toán 1 thư mục, 1 file Notebook)

Thư mục `notebooks/` được tổ chức tách biệt từng thuật toán thành từng thư mục và file `.ipynb` độc lập để từng thành viên trong nhóm phụ trách riêng mà không xung đột Git:

```text
notebooks/
├── 00_eda_data_cleaning/eda_data_cleaning.ipynb      # Khám phá dữ liệu & làm sạch chuỗi
├── 01_linear_regression/linear_regression.ipynb      # Thuật toán 1: Linear Regression (OLS)
├── 02_ridge_regression/ridge_regression.ipynb        # Thuật toán 2: Ridge Regression (L2)
├── 03_knn_regressor/knn_regressor.ipynb              # Thuật toán 3: KNN Regressor
├── 04_random_forest/random_forest.ipynb              # Thuật toán 4: Random Forest Regressor
├── 05_gradient_boosting/gradient_boosting.ipynb      # Thuật toán 5: Gradient Boosting Regressor
└── 06_model_comparison/model_comparison.ipynb        # Tổng hợp đối sánh cả 5 thuật toán
```

1. Tải bộ dữ liệu **[Mobiles Dataset (2025)](https://www.kaggle.com/datasets/abdulmalik1518/mobiles-dataset-2025)** từ Kaggle và đặt file `.csv` vào thư mục `data/raw/`.
2. Chạy `00_eda_data_cleaning/eda_data_cleaning.ipynb`, sau đó chạy từng file Notebook của từng thuật toán (`01` $\rightarrow$ `05`) và tổng hợp ở `06_model_comparison/model_comparison.ipynb` *(hoặc chạy nhanh cả 5 bằng lệnh CLI: `python train_price_model.py`)*.
3. Mỗi thuật toán tự xuất file trọng số riêng tại `models/regression/<ten_thuat_toan>/<ten_thuat_toan>_model.pkl` kèm `metrics.json`, đồng thời tự động đồng bộ gói model phục vụ Web & API.
4. Vào tab **Thống kê & Mô hình** trên giao diện Web, bấm **Nạp lại mô hình (.pkl)** để áp dụng ngay lập tức.
