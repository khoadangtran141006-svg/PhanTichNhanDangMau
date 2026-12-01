# DÀN Ý CHUẨN BỊ SLIDE POWERPOINT BẢO VỆ ĐỒ ÁN (14 SLIDE KÈM HÌNH ẢNH)

Tài liệu này giúp nhóm thiết kế nhanh bộ Slide PowerPoint trực quan, khớp 100% với thứ tự câu hỏi trong kịch bản bảo vệ.

| Slide | Tiêu đề Slide | Nội dung chính ngắn gọn trên Slide | Hình ảnh cần chèn vào Slide |
| :---: | :--- | :--- | :--- |
| **1** | Trang bìa | Tên đề tài: *Phân loại ảnh phát hiện sử dụng điện thoại khi học Online* • Môn: Phân tích & Nhận dạng mẫu • Tên thành viên nhóm | Ảnh minh họa lớp học trực tuyến kèm khung nhận diện điện thoại |
| **2** | 1. Giới thiệu bài toán | Phân loại nhị phân `phone (1)` vs `no_phone (0)` bằng quy trình Nhận dạng mẫu 7 bước | Sơ đồ khối 7 bước từ `README.md` |
| **3** | 2. Bối cảnh & Tình huống sử dụng | Lớp học Zoom/LMS & Thi trực tuyến 50–150 webcam cùng lúc; giám thị không thể quan sát thủ công liên tục | Ảnh lưới nhiều ô webcam Zoom + mũi tên chỉ ô sinh viên cầm điện thoại |
| **4** | 3 & 4. Lợi ích & Ứng dụng thực tế | Tự động cảnh báo • Chạy nhẹ trên CPU • Bảo mật riêng tư • Ứng dụng: Thi Online LMS, Trợ giảng ảo, Pomodoro Focus | 4 icon/ảnh thực tế: Phòng thi LMS, Lớp học từ xa, App tự học, Đào tạo doanh nghiệp |
| **5** | 8 & 10. Nguồn gốc & Đặc điểm Dataset | **Online Proctoring System** (~9,865 ảnh, 6 class gốc từ Roboflow/Kaggle — dự án *Automated Online Exam Proctoring*) → Gán nhãn `phone (1)` / `no_phone (0)` | Ảnh chụp 6 thư mục lớp gốc + Biểu đồ cột phân bố mẫu từ Notebook `00` |
| **6** | Bước 2: Tiền xử lý ảnh OpenCV | Resize `128×128` → Grayscale → Histogram Equalization (khử chênh sáng) → Chuẩn hóa `[0, 1]` | Ảnh chụp trực tiếp 4 ô tiền xử lý từ giao diện Web hoặc Notebook `00` |
| **7** | Bước 3: Trích xuất đặc trưng (2,164 chiều) | `HOG (1,764)` hình dạng cạnh + `Spatial LBP (256)` kết cấu mặt kính + `Color Histogram (144)` màu HSV/RGB | Ảnh bản đồ biên Gradient HOG + Bản đồ LBP từ Notebook `00` |
| **8** | 7. Xây dựng Mô hình 1 & Mô hình 2 | **Mô hình 1:** `KNN Classifier` (Khoảng cách Euclidean có trọng số trên Z-score) • **Mô hình 2:** `SVM Classifier` (Siêu phẳng biên cực đại + nhân phi tuyến `RBF`) | Hình minh họa láng giềng KNN & Siêu phẳng biên cực đại SVM RBF |
| **9** | 7. Xây dựng Mô hình 3 & Mô hình 4 | **Mô hình 3:** `Logistic Regression` (Hàm Sigmoid + điều chuẩn `L2`) • **Mô hình 4:** `Random Forest` (Bagging `250` cây CART + Feature Importance) | Biểu đồ đóng góp 3 nhóm đặc trưng `HOG / LBP / Color` từ Notebook `04` |
| **10** | 9. Đánh giá & So sánh theo 2 Tiêu chí | **Tiêu chí 1 (85%):** `F1-score & Recall` lớp `phone` • **Tiêu chí 2 (15%):** Tốc độ suy luận `ms/ảnh` • Lưới **4 Confusion Matrix** | Ảnh chụp bảng đối sánh & 4 Confusion Matrix từ Dashboard Web / Notebook `05` |
| **11** | Kiến trúc Triển khai 3 Tầng | React 19 UI (`5173`) ↔ Python Flask AI (`5000`) ↔ ASP.NET Core 10 Clean Architecture & SQL Server (`5049`) | Sơ đồ kiến trúc 3 tầng + Ảnh giao diện Web thực tế |
| **12** | 5 & 6. Demo Sản phẩm & Swagger / Postman | Demo Upload ảnh, Webcam Realtime, Batch CSV & Kiểm thử API trên Swagger UI kép / Postman | Ảnh chụp màn hình Swagger UI (`5000`/`5049`) & Postman |
| **13** | Sơ đồ luồng các Endpoint API chính | Luồng xử lý `POST /api/predict-image`, `POST /api/predict-batch`, `POST /api/PhoneDetections` | Sơ đồ Mermaid xuất từ mục 11 của tài liệu kịch bản |
| **14** | 12. Khó khăn, Trải nghiệm & Hướng phát triển | Xử lý ngược sáng, mất cân bằng lớp 6→2, tối ưu cache `.npz` 2,164 chiều, tích hợp đa nền tảng | Bảng tóm tắt Khó khăn → Giải pháp & Lời cảm ơn |
