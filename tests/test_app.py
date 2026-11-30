"""Automated tests for MobilePrice Python AI service and data cleaning."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from app.app import app
from src.data.clean_data import load_and_clean_dataset
from src.models.regression import (
    ALGORITHM_SLUGS,
    COMPARISON_REPORT_PATH,
    MODELS_DIR,
    MODEL_BUNDLE_PATH,
    MODEL_METADATA_PATH,
)
from train_price_model import train_and_evaluate


class MobilePriceAppTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_health_and_openapi(self):
        res_health = self.client.get("/api/health")
        self.assertEqual(res_health.status_code, 200)
        data = res_health.get_json()
        self.assertEqual(data["status"], "ok")

        res_spec = self.client.get("/openapi.json")
        self.assertEqual(res_spec.status_code, 200)
        spec = res_spec.get_json()
        self.assertEqual(spec["openapi"], "3.0.3")
        self.assertIn("/api/predict-price", spec["paths"])

    def test_options_and_preview_prediction(self):
        res_opt = self.client.get("/api/options")
        self.assertEqual(res_opt.status_code, 200)
        opt = res_opt.get_json()
        self.assertIn("Samsung", opt["brands"])

        payload = {
            "brand": "Apple",
            "model_name": "iPhone 16 Pro 256GB",
            "processor_brand": "Apple Bionic",
            "ram_gb": 8,
            "storage_gb": 256,
            "battery_mah": 3582,
            "screen_inches": 6.3,
            "back_cam_mp": 48,
            "front_cam_mp": 12,
            "weight_g": 199,
            "launched_year": 2024,
        }
        res_pred = self.client.post("/api/predict-preview", json=payload)
        self.assertEqual(res_pred.status_code, 200)
        pred = res_pred.get_json()
        self.assertEqual(pred["status"], "success")
        self.assertGreater(pred["predicted_price_usd"], 500)
        self.assertEqual(len(pred["comparisons"]), 5)

    def test_batch_csv_kaggle_format(self):
        csv_text = (
            "Company Name,Model Name,Mobile Weight,RAM,Front Camera,Back Camera,"
            "Processor,Battery Capacity,Screen Size,Launched Year,Launched Price (USA)\n"
            "Samsung,Galaxy S24 Ultra 256GB,232g,12GB,12MP,200MP,Snapdragon 8 Gen 3,5000mAh,6.8 inches,2024,USD 1299\n"
            "Xiaomi,Redmi Note 13 128GB,188g,8GB,16MP,108MP,Snapdragon 685,5000mAh,6.67 inches,2024,USD 229\n"
        )
        res = self.client.post(
            "/api/predict-batch",
            data={"file": (BytesIO(csv_text.encode("utf-8")), "test_kaggle.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertEqual(body["total_rows"], 2)
        self.assertEqual(body["items"][0]["storage_gb"], 256.0)

    def test_clean_data_parser(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "raw.csv"
            pd.DataFrame(
                [
                    {
                        "Company Name": "Apple",
                        "Model Name": "iPhone 16 128GB",
                        "Mobile Weight": "170g",
                        "RAM": "8GB",
                        "Front Camera": "12MP",
                        "Back Camera": "48MP + 12MP",
                        "Processor": "A18 Bionic",
                        "Battery Capacity": "3,561mAh",
                        "Screen Size": "6.1 inches",
                        "Launched Year": 2024,
                        "Launched Price (USA)": "USD 799",
                    }
                ]
            ).to_csv(p, index=False)
            df = load_and_clean_dataset(p)
            self.assertEqual(len(df), 1)
            self.assertEqual(df.loc[0, "processor_brand"], "Apple Bionic")
            self.assertEqual(df.loc[0, "storage_gb"], 128.0)
            self.assertEqual(df.loc[0, "price_usd"], 799.0)

    def test_end_to_end_training_pipeline(self):
        if MODEL_BUNDLE_PATH.exists():
            res_reload = self.client.post("/api/reload-model")
            self.assertEqual(res_reload.status_code, 200)
            self.assertTrue(res_reload.get_json()["model_ready"])
            return

        rows = []
        brands = ["Apple", "Samsung", "Xiaomi", "Oppo"]
        procs = ["Apple Bionic", "Snapdragon", "Dimensity", "Helio"]
        for i in range(40):
            b = brands[i % 4]
            pr = procs[i % 4]
            ram = [6, 8, 12, 16][i % 4]
            rom = [128, 256, 256, 512][i % 4]
            price = 220 + ram * 35 + (rom / 64) * 40 + (250 if b == "Apple" else 60)
            rows.append(
                {
                    "Company Name": b,
                    "Model Name": f"Model {i} {rom}GB",
                    "Mobile Weight": f"{180 + (i % 30)}g",
                    "RAM": f"{ram}GB",
                    "Front Camera": "16MP",
                    "Back Camera": "50MP",
                    "Processor": pr,
                    "Battery Capacity": "5000mAh",
                    "Screen Size": "6.6 inches",
                    "Launched Year": 2024,
                    "Launched Price (USA)": f"USD {price}",
                }
            )
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                csv_file = Path(tmpdir) / "synth.csv"
                pd.DataFrame(rows).to_csv(csv_file, index=False)
                report = train_and_evaluate(csv_file)
                self.assertIn("winner", report)
                self.assertEqual(len(report["holdout_metrics"]), 5)

                res_reload = self.client.post("/api/reload-model")
                self.assertEqual(res_reload.status_code, 200)
                self.assertTrue(res_reload.get_json()["model_ready"])
        finally:
            for slug in ALGORITHM_SLUGS:
                (MODELS_DIR / slug / f"{slug}_model.pkl").unlink(missing_ok=True)
                (MODELS_DIR / slug / "metrics.json").unlink(missing_ok=True)
            for artifact in (MODEL_BUNDLE_PATH, MODEL_METADATA_PATH, COMPARISON_REPORT_PATH):
                artifact.unlink(missing_ok=True)
            self.client.post("/api/reload-model")


if __name__ == "__main__":
    unittest.main()
