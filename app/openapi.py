"""OpenAPI 3.0.3 document for OnlineProctor Python AI Service (Phone Detection ML)."""

OPENAPI_SPEC = {
    "openapi": "3.0.3",
    "info": {
        "title": "OnlineProctor Python AI Service — Phát hiện Sử dụng Điện thoại khi Học Online",
        "version": "1.0.0",
        "description": (
            "Dịch vụ AI phân loại ảnh nhị phân ('phone' = 1 vs 'no_phone' = 0) phục vụ giám sát học/thi trực tuyến. "
            "Thực hiện tiền xử lý OpenCV (Resize 128x128, Grayscale, Histogram Equalization, chuẩn hóa [0,1]), "
            "trích xuất vector đặc trưng gộp 2,164 chiều (HOG 1764 + LBP 256 + Color Histogram 144) và "
            "đối chiếu đồng thời 4 thuật toán học máy: KNN, SVM, Logistic Regression và Random Forest."
        ),
    },
    "servers": [{"url": "http://localhost:5000"}],
    "tags": [
        {
            "name": "Phân loại ảnh & Webcam",
            "description": "Phân loại 1 ảnh, khung hình webcam base64, ảnh mẫu hoặc kiểm tra hàng loạt",
        },
        {
            "name": "Dataset & Ảnh mẫu",
            "description": "Kiểm tra trạng thái nạp bộ Online Proctoring System (9,865 ảnh) và lấy ảnh mẫu thử nhanh",
        },
        {
            "name": "Mô hình AI & Đánh giá",
            "description": "Metadata, Confusion Matrix, bảng so sánh 4 thuật toán theo 2 tiêu chí và nạp lại trọng số .pkl",
        },
        {
            "name": "Lịch sử tạm",
            "description": "Lịch sử phân loại gần nhất lưu trong RAM của dịch vụ Python",
        },
    ],
    "paths": {
        "/api/health": {
            "get": {
                "tags": ["Mô hình AI & Đánh giá"],
                "summary": "Kiểm tra trạng thái dịch vụ Python AI, chế độ mô hình và cấu hình đặc trưng",
                "operationId": "getAiHealth",
                "responses": {
                    "200": {
                        "description": "Trạng thái dịch vụ Python AI",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/dataset-status": {
            "get": {
                "tags": ["Dataset & Ảnh mẫu"],
                "summary": "Kiểm tra trạng thái thư mục data/raw/ và danh sách ảnh mẫu tích hợp",
                "operationId": "getDatasetStatus",
                "responses": {
                    "200": {
                        "description": "Thống kê số ảnh các lớp gốc (6 class) và sau khi gán nhãn 'phone' (1) vs 'no_phone' (0)",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/samples/{filename}/image": {
            "get": {
                "tags": ["Dataset & Ảnh mẫu"],
                "summary": "Xem trực tiếp tệp ảnh mẫu tích hợp sẵn trong data/samples/",
                "operationId": "getSampleImageFile",
                "parameters": [
                    {
                        "name": "filename",
                        "in": "path",
                        "required": True,
                        "schema": {"type": "string", "example": "sample_using_phone.jpg"},
                    }
                ],
                "responses": {
                    "200": {"description": "Luồng ảnh JPEG"},
                    "404": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-sample/{sample_id}": {
            "post": {
                "tags": ["Phân loại ảnh & Webcam"],
                "summary": "Chạy phân loại thử ngay trên 1 ảnh mẫu tích hợp sẵn (tiện test nhanh trên Swagger)",
                "operationId": "predictBuiltinSample",
                "parameters": [
                    {
                        "name": "sample_id",
                        "in": "path",
                        "required": True,
                        "schema": {
                            "type": "string",
                            "enum": [
                                "sample_using_phone",
                                "sample_holding_phone_dark",
                                "sample_focused_study",
                                "sample_reading_notes",
                            ],
                        },
                    },
                    {
                        "name": "save_db",
                        "in": "query",
                        "required": False,
                        "schema": {"type": "boolean", "default": False},
                        "description": "Đặt true nếu muốn đồng thời lưu bản ghi sang .NET Backend / SQL Server",
                    },
                ],
                "responses": {
                    "200": {
                        "description": "Kết quả phân loại 4 mô hình kèm hình ảnh tiền xử lý OpenCV",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ImagePredictionResult"}
                            }
                        },
                    },
                    "404": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-preview": {
            "post": {
                "tags": ["Phân loại ảnh & Webcam"],
                "summary": "Phân loại nhanh 1 ảnh hoặc frame Webcam (không lưu DB — tối ưu cho Realtime)",
                "operationId": "predictPreviewImage",
                "requestBody": {"$ref": "#/components/requestBodies/SingleImageBody"},
                "responses": {
                    "200": {
                        "description": "Kết quả 'phone' (1) hoặc 'no_phone' (0) đối chiếu trên cả 4 thuật toán",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ImagePredictionResult"}
                            }
                        },
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-image": {
            "post": {
                "tags": ["Phân loại ảnh & Webcam"],
                "summary": "Phân loại ảnh học online và lưu nhật ký sang .NET 10 API (SQL Server)",
                "description": (
                    "Thực hiện tiền xử lý OpenCV -> Trích đặc trưng HOG+LBP+ColorHist (2,164 chiều) -> "
                    "Dự đoán bằng 4 mô hình ML và gửi kết quả lưu trữ sang `POST /api/PhoneDetections`."
                ),
                "operationId": "predictAndSaveImage",
                "requestBody": {"$ref": "#/components/requestBodies/SingleImageBody"},
                "responses": {
                    "200": {
                        "description": "Kết quả phân loại kèm trạng thái lưu SQL Server / JSON Fallback",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ImagePredictionResult"}
                            }
                        },
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-batch": {
            "post": {
                "tags": ["Phân loại ảnh & Webcam"],
                "summary": "Tải lên nhiều ảnh cùng lúc để kiểm tra sử dụng điện thoại hàng loạt",
                "operationId": "predictBatchImages",
                "requestBody": {
                    "required": True,
                    "content": {
                        "multipart/form-data": {
                            "schema": {
                                "type": "object",
                                "required": ["files"],
                                "properties": {
                                    "files": {
                                        "type": "array",
                                        "items": {"type": "string", "format": "binary"},
                                        "description": "Danh sách ảnh JPG/PNG/WebP cần phân loại hàng loạt",
                                    }
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Danh sách kết quả phân loại hàng loạt và tỷ lệ phát hiện điện thoại",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/model-info": {
            "get": {
                "tags": ["Mô hình AI & Đánh giá"],
                "summary": "Xem metadata, Confusion Matrix và bảng đối sánh KNN, SVM, Logistic Regression, Random Forest",
                "operationId": "getModelInfo",
                "responses": {
                    "200": {
                        "description": "Chỉ số Accuracy, Precision, Recall, F1-score, Confusion Matrix và xếp hạng 2 tiêu chí",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/reload-model": {
            "post": {
                "tags": ["Mô hình AI & Đánh giá"],
                "summary": "Nạp nóng lại gói mô hình .pkl sau khi chạy Notebook / train_phone_model.py",
                "operationId": "reloadModel",
                "responses": {
                    "200": {
                        "description": "Trạng thái nạp lại trọng số mô hình",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/predictions": {
            "get": {
                "tags": ["Lịch sử tạm"],
                "summary": "Lấy tối đa 100 lượt phân loại ảnh gần nhất trong bộ nhớ Python AI Service",
                "operationId": "getMemoryPredictions",
                "responses": {
                    "200": {
                        "description": "Danh sách lượt phân loại lưu tạm trong RAM",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
    },
    "components": {
        "requestBodies": {
            "SingleImageBody": {
                "required": True,
                "content": {
                    "multipart/form-data": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "file": {
                                    "type": "string",
                                    "format": "binary",
                                    "description": "Ảnh khung hình học online (JPG/PNG/WebP, tối đa 10 MB)",
                                },
                                "student_code": {"type": "string", "example": "SV_3122410001"},
                                "session_name": {"type": "string", "example": "Ca thi Nhận dạng mẫu - Phòng A1"},
                                "source_type": {
                                    "type": "string",
                                    "enum": ["upload", "webcam", "sample"],
                                    "default": "upload",
                                },
                                "note": {"type": "string", "example": "Kiểm tra khung hình webcam phút thứ 15"},
                                "include_visuals": {"type": "boolean", "default": True},
                            },
                        }
                    },
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "required": ["image_base64"],
                            "properties": {
                                "image_base64": {
                                    "type": "string",
                                    "description": "Chuỗi data:image/jpeg;base64,... chụp từ Webcam trình duyệt",
                                },
                                "image_name": {"type": "string", "example": "webcam_frame_01.jpg"},
                                "student_code": {"type": "string", "example": "SV_3122410001"},
                                "session_name": {"type": "string", "example": "Học trực tuyến Zoom"},
                                "source_type": {"type": "string", "example": "webcam"},
                                "note": {"type": "string", "example": " Tự động chụp định kỳ"},
                                "include_visuals": {"type": "boolean", "default": False},
                            },
                        }
                    },
                },
            }
        },
        "schemas": {
            "ApiError": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "example": "error"},
                    "message": {"type": "string"},
                },
            },
            "ImagePredictionResult": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "example": "success"},
                    "predicted_class": {"type": "integer", "enum": [0, 1], "example": 1},
                    "predicted_label": {"type": "string", "enum": ["no_phone", "phone"], "example": "phone"},
                    "status_label": {"type": "string", "example": "Phát hiện sử dụng điện thoại (Cảnh báo)"},
                    "phone_detected": {"type": "boolean", "example": True},
                    "phone_probability": {"type": "number", "example": 0.9125},
                    "confidence_score": {"type": "number", "example": 0.9125},
                    "algorithm": {"type": "string", "example": "SVMClassifier"},
                    "algorithm_label": {"type": "string", "example": "Support Vector Machine (SVM - RBF)"},
                    "model_mode": {"type": "string", "enum": ["trained_ml", "demo_baseline"]},
                    "model_ready": {"type": "boolean"},
                    "processing_ms": {"type": "number", "example": 6.4},
                    "feature_breakdown": {"type": "object"},
                    "comparisons": {"type": "array", "items": {"type": "object"}},
                    "database_saved": {"type": "boolean"},
                    "database_message": {"type": "string", "nullable": True},
                },
            },
        },
        "responses": {
            "BadRequest": {
                "description": "Dữ liệu ảnh hoặc tham số đầu vào không hợp lệ",
                "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}
                },
            }
        },
    },
}
