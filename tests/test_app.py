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

from app.app import PRESET_EMAILS, app
from src.data.clean_data import (
    clean_email_text,
    load_processed_splits,
    normalize_label,
    prepare_and_split_dataset,
)
from src.features.feature_extraction import build_tfidf_vectorizer
from src.inference import predict as predict_module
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

        # Kiểm tra upload trực tiếp file định dạng data/processed/test.csv (raw_text, clean_text, label_num, label)
        processed_csv = (
            b"raw_text,clean_text,label_num,label,char_length,word_count\n"
            b"Win $5000 free cash click http://x.biz,win moneytoken numtoken free cash click urltoken,1,spam,38,7\n"
            b"See you in class tomorrow morning,class tomorrow morning,0,ham,33,3\n"
        )
        r_batch_proc = self.client.post(
            "/api/predict-batch",
            data={"file": (BytesIO(processed_csv), "test.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(r_batch_proc.status_code, 200)
        self.assertEqual(r_batch_proc.get_json()["total_rows"], 2)

        # Kiểm tra quét hàng loạt > 300 dòng (ví dụ 450 dòng, không còn bị cắt ở 300)
        large_lines = ["raw_text,clean_text,label_num,label,char_length,word_count"]
        for idx in range(450):
            if idx % 2 == 0:
                large_lines.append(
                    f"Win $5000 free cash click http://x.biz #{idx},win moneytoken numtoken free cash click urltoken,1,spam,42,7"
                )
            else:
                large_lines.append(
                    f"Project meeting schedule room {idx} tomorrow,project meeting schedule room numtoken tomorrow,0,ham,42,6"
                )
        large_csv = ("\n".join(large_lines) + "\n").encode("utf-8")
        r_large = self.client.post(
            "/api/predict-batch",
            data={"file": (BytesIO(large_csv), "full_test.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(r_large.status_code, 200)
        self.assertEqual(r_large.get_json()["total_rows"], 450)

    def test_oov_vietnamese_ham_and_english_presets_with_trained_models(self) -> None:
        # Giả lập bộ TF-IDF + 3 mô hình train trên tập tiếng Anh nơi numtoken xuất hiện dày đặc ở Spam
        train_texts = [
            "Win $5000 free cash prize call 0900 123456 now click http://spam.biz",
            "Urgent lottery winner claim 1000 bonus reward call 888 999 today",
            "Free voucher offer $200 cash prize code 4567 verify bank password",
            "Congratulations you won 5000 cash click http://win.biz code 302",
            "Claim your $300 free credit loan now call 0800 555 247 urgent",
            "Hi team please review the final project presentation schedule tomorrow",
            "Dear student teams submit your final report before Friday class",
            "Weekly sync notes attached please review pull request and unit tests",
            "Hello everyone our lecture meeting is moved to Friday morning",
            "Thanks for sending the project slides and demo checklist",
        ]
        train_labels = [1, 1, 1, 1, 1, 0, 0, 0, 0, 0]
        cleaned_train = [clean_email_text(t) for t in train_texts]

        vec = build_tfidf_vectorizer(min_df=1)
        X_train = vec.fit_transform(cleaned_train)
        clfs = build_classifiers()
        fitted = {
            "naive_bayes": clfs["NaiveBayes"].fit(X_train, train_labels),
            "svm": clfs["SVM"].fit(X_train, train_labels),
            "logistic_regression": clfs["LogisticRegression"].fit(X_train, train_labels),
        }

        prev_cache = dict(predict_module._CACHE)
        try:
            predict_module._CACHE.update(
                {
                    "loaded": True,
                    "vectorizer": vec,
                    "models": fitted,
                    "metrics": {},
                    "winner_slug": "svm",
                }
            )

            # 1. Kiểm tra cả 4 preset đều khớp nhãn mong đợi và chạy đúng trained_ml
            for preset in PRESET_EMAILS:
                res = predict_email(
                    text=preset["email"]["body"],
                    subject=preset["email"]["subject"],
                    sender=preset["email"]["sender"],
                    model_name="svm",
                )
                self.assertEqual(res["label"], preset["expected"], msg=f"Preset {preset['id']} sai nhãn")
                self.assertEqual(res["model_mode"], "trained_ml")

            # 2. Email tiếng Việt hợp lệ có giờ 08:00 và phòng C.302 không được nhận nhầm thành Spam
            vn_ham = predict_email(
                subject="Thông báo lịch báo cáo đồ án Phân tích và Nhận dạng mẫu",
                text=(
                    "Chào các nhóm sinh viên, buổi báo cáo cuối kỳ sẽ diễn ra vào lúc 08:00 sáng "
                    "thứ Sáu tại phòng C.302. Các nhóm nộp trước quyển báo cáo."
                ),
                model_name="svm",
            )
            self.assertEqual(vn_ham["label"], "ham")
            self.assertEqual(vn_ham["model_mode"], "trained_ml_oov_fallback")
            self.assertIsNotNone(vn_ham["oov_warning"])

            # 3. Email tiếng Việt có dấu hiệu lừa đảo vẫn bị bắt Spam
            vn_spam = predict_email(
                subject="CẢNH BÁO KHẨN CẤP: Trúng thưởng khuyến mãi miễn phí!",
                text="Truy cập ngay http://xac-minh-247.com nhận thưởng $200 miễn phí!",
                model_name="svm",
            )
            self.assertEqual(vn_spam["label"], "spam")
        finally:
            predict_module._CACHE.clear()
            predict_module._CACHE.update(prev_cache)


if __name__ == "__main__":
    unittest.main()
