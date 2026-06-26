"""
Collect Google Play Store reviews for online grocery apps.
Saves raw data to data/raw/playstore_raw.csv
"""

import pandas as pd
import time
from tqdm import tqdm
from google_play_scraper import reviews, Sort
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"

RAW_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = RAW_DIR / "playstore_raw.csv"
"""
# ── App IDs ──────────────────────────────────────────────────────────────────
# Find an app's ID by opening its Play Store page:
# https://play.google.com/store/apps/details?id=de.rewe.app.mobile
# The part after "id=" is the app_id.
"""
GROCERY_APPS = {
    "REWE":    "de.rewe.app.mobile",
    "Picnic":  "com.picnic.android",
    "Flink":   "de.flink.app",
    "Gorillas": "com.gorillas.app",
    "Knuspr":  "cz.rohlik.app",       # Knuspr/Rohlik
    "Bringmeister": "de.edeka.android.bringmeister",
}

def collect_app_reviews(app_id: str, app_name: str, max_reviews: int = 2000) -> list:
    """
    Collect reviews for one app, in batches.
    google-play-scraper returns max 200 per call, so we loop.
    """
    all_reviews = []
    continuation_token = None

    with tqdm(total=max_reviews, desc=f"  {app_name}", unit="reviews") as pbar:
        while len(all_reviews) < max_reviews:
            batch_size = min(200, max_reviews - len(all_reviews))

            result, continuation_token = reviews(
                app_id,
                lang="en",           # English reviews only first pass
                country="de",        # Germany store
                sort=Sort.NEWEST,    # Newest first keeps dataset fresh
                count=batch_size,
                continuation_token=continuation_token,
            )

            if not result:
                break  # No more reviews available

            all_reviews.extend(result)
            pbar.update(len(result))

            # Be polite — avoid rate limiting
            time.sleep(0.5)

            if continuation_token is None:
                break

    return all_reviews


def parse_reviews_to_dataframe(raw_reviews: list, app_name: str) -> pd.DataFrame:
    """Convert raw API response to a clean DataFrame."""
    records = []
    for r in raw_reviews:
        records.append({
            "review_text":  r.get("content", ""),
            "rating":       r.get("score", None),       # 1–5 stars
            "date":         r.get("at", None),           # datetime object
            "thumbs_up":    r.get("thumbsUpCount", 0),
            "app_name":     app_name,
            "source":       "google_play",
            "review_id":    r.get("reviewId", ""),
        })
    return pd.DataFrame(records)


def main():
    all_dfs = []

    for app_name, app_id in GROCERY_APPS.items():
        print(f"\nCollecting: {app_name} ({app_id})")
        try:
            raw = collect_app_reviews(app_id, app_name, max_reviews=1000)
            df = parse_reviews_to_dataframe(raw, app_name)
            all_dfs.append(df)
            print(f"  → {len(df)} reviews collected")
        except Exception as e:
            print(f"  ✗ Failed for {app_name}: {e}")
        
        time.sleep(2)  # Pause between apps

    if all_dfs:
        combined = pd.concat(all_dfs, ignore_index=True)
        combined.to_csv(OUTPUT_FILE, index=False)
        print(f"\n✓ Saved {len(combined)} total reviews to data/raw/playstore_raw.csv")
        print(combined["app_name"].value_counts())
    else:
        print("No data collected.")


if __name__ == "__main__":
    main()
# Add this to the GROCERY_APPS loop — change lang="de"
result_de, _ = reviews(app_id, lang="de", country="de", sort=Sort.NEWEST, count=200)
