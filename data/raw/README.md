# Thư mục nạp Dataset: Online Proctoring System (9,865 ảnh, 6 class)

Hãy giải nén bộ dữ liệu **Online Proctoring System** vào thư mục `data/raw/` này trước khi chạy huấn luyện.

## Các cấu trúc thư mục được hệ thống tự động nhận diện

### Cách 1: Giữ nguyên 6 thư mục class gốc của bộ dữ liệu Online Proctoring System
Ví dụ:
```text
data/raw/
└── Online_Proctoring_System/        # (hoặc đặt trực tiếp các thư mục con trong data/raw/)
    ├── mobile_phone/                # Tự động gán nhãn -> "phone" (1)
    ├── normal/                      # Tự động gán nhãn -> "no_phone" (0)
    ├── looking_left/                # Tự động gán nhãn -> "no_phone" (0)
    ├── looking_right/               # Tự động gán nhãn -> "no_phone" (0)
    ├── looking_up_down/             # Tự động gán nhãn -> "no_phone" (0)
    └── no_person/                   # Tự động gán nhãn -> "no_phone" (0)
```
*(Hỗ trợ cả trường hợp bộ dữ liệu chia sẵn thành các thư mục `train/`, `valid/`, `test/` bên trong, hoặc kèm file `_classes.csv` của Roboflow / Kaggle).*

**Quy tắc gán nhãn nhị phân tự động:**
- Các thư mục/nhãn chứa từ khóa: `phone`, `mobile`, `cellphone`, `using_phone`, `handset`, `gadget`, `1` $\rightarrow$ **`phone` (`1`)**.
- Tất cả các lớp hành vi còn lại $\rightarrow$ **`no_phone` (`0`)**.

### Cách 2: Đặt theo 2 thư mục đã gom nhãn sẵn
```text
data/raw/
├── phone/       # Nhãn 1 (Có sử dụng điện thoại)
└── no_phone/    # Nhãn 0 (Không sử dụng điện thoại)
```

## Lệnh huấn luyện sau khi nạp Dataset
Chạy lần lượt các Notebook trong `notebooks/00_eda_preprocessing` $\rightarrow$ `05_model_comparison`, hoặc chạy nhanh cả 4 mô hình bằng 1 lệnh:
```powershell
python train_phone_model.py
```
Sau khi huấn luyện xong, mở giao diện Web và nhấn **Nạp lại mô hình (.pkl)** để áp dụng ngay lập tức.
