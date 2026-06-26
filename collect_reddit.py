"""
Collect Reddit posts and comments about online grocery services.
Uses PRAW (Python Reddit API Wrapper) — free, legal, well-documented.
"""

import praw
import pandas as pd
import time

# ── Credentials (replace with your own) ─────────────────────────────────────
reddit = praw.Reddit(
    client_id     = "YOUR_CLIENT_ID",
    client_secret = "YOUR_CLIENT_SECRET",
    user_agent    = "grocery_sentiment_research/0.1 by your_reddit_username",
    # read-only mode — no password needed
)

SEARCH_QUERIES = [
    "REWE delivery online", "Picnic grocery delivery",
    "Flink delivery review", "Gorillas grocery",
    "online supermarket Germany", "Lebensmittellieferung",
    "grocery app review Germany",
]

SUBREDDITS = [
    "germany", "berlin", "Munich", "expats",
    "AskEurope", "lebensmittel",
]

def collect_reddit_posts(queries: list, subreddits: list, limit: int = 100) -> pd.DataFrame:
    records = []
    
    for sub_name in subreddits:
        subreddit = reddit.subreddit(sub_name)
        
        for query in queries:
            print(f"  Searching r/{sub_name} for '{query}'...")
            try:
                for post in subreddit.search(query, limit=limit, sort="relevance"):
                    records.append({
                        "review_text": post.title + " " + (post.selftext or ""),
                        "rating":      None,          # Reddit has no star rating
                        "date":        pd.Timestamp(post.created_utc, unit="s"),
                        "source":      "reddit",
                        "app_name":    "unknown",     # Will be assigned manually
                        "upvotes":     post.score,
                        "url":         post.url,
                    })
                time.sleep(1)
            except Exception as e:
                print(f"  ✗ Error: {e}")
    
    return pd.DataFrame(records)


df = collect_reddit_posts(SEARCH_QUERIES, SUBREDDITS, limit=50)
df.to_csv("data/raw/reddit_raw.csv", index=False)
print(f"\n✓ Saved {len(df)} Reddit posts")
