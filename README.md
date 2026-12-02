# EmailSH / SpamGuard ML — Hệ thống Phân loại Email Spam / Ham

Ứng dụng nhận dạng và phân loại nội dung Email (**Spam = 1** vs **Ham = 0**) dựa trên tiền xử lý ngôn ngữ tự nhiên, trích xuất đặc trưng **TF-IDF Vectorizer** và đối sánh 3 thuật toán học máy có giám sát (**Multinomial Naive Bayes**, **Linear SVM**, **Logistic Regression**), được xây dựng theo kiến trúc 3 tầng tương tự nhánh `Khoi`: **React 19 + TypeScript + Vite**, **ASP.NET Core 10 Clean Architecture (Swagger Kép + Dapper + SQL Server)** và **Python Flask AI Service + Jupyter Notebooks**.

## Chức năng chính

- **Phân loại nội dung Email đơn lẻ:** Nhập Người gửi, Tiêu đề, Nội dung email (hoặc chọn mẫu Spam/Ham tham chiếu) để kiểm tra xác suất Spam, mức độ rủi ro và các từ khóa `TF-IDF` trọng số cao nhất.
- **Đối chiếu song song 3 thuật toán Phân loại:** Hiển thị đồng thời kết quả dự đoán của **Naive Bayes**, **SVM** và **Logistic Regression**.
- **Quét thư rác hàng loạt bằng file CSV:** Hỗ trợ kéo thả trực tiếp định dạng `spam_email.csv` và xuất báo cáo CSV.
- **Nhật ký & Thống kê SQL Server:** Lưu trữ, tìm kiếm, lọc theo nhãn `Spam` / `Ham` qua `SpamGuard.Api` (.NET 10 + Dapper + cơ chế fallback `predictions_local.json`).
- **Swagger UI Kép & Chế độ chờ Dataset (`Demo Baseline`):** Toàn bộ giao diện và API chạy ngay lập tức trước khi nạp `spam_email.csv`; sau khi nạp CSV và chạy Notebook, bấm **Nạp lại mô hình (.pkl)** để áp dụng ngay.

## Cấu trúc Thư mục Dự án

```text
EmailSH/
├── data/
│   ├── raw/README.md                                     # Đặt file spam_email.csv vào đây
│   └── processed/                                        # Lưu train.csv (80%) & test.csv (20%) chia sẵn từ Notebook 00
├── notebooks/
│   ├── 00_eda_data_cleaning/eda_data_cleaning.ipynb      # EDA + tiền xử lý + chia train.csv/test.csv (80/20) + fit TF-IDF
│   ├── 01_naive_bayes/naive_bayes.ipynb                  # Đọc train.csv/test.csv -> Train + đánh giá Naive Bayes
│   ├── 02_svm/svm.ipynb                                  # Đọc train.csv/test.csv -> Train + đánh giá Linear SVM
│   ├── 03_logistic_regression/logistic_regression.ipynb  # Đọc train.csv/test.csv -> Train + đánh giá Logistic Regression
│   └── 04_model_comparison/model_comparison.ipynb        # Tổng hợp, đối sánh 3 thuật toán
├── src/
│   ├── data/clean_data.py                                # Đọc CSV, làm sạch văn bản (lowercase, bỏ ký tự đặc biệt, stop words) & chia 80/20
│   ├── features/feature_extraction.py                    # Hàm khởi tạo, lưu/nạp TF-IDF Vectorizer
│   ├── models/classification.py                          # Định nghĩa 3 thuật toán + hàm train/evaluate chung
│   └── inference/predict.py                              # Module suy luận tập trung: predict_email(text, model_name)
├── models/classification/
│   ├── naive_bayes/                                      # Trọng số naive_bayes_model.pkl + metrics.json
│   ├── svm/                                              # Trọng số svm_model.pkl + metrics.json
│   ├── logistic_regression/                              # Trọng số logistic_regression_model.pkl + metrics.json
│   └── tfidf_vectorizer/                                 # Bộ TF-IDF đã fit (tfidf_vectorizer.pkl)
├── outputs/results/
│   ├── confusion_matrices/                               # Ảnh Confusion Matrix (.png) của từng thuật toán
│   └── algorithm_comparison.json                         # Báo cáo đối sánh tổng hợp 3 thuật toán
├── app/                                                  # Python Flask AI Service + OpenAPI 3.0 (cổng 5000)
├── Backend/                                              # ASP.NET Core 10 SpamGuard.Api + Swagger Kép (cổng 5049)
├── frontend/                                             # React 19 + Vite + TypeScript + Tailwind v4 (cổng 5173)
├── database/init_spamguard_sqlserver.sql                 # Script khởi tạo DB SpamGuard & bảng SpamPredictions
├── postman/SpamGuard_ML.postman_collection.json          # Bộ request kiểm thử API trên Postman
├── tests/test_app.py                                     # Unit & API Integration Tests
├── train_spam_model.py                                   # CLI huấn luyện nhanh cả 3 thuật toán
├── requirements.txt
└── README.md
```

## Hướng dẫn Khởi chạy Nhanh

### Cách 1: Khởi chạy tự động bằng 1 lệnh PowerShell
```powershell
.\run_spam_system.ps1
```

### Cách 2: Chạy từng dịch vụ riêng biệt
1. **Python Flask AI Service (cổng 5000):**
   ```powershell
   pip install -r requirements.txt
   python app\app.py
   ```
   Swagger độc lập Python: `http://127.0.0.1:5000/swagger`

2. **Backend .NET 10 & Swagger Kép (cổng 5049):**
   ```powershell
   dotnet run --project Backend\src\SpamGuard.Api --launch-profile http
   ```
   Swagger UI tích hợp (.NET + Python AI): `http://127.0.0.1:5049/swagger`

3. **Giao diện React Vite (cổng 5173):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Mở trình duyệt tại: `http://localhost:5173`

## Quy trình Nạp `spam_email.csv` & Huấn luyện

1. Đặt tệp **`spam_email.csv`** vào thư mục `data/raw/`.
2. Chạy lần lượt các Notebook từ `00_eda_data_cleaning` $\rightarrow$ `04_model_comparison` *(hoặc chạy nhanh bằng CLI: `python train_spam_model.py`)*.
3. Trên giao diện Web, bấm **🔄 Nạp lại mô hình (.pkl)** để áp dụng bộ `TF-IDF` và 3 mô hình vừa huấn luyện.
