"""Unit & API tests cho dự án SpamGuardML (nhánh Letter)."""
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
from src.data.clean_data import (
    clean_email_text,
    load_processed_splits,
    normalize_label,
    prepare_and_split_dataset,
)
from src.features.feature_extraction import build_tfidf_vectorizer
from src.inference.predict import predict_email
from src.models.classification import build_classifiers


class TestSpamGuardML(unittest.TestCase):
    def setUp(self) -> None:
        self.client = app.test_client()

    def test_clean_text_stopwords_and_labels(self) -> None:
        self.assertEqual(normalize_label("spam"), 1)
        self.assertEqual(normalize_label("ham"), 0)
        cleaned = clean_email_text("URGENT! Visit https://win-cash.biz to claim the $5000 NOW!!!")
        self.assertIn("urltoken", cleaned)
        self.assertIn("moneytoken", cleaned)
        self.assertIn("numtoken", cleaned)
        # Kiểm tra đã lọc stop word tiếng Anh ("the", "to")
        self.assertNotIn(" the ", f" {cleaned} ")
        self.assertNotIn(" to ", f" {cleaned} ")

    def test_prepare_and_load_processed_train_test_splits(self) -> None:
        topics = [
            "alpha", "beta", "gamma", "delta", "epsilon",
            "zeta", "eta", "theta", "iota", "kappa",
        ]
        rows = ["Category,Message"]
        for t in topics:
            rows.append(f'spam,"Win $1000 free cash prize now click http://spam.biz {t} voucher"')
            rows.append(f'ham,"Hi team please review project meeting notes {t} schedule tomorrow"')
        csv_content = "\n".join(rows) + "\n"

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            raw_csv = tmp_root / "spam_email.csv"
            raw_csv.write_text(csv_content, encoding="utf-8")
            proc_dir = tmp_root / "processed"

            train_df, test_df = prepare_and_split_dataset(
                raw_csv, processed_dir=proc_dir, test_size=0.20, random_state=42
            )
            self.assertTrue((proc_dir / "train.csv").is_file())
            self.assertTrue((proc_dir / "test.csv").is_file())
            self.assertEqual(len(train_df), 16)
            self.assertEqual(len(test_df), 4)

            loaded_train, loaded_test = load_processed_splits(proc_dir)
            self.assertEqual(len(loaded_train), 16)
            self.assertEqual(len(loaded_test), 4)

            vec = build_tfidf_vectorizer(min_df=1)
            X = vec.fit_transform(loaded_train["clean_text"])
            self.assertGreater(X.shape[1], 5)
            clfs = build_classifiers()
            self.assertEqual(set(clfs.keys()), {"NaiveBayes", "SVM", "LogisticRegression"})

    def test_inference_predict_email_module(self) -> None:
        res = predict_email(
            text="URGENT! Click http://free-bonus.biz to claim your $5000 cash winner prize!",
            model_name="naive_bayes",
        )
        self.assertEqual(res["label"], "spam")
        self.assertEqual(res["model_used"], "naive_bayes")
        self.assertGreaterEqual(res["confidence"], 0.5)
        self.assertEqual(len(res["comparisons"]), 3)

        res_ham = predict_email(
            text="Chào nhóm, chiều mai mình họp kiểm tra tiến độ báo cáo đồ án nhé.",
            model_name="svm",
        )
        self.assertEqual(res_ham["label"], "ham")
        self.assertEqual(res_ham["model_used"], "svm")

    def test_flask_api_uses_predict_email(self) -> None:
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.get_json()["status"], "ok")

        r_pred = self.client.post(
            "/api/predict-preview",
            json={
                "sender": "promo@win.biz",
                "subject": "URGENT FREE PRIZE $5000",
                "body": "Click http://free-bonus.biz to claim your cash winner reward!",
                "model_name": "logistic_regression",
            },
        )
        self.assertEqual(r_pred.status_code, 200)
        data = r_pred.get_json()
        self.assertEqual(data["label"], "spam")
        self.assertEqual(data["model_used"], "logistic_regression")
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
