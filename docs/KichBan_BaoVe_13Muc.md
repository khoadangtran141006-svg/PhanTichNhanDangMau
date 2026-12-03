# Kịch Bản Bảo Vệ Đồ Án 13 Mục — Hệ Thống Phân Loại Email Spam / Ham

Tài liệu này khớp trực tiếp từng trang với tệp PowerPoint `docs/Slide_BaoCao_SpamGuardML.pptx` (15 slide), viết ngắn gọn theo văn phong báo cáo sinh viên để tra cứu nhanh khi trình bày.

---

## Kiểm tra mức độ đáp ứng 13 mục của dự án
Dự án trên nhánh `Letter` đã đáp ứng **đầy đủ 13 / 13 mục** yêu cầu:
- **Mục 1–4 (Slide 2–5):** Phát biểu bài toán, 3 tình huống thực tế, 4 lợi ích cốt lõi và kiến trúc Web 3 tầng có hình minh họa.
- **Mục 5 (Demo trực tiếp):** Web React `http://localhost:5173` (phân loại đơn lẻ, quét hàng loạt toàn bộ `test.csv` 1.010 dòng, lưu/lọc/xóa lịch sử SQL Server, nạp nóng `.pkl`).
- **Mục 6 (Review API):** Swagger UI kép tại `http://localhost:5049/swagger` (gồm cả `.NET 10 API` và `Python Flask OpenAPI 3.0`) + bộ Postman tại `postman/SpamGuard_ML.postman_collection.json`.
- **Mục 7–11 (Slide 6–10):** Quy trình 5 bước, đặc điểm dữ liệu gốc & sau xử lý (`5.050` mẫu), đánh giá theo **2 tiêu chí** (`F1-score` và `Precision / FP thấp`), nguồn gốc dữ liệu từ UCI (*Almeida & Gómez Hidalgo, DocEng 2011*), thứ tự 3 mô hình (`Naive Bayes` -> `Linear SVM` -> `Logistic Regression`).
- **Mục 12 (Slide 11–14):** 4 sơ đồ luồng riêng biệt cho `POST /api/predict-email`, `POST /api/predict-batch`, `GET /api/model-info`, `GET /api/samples`.
- **Mục 13 (Slide 15):** Tổng kết khó khăn thực tế (lệch nhãn, OOV tiếng Việt `numtoken`, vector hóa CSV, tích hợp CORS/Swagger kép) và bài học rút ra.

---

## Gợi ý ý chính khi nói theo từng Slide

- **Slide 1 (Trang bìa):** Giới thiệu tên đề tài *Hệ thống phân loại Email Spam / Ham*, sử dụng TF-IDF kết hợp đối sánh 3 mô hình học máy và triển khai trên kiến trúc React + Python Flask + ASP.NET Core 10 + SQL Server.
- **Slide 2 (Mục 1 — Giới thiệu bài toán):** Bài toán phân loại nhị phân văn bản thành `Ham (0)` và `Spam (1)`. Hệ thống nhận tiêu đề + nội dung (hoặc file CSV), trả ra nhãn, xác suất `%` và các từ khóa TF-IDF giải thích lý do dự đoán.
- **Slide 3 (Mục 2 — Tình huống & Bối cảnh):** Hộp thư trường học/công ty bị trộn lẫn thông báo quan trọng với thư lừa đảo. Áp dụng ở 3 nơi: cổng lọc tự động đầu vào, công cụ kiểm tra email lạ cho người dùng, và quét lô CSV cho quản trị viên.
- **Slide 4 (Mục 3 — Lợi ích):** Chặn sớm link Phishing lấy mật khẩu/OTP, tiết kiệm thời gian lọc tay, giảm tối đa việc bắt nhầm email quan trọng và lưu nhật ký đối soát trên SQL Server.
- **Slide 5 (Mục 4 — Ứng dụng, sau đó chuyển sang Mục 5 & 6):** Trình bày nhanh 3 tầng ứng dụng trên hình, rồi **tạm dừng slide để chuyển sang màn hình trình duyệt Demo trực tiếp (Mục 5)** tại `http://localhost:5173` và **mở Swagger / Postman (Mục 6)** tại `http://localhost:5049/swagger`.
- **Slide 6 (Mục 7 — Cách xây dựng mỗi mô hình):** Nhấn mạnh 2 điểm: (1) Chia cố định `80/20` ngay từ Notebook `00` để cả 3 mô hình học và thi trên cùng một tập dữ liệu; (2) Chỉ `fit` TF-IDF trên tập `Train` để chống rò rỉ dữ liệu (`Data Leakage`).
- **Slide 7 (Mục 8 — Dữ liệu gốc & huấn luyện):** Dữ liệu gốc tiếng Anh nhiều nhiễu (viết hoa, tiền tệ, SĐT, trùng lặp). Sau làm sạch còn `5.050` mẫu (`4.455` Ham / `595` Spam), chia `4.040` Train và `1.010` Test.
- **Slide 8 (Mục 9 — Đánh giá theo 2 tiêu chí):**
  1. *Tiêu chí 1 (`F1-score` lớp Spam):* Do dữ liệu lệch nhãn (`88.2%` Ham), dùng F1 khách quan hơn Accuracy -> **SVM cao nhất (`94.37%`)**.
  2. *Tiêu chí 2 (`Precision` cao / bắt nhầm Ham thấp nhất):* Bắt nhầm email công việc/học tập nguy hiểm hơn sót thư quảng cáo -> trên `891` email Ham tập Test, **SVM chỉ nhầm `3` mẫu (`Precision = 97.32%`)**.
- **Slide 9 (Mục 10 — Nguồn gốc dữ liệu):** Bộ *SMS/Email Spam Collection* trên kho **UCI**, chủ sở hữu là **Tiago A. Almeida** (ĐH São Carlos, Brazil) và **José María Gómez Hidalgo** (Optenet, Tây Ban Nha), công bố tại *ACM DocEng 2011*, tổng hợp từ 4 nguồn: diễn đàn Grumbletext (Anh), NUS Corpus (ĐH Quốc gia Singapore), luận án TS của Caroline Tag và dự án Spam Corpus v.0.1 Big.
- **Slide 10 (Mục 11 — Thứ tự 3 mô hình):** Mô hình 1 là `Multinomial Naive Bayes` (`alpha=0.3`), Mô hình 2 là `Linear SVM` (`C=1.2`, hiệu chuẩn xác suất Sigmoid — mô hình tốt nhất), Mô hình 3 là `Logistic Regression` (`C=2.0`, điều chuẩn `L2`).
- **Slide 11 -> 14 (Mục 12 — Sơ đồ luồng 4 Endpoint Python API):** Đọc thẳng từ trên xuống dưới theo 5 bước trên lưu đồ:
  - `POST /api/predict-email`: Nhập email & bấm Lưu -> Kiểm tra có nội dung không (trống thì báo lỗi) -> Làm sạch chữ & đổi sang dãy số TF-IDF -> Chạy cả 3 mô hình tính % Spam -> Gửi sang `.NET 10` lưu SQL Server & hiện kết quả.
  - `POST /api/predict-batch`: Chọn file `.CSV` -> Kiểm tra cột nội dung (thiếu cột thì báo lỗi) -> Làm sạch cả danh sách & đổi sang bảng số TF-IDF -> Chạy SVM gắn nhãn hàng loạt -> Đếm tổng Spam/Ham, xóa file tạm & cho tải Báo cáo CSV.
  - `GET /api/model-info`: Mở trang Thống kê -> Kiểm tra mô hình có sẵn trên RAM chưa (chưa có thì đọc từ ổ cứng lên RAM) -> Lấy điểm đánh giá 3 thuật toán & tên mô hình tốt nhất (SVM) -> Lấy số liệu 3 Ma trận nhầm lẫn -> Trả về vẽ bảng và biểu đồ.
  - `GET /api/samples`: Mở trang Web -> Giao diện tự gọi lấy mẫu -> API đọc 4 thư mẫu soạn sẵn (2 Spam + 2 Ham) -> Đóng gói Người gửi, Tiêu đề, Nội dung -> Trả về tạo 4 nút chọn nhanh để bấm thử ngay.
- **Slide 15 (Mục 13 — Khó khăn & Trải nghiệm):** Nêu đúng 3 vấn đề thực tế đã giải quyết (hiện tượng OOV `numtoken` khi nhập tiếng Việt có số giờ/phòng, tối ưu quét CSV trên 1.000 dòng, và tích hợp Swagger kép `.NET 10` – `Python Flask`).
