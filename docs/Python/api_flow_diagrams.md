# Sơ đồ luồng xử lý — Flask AI Service (SpamGuard ML)

1. Nhóm **Phân loại Email**
2. Nhóm **Mẫu thử Email**
3. Nhóm **Mô hình AI & TF-IDF**
4. Nhóm **Lịch sử tạm**

---

## 📁 Nhóm 1 — Phân loại Email

### 1.1. `POST /api/predict-batch` — Tải file CSV để phân loại hàng loạt

```mermaid
flowchart TD
    A([Người dùng chọn 1 file CSV<br/>chứa danh sách nhiều email]) --> B[Giao diện web gửi file này<br/>lên hệ thống xử lý]
    B --> C[Hệ thống đọc file,<br/>tự tìm ra cột nào là nội dung email]
    C --> D[Làm sạch nội dung từng email<br/>bỏ ký tự thừa, chuẩn hóa chữ]
    D --> E{Duyệt qua<br/>từng email một}
    E --> F[Phân tích nội dung email<br/>và đoán xem là Spam hay Ham]
    F --> G[So sánh kết quả đoán<br/>với đáp án thật nếu có sẵn]
    G --> E
    E -->|Đã xong hết email| H[Tổng kết: có bao nhiêu<br/>thư Spam, bao nhiêu thư Ham]
    H --> I([Gửi kết quả về<br/>cho giao diện web])
    I --> J[Giao diện hiển thị bảng kết quả:<br/>từng email kèm nhãn dự đoán]
```

---

### 1.2. `POST /api/predict-email` — Phân loại 1 email và lưu lại lịch sử

```mermaid
flowchart TD
    A([Người dùng gõ nội dung 1 email<br/>và bấm Kiểm tra và Lưu]) --> B[Giao diện web gửi nội dung<br/>email này lên hệ thống]
    B --> C[Hệ thống làm sạch nội dung email<br/>bỏ ký tự thừa, chuẩn hóa chữ]
    C --> D[Chuyển nội dung thành<br/>dạng số để máy hiểu được]
    D --> E[Mô hình đã học phân tích<br/>và đưa ra kết luận Spam hay Ham]
    E --> F[Hệ thống ghi nhớ tạm<br/>kết quả vừa phân loại]
    F --> G[Gửi kết quả này sang<br/>nơi lưu trữ lâu dài để ghi sổ]
    G --> H{Việc lưu sổ<br/>có thành công không?}
    H -->|Thành công| I[Đánh dấu: đã lưu vào<br/>cơ sở dữ liệu]
    H -->|Thất bại/mất kết nối| J[Đánh dấu: chưa lưu được<br/>kèm lý do]
    I --> K([Trả kết quả cuối<br/>về cho giao diện web])
    J --> K
    K --> L[Giao diện hiển thị:<br/>Email này là SPAM hay HAM,<br/>kèm % độ tin cậy]
```

---

### 1.3. `POST /api/predict-preview` — Phân loại thử 1 email (không lưu lại)

```mermaid
flowchart TD
    A([Người dùng gõ nội dung 1 email<br/>và bấm Kiểm tra nhanh]) --> B[Giao diện web gửi nội dung<br/>email này lên hệ thống]
    B --> C[Hệ thống làm sạch nội dung email]
    C --> D[Chuyển nội dung thành<br/>dạng số để máy hiểu được]
    D --> E[Mô hình đã học phân tích<br/>và đưa ra kết luận Spam hay Ham]
    E --> F[Hệ thống ghi nhớ tạm<br/>trong bộ nhớ của phiên làm việc]
    F --> G[KHÔNG gửi sang nơi lưu trữ lâu dài<br/>chỉ xem thử kết quả]
    G --> H([Trả kết quả về<br/>cho giao diện web])
    H --> I[Giao diện hiển thị ngay kết quả<br/>Spam/Ham, không lưu vào lịch sử chính thức]
```

---

## 📁 Nhóm 2 — Mẫu thử Email

### 2.1. `GET /api/samples` — Lấy danh sách email mẫu có sẵn

```mermaid
flowchart TD
    A([Người dùng mở trang<br/>Phân loại Email]) --> B[Giao diện web hỏi hệ thống:<br/>có email mẫu nào không?]
    B --> C[Hệ thống trả về 4 email mẫu<br/>đã soạn sẵn: 2 thư rác, 2 thư bình thường]
    C --> D([Gửi danh sách này<br/>về cho giao diện web])
    D --> E[Giao diện hiển thị thành<br/>các nút bấm nhanh]
    E --> F[Người dùng bấm chọn 1 mẫu<br/>→ nội dung tự điền vào ô nhập]
```

---

## 📁 Nhóm 3 — Mô hình AI & TF-IDF

### 3.1. `GET /api/health` — Kiểm tra hệ thống còn hoạt động không

```mermaid
flowchart TD
    A([Có ai đó muốn kiểm tra<br/>hệ thống AI còn sống không]) --> B[Hệ thống tự kiểm tra:<br/>mô hình đã sẵn sàng chưa]
    B --> C[Hệ thống kiểm tra:<br/>đã có dữ liệu huấn luyện chưa]
    C --> D([Trả lời: Tình trạng hiện tại<br/>của hệ thống])
    D --> E[Giao diện hiển thị dấu hiệu:<br/>Đã sẵn sàng hoặc Chưa có mô hình]
```

---

### 3.2. `GET /api/model-info` — Xem thông tin và so sánh 3 mô hình

```mermaid
flowchart TD
    A([Người dùng mở trang<br/>Thống kê và Mô hình]) --> B[Giao diện web hỏi hệ thống:<br/>cho xem thông tin các mô hình]
    B --> C[Hệ thống lấy lại thông tin<br/>mô hình đang dùng]
    C --> D[Hệ thống đọc báo cáo<br/>kết quả đánh giá đã lưu trước đó]
    D --> E([Trả về: bảng điểm số<br/>của 3 mô hình])
    E --> F[Giao diện hiển thị bảng so sánh:<br/>độ chính xác, độ nhạy... của<br/>3 thuật toán Naive Bayes, SVM, Logistic Regression]
```

---

### 3.3. `POST /api/reload-model` — Nạp lại mô hình vừa huấn luyện xong

```mermaid
flowchart TD
    A([Người quản trị vừa huấn luyện<br/>xong mô hình mới]) --> B[Người dùng bấm nút<br/>Nạp lại mô hình trên giao diện]
    B --> C[Giao diện web báo hệ thống:<br/>hãy nạp lại mô hình mới nhất]
    C --> D[Hệ thống đọc lại toàn bộ<br/>3 mô hình đã huấn luyện từ ổ đĩa]
    D --> E[Hệ thống thay thế<br/>mô hình cũ bằng mô hình mới]
    E --> F([Báo kết quả: nạp lại<br/>thành công hay chưa])
    F --> G[Giao diện cập nhật trạng thái mới]
    G --> H[Từ lúc này, mọi lần phân loại<br/>sau đều dùng mô hình vừa cập nhật]
```

---

## 📁 Nhóm 4 — Lịch sử tạm

### 4.1. `GET /api/predictions` — Xem lại các lần phân loại gần đây

```mermaid
flowchart TD
    A([Người dùng mở trang<br/>Nhật ký Phân loại]) --> B[Giao diện web hỏi hệ thống:<br/>cho xem lịch sử gần đây]
    B --> C[Hệ thống lấy ra tối đa<br/>100 lượt phân loại gần nhất<br/>đang ghi nhớ tạm thời]
    C --> D([Trả về danh sách<br/>các lần đã kiểm tra])
    D --> E[Giao diện hiển thị danh sách:<br/>mỗi dòng là 1 lần kiểm tra trước đó]
    E --> F[["Lưu ý: đây chỉ là bộ nhớ tạm,<br/>sẽ mất khi hệ thống khởi động lại.<br/>Lịch sử lưu lâu dài nằm ở phần<br/>cơ sở dữ liệu riêng (sẽ nói ở phần .NET)"]]
```

---

## Tổng quan: Ai làm việc gì trong hệ thống

```mermaid
flowchart LR
    FE(["Giao diện Web<br/>nơi người dùng thao tác"])

    subgraph AI["Hệ thống AI (Python)"]
        direction TB
        A1[Đọc hiểu nội dung email]
        A2[Chuyển nội dung<br/>thành dạng số]
        A3[Phân tích và kết luận:<br/>Spam hay Ham]
        A1 --> A2 --> A3
    end

    subgraph NET["Hệ thống Lưu trữ (.NET) — sẽ mô tả chi tiết sau"]
        direction TB
        N1[Nhận kết quả đã có sẵn]
        N2[Ghi vào sổ lưu trữ lâu dài]
        N1 --> N2
    end

    FE -->|"Gửi email cần kiểm tra"| AI
    AI -->|"Gửi kết quả đã phân loại"| NET
    NET -->|"Xác nhận đã ghi sổ"| AI
    AI -->|"Trả kết quả cuối cùng"| FE
```
