# Thư mục dữ liệu gốc (`data/raw/`)

Đặt file CSV tải từ Kaggle (ví dụ: **`Mobiles Dataset (2025).csv`** từ `abdulmalik1518/mobiles-dataset-2025`) vào thư mục này.

Sau khi đặt file CSV vào `data/raw/`, bạn có thể huấn luyện mô hình theo 1 trong 2 cách:
1. Mở và chạy các cell trong `notebooks/01_eda_and_cleaning.ipynb` và `notebooks/02_train_and_model_comparison.ipynb`.
2. Hoặc chạy trực tiếp từ thư mục gốc:
   ```powershell
   python train_price_model.py
   ```
Sau khi huấn luyện xong, bấm nút **Nạp lại mô hình** trên giao diện web (hoặc gọi `POST /api/reload-model` trên Swagger) để dịch vụ Python AI áp dụng ngay trọng số mới mà không cần khởi động lại!
