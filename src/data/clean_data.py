"""Tiền xử lý văn bản Email và chia tập train/test cố định (80/20) cho SpamGuardML."""
from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.model_selection import train_test_split

# Biểu thức chính quy phục vụ làm sạch văn bản email
HTML_TAG_RE = re.compile(r"<[^>]+>")
URL_RE = re.compile(r"(?:https?://|www\.)\S+", flags=re.IGNORECASE)
EMAIL_ADDR_RE = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w+\b")
CURRENCY_RE = re.compile(r"[$£€₫¥]")
PHONE_OR_NUM_RE = re.compile(r"\b\d+(?:[.,:-]\d+)*\b")
NON_WORD_RE = re.compile(
    r"[^a-z0-9\sàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]"
)
MULTI_SPACE_RE = re.compile(r"\s+")

# Tập stop words cơ bản (tiếng Anh chuẩn của scikit-learn + một số hư từ tiếng Việt thông dụng)
# Giữ lại các từ mang tín hiệu mạnh cho bài toán Spam như "free", "call", "now", "only"
VIETNAMESE_STOP_WORDS = {
    "và", "là", "của", "các", "những", "một", "cho", "trong", "được", "với",
    "này", "đó", "khi", "để", "từ", "tại", "về", "như", "thì", "mà", "cũng",
}
STOP_WORDS = (set(ENGLISH_STOP_WORDS) - {"free", "call", "now", "only", "top"}) | VIETNAMESE_STOP_WORDS

# Các từ khóa tín hiệu giúp giải thích nhanh nguyên nhân nghi ngờ Spam trên giao diện
SPAM_SIGNAL_KEYWORDS = (
    "free",
    "winner",
    "win",
    "won",
    "prize",
    "urgent",
    "claim",
    "cash",
    "bonus",
    "offer",
    "click",
    "unsubscribe",
    "guaranteed",
    "congratulations",
    "lottery",
    "credit",
    "loan",
    "discount",
    "limited time",
    "verify your account",
    "password",
    "bank",
    "trúng thưởng",
    "miễn phí",
    "khuyến mãi",
    "nhận thưởng",
    "vay tiền",
    "cấp bách",
)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
TRAIN_CSV_PATH = PROCESSED_DIR / "train.csv"
TEST_CSV_PATH = PROCESSED_DIR / "test.csv"


def normalize_label(raw_label: object) -> Optional[int]:
    """Quy đổi nhãn gốc ('spam'/'ham' hoặc 1/0) về nhãn nhị phân: spam -> 1, ham -> 0."""
    if raw_label is None:
        return None
    text = str(raw_label).strip().lower()
    if text in {"spam", "1", "true", "junk", "yes", "phishing"}:
        return 1
    if text in {"ham", "0", "false", "normal", "legit", "not_spam", "no"}:
        return 0
    if "spam" in text:
        return 1
    if "ham" in text:
        return 0
    return None


def clean_email_text(raw_text: object, remove_stopwords: bool = True) -> str:
    """Chuẩn hóa văn bản email thống nhất cho cả lúc huấn luyện (train) và lúc dự đoán (inference).

    Các bước thực hiện:
    1. Bỏ thẻ HTML, thay thế URL / địa chỉ email / ký hiệu tiền tệ / chữ số bằng token chuẩn.
    2. Chuyển toàn bộ về chữ thường (lowercase).
    3. Loại bỏ ký tự đặc biệt và dấu câu dư thừa.
    4. Loại bỏ stop words (từ dừng ít mang nghĩa phân loại) và chuẩn hóa khoảng trắng.
    """
    if raw_text is None:
        return ""
    text = str(raw_text)
    text = HTML_TAG_RE.sub(" ", text)
    text = URL_RE.sub(" urltoken ", text)
    text = EMAIL_ADDR_RE.sub(" emailtoken ", text)
    text = CURRENCY_RE.sub(" moneytoken ", text)
    text = PHONE_OR_NUM_RE.sub(" numtoken ", text)

    # Bước chuyển chữ thường và bỏ ký tự đặc biệt
    text = text.lower()
    text = NON_WORD_RE.sub(" ", text)
    text = MULTI_SPACE_RE.sub(" ", text).strip()

    if not remove_stopwords:
        return text

    # Bước lọc stop words và các ký tự đơn lẻ vô nghĩa
    tokens = [tok for tok in text.split() if tok not in STOP_WORDS and len(tok) > 1]
    return " ".join(tokens)


def extract_email_signal_stats(subject: str, body: str) -> Dict[str, Any]:
    """Trích xuất các chỉ số cấu trúc trực quan của email (độ dài, URL, chữ hoa, từ khóa Spam)."""
    combined = f"{subject or ''} {body or ''}".strip()
    alpha_chars = [c for c in combined if c.isalpha()]
    upper_chars = [c for c in alpha_chars if c.isupper()]
    upper_ratio = (len(upper_chars) / len(alpha_chars)) if alpha_chars else 0.0

    urls = URL_RE.findall(combined)
    lower_comb = combined.lower()
    matched_kw: List[str] = [kw for kw in SPAM_SIGNAL_KEYWORDS if kw in lower_comb]

    words = combined.split()
    return {
        "char_length": len(combined),
        "word_count": len(words),
        "url_count": len(urls),
        "exclamation_count": combined.count("!"),
        "currency_count": len(CURRENCY_RE.findall(combined)),
        "uppercase_ratio": round(upper_ratio, 4),
        "matched_spam_keywords": matched_kw[:10],
    }


def load_and_clean_dataset(csv_path: str | Path, deduplicate: bool = True) -> pd.DataFrame:
    """Đọc file spam_email.csv (hỗ trợ nhiều biến thể tên cột), làm sạch văn bản và loại trùng lặp."""
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy tệp dữ liệu: {path}. Hãy đặt 'spam_email.csv' vào thư mục data/raw/!"
        )

    raw_df = None
    for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            raw_df = pd.read_csv(path, encoding=enc)
            break
        except UnicodeDecodeError:
            continue

    if raw_df is None or raw_df.empty:
        raise ValueError(f"Không thể đọc nội dung CSV hợp lệ từ: {path}")

    cols_lower = {str(c).strip().lower(): c for c in raw_df.columns}

    def pick_col(*candidates: str) -> Optional[str]:
        for cand in candidates:
            if cand.lower() in cols_lower:
                return cols_lower[cand.lower()]
        return None

    label_col = pick_col("label_num", "category", "label", "v1", "class", "spam", "target", "type")
    body_col = pick_col(
        "message", "text", "v2", "email", "body", "content", "sms", "email_text", "raw_text", "clean_text"
    )
    subj_col = pick_col("subject", "title")

    if body_col is None:
        raise ValueError(
            f"File CSV thiếu cột nội dung email (hỗ trợ: Message, text, v2, email, body, raw_text, clean_text). "
            f"Các cột hiện có: {list(raw_df.columns)}"
        )

    out = pd.DataFrame()
    subjects = raw_df[subj_col].fillna("").astype(str) if subj_col else pd.Series([""] * len(raw_df))
    bodies = raw_df[body_col].fillna("").astype(str)
    out["raw_text"] = [
        f"{s.strip()} {b.strip()}".strip() if s.strip() else b.strip()
        for s, b in zip(subjects, bodies)
    ]
    out["clean_text"] = out["raw_text"].apply(clean_email_text)

    if label_col is not None:
        out["label_num"] = raw_df[label_col].apply(normalize_label)
        out = out.dropna(subset=["label_num"]).copy()
        out["label_num"] = out["label_num"].astype(int)
        out["label"] = out["label_num"].map({0: "ham", 1: "spam"})

    # Loại bỏ các dòng trống sau khi làm sạch và khử trùng lặp (nếu bật deduplicate cho bước train/EDA)
    out = out[out["clean_text"].str.len() >= 2].copy()
    if deduplicate and "label_num" in out.columns:
        out = out.drop_duplicates(subset=["clean_text", "label_num"]).reset_index(drop=True)
    else:
        out = out.reset_index(drop=True)

    out["char_length"] = out["raw_text"].str.len()
    out["word_count"] = out["clean_text"].str.split().str.len()
    return out


def prepare_and_split_dataset(
    csv_path: str | Path,
    processed_dir: str | Path = PROCESSED_DIR,
    test_size: float = 0.20,
    random_state: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Tiền xử lý dữ liệu gốc rồi chia sẵn 80% Train / 20% Test (stratify) và lưu ra data/processed/.

    Việc chia cố định tại bước EDA giúp cả 3 thuật toán (Naive Bayes, SVM, Logistic Regression)
    đọc đúng cùng 1 tập train.csv và test.csv, đảm bảo so sánh công bằng tuyệt đối.
    """
    df = load_and_clean_dataset(csv_path)
    if "label_num" not in df.columns or len(df) < 10:
        raise ValueError(
            f"Dữ liệu cần có cột nhãn spam/ham và tối thiểu 10 dòng hợp lệ (hiện có {len(df)} dòng)."
        )

    train_df, test_df = train_test_split(
        df,
        test_size=test_size,
        stratify=df["label_num"],
        random_state=random_state,
    )
    train_df = train_df.reset_index(drop=True)
    test_df = test_df.reset_index(drop=True)

    out_dir = Path(processed_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    train_df.to_csv(out_dir / "train.csv", index=False, encoding="utf-8")
    test_df.to_csv(out_dir / "test.csv", index=False, encoding="utf-8")
    return train_df, test_df


def load_processed_splits(
    processed_dir: str | Path = PROCESSED_DIR,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Đọc trực tiếp 2 file data/processed/train.csv và data/processed/test.csv đã chia sẵn."""
    out_dir = Path(processed_dir)
    train_path = out_dir / "train.csv"
    test_path = out_dir / "test.csv"

    if not train_path.is_file() or not test_path.is_file():
        raise FileNotFoundError(
            f"Chưa tìm thấy '{train_path}' hoặc '{test_path}'. "
            "Hãy chạy Notebook 00_eda_data_cleaning.ipynb trước để tiền xử lý và chia tập train/test!"
        )

    train_df = pd.read_csv(train_path)
    test_df = pd.read_csv(test_path)
    train_df["clean_text"] = train_df["clean_text"].fillna("").astype(str)
    test_df["clean_text"] = test_df["clean_text"].fillna("").astype(str)
    return train_df, test_df
