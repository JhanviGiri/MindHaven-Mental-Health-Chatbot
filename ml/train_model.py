"""Train the (optional) offline fallback model: TF-IDF + Logistic Regression.

Fixed version of the original model.py (which had Windows-only hard-coded paths, an f-string syntax
error and an existence check on a path without its file extension).

Usage:
    python ml/train_model.py                                  # trains on data/responses_seed.csv
    python ml/train_model.py --data path/to/extended_responses.xlsx
Dataset columns required: "User Input", "Bot Response" (.xlsx, .xls or .csv).
Output: ml/chatbot_response_model.pkl  (loaded automatically by the app if present).
The model is only used when every cloud AI provider is unavailable.
"""
import argparse
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parent.parent


def load(path: Path) -> pd.DataFrame:
    if not path.exists():
        sys.exit(f"Dataset not found: {path}")
    df = pd.read_csv(path) if path.suffix.lower() == ".csv" else pd.read_excel(path)
    missing = {"User Input", "Bot Response"} - set(df.columns)
    if missing:
        sys.exit(f"Missing columns in dataset: {sorted(missing)}")
    return df.dropna(subset=["User Input", "Bot Response"]).astype(str)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "responses_seed.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "ml" / "chatbot_response_model.pkl")
    args = ap.parse_args()

    df = load(args.data)
    X, y = df["User Input"], df["Bot Response"]
    print(f"Loaded {len(df)} samples, {y.nunique()} response classes.")

    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=2000, C=10)),
    ])
    counts = y.value_counts()
    n_test = int(len(df) * 0.2)
    if counts.min() >= 5 and n_test >= y.nunique():
        Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
        pipe.fit(Xtr, ytr)
        print(f"Hold-out accuracy: {pipe.score(Xte, yte):.2f}")
        print(classification_report(yte, pipe.predict(Xte), zero_division=0))
    else:
        print("Dataset is small: skipping hold-out split and training on all rows.")
    pipe.fit(X, y)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, args.out)
    print(f"Saved model to {args.out}")
    for t in ["I feel really anxious", "I can't sleep", "any tips to relax?", "what should I eat?"]:
        print(f"  {t!r} -> {pipe.predict([t])[0][:70]}...")


if __name__ == "__main__":
    main()
