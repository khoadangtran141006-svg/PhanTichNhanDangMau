"""OpenAPI 3.0.3 document for the Flask MobilePrice AI service."""

OPENAPI_SPEC = {
    "openapi": "3.0.3",
    "info": {
        "title": "MobilePrice Python AI Service",
        "version": "1.0.0",
        "description": (
            "Dịch vụ AI dự đoán giá bán khởi điểm điện thoại thông minh (USD & VNĐ), "
            "đối chiếu đồng thời nhiều thuật toán hồi quy (Random Forest, Gradient Boosting, "
            "Ridge, Linear Regression) và hỗ trợ dự đoán hàng loạt qua file CSV."
        ),
    },
    "servers": [{"url": "http://localhost:5000"}],
    "tags": [
        {"name": "Dự đoán giá", "description": "Dự đoán giá một cấu hình hoặc dự đoán hàng loạt từ CSV"},
        {"name": "Danh mục & Cấu hình", "description": "Danh sách hãng, chip, mẫu cấu hình gợi ý"},
        {"name": "Mô hình AI", "description": "Metadata, chỉ số đánh giá (R2, RMSE, MAE, MAPE) và nạp lại model"},
        {"name": "Lịch sử tạm", "description": "Lịch sử dự đoán gần nhất lưu trong bộ nhớ dịch vụ Python"},
    ],
    "paths": {
        "/api/health": {
            "get": {
                "tags": ["Mô hình AI"],
                "summary": "Kiểm tra trạng thái dịch vụ Python AI và mô hình",
                "operationId": "getAiHealth",
                "responses": {
                    "200": {
                        "description": "Trạng thái dịch vụ AI",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/options": {
            "get": {
                "tags": ["Danh mục & Cấu hình"],
                "summary": "Lấy danh sách hãng sản xuất, dòng chip và cấu hình mẫu",
                "operationId": "getSpecOptions",
                "responses": {
                    "200": {
                        "description": "Các tùy chọn hợp lệ cho form giao diện",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/predict-preview": {
            "post": {
                "tags": ["Dự đoán giá"],
                "summary": "Dự đoán thử cấu hình điện thoại (không lưu vào SQL Server)",
                "operationId": "predictPreview",
                "requestBody": {"$ref": "#/components/requestBodies/PhoneSpecBody"},
                "responses": {
                    "200": {
                        "description": "Kết quả dự đoán giá và đối chiếu mô hình",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/PredictionResult"}
                            }
                        },
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-price": {
            "post": {
                "tags": ["Dự đoán giá"],
                "summary": "Dự đoán giá điện thoại và lưu bản ghi sang .NET API (SQL Server)",
                "description": (
                    "Chạy các mô hình hồi quy để ước tính giá USD/VNĐ, phân khúc sản phẩm "
                    "và tự động gửi bản ghi sang .NET Web API (`POST /api/PricePredictions`). "
                    "Kiểm tra trường `database_saved` để biết trạng thái lưu SQL Server."
                ),
                "operationId": "predictAndSavePrice",
                "requestBody": {"$ref": "#/components/requestBodies/PhoneSpecBody"},
                "responses": {
                    "200": {
                        "description": "Kết quả dự đoán kèm trạng thái lưu SQL Server",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/PredictionResult"}
                            }
                        },
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/predict-batch": {
            "post": {
                "tags": ["Dự đoán giá"],
                "summary": "Tải file CSV để dự đoán giá hàng loạt",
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
                                        "description": "File CSV chứa danh sách cấu hình điện thoại (tối đa 5 MB)",
                                    }
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Danh sách kết quả dự đoán hàng loạt và thống kê tóm tắt",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    },
                    "400": {"$ref": "#/components/responses/BadRequest"},
                },
            }
        },
        "/api/model-info": {
            "get": {
                "tags": ["Mô hình AI"],
                "summary": "Xem metadata mô hình và bảng so sánh thuật toán hồi quy",
                "operationId": "getModelInfo",
                "responses": {
                    "200": {
                        "description": "Thông tin mô hình và chỉ số R2, RMSE, MAE, MAPE",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        "/api/reload-model": {
            "post": {
                "tags": ["Mô hình AI"],
                "summary": "Nạp lại trọng số mô hình sau khi chạy Jupyter Notebook / train_price_model.py",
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
                "summary": "Lấy tối đa 100 lượt dự đoán gần nhất trong bộ nhớ Python service",
                "operationId": "getMemoryPredictions",
                "responses": {
                    "200": {
                        "description": "Danh sách dự đoán tạm thời",
                        "content": {"application/json": {"schema": {"type": "object"}}},
                    }
                },
            }
        },
    },
    "components": {
        "requestBodies": {
            "PhoneSpecBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/PhoneSpecInput"},
                        "examples": {
                            "flagship_samsung": {
                                "summary": "Samsung Galaxy S24 Ultra",
                                "value": {
                                    "brand": "Samsung",
                                    "model_name": "Galaxy S24 Ultra 256GB",
                                    "processor_brand": "Snapdragon",
                                    "ram_gb": 12,
                                    "storage_gb": 256,
                                    "battery_mah": 5000,
                                    "screen_inches": 6.8,
                                    "back_cam_mp": 200,
                                    "front_cam_mp": 12,
                                    "weight_g": 232,
                                    "launched_year": 2024,
                                    "note": "Thử nghiệm phân khúc Flagship",
                                },
                            },
                            "midrange_xiaomi": {
                                "summary": "Xiaomi Redmi Note 13 Pro",
                                "value": {
                                    "brand": "Xiaomi",
                                    "model_name": "Redmi Note 13 Pro 256GB",
                                    "processor_brand": "Snapdragon",
                                    "ram_gb": 8,
                                    "storage_gb": 256,
                                    "battery_mah": 5100,
                                    "screen_inches": 6.67,
                                    "back_cam_mp": 200,
                                    "front_cam_mp": 16,
                                    "weight_g": 187,
                                    "launched_year": 2024,
                                    "note": "Thử nghiệm phân khúc Tầm trung",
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
            "PhoneSpecInput": {
                "type": "object",
                "required": [
                    "brand",
                    "processor_brand",
                    "ram_gb",
                    "storage_gb",
                    "battery_mah",
                    "screen_inches",
                    "back_cam_mp",
                    "front_cam_mp",
                    "weight_g",
                    "launched_year",
                ],
                "properties": {
                    "brand": {"type": "string", "example": "Apple"},
                    "model_name": {"type": "string", "example": "iPhone 16 Pro 256GB"},
                    "processor_brand": {"type": "string", "example": "Apple Bionic"},
                    "ram_gb": {"type": "number", "example": 8},
                    "storage_gb": {"type": "number", "example": 256},
                    "battery_mah": {"type": "integer", "example": 3582},
                    "screen_inches": {"type": "number", "example": 6.3},
                    "back_cam_mp": {"type": "number", "example": 48},
                    "front_cam_mp": {"type": "number", "example": 12},
                    "weight_g": {"type": "number", "example": 199},
                    "launched_year": {"type": "integer", "example": 2024},
                    "note": {"type": "string", "example": "Bản quốc tế Mỹ"},
                },
            },
            "PredictionResult": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "example": "success"},
                    "predicted_price_usd": {"type": "number", "example": 1099.0},
                    "predicted_price_vnd": {"type": "number", "example": 28025000},
                    "price_range_usd": {
                        "type": "object",
                        "properties": {
                            "min": {"type": "number", "example": 1005.0},
                            "max": {"type": "number", "example": 1193.0},
                        },
                    },
                    "segment_code": {
                        "type": "string",
                        "enum": ["Budget", "MidRange", "UpperMid", "Flagship"],
                    },
                    "segment_label": {"type": "string", "example": "Flagship"},
                    "algorithm": {"type": "string", "example": "RandomForestRegressor"},
                    "algorithm_label": {"type": "string", "example": "Random Forest"},
                    "confidence_score": {"type": "number", "example": 0.915},
                    "model_mode": {
                        "type": "string",
                        "enum": ["trained_ml", "demo_baseline"],
                    },
                    "model_ready": {"type": "boolean"},
                    "database_saved": {"type": "boolean"},
                    "database_message": {"type": "string", "nullable": True},
                    "spec": {"$ref": "#/components/schemas/PhoneSpecInput"},
                    "comparisons": {"type": "array", "items": {"type": "object"}},
                },
            },
        },
        "responses": {
            "BadRequest": {
                "description": "Dữ liệu đầu vào không hợp lệ",
                "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}
                },
            }
        },
    },
}
