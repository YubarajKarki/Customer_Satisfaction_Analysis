"""
Scrape Trustpilot reviews for online grocery companies.
Works by parsing the public HTML pages — no login required.
"""

import requests
import pandas as pd
import time
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

# Trustpilot company slugs — find by visiting the company page on Trustpilot
COMPANIES = {
    "REWE":   "www.rewe.de",
    "Picnic": "picnic.app",
    "Flink":  "goflink.com",
    "Gorillas": "gorillas.io",
}

def scrape_trustpilot_page(company_slug: str, page: int) -> list:
    """Scrape one page of Trustpilot reviews (default ~20 per page)."""
    url = f"https://www.trustpilot.com/review/{company_slug}?page={page}&languages=all"
    
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  Request failed (page {page}): {e}")
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    records = []

    # Each review is in a <article> tag with data-service-review-id
    articles = soup.find_all("article", {"data-service-review-id": True})

    for article in articles:
        # Rating: look for the TrustScore star image alt text
        rating_tag = article.find("img", {"alt": True})
        rating = None
        if rating_tag:
            alt = rating_tag.get("alt", "")
            # Alt text is like "Rated 4 out of 5 stars"
            try:
                rating = int(alt.split()[1]) if "Rated" in alt else None
            except (IndexError, ValueError):
                pass

        # Review text
        text_tag = article.find("p", {"data-service-review-text-typography": True})
        review_text = text_tag.get_text(strip=True) if text_tag else ""

        # Date
        date_tag = article.find("time")
        date = date_tag.get("datetime", "") if date_tag else ""

        if review_text:  # Only keep if there's actual text
            records.append({
                "review_text": review_text,
                "rating":      rating,
                "date":        date,
                "source":      "trustpilot",
                "app_name":    None,  # filled in by caller
            })

    return records


def collect_company(company_name: str, company_slug: str, max_pages: int = 20) -> pd.DataFrame:
    """Collect all pages for one company."""
    all_records = []
    
    for page in range(1, max_pages + 1):
        print(f"  Page {page}/{max_pages}...", end=" ")
        records = scrape_trustpilot_page(company_slug, page)
        
        if not records:
            print("no reviews found, stopping.")
            break
        
        print(f"{len(records)} reviews")
        all_records.extend(records)
        time.sleep(1.5)  # Polite delay between pages

    df = pd.DataFrame(all_records)
    df["app_name"] = company_name
    return df


def main():
    all_dfs = []
    
    for name, slug in COMPANIES.items():
        print(f"\nCollecting Trustpilot: {name}")
        df = collect_company(name, slug, max_pages=30)
        all_dfs.append(df)
        print(f"  → Total: {len(df)} reviews for {name}")
        time.sleep(3)

    combined = pd.concat(all_dfs, ignore_index=True)
    combined.to_csv("data/raw/trustpilot_raw.csv", index=False)
    print(f"\n✓ Saved {len(combined)} Trustpilot reviews")


if __name__ == "__main__":
    main()
