import time
from pathlib import Path
import pandas as pd
from tqdm import tqdm
from google_play_scraper import reviews, Sort


# ─────────────────────────────────────────────
# APP LIST
# ─────────────────────────────────────────────
GROCERY_APPS = {
    "REWE": "de.rewe.app.mobile",
    "Picnic": "com.picnic.android",
    "Flink": "de.flink.app",
    "Gorillas": "com.gorillas.app",
    "Knuspr": "cz.rohlik.app",
    "Bringmeister": "de.edeka.android.bringmeister",
}


# ─────────────────────────────────────────────
# COLLECT REVIEWS
# ─────────────────────────────────────────────
def collect_app_reviews(app_id: str, app_name: str, max_reviews: int = 1000):
    all_reviews = []
    continuation_token = None

    with tqdm(total=max_reviews, desc=app_name, unit="reviews") as pbar:
        while len(all_reviews) < max_reviews:

            batch_size = min(200, max_reviews - len(all_reviews))

            result, continuation_token = reviews(
                app_id,                 # FIXED: always passed properly
                lang="en",              # change to "de" if needed
                country="de",
                sort=Sort.NEWEST,
                count=batch_size,
                continuation_token=continuation_token,
            )

            if not result:
                break

            all_reviews.extend(result)
            pbar.update(len(result))

            time.sleep(0.5)

            if continuation_token is None:
                break

    return all_reviews


# ─────────────────────────────────────────────
# CLEAN + CONVERT TO DATAFRAME
# ─────────────────────────────────────────────
def parse_reviews_to_dataframe(raw_reviews: list, app_name: str):
    records = []

    for r in raw_reviews:
        records.append({
            "review_text": r.get("content", ""),
            "rating": r.get("score", None),
            "date": r.get("at", None),
            "thumbs_up": r.get("thumbsUpCount", 0),
            "app_name": app_name,
            "source": "google_play",
            "review_id": r.get("reviewId", ""),
        })

    return pd.DataFrame(records)


# ─────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────
def main():
    output_dir = Path("data/raw")
    output_dir.mkdir(parents=True, exist_ok=True)

    for app_name, app_id in GROCERY_APPS.items():

        print(f"\nCollecting reviews for: {app_name}")

        try:
            # FIXED: app_id is always defined here inside loop
            raw_reviews = collect_app_reviews(
                app_id=app_id,
                app_name=app_name,
                max_reviews=5000
            )

            df = parse_reviews_to_dataframe(raw_reviews, app_name)

            # Save separately per app
            file_path = output_dir / f"{app_name.lower()}_playstore.csv"
            df.to_csv(file_path, index=False)

            print(f"Saved {len(df)} reviews → {file_path}")

        except Exception as e:
            print(f"Failed for {app_name}: {e}")

        time.sleep(2)

    print("\nDone collecting all app reviews!")


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    main()
