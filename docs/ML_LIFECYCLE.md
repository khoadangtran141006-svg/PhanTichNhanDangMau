# Quy trình Vòng đời Học máy (ML Lifecycle) — Phát hiện Sử dụng Điện thoại khi Học Online

Tài liệu này mô tả chi tiết vòng đời xử lý dữ liệu, trích xuất đặc trưng, huấn luyện, đánh giá kiểm chứng và triển khai mô hình của nhánh `NDDT` (tương đồng chuẩn kiến trúc với hệ thống Nhận diện biển số xe `SMART_PARKING_ML`).

## 1. Dữ liệu đầu vào & Quy tắc gán nhãn nhị phân

Giải nén bộ dữ liệu **Online Proctoring System** (~9,865 ảnh, 6 lớp hành vi gốc) vào thư mục `data/raw/`. Hệ thống hỗ trợ tự động cả 3 định dạng xuất phổ biến từ Roboflow / Kaggle:
1. **Cấu trúc thư mục theo từng lớp (Folder-per-class):** `data/raw/<Dataset>/<class_name>/*.jpg`
2. **Định dạng bảng nhãn CSV (`_classes.csv` / `labels.csv`):** Multi-label hoặc Single-label CSV đi kèm ảnh.
3. **Định dạng YOLOv8 / YOLOv8-OBB (`data.yaml` + `images/` & `labels/*.txt`):** Đọc danh sách `names` trong `data.yaml`, kiểm tra tệp `.txt` cùng tên ảnh — nếu xuất hiện bất kỳ bounding box thuộc lớp điện thoại (`phone` / `mobile`) thì gán nhãn **`phone` (`1`)**, ngược lại gán nhãn **`no_phone` (`0`)**.

## 2. Tiền xử lý OpenCV & Hợp nhất Đặc trưng (2,164 chiều)

Mỗi ảnh đầu vào đi qua hàm `preprocess_image_bgr` cố định:
- Chuẩn hóa kích thước `128×128` (`cv2.INTER_AREA`).
- Chuyển ảnh đa cấp xám (`BGR2GRAY`) và cân bằng biểu đồ xám (`cv2.equalizeHist`) khử nhiễu chiếu sáng.
- Chuẩn hóa biên độ điểm ảnh về đoạn `[0, 1]`.

Ba nhóm đặc trưng độc lập được nối ghép thành một vector 1 chiều `float32` kích thước `2,164`:
- **Dalal-Triggs HOG (`1,764` chiều):** Gradient Sobel không dấu `[0°, 180°)` chia `9` bin trên lưới `8×8` ô (`16×16` px), chuẩn hóa khối trượt `2×2` theo chuẩn `L2-Hys`.
- **Spatial LBP (`256` chiều):** Mã nhị phân cục bộ `3×3` (`8` láng giềng) chia lưới không gian `4×4`, mỗi vùng lấy biểu đồ `16` bin chuẩn hóa `L1`.
- **Color Histogram (`144` chiều):** Biểu đồ phân bố màu chuẩn hóa `L1` trên không gian `HSV` (`3×32 = 96`) và `RGB` (`3×16 = 48`).

## 3. Phân chia Tập dữ liệu, Huấn luyện & Đánh giá 2 Tiêu chí

- Dữ liệu được chia cố định **80% Train / 20% Test** phân tầng (`stratify=y, random_state=42`) dùng chung cho cả 4 mô hình:
  1. `KNNClassifier` (`models/classification/knn_classifier/`)
  2. `SVMClassifier` (`models/classification/svm_classifier/`)
  3. `LogisticRegression` (`models/classification/logistic_regression/`)
  4. `RandomForestClassifier` (`models/classification/random_forest/`)
- Kết quả thực nghiệm lưu tại `outputs/results/algorithm_comparison.json` và `outputs/results/classification_results.csv`, chấm điểm chọn mô hình tốt nhất theo **2 tiêu chí**:
  - **Tiêu chí 1 (85%):** Chất lượng phát hiện vi phạm (`0.70 * F1 + 0.30 * Recall` trên lớp `phone = 1`).
  - **Tiêu chí 2 (15%):** Hiệu năng suy luận thời gian thực (`ms/ảnh` thấp nhất).
