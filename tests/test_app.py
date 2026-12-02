"""Unit & API tests for EmailSH / SpamGuard ML (branch Letter)."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.app import app
from src.data.clean_data import clean_email_text, load_and_clean_dataset, normalize_label
from src.features.feature_extraction import build_tfidf_vectorizer
from src.models.classification import build_classifiers


class TestSpamGuardFoundation(unittest.TestCase):
    def setUp(self) -> None:
        self.client = app.test_client()

    def test_clean_text_and_labels(self) -> None:
        self.assertEqual(normalize_label("spam"), 1)
        self.assertEqual(normalize_label("ham"), 0)
        cleaned = clean_email_text("URGENT! Visit https://win-cash.biz to claim $5000 NOW!!!")
        self.assertIn("urltoken", cleaned)
        self.assertIn("moneytoken", cleaned)
        self.assertIn("numtoken", cleaned)

    def test_csv_loader_and_tfidf_and_three_classifiers(self) -> None:
        csv_content = (
            "Category,Message\n"
            "spam,\"Win $1000 free cash prize now click http://spam.biz\"\n"
            "spam,\"URGENT lottery winner claim bonus reward today\"\n"
            "ham,\"Hi team please review the project meeting notes tomorrow\"\n"
            "ham,\"Lịch học môn Phân tích nhận dạng mẫu sáng thứ Sáu\"\n"
        )
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as tmp:
            tmp.write(csv_content)
            tmp_path = Path(tmp.name)
        try:
            df = load_and_clean_dataset(tmp_path)
            self.assertEqual(len(df), 4)
            vec = build_tfidf_vectorizer(min_df=1)
            X = vec.fit_transform(df["clean_text"])
            self.assertGreater(X.shape[1], 5)
            clfs = build_classifiers()
            self.assertEqual(set(clfs.keys()), {"NaiveBayes", "SVM", "LogisticRegression"})
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_flask_api_and_swagger_endpoints(self) -> None:
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.get_json()["status"], "ok")

        r_spec = self.client.get("/openapi.json")
        self.assertEqual(r_spec.status_code, 200)
        self.assertIn("/api/predict-email", r_spec.get_json()["paths"])

        r_pred = self.client.post(
            "/api/predict-preview",
            json={
                "sender": "promo@win.biz",
                "subject": "URGENT FREE PRIZE $5000",
                "body": "Click http://free-bonus.biz to claim your cash winner reward!",
            },
        )
        self.assertEqual(r_pred.status_code, 200)
        data = r_pred.get_json()
        self.assertEqual(data["predicted_label"], "spam")
        self.assertEqual(len(data["comparisons"]), 3)

        sample_csv = b"Category,Message\nspam,Free cash winner click http://x.biz\nham,See you in class tomorrow\n"
        r_batch = self.client.post(
            "/api/predict-batch",
            data={"file": (BytesIO(sample_csv), "mini.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(r_batch.status_code, 200)
        self.assertEqual(r_batch.get_json()["total_rows"], 2)


if __name__ == "__main__":
    unittest.main()
