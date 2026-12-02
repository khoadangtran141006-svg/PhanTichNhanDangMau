"""Module suy luận (Inference) cho hệ thống phân loại Email Spam / Ham."""
from src.inference.predict import (
    get_inference_state,
    predict_email,
    reload_inference_models,
)

__all__ = ["predict_email", "reload_inference_models", "get_inference_state"]
