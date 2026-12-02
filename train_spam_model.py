"""CLI trainer for all 3 Email Spam/Ham classification models (Naive Bayes, SVM, Logistic Regression)."""
from __future__ import annotations

import argparse
from pathlib import Path

from src.models.classification import train_all_models_from_csv

ROOT_DIR = Path(__file__).resolve().parent


def find_default_csv() -> Path:
    raw_dir = ROOT_DIR / "data" / "raw"
    preferred = raw_dir / "spam_email.csv"
    if preferred.is_file():
        return preferred
    candidates = sorted(raw_dir.glob("*.csv")) if raw_dir.exists() else []
    if not candidates:
        raise FileNotFoundError(
            "Chưa có file CSV trong data/raw/. Hãy đặt 'spam_email.csv' vào data/raw/ trước khi chạy huấn luyện!"
        )
    return candidates[0]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Huấn luyện bộ TF-IDF và 3 mô hình phân loại Email Spam/Ham."
    )
    parser.add_argument("--csv", type=str, default=None, help="Đường dẫn tới file spam_email.csv")
    args = parser.parse_args()

    csv_file = Path(args.csv) if args.csv else find_default_csv()
    print(f"[1/2] Đang đọc, làm sạch văn bản và trích đặc trưng TF-IDF từ: {csv_file}")
    report = train_all_models_from_csv(csv_file)
    print(
        f"[2/2] Hoàn tất! Tổng {report['total_samples']} email (Spam={report['spam_samples']}, Ham={report['ham_samples']}) | Winner: {report['winner']}"
    )
    for algo, m in report["holdout_metrics"].items():
        print(
            f"  - {algo:20s} | Acc={m['accuracy']*100:6.2f}% | Prec={m['precision']*100:6.2f}% "
            f"| Rec={m['recall']*100:6.2f}% | F1={m['f1_score']*100:6.2f}% | AUC={m['roc_auc']:.4f}"
        )


if __name__ == "__main__":
    main()
