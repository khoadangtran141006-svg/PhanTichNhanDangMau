# KỊCH BẢN THUYẾT TRÌNH BẢO VỆ ĐỒ ÁN & SƠ ĐỒ LUỒNG TỪNG ENDPOINT API

> **Đề tài:** Phân loại ảnh phát hiện sử dụng điện thoại khi học trực tuyến (Online Learning / Online Proctoring)  
> **Môn học:** Phân tích và Nhận dạng mẫu — **Nhánh:** `NDDT`

---

## 1. Giới thiệu bài toán của nhóm

Bài toán đặt ra là **Phân loại ảnh nhị phân có giám sát (Supervised Binary Image Classification)**: từ một khung hình thu nhận qua camera/webcam của người học trực tuyến, hệ thống tự động nhận dạng và phân loại khung hình vào 1 trong 2 lớp:
- **Lớp `1` (`"phone"`):** Phát hiện học viên/sinh viên đang cầm hoặc sử dụng điện thoại di động.
- **Lớp `0` (`"no_phone"`):** Học viên đang học tập bình thường hoặc thực hiện các hành vi không liên quan đến điện thoại.

Thay vì phụ thuộc vào các mạng học sâu nặng nề đòi hỏi GPU chuyên dụng, đồ án bám sát quy trình cốt lõi của học phần **Phân tích và Nhận dạng mẫu**:
1. **Tiền xử lý ảnh bằng OpenCV:** Chuẩn hóa kích thước `128×128`, chuyển ảnh đa cấp xám (Grayscale), cân bằng biểu đồ xám (`Histogram Equalization`) để triệt tiêu ảnh hưởng ánh sáng không đều và chuẩn hóa cường độ sáng về `[0, 1]`.
2. **Trích xuất đặc trưng thủ công đa phương thức (Multi-modal Handcrafted Features):** Kết hợp đặc trưng hình dạng cạnh biên (**HOG — 1,764 chiều**), đặc trưng kết cấu bề mặt cục bộ (**Spatial LBP — 256 chiều**) và đặc trưng phân bố màu sắc (**Color Histogram HSV+RGB — 144 chiều**) thành **1 vector đặc trưng thống nhất 2,164 chiều**.
3. **Huấn luyện & Đối sánh 4 bộ phân loại kinh điển:** `KNN`, `SVM`, `Logistic Regression` và `Random Forest`.

---

## 2. Tình huống sử dụng thuật toán và bối cảnh thực tế

- **Bối cảnh:** Trong các buổi học trực tuyến trên Zoom, Microsoft Teams, Google Meet hoặc các kỳ kiểm tra/thi đánh giá năng lực trực tuyến trên LMS đại học, một giảng viên hoặc giám thị phải theo dõi đồng thời **40 đến 150 ô webcam nhỏ** trên màn hình trong suốt 90–120 phút.
- **Vấn đề thực tế:** Mắt người rất dễ bỏ sót các khoảnh khắc sinh viên cúi xuống lướt điện thoại giải trí trong giờ giảng, hoặc lén chụp đề / tra cứu đáp án bằng điện thoại trong giờ kiểm tra chỉ diễn ra trong vài giây.
- **Tình huống vận hành thuật toán:** Hệ thống lấy mẫu định kỳ khung hình từ webcam (ví dụ mỗi `1–2 giây/khung hình`) hoặc nhận tệp ảnh chụp phiên học, trích xuất vector `2,164` chiều và chạy bộ phân loại để đánh dấu đỏ tức thì các ô camera có xác suất `phone >= 0.50`, đồng thời lưu nhật ký thời gian vi phạm giúp giảng viên hậu kiểm minh bạch.

---

## 3. Lợi ích của bài toán

1. **Giảm tải cho giảng viên & giám thị:** Tự động sàng lọc hàng nghìn khung hình, chỉ cảnh báo những trường hợp thực sự nghi vấn sử dụng điện thoại.
2. **Chi phí tính toán cực thấp — Chạy mượt trên CPU phổ thông:** Nhờ sử dụng vector đặc trưng `HOG + LBP + Color Histogram` kết hợp các bộ phân loại cổ điển (`SVM`, `Logistic Regression`, `Random Forest`), thời gian xử lý mỗi ảnh chỉ mất vài mili-giây mà không cần card đồ họa rời (GPU).
3. **Tính giải thích cao (Explainable AI) & Bảo vệ quyền riêng tư:** Từng bước biến đổi ảnh và đóng góp của hình dạng (`HOG`), độ nhẵn mặt kính (`LBP`), màu sắc (`Color`) đều minh bạch về mặt toán học; hệ thống không định danh khuôn mặt sinh trắc học cá nhân.
4. **Kiến trúc mở dễ tích hợp:** Cung cấp RESTful API chuẩn OpenAPI 3.0 (Swagger) để nhúng vào bất kỳ nền tảng LMS hay Web Thi Online nào.

---

## 4. Ứng dụng thực tế (Kèm gợi ý chuẩn bị Slide PPT có hình ảnh)

> *(Xem bố cục chi tiết từng slide và gợi ý ảnh minh họa trong file [DAN_Y_SLIDE_PPT.md](DAN_Y_SLIDE_PPT.md)).*

- **Hệ thống giám sát thi trực tuyến tự động (Automated Online Exam Proctoring):** Cảnh báo thí sinh dùng điện thoại tra cứu tài liệu trong các kỳ thi chuẩn đầu ra ngoại ngữ, tin học, trắc nghiệm LMS.
- **Trợ lý quản lý lớp học trực tuyến (Virtual Classroom Engagement Assistant):** Thống kê tỷ lệ mất tập trung do dùng điện thoại theo từng mốc thời gian của bài giảng để giảng viên điều chỉnh nhịp độ truyền đạt.
- **Ứng dụng tự rèn luyện sự tập trung cá nhân (Pomodoro Focus Companion):** Người tự học bật webcam tại bàn học; khi cầm điện thoại lên lướt mạng xã hội, ứng dụng phát âm thanh nhắc nhở quay lại bài học.
- **Đào tạo trực tuyến doanh nghiệp & E-learning bắt buộc:** Đảm bảo học viên tham gia nghiêm túc các khóa huấn luyện an toàn lao động / tuân thủ quy định từ xa.

---

## 5. Kịch bản Demo Sản phẩm trực tiếp (5 bước mạch lạc)

1. **Bước 1 — Giới thiệu tổng quan kiến trúc 3 tầng:** Mở giao diện `http://localhost:5173`, chỉ rõ trạng thái kết nối thời gian thực giữa React 19 UI, Python Flask AI (cổng `5000`) và .NET 10 Backend API (cổng `5049`).
2. **Bước 2 — Demo Phân loại ảnh đơn lẻ & Giải thích Pipeline OpenCV:**
   - Tại tab **Phân loại Ảnh học Online**, tải lên 1 ảnh sinh viên cầm điện thoại và 1 ảnh sinh viên ngồi học bình thường (hoặc bấm 4 mẫu thử tích hợp sẵn).
   - Chỉ trực tiếp vào **4 ô ảnh trực quan hóa Bước 2 OpenCV** (`Resize 128×128` → `Grayscale` → `Cân bằng Histogram` → `Biên Gradient HOG`), thanh phân rã **vector 2,164 chiều** và bảng đối chiếu kết quả song song của cả 4 thuật toán (`KNN`, `SVM`, `Logistic Regression`, `Random Forest`).
3. **Bước 3 — Demo Giám sát Webcam Realtime:** Chuyển sang tab **Giám sát Webcam Realtime**, bật camera, ngồi học bình thường (`no_phone = 0`, thẻ xanh) rồi đưa điện thoại lên trước ngực/mặt (`phone = 1`, cảnh báo đỏ tức thì & tự động ghi nhận vi phạm).
4. **Bước 4 — Demo Kiểm tra hàng loạt & Nhật ký SQL Server:** Vào tab **Kiểm tra Hàng loạt**, kéo thả 10–20 ảnh bất kỳ từ tập Test, bấm lọc ảnh vi phạm và xuất file báo cáo `.csv`; mở tab **Nhật ký Phát hiện** để cho thấy dữ liệu đã được lưu bền vững qua `.NET 10 API`.
5. **Bước 5 — Demo Dashboard Đánh giá Mô hình:** Mở tab **Thống kê & 4 Mô hình**, trình bày bảng `Accuracy, Precision, Recall, F1-score` và **4 ma trận nhầm lẫn (Confusion Matrix)**.

---

## 6. Review Endpoint API bằng Swagger hoặc Postman

Khi bảo vệ mục 6, mở trực tiếp 1 trong 2 công cụ:
- **Swagger UI tích hợp kép (.NET 10 + Python AI):** `http://127.0.0.1:5049/swagger` (chọn dropdown góc trên phải để chuyển đổi giữa nhóm API nghiệp vụ `.NET 10` và nhóm API học máy `Python AI Service`), hoặc mở trực tiếp `http://127.0.0.1:5000/swagger`.
- **Postman:** Import file `postman/OnlineProctor_ML.postman_collection.json` kèm môi trường `postman/OnlineProctor_Local.postman_environment.json` đã cấu hình sẵn toàn bộ biến và body mẫu:
  1. Gọi `GET /api/health` & `GET /api/dataset-status`.
  2. Gọi `POST /api/predict-sample/sample_using_phone?save_db=true` hoặc `POST /api/predict-image` (đính kèm ảnh thực tế) để xem JSON trả về gồm nhãn dự đoán, xác suất 4 mô hình và xác nhận lưu DB.
  3. Gọi `GET /api/PhoneDetections` và `GET /api/PhoneDetections/stats` bên `.NET 10` để kiểm chứng bản ghi vừa lưu.

---

## 7. Mô tả chi tiết cách xây dựng 4 Mô hình (Trả lời câu hỏi Mô hình 1 & Mô hình 2)

Mỗi ảnh sau Bước 2 & Bước 3 được biểu diễn thành vector $\mathbf{x} \in \mathbb{R}^{2164}$. Trước khi đưa vào bất kỳ mô hình nào, dữ liệu đều đi qua bước chuẩn hóa Z-score (`StandardScaler`) khớp trên tập Train (80%):
$$\mathbf{z} = \frac{\mathbf{x} - \boldsymbol{\mu}_{\text{train}}}{\boldsymbol{\sigma}_{\text{train}}}$$
nhằm đưa 3 nhóm đặc trưng có thang đo khác nhau (`HOG`, `LBP`, `Color Histogram`) về cùng trung bình $0$ và phương sai $1$.

### Câu hỏi trọng tâm 1: Mô hình đầu tiên là mô hình gì, sử dụng thuật toán gì trong mô hình đó?
- **Mô hình đầu tiên (`notebooks/01_knn_classifier/`):** Là mô hình phân loại phi tham số **KNN Classifier**, sử dụng thuật toán **K-Láng giềng gần nhất có trọng số khoảng cách (Distance-Weighted K-Nearest Neighbors)**.
- **Cách xây dựng & Nguyên lý hoạt động:**
  - Mô hình lưu trữ các vector đặc trưng chuẩn hóa của tập huấn luyện (`80% Train`).
  - Khi có một ảnh mới $\mathbf{z}$, thuật toán tính khoảng cách **Euclidean** từ $\mathbf{z}$ tới toàn bộ mẫu huấn luyện: $d(\mathbf{z}, \mathbf{z}_i) = \|\mathbf{z} - \mathbf{z}_i\|_2$.
  - Chọn ra $K$ láng giềng gần nhất (khảo sát $K \in \{3, 5, 7, 9, 11\}$ qua 5-Fold Stratified Cross-Validation). Thay vì bỏ phiếu ngang bằng, mô hình gán trọng số nghịch đảo khoảng cách $w_i = \frac{1}{d(\mathbf{z}, \mathbf{z}_i) + \varepsilon}$ để các mẫu thực sự giống về góc cầm điện thoại có tiếng nói quyết định mạnh hơn.

### Câu hỏi trọng tâm 2: Mô hình thứ 2 là mô hình gì, sử dụng thuật toán gì trong mô hình đó?
- **Mô hình thứ hai (`notebooks/02_svm_classifier/`):** Là mô hình **SVM Classifier**, sử dụng thuật toán **Máy Vector Hỗ trợ phân lớp mềm (Soft-Margin C-Support Vector Classification)** kết hợp **nhân phi tuyến RBF (Radial Basis Function Kernel)** và hiệu chuẩn xác suất **Platt Scaling**.
- **Cách xây dựng & Nguyên lý hoạt động:**
  - Ánh xạ phi tuyến vector `2,164` chiều sang không gian chiều cao qua hàm nhân $K(\mathbf{z}_i, \mathbf{z}_j) = \exp(-\gamma \|\mathbf{z}_i - \mathbf{z}_j\|^2)$ với $\gamma = \frac{1}{2164 \cdot \text{Var}(\mathbf{z})}$ (`gamma='scale'`).
  - Giải bài toán tối ưu lồi tìm siêu phẳng có **lề phân cách cực đại (Maximum Margin)** giữa lớp `phone (1)` và `no_phone (0)`, sử dụng hệ số phạt $C$ (khảo sát $C \in \{0.5, 1.0, 3.0, 5.0\}$) cùng trọng số cân bằng lớp `class_weight='balanced'` để không thiên vị lớp đa số `no_phone`.
  - Áp dụng **Platt Scaling** (`probability=True`) để quy đổi khoảng cách tới siêu phẳng thành xác suất $P(y=1 \mid \mathbf{z}) \in [0, 1]$.

### Mô hình thứ 3 (`notebooks/03_logistic_regression/`): Logistic Regression (L2)
- Sử dụng thuật toán **Hồi quy Logistic nhị phân** tối ưu bằng bộ giải **L-BFGS** trên hàm mất mát **Binary Cross-Entropy** kèm điều chuẩn **L2 (Ridge Regularization)** và `class_weight='balanced'`. Xác suất đầu ra tính qua hàm Sigmoid $P(y=1\mid\mathbf{z}) = \frac{1}{1 + e^{-(\mathbf{w}^\top \mathbf{z} + b)}}$. Siêu nhẹ và suy luận nhanh nhất trong 4 mô hình.

### Mô hình thứ 4 (`notebooks/04_random_forest/`): Random Forest Classifier
- Sử dụng thuật toán học kết hợp **Bagging (Bootstrap Aggregating)** xây dựng song song `250` cây quyết định **CART** phân nhánh theo chỉ số **Gini Impurity**. Tại mỗi nút chỉ xét ngẫu nhiên $\sqrt{2164} \approx 46$ đặc trưng giúp giảm phương sai, chống nhiễu tốt và cho phép trích xuất trực tiếp tầm quan trọng của từng nhóm đặc trưng (`HOG` vs `LBP` vs `Color Histogram`).

---

## 8. Dữ liệu dùng để xây dựng mô hình & Đặc điểm dữ liệu gốc

- **Quy mô dữ liệu gốc:** **9,865 ảnh màu** chụp từ góc nhìn webcam trực diện/hơi chếch của người học trước màn hình máy tính, chia thành **6 lớp hành vi giám sát thi trực tuyến** (gồm lớp sử dụng điện thoại di động và 5 lớp hành vi khác như nhìn thẳng màn hình, quay trái, quay phải, ngẩng/cúi đầu, rời khỏi khung hình / vật thể khác).
- **Đặc điểm dữ liệu gốc:**
  - Độ phân giải không đồng nhất (từ `416×416`, `640×480` đến `1280×720`), tỷ lệ khung hình khác nhau.
  - Điều kiện chiếu sáng rất đa dạng: ánh sáng đèn tuýp trắng, đèn bàn vàng, ngược sáng từ cửa sổ hoặc phòng tối chỉ có ánh sáng màn hình laptop hắt vào mặt.
  - Khi gộp 6 lớp về bài toán nhị phân:
    - Lớp **`"phone"` (`1`):** Các ảnh thuộc lớp sử dụng điện thoại (~1/6 tổng dữ liệu).
    - Lớp **`"no_phone"` (`0`):** Gộp 5 lớp không sử dụng điện thoại (~5/6 tổng dữ liệu).
  - Do đó dữ liệu sau gán nhãn có tính **mất cân bằng lớp tự nhiên (Class Imbalance)** — đây là lý do nhóm bắt buộc dùng **chia dữ liệu phân tầng (`Stratified 80% Train / 20% Test`)** và **`class_weight='balanced'`** trong quá trình huấn luyện.

---

## 9. Đánh giá mô hình nào tốt hơn dựa trên 2 tiêu chí

Nhóm đánh giá và xếp hạng chọn mô hình triển khai chính thức dựa trên **2 tiêu chí cốt lõi**:

1. **Tiêu chí 1 — Chất lượng nhận dạng hành vi vi phạm (`F1-score` kết hợp `Recall` trên lớp `phone = 1`, trọng số 85%):**
   - Vì dữ liệu lệch về lớp `no_phone (0)`, nếu chỉ nhìn vào `Accuracy` sẽ dễ bị đánh lừa (một mô hình đoán tất cả là `no_phone` vẫn có Accuracy ~83% nhưng bỏ lọt 100% gian lận!).
   - Do đó, **`F1-score`** (trung bình điều hòa giữa `Precision` và `Recall`) và **`Recall`** của lớp `phone (1)` là thước đo chính xác nhất: vừa đảm bảo bắt trúng sinh viên dùng điện thoại (`FN` thấp), vừa hạn chế báo động giả gây phiền nhiễu (`FP` thấp).
2. **Tiêu chí 2 — Hiệu năng vận hành thời gian thực (`Latency ms/ảnh` & độ ổn định 5-Fold CV, trọng số 15%):**
   - Hệ thống cần chạy qua REST API và quét Webcam liên tục trên CPU.
   - **Phân tích đối sánh thực tế:**
     - `KNN` là thuật toán *Lazy Learning*: lúc suy luận phải tính khoảng cách tới toàn bộ ~`7,892` mẫu huấn luyện trong không gian `2,164` chiều ($\mathcal{O}(N \cdot D)$), dẫn đến độ trễ suy luận cao nhất và dễ chịu ảnh hưởng bởi *lời nguyền số chiều (Curse of Dimensionality)*.
     - `Logistic Regression` nhanh nhất nhưng ranh giới tuyến tính đơn thuần khó tách triệt để các góc cầm điện thoại phức tạp.
     - **`SVM (RBF Kernel)`** và **`Random Forest`** tạo được ranh giới phân lớp phi tuyến sắc nét trong không gian `HOG + LBP + Color`, đạt **`F1-score` & `ROC-AUC` vượt trội** trong khi thời gian suy luận chỉ vài mili-giây/ảnh $\Rightarrow$ được hệ thống tự động chấm điểm tổng hợp cao nhất để làm mô hình mặc định cho API!

---

## 10. Nguồn gốc tập dữ liệu: Từ đâu? Chủ sở hữu? Cách thu thập? Thuộc dự án nào?

- **Tên bộ dữ liệu:** **Online Proctoring System Dataset** (~9,865 ảnh, 6 lớp hành vi).
- **Nguồn phát hành & Chủ sở hữu:** Được công bố công khai phục vụ nghiên cứu học thuật trên nền tảng cộng đồng Thị giác máy tính **Roboflow Universe / Kaggle** bởi nhóm tác giả dự án **Online Proctoring System (Automated Online Exam Proctoring)**.
- **Thuộc dự án gốc nào:** Dự án xây dựng **Hệ thống giám sát thi trực tuyến tự động chống gian lận (AI-based Online Exam Proctoring System)** nhằm phát hiện các hành vi bất thường của thí sinh trong giai đoạn chuyển đổi số giáo dục và thi cử từ xa.
- **Quy trình thu thập dữ liệu gốc:**
  1. Ghi hình các phiên mô phỏng học tập và làm bài thi trực tuyến thực tế qua webcam laptop/PC của nhiều tình nguyện viên ở các bối cảnh phòng học/phòng ngủ gia đình khác nhau.
  2. Trích xuất các khung hình tĩnh (frames) từ video theo chu kỳ thời gian ở nhiều góc mặt, khoảng cách ngồi và điều kiện ánh sáng khác nhau.
  3. Kiểm duyệt và gán nhãn thủ công (Manual Annotation) từng ảnh vào **6 lớp hành vi chuẩn** của bài toán giám sát thi (bao gồm hành vi cầm/nhìn điện thoại di động, nhìn thẳng tập trung, quay ngang trái/phải, nhìn lên/xuống, vắng mặt/người lạ).
  4. Trong đồ án nhánh `NDDT`, nhóm kế thừa nguồn ảnh thực tế này và xây dựng bộ chuyển đổi nhãn tự động (`discover_dataset` trong `src/data/preprocess_data.py`) quy chuẩn 6 lớp gốc về bài toán phân loại nhị phân **`"phone" (1)` vs `"no_phone" (0)`**.

---

## 11. Sơ đồ Luồng (Flowchart) Chi tiết cho TỪNG Endpoint API

### A. Nhóm Endpoint Dịch vụ Python Flask AI (`http://localhost:5000`)

#### 1. `GET /api/health` — Kiểm tra sức khỏe dịch vụ AI & cấu hình mô hình
```mermaid
flowchart LR
    A["Client / Swagger"] -->|"GET /api/health"| B["Flask Router"]
    B --> C["Lấy Singleton PhoneDetectionEngine"]
    C --> D{"Đã có trọng số .pkl?"}
    D -->|"Có"| E["model_mode = trained_ml + winner"]
    D -->|"Chưa"| F["model_mode = demo_baseline"]
    E --> G["Trả JSON 200 (status, 2164 dims, backend_target)"]
    F --> G
```

#### 2. `GET /api/dataset-status` — Quét kiểm tra Dataset Online Proctoring System
```mermaid
flowchart LR
    A["Client / Dashboard"] -->|"GET /api/dataset-status"| B["discover_dataset('data/raw')"]
    B --> C["Đệ quy quét ảnh & _classes.csv"]
    C --> D["Gán nhãn 6 class gốc -> phone(1) / no_phone(0)"]
    D --> E["Đếm số lượng từng lớp & kiểm tra ngưỡng >= 20 ảnh"]
    E --> F["Đảm bảo 4 ảnh mẫu trong data/samples/"]
    F --> G["Trả JSON 200 (summary + samples)"]
```

#### 3. `GET /api/samples/{filename}/image` — Phục vụ tệp ảnh mẫu thử nghiệm
```mermaid
flowchart LR
    A["Trình duyệt / UI"] -->|"GET /api/samples/{filename}/image"| B["Lọc tên tệp an toàn Path.name"]
    B --> C{"Tệp tồn tại trong data/samples/?"}
    C -->|"Không"| D["Trả JSON 404 Not Found"]
    C -->|"Có"| E["send_file JPEG 200 OK"]
```

#### 4. `POST /api/predict-sample/{sample_id}` — Chạy phân loại trên ảnh mẫu tích hợp
```mermaid
flowchart TD
    A["Swagger / Web UI"] -->|"POST /api/predict-sample/{sample_id}?save_db=..."| B{"Tìm sample_id hợp lệ?"}
    B -->|"Không"| C["Trả JSON 404"]
    B -->|"Có"| D["Đọc ảnh mẫu BGR từ data/samples/"]
    D --> E["OpenCV: Resize 128x128 -> Gray -> EqualizeHist -> [0,1]"]
    E --> F["Trích đặc trưng: HOG(1764) + LBP(256) + Color(144) = 2164 chiều"]
    F --> G["Dự đoán song song 4 mô hình: KNN, SVM, Logistic, Random Forest"]
    G --> H{"Query save_db == true?"}
    H -->|"Có"| I["POST /api/PhoneDetections sang .NET 10 API"]
    H -->|"Không"| J["Chỉ lưu lịch sử RAM Python"]
    I --> K["Trả JSON 200 (Nhãn, Xác suất, 4 ảnh OpenCV, Bảng so sánh)"]
    J --> K
```

#### 5. `POST /api/predict-preview` — Phân loại nhanh 1 ảnh / Webcam frame (Không lưu DB)
```mermaid
flowchart TD
    A["Webcam / Upload Xem trước"] -->|"POST /api/predict-preview (Multipart file hoặc JSON base64)"| B{"Giải mã ảnh hợp lệ?"}
    B -->|"Lỗi định dạng/trống"| C["Trả JSON 400 Bad Request"]
    B -->|"Hợp lệ"| D["Bước 2 OpenCV: Resize 128x128, Grayscale, EqualizeHist, [0,1]"]
    D --> E["Bước 3 Feature Extraction: Ghép vector 2,164 chiều"]
    E --> F["Suy luận 4 mô hình (KNN, SVM, Logistic Regression, Random Forest)"]
    F --> G["Lưu vào bộ đệm RAM (_prediction_history tối đa 100 bản ghi)"]
    G --> H["Trả JSON 200 (phone/no_phone, xác suất, thời gian ms)"]
```

#### 6. `POST /api/predict-image` — Phân loại ảnh & Lưu nhật ký sang .NET 10 / SQL Server
```mermaid
flowchart TD
    A["Client / Postman / Webcam Cảnh báo"] -->|"POST /api/predict-image"| B{"Giải mã ảnh Multipart / Base64?"}
    B -->|"Thất bại"| C["Trả JSON 400 Bad Request"]
    B -->|"Thành công"| D["Tiền xử lý OpenCV (128x128, Grayscale, EqualizeHist, [0,1])"]
    D --> E["Trích đặc trưng hợp nhất 2,164 chiều (HOG + LBP + Color)"]
    E --> F["Chạy suy luận cả 4 mô hình & lấy kết quả mô hình Winner"]
    F --> G["Gửi HTTP POST /api/PhoneDetections sang .NET 10 Backend"]
    G --> H{".NET 10 phản hồi 201?"}
    H -->|"Thành công"| I["database_saved = true (SQL Server / JSON Fallback)"]
    H -->|"Chưa bật .NET"| J["database_saved = false + giữ bản ghi trong RAM Python"]
    I --> K["Trả JSON 200 đầy đủ kết quả & trạng thái lưu trữ"]
    J --> K
```

#### 7. `POST /api/predict-batch` — Kiểm tra hàng loạt nhiều ảnh cùng lúc
```mermaid
flowchart LR
    A["Client Upload files[]"] -->|"POST /api/predict-batch"| B{"Có ít nhất 1 ảnh?"}
    B -->|"Không"| C["Trả JSON 400"]
    B -->|"Có (tối đa 100 ảnh/lần)"| D["Vòng lặp từng ảnh: Giải mã -> OpenCV -> 2,164 chiều -> 4 Models"]
    D --> E["Tổng hợp số ảnh phone(1), no_phone(0) & Tỷ lệ vi phạm (%)"]
    E --> F["Trả JSON 200 (summary + danh sách chi tiết từng ảnh)"]
```

#### 8. `GET /api/model-info` — Truy xuất thông số 4 mô hình, Confusion Matrix & xếp hạng 2 tiêu chí
```mermaid
flowchart LR
    A["Dashboard / Swagger"] -->|"GET /api/model-info"| B["Đọc PhoneDetectionEngine"]
    B --> C["Tổng hợp thông số Pipeline (128x128, 2164 chiều, 80/20 split)"]
    C --> D["Đính kèm model_metadata.json & algorithm_comparison.json"]
    D --> E["Trả JSON 200 (Holdout metrics, 4 Confusion Matrix, 2-Criteria Ranking)"]
```

#### 9. `POST /api/reload-model` — Nạp nóng lại trọng số `.pkl` sau khi huấn luyện
```mermaid
flowchart LR
    A["Nút Nạp lại mô hình / Swagger"] -->|"POST /api/reload-model"| B["Quét models/classification/<slug>/*.pkl"]
    B --> C["sync_bundle_from_individual_models()"]
    C --> D["Cập nhật trực tiếp các Pipeline trong bộ nhớ Flask"]
    D --> E["Trả JSON 200 (model_mode mới & mô hình Winner)"]
```

#### 10. `GET /api/predictions` — Đọc lịch sử phân loại tạm trong RAM Python
```mermaid
flowchart LR
    A["Frontend Fallback / Swagger"] -->|"GET /api/predictions"| B["Đọc danh sách _prediction_history (<= 100 mục mới nhất)"]
    B --> C["Trả JSON 200 (count + items)"]
```

---

### B. Nhóm Endpoint Dịch vụ ASP.NET Core 10 Clean Architecture (`http://localhost:5049`)

#### 11. `GET /api/health` — Kiểm tra trạng thái .NET 10 Gateway
```mermaid
flowchart LR
    A["Client"] -->|"GET /api/health"| B["Minimal API Endpoint"]
    B --> C["Trả JSON 200 { status: ok, service: OnlineProctor.Api (.NET 10) }"]
```

#### 12. `GET /api/PhoneDetections` — Tra cứu & Lọc lịch sử phát hiện điện thoại
```mermaid
flowchart TD
    A["Web UI / Postman"] -->|"GET /api/PhoneDetections?search=...&label=..."| B["PhoneDetectionsController.GetAll"]
    B --> C["PhoneDetectionService -> PhoneDetectionRepository"]
    C --> D{"Kết nối được SQL Server?"}
    D -->|"Có"| E["Dapper SELECT từ dbo.PhoneDetections (ORDER BY DetectionId DESC)"]
    D -->|"SqlException"| F["Đọc & lọc trực tiếp từ tệp detections_local.json"]
    E --> G["Map sang PhoneDetectionResponse -> Trả JSON 200"]
    F --> G
```

#### 13. `GET /api/PhoneDetections/stats` — Thống kê tổng hợp tỷ lệ vi phạm
```mermaid
flowchart LR
    A["Dashboard"] -->|"GET /api/PhoneDetections/stats"| B["PhoneDetectionService.GetStatsAsync"]
    B --> C["Lấy toàn bộ bản ghi từ Repository (SQL Server / JSON Fallback)"]
    C --> D["Tính tổng lượt, số ca phone(1), tỷ lệ vi phạm (%), độ tin cậy & ms trung bình"]
    D --> E["Trả JSON 200 PhoneDetectionStatsResponse"]
```

#### 14. `GET /api/PhoneDetections/{id}` — Xem chi tiết 1 bản ghi theo ID
```mermaid
flowchart LR
    A["Client"] -->|"GET /api/PhoneDetections/{id}"| B["PhoneDetectionRepository.GetByIdAsync"]
    B --> C{"Tìm thấy bản ghi?"}
    C -->|"Không"| D["Trả JSON 404 Not Found"]
    C -->|"Có"| E["Trả JSON 200 PhoneDetectionResponse"]
```

#### 15. `POST /api/PhoneDetections` — Lưu mới một lượt phát hiện điện thoại
```mermaid
flowchart TD
    A["Python AI Service / Postman"] -->|"POST /api/PhoneDetections"| B["Chuẩn hóa nhãn phone(1) / no_phone(0) & kẹp xác suất [0,1]"]
    B --> C["PhoneDetectionRepository.CreateAsync"]
    C --> D{"Kết nối được SQL Server?"}
    D -->|"Có"| E["Tự tạo DB/Bảng nếu chưa có -> Dapper INSERT OUTPUT DetectionId"]
    D -->|"SqlException"| F["Khóa SemaphoreSlim -> Ghi nối an toàn vào detections_local.json"]
    E --> G["Trả HTTP 201 Created kèm bản ghi vừa tạo"]
    F --> G
```

#### 16. `DELETE /api/PhoneDetections/{id}` — Xóa một bản ghi lịch sử
```mermaid
flowchart LR
    A["Web UI / Swagger"] -->|"DELETE /api/PhoneDetections/{id}"| B["Repository.DeleteAsync (SQL DELETE hoặc xóa trong JSON)"]
    B --> C{"Xóa thành công?"}
    C -->|"Không tồn tại"| D["Trả JSON 404 Not Found"]
    C -->|"Đã xóa"| E["Trả JSON 200 OK"]
```

---

## 12. Tổng kết những Khó khăn và Trải nghiệm thực tế khi thực hiện Đồ án

### Những khó khăn kỹ thuật gặp phải và cách nhóm giải quyết
1. **Chênh lệch ánh sáng mạnh trong ảnh webcam thực tế:**
   - *Khó khăn:* Nhiều ảnh trong bộ *Online Proctoring System* bị tối nửa mặt hoặc chói sáng từ cửa sổ làm biến dạng gradient cạnh của điện thoại.
   - *Giải pháp:* Bổ sung bước **Cân bằng biểu đồ xám (`cv2.equalizeHist`)** ngay trước khi trích xuất `HOG` và `LBP`, giúp làm nổi bật viền chữ nhật của điện thoại ngay cả trong phòng thiếu sáng.
2. **Mất cân bằng lớp khi gộp từ 6 class gốc về 2 class nhị phân:**
   - *Khó khăn:* Khi gộp 1 lớp dùng điện thoại (`phone = 1`) với 5 lớp hành vi khác (`no_phone = 0`), số mẫu `no_phone` nhiều gấp ~4–5 lần `phone`, khiến mô hình mặc định dễ thiên vị đoán toàn bộ là `no_phone`.
   - *Giải pháp:* Kết hợp **Stratified Split (`stratify=y`)**, **Stratified 5-Fold CV**, thiết lập **`class_weight='balanced'`** cho `SVM`, `Logistic Regression`, `Random Forest` và dùng **`F1-score` + `Recall`** làm tiêu chí đánh giá chính thay vì chỉ nhìn `Accuracy`.
3. **Số chiều vector đặc trưng lớn (`2,164` chiều) và tốc độ trích xuất trên ~9,865 ảnh:**
   - *Khó khăn:* Nếu mỗi lần chạy từng file Notebook (`KNN`, `SVM`, `Logistic`, `Random Forest`) đều đọc lại gần 10,000 ảnh từ ổ cứng thì rất tốn thời gian; ngoài ra `KNN` tính khoảng cách trên 2,164 chiều có độ trễ cao hơn hẳn các mô hình có tham số.
   - *Giải pháp:* Thiết kế cơ chế lưu đệm ma trận đặc trưng nén `data/processed/extracted_features.npz` dùng chung cho cả 4 Notebook, đồng thời chuẩn hóa `StandardScaler` để cân bằng thang đo giữa `HOG (1764)`, `LBP (256)` và `Color Histogram (144)`.
4. **Các tình huống dễ gây nhầm lẫn (Hard Negatives):**
   - *Khó khăn:* Bàn tay chống cằm, cầm máy tính bỏ túi (calculator), cầm cuốn sổ nhỏ hoặc cốc nước tối màu có hình khối gần giống điện thoại nếu chỉ dùng mỗi `HOG`.
   - *Giải pháp:* Kết hợp đa đặc trưng — bổ sung **Spatial LBP** (nhận diện độ phẳng bóng của mặt kính màn hình) và **Color Histogram HSV/RGB** giúp giảm đáng kể tỷ lệ báo động giả (`FP`).
5. **Đồng bộ kiến trúc đa nền tảng (React + Flask Python + ASP.NET Core 10 + SQL Server):**
   - *Khó khăn:* Đảm bảo hệ thống vẫn demo trơn tru trên mọi máy tính phòng bảo vệ kể cả khi chưa cài SQL Server hoặc đang trong quá trình huấn luyện lại mô hình.
   - *Giải pháp:* Xây dựng cơ chế **Swagger Kép**, **JSON Local Fallback** bên `.NET 10` và chế độ **Hot-Reload `.pkl` + Demo Baseline** bên `Python Flask`.

### Trải nghiệm & Bài học rút ra của nhóm
- Hiểu sâu bản chất toán học của quy trình **Nhận dạng mẫu truyền thống** (từ tiền xử lý mức điểm ảnh, biểu diễn đặc trưng hình thái - kết cấu - màu sắc đến biên quyết định của từng bộ phân loại) thay vì coi AI như một "hộp đen".
- Biết cách tổ chức kho mã nguồn làm việc nhóm khoa học trên Git: tách độc lập từng thuật toán thành từng thư mục Notebook & file trọng số riêng để các thành viên thực nghiệm song song không xung đột mã nguồn.
- Rèn luyện kỹ năng xây dựng sản phẩm hoàn chỉnh từ khâu thực nghiệm dữ liệu (Notebook) đến đóng gói dịch vụ API chuẩn công nghiệp (OpenAPI/Swagger, Clean Architecture, Docker).
