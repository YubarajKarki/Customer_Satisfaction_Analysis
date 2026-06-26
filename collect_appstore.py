"""
Collect Apple App Store reviews using app-store-scraper.
Note: Volume is limited (~100–500 per app).
"""

import pandas as pd
import time
from app_store_scraper import AppStore

# How to find the app ID:
# Search the app on apps.apple.com, look at the URL:
# https://apps.apple.com/de/app/rewe-online-supermarkt/id1099510303
# The number after the last "/" is the app ID.

APPS = {
    "REWE":   {"app_id": "1099510303", "app_name": "REWE Online Supermarkt"},
    "Picnic": {"app_id": "1225705958", "app_name": "Picnic Online Supermarkt"},
    "Flink":  {"app_id": "1529049547", "app_name": "Flink"},
}

all_dfs = []

for company, info in APPS.items():
    print(f"\nCollecting App Store: {company}")
    try:
        app = AppStore(
            country="de",
            app_name=info["app_name"],
            app_id=info["app_id"]
        )
        app.review(how_many=500)  # Max practical limit
        
        df = pd.DataFrame(app.reviews)
        df = df.rename(columns={
            "review": "review_text",
            "rating": "rating",
            "date":   "date",
        })
        df["source"]   = "apple_appstore"
        df["app_name"] = company
        
        # Keep only relevant columns
        df = df[["review_text", "rating", "date", "source", "app_name"]].copy()
        all_dfs.append(df)
        print(f"  → {len(df)} reviews")
        
    except Exception as e:
        print(f"  ✗ Error: {e}")
    
    time.sleep(3)

if all_dfs:
    combined = pd.concat(all_dfs, ignore_index=True)
    combined.to_csv("data/raw/appstore_raw.csv", index=False)
    print(f"\n✓ Saved {len(combined)} App Store reviews")
