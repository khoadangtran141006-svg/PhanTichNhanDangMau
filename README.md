# OnlineProctor ML — Hệ thống Phân loại Ảnh Phát hiện Sử dụng Điện thoại khi Học Online

Hệ thống nhận dạng mẫu tự động phát hiện hành vi sử dụng điện thoại (`phone = 1` vs `no_phone = 0`) từ ảnh chụp khung hình học tập / thi trực tuyến và Webcam thời gian thực, xây dựng theo kiến trúc 3 tầng đồng bộ: **React 19 + TypeScript + Vite**, **ASP.NET Core 10 Clean Architecture (Swagger Kép + Dapper + SQL Server / JSON Fallback)** và **Python Flask AI Service + Jupyter Notebooks**.

## Quy trình Nhận dạng Mẫu 7 Bước

```text
┌─────────────────────────────────────────────────────────────┐
│ BƯỚC 1: THU THẬP & GÁN LẠI NHÃN DỮ LIỆU                     │
│ Dataset: Online Proctoring System (~9,865 ảnh, 6 class gốc) │
│ → Ánh xạ nhị phân: "phone" (1) vs "no_phone" (0)            │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ BƯỚC 2: TIỀN XỬ LÝ ẢNH (OpenCV — src/data/preprocess_data)  │
│ - Resize cố định 128×128 (INTER_AREA)                       │
│ - Chuyển ảnh đa cấp xám (Grayscale)                         │
│ - Cân bằng biểu đồ xám (Histogram Equalization)             │
│ - Chuẩn hóa giá trị pixel về đoạn [0, 1]                    │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ BƯỚC 3: TRÍCH ĐẶC TRƯNG (src/features/feature_extraction)   │
│ - HOG (1,764 chiều): Đặc trưng hình dạng cạnh bàn tay/máy   │
│ - Spatial LBP (256 chiều): Đặc trưng kết cấu mặt kính/vỏ    │
│ - Color Histogram (144 chiều): Phân bố màu HSV + RGB        │
│ → Hợp nhất thành 1 vector duy nhất 2,164 chiều / mỗi ảnh    │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ BƯỚC 4: CHIA TẬP DỮ LIỆU                                    │
│ 80% Train / 20% Test (Stratified Split, random_state = 42)  │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ BƯỚC 5: HUẤN LUYỆN 4 MÔ HÌNH (Mỗi thuật toán 1 thư mục riêng)│
│ 1. KNN Classifier (01_knn_classifier)                       │
│ 2. SVM Classifier - RBF (02_svm_classifier)                 │
│ 3. Logistic Regression - L2 (03_logistic_regression)        │
│ 4. Random Forest Classifier (04_random_forest)              │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ BƯỚC 6: ĐÁNH GIÁ & SO SÁNH (05_model_comparison)            │
│ - Accuracy, Precision, Recall, F1-score, ROC-AUC            │
│ - Confusion Matrix cho từng mô hình                         │
│ - Xếp hạng mô hình tốt nhất dựa trên 2 tiêu chí (F1 & ms)   │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│ BƯỚC 7: TRIỂN KHAI WEB, WEBCAM REALTIME & SWAGGER API       │
│ - Python Flask AI + OpenAPI 3.0 (cổng 5000)                 │
│ - ASP.NET Core 10 Swagger Kép + SQL Server (cổng 5049)      │
│ - React 19 Vite UI: Upload ảnh, Webcam, Batch CSV (5173)    │
└─────────────────────────────────────────────────────────────┘
```

## Tài liệu Thuyết trình & Bảo vệ Đồ án

- **[docs/KICH_BAN_THUYET_TRINH_VA_LUONG_API.md](docs/KICH_BAN_THUYET_TRINH_VA_LUONG_API.md):** Trả lời chi tiết toàn bộ **10 mục kịch bản bảo vệ**, nguồn gốc dataset, mô tả toán học từng mô hình, đánh giá theo 2 tiêu chí, **sơ đồ luồng cho từng Endpoint API** và tổng kết khó khăn/trải nghiệm.
- **[docs/DAN_Y_SLIDE_PPT.md](docs/DAN_Y_SLIDE_PPT.md):** Bố cục 14 Slide PowerPoint kèm gợi ý hình ảnh minh họa trực quan cho buổi báo cáo.
- **[docs/ML_LIFECYCLE.md](docs/ML_LIFECYCLE.md):** Tài liệu vòng đời học máy và sơ đồ kiến trúc trong `docs/diagrams/`.
- **[postman/OnlineProctor_ML.postman_collection.json](postman/OnlineProctor_ML.postman_collection.json):** Bộ Postman Collection + Environment (`OnlineProctor_Local.postman_environment.json`) kiểm thử toàn bộ API.

## Dọn sạch thư mục cũ nếu chuyển nhánh từ `main` / `Khoi` trên Windows

Khi chuyển nhánh (`git checkout NDDT`) từ `main` hoặc `Khoi` trên cùng một thư mục Windows, Git không tự xóa các thư mục untracked/gitignored cũ (`backend/.venv`, `backend/app`, `MobilePrice.*`...). Chỉ cần chạy 1 lệnh sau tại thư mục gốc để dọn sạch hoàn toàn và chuẩn hóa tên thư mục hoa `Backend` giống hệt cấu trúc chuẩn:

```powershell
.\clean_backend.ps1
```

## Cấu trúc Thư mục Dự án

```text
├── app/                                            # Tầng Python Flask AI Service & OpenAPI 3.0 (cổng 5000)
├── Backend/                                        # Tầng ASP.NET Core 10 Clean Architecture & Swagger Kép (5049)
├── data/
│   ├── raw/                                        # Nơi giải nén bộ Online Proctoring System (9,865 ảnh, 6 class)
│   ├── processed/                                  # Lưu dataset_manifest.csv & cache đặc trưng extracted_features.npz
│   └── samples/                                    # 4 ảnh mẫu tự sinh để test nhanh UI/Swagger trước khi nạp dataset
├── database/init_onlineproctor_sqlserver.sql       # Script tạo DB OnlineProctor & bảng dbo.PhoneDetections
├── docs/                                           # Kịch bản thuyết trình 10 mục, sơ đồ luồng API & dàn ý Slide PPT
├── frontend/                                       # Giao diện React 19 + TypeScript + Vite + Tailwind CSS v4 (5173)
├── models/classification/                          # Trọng số .pkl & metrics.json riêng cho từng thuật toán
│   ├── knn_classifier/
│   ├── svm_classifier/
│   ├── logistic_regression/
│   └── random_forest/
├── notebooks/                                      # Mỗi thuật toán tách riêng 1 thư mục & 1 file .ipynb độc lập
│   ├── 00_eda_preprocessing/eda_preprocessing.ipynb
│   ├── 01_knn_classifier/knn_classifier.ipynb
│   ├── 02_svm_classifier/svm_classifier.ipynb
│   ├── 03_logistic_regression/logistic_regression.ipynb
│   ├── 04_random_forest/random_forest.ipynb
│   └── 05_model_comparison/model_comparison.ipynb
├── outputs/results/                                # Bảng đối sánh tổng hợp algorithm_comparison.json
├── postman/                                        # Bộ sưu tập request kiểm thử API trên Postman
├── src/                                            # Core ML: OpenCV preprocessing, HOG+LBP+ColorHist, 4 Classifiers
├── tests/                                          # Unit & API Integration Tests (pytest)
└── train_phone_model.py                            # Script CLI huấn luyện đồng loạt cả 4 thuật toán
```

## Hướng dẫn Khởi chạy Hệ thống (Chạy được ngay trước cả khi nạp Dataset)

### Cách 1: Khởi chạy tự động bằng 1 lệnh PowerShell
```powershell
.\run_proctor_system.ps1
```

### Cách 2: Khởi chạy từng dịch vụ riêng biệt
1. **Python Flask AI Service (cổng 5000):**
   ```powershell
   pip install -r requirements.txt
   python app\app.py
   ```
   Swagger độc lập của Python: `http://127.0.0.1:5000/swagger`

2. **Backend .NET 10 & Swagger Kép (cổng 5049):**
   ```powershell
   dotnet run --project Backend\src\OnlineProctor.Api --launch-profile http
   ```
   Swagger tích hợp (.NET 10 + Python AI): `http://127.0.0.1:5049/swagger`

3. **Giao diện React 19 Vite (cổng 5173):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Mở trình duyệt tại: `http://localhost:5173`

## Quy trình Nạp Dataset & Huấn luyện 4 Mô hình

1. Giải nén bộ dữ liệu **Online Proctoring System (9,865 ảnh, 6 class)** vào thư mục `data/raw/` (xem hướng dẫn chi tiết trong `data/raw/README.md`).
2. Chạy lần lượt các Notebook từ `00_eda_preprocessing` $\rightarrow$ `05_model_comparison` *(hoặc chạy nhanh cả 4 thuật toán bằng lệnh: `python train_phone_model.py`)*.
3. Mở giao diện Web tại `http://localhost:5173`, bấm nút **🔄 Nạp lại mô hình (.pkl)** ở góc trên bên phải để áp dụng ngay bộ trọng số vừa huấn luyện và xem đầy đủ 4 Confusion Matrix!
