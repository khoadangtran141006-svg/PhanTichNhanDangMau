# Thư mục dữ liệu thô

Đặt file **`spam_email.csv`** vào thư mục này trước khi chạy Notebook hoặc huấn luyện.

## Định dạng cột được hỗ trợ (tự nhận diện)

| Cột nhãn | Cột nội dung |
|---|---|
| `Category` / `label` / `v1` / `class` | `Message` / `text` / `v2` / `email` / `body` |

Giá trị nhãn: `spam` hoặc `ham` (cũng chấp nhận `1`/`0`). Nhãn quy đổi: `spam` → 1, `ham` → 0.

File CSV không được commit lên Git (đã nằm trong `.gitignore`).
