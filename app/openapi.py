"""OpenAPI 3.0.3 specification for SpamGuard Python AI Service (Email Spam/Ham Classification)."""

OPENAPI_SPEC = {
    "openapi": "3.0.3",
    "info": {
        "title": "SpamGuard Python AI Service — Phân loại Email Spam / Ham",
        "version": "1.0.0",
        "description": (
            "Dịch vụ AI phân loại thư rác (Spam = 1) và email hợp lệ (Ham = 0) dựa trên tiền xử lý văn bản, "
            "đặc trưng TF-IDF Vectorizer và đối chiếu đồng thời 3 thuật toán: Multinomial Naive Bayes, "
            "Linear SVM và Logistic Regression."
        ),
    },
    "servers": [{"url": "http://localhost:5000"}],
    "tags": [
        {"name": "Phân loại Email", "description": "Kiểm tra 1 email hoặc tải file CSV kiểm tra hàng loạt"},
        {"name": "Mẫu thử Email", "description": "Danh sách các mẫu email Spam/Ham gợi ý để kiểm thử nhanh"},
        {"name": "Mô hình AI & TF-IDF", "description": "Metadata bộ TF-IDF, Confusion Matrix, bảng đối sánh 3 mô hình và nạp lại .pkl"},
        {"name": "Lịch sử tạm", "description": "Lịch sử dự đoán gần nhất lưu trong bộ nhớ dịch vụ Python"},
    ],
    "paths": {
        "/api/health": {
            "get": {
                "tags": ["Mô hình AI & TF-IDF"],
                "summary": "Kiểm tra trạng thái dịch vụ Python AI và bộ TF-IDF",
                "operationId": "getAiHealth",
                "responses": {
                    "200": {
                        "description": "Trạng thái dịch vụ AI",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/samples": {
            "get": {
                "tags": ["Mẫu thử Email"],
                "summary": "Lấy danh sách các mẫu email Spam và Ham tích hợp sẵn",
                "operationId": "getPresetEmails",
                "responses": {
                    "200": {
                        "description": "Danh sách email mẫu thử nhanh",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/predict-preview": {
            "post": {
                "tags": ["Phân loại Email"],
                "summary": "Phân loại thử một email (không lưu vào SQL Server)",
                "operationId": "predictEmailPreview",
                "requestBody": {"$ref": "#/components/requestBodies/EmailInputBody"},
                "responses": {
                    "200": {
                        "description": "Kết quả Spam/Ham và bảng đối chiếu 3 thuật toán",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/EmailPredictionResult"}
                            }
                        },
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-email": {
            "post": {
                "tags": ["Phân loại Email"],
                "summary": "Phân loại email và lưu nhật ký sang .NET API (SQL Server)",
                "operationId": "predictAndSaveEmail",
                "requestBody": {"$ref": "#/components/requestBodies/EmailInputBody"},
                "responses": {
                    "200": {
                        "description": "Kết quả phân loại kèm trạng thái lưu SQL Server",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/EmailPredictionResult"}
                            }
                        },
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-batch": {
            "post": {
                "tags": ["Phân loại Email"],
                "summary": "Tải file CSV chứa danh sách email để phân loại hàng loạt",
                "operationId": "predictBatchCsv",
                "requestBody": {
                    "required": True,
                    "content": {
                        "multipart/form-data": {
                            "schema": {
                                "type": "object",
                                "required": ["file"],
                                "properties": {
                                    "file": {
                                        "type": "string",
                                        "format": "binary",
                                        "description": "File CSV chứa danh sách email (hỗ trợ định dạng spam_email.csv)",
                                    }
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Kết quả phân loại hàng loạt và tỷ lệ Spam/Ham",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/model-info": {
            "get": {
                "tags": ["Mô hình AI & TF-IDF"],
                "summary": "Xem thông tin TF-IDF Vectorizer, Confusion Matrix và đối sánh 3 mô hình",
                "operationId": "getModelInfo",
                "responses": {
                    "200": {
                        "description": "Chỉ số Accuracy, Precision, Recall, F1-score, ROC-AUC của 3 thuật toán",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/reload-model": {
            "post": {
                "tags": ["Mô hình AI & TF-IDF"],
                "summary": "Nạp lại bộ TF-IDF & 3 mô hình .pkl sau khi chạy Notebook / train_spam_model.py",
                "operationId": "reloadModel",
                "responses": {
                    "200": {
                        "description": "Trạng thái nạp lại mô hình",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/predictions": {
            "get": {
                "tags": ["Lịch sử tạm"],
                "summary": "Lấy tối đa 100 lượt phân loại email gần nhất trong bộ nhớ Python",
                "operationId": "getMemoryPredictions",
                "responses": {
                    "200": {
                        "description": "Danh sách phân loại lưu tạm trong RAM",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
    },
    "components": {
        "requestBodies": {
            "EmailInputBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/EmailInput"},
                        "examples": {
                            "spam_prize": {
                                "summary": "Mẫu Email Spam trúng thưởng",
                                "value": {
                                    "sender": "promo@lucky-prize-winner.biz",
                                    "subject": "URGENT! Congratulations you WON $5,000 FREE cash prize!",
                                    "body": "Click http://claim-bonus-now.biz immediately to verify your bank account and claim your guaranteed $5,000 lottery reward!",
                                    "note": "Mẫu kiểm thử Spam",
                                },
                            },
                            "ham_meeting": {
                                "summary": "Mẫu Email công việc hợp lệ (Ham)",
                                "value": {
                                    "sender": "giangvien@sgu.edu.vn",
                                    "subject": "Lịch báo cáo đồ án môn Phân tích và Nhận dạng mẫu",
                                    "body": "Chào các bạn sinh viên, nhóm chuẩn bị slide và mã nguồn để báo cáo đồ án vào sáng thứ Sáu tuần này tại phòng C.302 nhé.",
                                    "note": "Mẫu kiểm thử Ham",
                                },
                            },
                        },
                    }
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
            "EmailInput": {
                "type": "object",
                "required": ["body"],
                "properties": {
                    "sender": {"type": "string", "example": "promo@offer.com"},
                    "subject": {"type": "string", "example": "Congratulations! Claim your free voucher"},
                    "body": {"type": "string", "example": "Click here to claim your $1000 reward today!"},
                    "model_name": {
                        "type": "string",
                        "enum": ["auto", "naive_bayes", "svm", "logistic_regression"],
                        "default": "auto",
                        "description": "Chọn mô hình suy luận trong src/inference/predict.py",
                    },
                    "note": {"type": "string", "example": "Kiểm tra email nghi vấn"},
                },
            },
            "EmailPredictionResult": {
                "type": "object",
                "properties": {
                    "label": {"type": "string", "enum": ["ham", "spam"], "example": "spam"},
                    "confidence": {"type": "number", "example": 0.942},
                    "model_used": {"type": "string", "example": "naive_bayes"},
                    "status": {"type": "string", "example": "success"},
                    "predicted_class": {"type": "integer", "enum": [0, 1], "example": 1},
                    "predicted_label": {"type": "string", "enum": ["ham", "spam"], "example": "spam"},
                    "is_spam": {"type": "boolean", "example": True},
                    "spam_probability": {"type": "number", "example": 0.942},
                    "confidence_score": {"type": "number", "example": 0.942},
                    "risk_code": {"type": "string", "enum": ["SafeHam", "Suspicious", "SpamAlert"]},
                    "risk_label": {"type": "string", "example": "Thư rác / Lừa đảo (Spam)"},
                    "algorithm": {"type": "string", "example": "SVM"},
                    "algorithm_label": {"type": "string", "example": "Support Vector Machine (Linear SVM)"},
                    "model_mode": {"type": "string", "enum": ["trained_ml", "demo_baseline"]},
                    "model_ready": {"type": "boolean"},
                    "database_saved": {"type": "boolean"},
                    "database_message": {"type": "string", "nullable": True},
                    "comparisons": {"type": "array", "items": {"type": "object"}},
                },
            },
        },
        "responses": {
            "BadRequest": {
                "description": "Dữ liệu email đầu vào không hợp lệ",
                "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}
                },
            }
        },
    },
}
