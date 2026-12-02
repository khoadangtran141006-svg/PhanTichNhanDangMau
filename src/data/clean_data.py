"""Read spam_email.csv and clean/normalize email text for TF-IDF modeling."""
from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Optional

import pandas as pd

HTML_TAG_RE = re.compile(r"<[^>]+>")
URL_RE = re.compile(r"(?:https?://|www\.)\S+", flags=re.IGNORECASE)
EMAIL_ADDR_RE = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w+\b")
CURRENCY_RE = re.compile(r"[$£€₫¥]")
PHONE_OR_NUM_RE = re.compile(r"\b\d+(?:[.,:-]\d+)*\b")
NON_WORD_RE = re.compile(r"[^a-z0-9<>_\sàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]")
MULTI_SPACE_RE = re.compile(r"\s+")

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


def normalize_label(raw_label: object) -> Optional[int]:
    """Map raw label ('spam'/'ham' or 1/0) to binary int: spam -> 1, ham -> 0."""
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


def clean_email_text(raw_text: object) -> str:
    """Standardize raw email subject/body into normalized tokens for TF-IDF."""
    if raw_text is None:
        return ""
    text = str(raw_text)
    text = HTML_TAG_RE.sub(" ", text)
    text = URL_RE.sub(" urltoken ", text)
    text = EMAIL_ADDR_RE.sub(" emailtoken ", text)
    text = CURRENCY_RE.sub(" moneytoken ", text)
    text = PHONE_OR_NUM_RE.sub(" numtoken ", text)
    text = text.lower()
    text = NON_WORD_RE.sub(" ", text)
    text = MULTI_SPACE_RE.sub(" ", text).strip()
    return text


def extract_email_signal_stats(subject: str, body: str) -> Dict[str, Any]:
    """Compute human-interpretable structural indicators of an email."""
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


def load_and_clean_dataset(csv_path: str | Path) -> pd.DataFrame:
    """Load spam_email.csv (supports UCI/Kaggle/Enron column variants), clean text & deduplicate."""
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
    body_col = pick_col("message", "text", "v2", "email", "body", "content", "sms", "email_text")
    subj_col = pick_col("subject", "title")

    if body_col is None:
        raise ValueError(
            f"File CSV thiếu cột nội dung email (hỗ trợ: Message, text, v2, email, body). Các cột hiện có: {list(raw_df.columns)}"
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

    out = out[out["clean_text"].str.len() >= 2].copy()
    if "label_num" in out.columns:
        out = out.drop_duplicates(subset=["clean_text", "label_num"]).reset_index(drop=True)
    else:
        out = out.reset_index(drop=True)

    out["char_length"] = out["raw_text"].str.len()
    out["word_count"] = out["clean_text"].str.split().str.len()
    return out
