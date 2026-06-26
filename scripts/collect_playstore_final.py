"""
collect_playstore_final.py

Single-run script that:
  1. Collects EN + DE reviews from Google Play
  2. Cleans and deduplicates on the fly
  3. Detects language (as verification)
  4. Saves ONE merged CSV ready for DistilBERT sentiment analysis

Output:
  data/raw/     → per-app raw backups  (never touch these)
  data/final/   → dataset_final.csv    (single analysis-ready file)
"""

import re
import time
from pathlib import Path

import pandas as pd
from tqdm import tqdm
from langdetect import detect, LangDetectException
from google_play_scraper import reviews, Sort


# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION — edit this section only
# ─────────────────────────────────────────────────────────────────────────────

GROCERY_APPS = {
    "REWE":        "de.rewe.app.mobile",
    "Picnic":      "com.picnic.android",
    "Knuspr":      "cz.rohlik.app",
    "Flink":       "de.flink.app",
    "Gorillas":    "com.gorillas.app",
    "Bringmeister":"de.edeka.android.bringmeister",
}

MAX_REVIEWS_PER_LANG = 2000   # per language per app (2000 EN + 2000 DE = 4000 max per app)
MIN_TEXT_LENGTH      = 20     # discard reviews shorter than this (characters)
MAX_TEXT_LENGTH      = 512    # DistilBERT hard limit — truncate anything longer
LANGUAGES_TO_COLLECT = ["en", "de"]

RAW_DIR   = Path("data/raw")
FINAL_DIR = Path("data/final")


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def clean_text(text: str) -> str:
    """Normalize review text — remove noise while preserving meaning."""
    text = str(text).strip()
    text = re.sub(r"http\S+|www\S+", "", text)           # remove URLs
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text) # control characters
    text = re.sub(r"\s+", " ", text)                      # normalize whitespace
    return text.strip()


def detect_language(text: str) -> str:
    """Detect language code (e.g. 'en', 'de'). Returns 'unknown' on failure."""
    try:
        return detect(str(text))
    except LangDetectException:
        return "unknown"


def rating_to_sentiment(rating) -> str | None:
    """
    Convert 1–5 star rating to sentiment label.
    This becomes your ground-truth label for evaluating DistilBERT.
    """
    try:
        r = int(rating)
        if r <= 2:  return "negative"
        if r == 3:  return "neutral"
        if r >= 4:  return "positive"
    except (ValueError, TypeError):
        return None


# ─────────────────────────────────────────────────────────────────────────────
# COLLECTOR
# ─────────────────────────────────────────────────────────────────────────────

def collect_app_reviews(app_id: str, app_name: str) -> pd.DataFrame:
    """
    Collect EN and DE reviews for one app.
    Returns a cleaned DataFrame with standardized columns.
    """
    all_records = []

    for lang in LANGUAGES_TO_COLLECT:
        continuation_token = None
        lang_count = 0

        print(f"  [{lang.upper()}] Collecting {app_name}...")

        with tqdm(total=MAX_REVIEWS_PER_LANG, desc=f"  {app_name}-{lang}", unit="rev") as pbar:
            while lang_count < MAX_REVIEWS_PER_LANG:
                batch_size = min(200, MAX_REVIEWS_PER_LANG - lang_count)

                try:
                    result, continuation_token = reviews(
                        app_id,
                        lang=lang,
                        country="de",
                        sort=Sort.NEWEST,
                        count=batch_size,
                        continuation_token=continuation_token,
                    )
                except Exception as e:
                    print(f"\n  ✗ API error for {app_name} [{lang}]: {e}")
                    break

                if not result:
                    break

                for r in result:
                    text = clean_text(r.get("content", ""))

                    # Skip too-short reviews immediately
                    if len(text) < MIN_TEXT_LENGTH:
                        continue

                    rating = r.get("score", None)

                    all_records.append({
                        # ── Core analysis columns ──────────────────────────
                        "review_text":      text[:MAX_TEXT_LENGTH],
                        "rating":           rating,
                        "sentiment_label":  rating_to_sentiment(rating),
                        "language":         lang,   # as collected (verified below)

                        # ── Metadata columns ───────────────────────────────
                        "app_name":         app_name,
                        "source":           "google_play",
                        "date":             r.get("at", None),
                        "thumbs_up":        r.get("thumbsUpCount", 0),
                        "review_id":        r.get("reviewId", ""),
                    })

                lang_count += len(result)
                pbar.update(len(result))
                time.sleep(0.3)

                if continuation_token is None:
                    break

    df = pd.DataFrame(all_records)

    # Remove duplicates using review_id
    before = len(df)
    df = df.drop_duplicates(subset=["review_id"])
    if before - len(df) > 0:
        print(f"  Removed {before - len(df)} duplicates")

    return df


# ─────────────────────────────────────────────────────────────────────────────
# LANGUAGE VERIFICATION  (optional but recommended)
# ─────────────────────────────────────────────────────────────────────────────

def verify_languages(df: pd.DataFrame) -> pd.DataFrame:
    """
    Re-detect language using langdetect as a sanity check.
    Google Play's lang= filter is not 100% accurate —
    some DE reviews slip into EN batches and vice versa.
    """
    print("\n  Verifying languages with langdetect...")
    tqdm.pandas(desc="  Detecting", leave=False)
    df["language_detected"] = df["review_text"].progress_apply(detect_language)

    # Flag mismatches for your records
    mismatches = (df["language"] != df["language_detected"]).sum()
    print(f"  Language mismatches (Play Store tag vs detected): {mismatches}")

    # Use detected language as the authoritative value
    df["language"] = df["language_detected"]
    df = df.drop(columns=["language_detected"])
    return df


# ─────────────────────────────────────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────────────────────────────────────

def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    FINAL_DIR.mkdir(parents=True, exist_ok=True)

    all_app_dfs = []

    for app_name, app_id in GROCERY_APPS.items():
        print(f"\n{'='*55}")
        print(f"  Collecting: {app_name}")
        print(f"{'='*55}")

        df = collect_app_reviews(app_id, app_name)

        if df.empty:
            print(f"  ⚠ No reviews collected for {app_name}, skipping.")
            continue

        # ── Save raw backup per app ───────────────────────────────────────
        raw_path = RAW_DIR / f"{app_name.lower()}_playstore_raw.csv"
        df.to_csv(raw_path, index=False)

        # ── Per-app summary ───────────────────────────────────────────────
        en_count = (df["language"] == "en").sum()
        de_count = (df["language"] == "de").sum()
        print(f"\n  📊 {app_name}: {en_count} EN | {de_count} DE | {len(df)} total → {raw_path.name}")

        all_app_dfs.append(df)
        time.sleep(2)

    if not all_app_dfs:
        print("\n❌ No data collected. Check your internet connection and app IDs.")
        return

    # ── Merge all apps ────────────────────────────────────────────────────
    print(f"\n{'='*55}")
    print("  Merging and finalizing dataset")
    print(f"{'='*55}")

    merged = pd.concat(all_app_dfs, ignore_index=True)
    print(f"\n  Total rows after merge: {len(merged)}")

    # ── Verify languages ──────────────────────────────────────────────────
    merged = verify_languages(merged)

    # ── Remove cross-app duplicates (same review text, different app) ─────
    before = len(merged)
    merged = merged.drop_duplicates(subset=["review_text"])
    print(f"  Removed {before - len(merged)} cross-app text duplicates")

    # ── Split and save ────────────────────────────────────────────────────

    # English only — PRIMARY file for DistilBERT
    df_en = merged[merged["language"] == "en"].copy()
    df_en = df_en.drop(columns=["review_id"])  # not needed for analysis
    df_en.to_csv(FINAL_DIR / "dataset_english.csv", index=False)

    # German only — optional, for translation or separate analysis
    df_de = merged[merged["language"] == "de"].copy()
    df_de.to_csv(FINAL_DIR / "dataset_german.csv", index=False)

    # All languages combined — backup
    merged.to_csv(FINAL_DIR / "dataset_all_languages.csv", index=False)

    # ── Final summary ─────────────────────────────────────────────────────
    print(f"""
{'='*55}
✅ COLLECTION COMPLETE
{'='*55}

  Total reviews collected : {len(merged):,}
  English (analysis-ready): {len(df_en):,}
  German                  : {len(df_de):,}

  By app (English only):
{df_en['app_name'].value_counts().to_string()}

  Sentiment label distribution (English):
{df_en['sentiment_label'].value_counts().to_string()}

  Output files:
  → data/final/dataset_english.csv       ← USE THIS for DistilBERT
  → data/final/dataset_german.csv
  → data/final/dataset_all_languages.csv
  → data/raw/<app>_playstore_raw.csv     ← raw backups per app
""")


if __name__ == "__main__":
    main()
