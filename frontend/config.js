// Cấu hình frontend. Sửa API_BASE_URL nếu backend chạy ở địa chỉ/cổng khác.
window.APP_CONFIG = {
  API_BASE_URL: "http://localhost:8000/api/v1",
  HEALTH_URL: "http://localhost:8000/health",
  ANALYZE_FPS: 4,        // số khung hình gửi lên backend mỗi giây
  FRAME_WIDTH: 640,      // thu nhỏ khung hình trước khi gửi để nhẹ băng thông
  JPEG_QUALITY: 0.75,
};
