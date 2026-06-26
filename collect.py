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
# SCRAPER (EN + DE)
# ─────────────────────────────────────────────
def collect_multi_language_reviews(
    app_id: str,
    app_name: str,
    max_reviews: int = 5000,
):
    all_reviews = []

    stats = {
        "en": 0,
        "de": 0,
        "total": 0,
    }

    for lang in ["en", "de"]:
        continuation_token = None

        print(f"\n→ Collecting {lang.upper()} reviews for {app_name}")

        with tqdm(
            total=max_reviews,
            desc=f"{app_name}-{lang}",
            unit="reviews",
        ) as pbar:

            while len(all_reviews) < max_reviews:

                batch_size = min(
                    200,
                    max_reviews - len(all_reviews),
                )

                result, continuation_token = reviews(
                    app_id,
                    lang=lang,
                    country="de",
                    sort=Sort.NEWEST,
                    count=batch_size,
                    continuation_token=continuation_token,
                )

                if not result:
                    break

                # tag language
                for r in result:
                    r["language"] = lang

                all_reviews.extend(result)

                stats[lang] += len(result)
                stats["total"] += len(result)

                pbar.update(len(result))

                time.sleep(0.3)

                if continuation_token is None:
                    break

    return all_reviews, stats


# ─────────────────────────────────────────────
# DATAFRAME PARSER
# ─────────────────────────────────────────────
def parse_reviews_to_dataframe(
    raw_reviews: list,
    app_name: str,
):
    records = []

    for r in raw_reviews:
        records.append(
            {
                "review_text": r.get("content", ""),
                "rating": r.get("score", None),
                "date": r.get("at", None),
                "thumbs_up": r.get("thumbsUpCount", 0),
                "app_name": app_name,
                "source": "google_play",
                "review_id": r.get("reviewId", ""),
                "language": r.get("language", "unknown"),
            }
        )

    return pd.DataFrame(records)


# ─────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────
def main():
    output_dir = Path("data/raw")
    output_dir.mkdir(parents=True, exist_ok=True)

    for app_name, app_id in GROCERY_APPS.items():

        print("\n==============================")
        print(f"Collecting: {app_name}")
        print("==============================")

        try:
            raw_reviews, stats = collect_multi_language_reviews(
                app_id=app_id,
                app_name=app_name,
                max_reviews=5000,
            )

            df = parse_reviews_to_dataframe(
                raw_reviews,
                app_name,
            )

            # remove duplicates (important)
            df = df.drop_duplicates(subset="review_id")

            # create unique filename if file already exists
            file_path = output_dir / f"{app_name.lower()}_playstore.csv"

            if file_path.exists():
                counter = 1

                while True:
                    candidate = (
                        output_dir
                        / f"{app_name.lower()}_playstore_{counter}.csv"
                    )

                    if not candidate.exists():
                        file_path = candidate
                        break

                    counter += 1

            # save file
            df.to_csv(file_path, index=False)

            print(
                f"""
📊 {app_name} Summary:
- English reviews: {stats['en']}
- German reviews: {stats['de']}
- Total collected: {stats['total']}
- Final saved rows: {len(df)}
- File: {file_path}
"""
            )

        except Exception as e:
            print(f"❌ Failed for {app_name}: {e}")

        time.sleep(2)

    print("\n✅ Done collecting all apps!")


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    main()
