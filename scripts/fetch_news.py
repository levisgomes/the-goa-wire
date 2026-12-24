import calendar
import datetime
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import quote_plus, urljoin
from bs4 import BeautifulSoup
import feedparser
import requests

def gnews_rss(query: str, gl: str = "IN", ceid: str = "IN:en") -> str:
    host = "https://news." + "google.com"
    return f"{host}/rss/search?q={quote_plus(query)}&hl=en-{gl}&gl={gl}&ceid={ceid}"

FEEDS = [
    {"name": "O Heraldo", "url": gnews_rss("site:heraldgoa.in -site:epaper.heraldgoa.in Goa", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "The Goan", "url": gnews_rss("site:thegoan.net Goa", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "Gomantak Times", "url": gnews_rss("site:gomantaktimes.com Goa", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "The Navhind Times", "url": gnews_rss("site:navhindtimes.in Goa", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "Goa Chronicle", "url": "https://goachronicle." + "com" + "/feed/", "default_cat": "Goa News"},
    {"name": "Times of India - Goa", "url": "https://timesofindia." + "indiatimes.com" + "/rssfeeds/3012535.cms", "default_cat": "Goa News"},
    {"name": "Google News - Goan Diaspora", "url": gnews_rss('"Goan community" OR "Goan association" OR "Goans in" OR "Goan diaspora"', "CA", "CA:en"), "default_cat": "Diaspora"},
]

CATEGORY_THUMBS = {
    "Top Stories": "/images/thumbs/top-stories.jpg",
    "Goa News": "/images/thumbs/goa-news.jpg",
    "Environment & Heritage": "/images/thumbs/heritage.jpg",
    "Diaspora": "/images/thumbs/diaspora.jpg",
    "Culture & Sports": "/images/thumbs/culture.jpg",
}

KEYWORDS = [
    "goa", "goan", "goans", "panaji", "panjim", "margao", "mapusa",
    "vasco", "ponda", "calangute", "candolim", "anjuna", "baga", "colva",
    "bicholim", "quepem", "canacona", "aldona", "saligao", "verna",
    "siolim", "porvorim", "fatorda", "curchorem", "sanquelim", "pernem",
    "mopa", "dabolim", "konkani", "mandovi", "zuari", "tiatr", "shigmo",
    "sao joao", "fc goa", "churchill brothers", "dempos", "salgaocar",
    "feni", "goan association", "goan convention", "goan diaspora"
]

EXCLUDE_KEYWORDS = [
    "epaper", "e-paper", "page_", "horoscope", "zodiac", "tarot",
    "astrology", "easy recipes", "lesser-known dish recipes",
    "stock market", "sensex", "nifty", "bigg boss",
    "bollywood box office", "crossword", "sudoku"
]

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"}
DATA_DIR = Path("data/editions")
DATA_DIR.mkdir(parents=True, exist_ok=True)

def clean_html(raw_html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_html or "")).strip()

def is_recent(entry, max_days: int = 5) -> bool:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return True
    pub_dt = datetime.datetime.fromtimestamp(calendar.timegm(parsed), tz=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - pub_dt).days <= max_days

def is_relevant(title: str, summary: str) -> bool:
    blob = f"{title} {summary}".lower()
    if any(re.search(rf"\b{re.escape(bad)}\b", blob) for bad in EXCLUDE_KEYWORDS):
        return False
    return any(re.search(rf"\b{re.escape(kw)}\b", blob) for kw in KEYWORDS)

def extract_thumbnail(entry, article_url: str, category: str) -> str:
    """Uses direct RSS enclosure/media or og:image if available; otherwise falls back to Goa category photo."""
    for media in entry.get("media_content", []) + entry.get("media_thumbnail", []) + entry.get("enclosures", []):
        u = media.get("url") or media.get("href") or ""
        if u.startswith("http"):
            return u
    if "news." + "google.com" not in article_url:
        try:
            resp = requests.get(article_url, headers=HEADERS, timeout=8, allow_redirects=True)
            if resp.status_code == 200 and "text/html" in resp.headers.get("Content-Type", ""):
                soup = BeautifulSoup(resp.text[:50000], "html.parser")
                for prop in ("og:image", "twitter:image"):
                    tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
                    if tag and tag.get("content"):
                        img_url = urljoin(resp.url, tag["content"].strip())
                        if img_url.startswith("http"):
                            return img_url
        except Exception:
            pass
    return CATEGORY_THUMBS.get(category, "/images/thumbs/goa-news.jpg")

def summarize_with_gemini(title: str, raw_summary: str) -> tuple[str, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    fallback = (raw_summary[:260].rsplit(" ", 1)[0] + "...") if len(raw_summary) > 260 else raw_summary
    if not api_key:
        return "Goa News", fallback or "Click through to read the full report from the original publisher."
    prompt = (
        "You are an editor for 'The Goa Wire'. First decide if this story is genuinely about Goa or the Goan diaspora. "
        "If it is NOT relevant to Goa or Goans, return ONLY: {\"relevant\": false}. "
        "Otherwise return ONLY valid JSON with keys 'relevant' (true), 'category' (Top Stories, Goa News, Environment & Heritage, Diaspora, Culture & Sports), "
        "and 'summary' (a neutral 2-sentence summary without copying verbatim).\n"
        f"Headline: {title}\nSnippet: {raw_summary}"
    )
    endpoint = "https://generativelanguage." + "googleapis.com" + f"/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    try:
        resp = requests.post(endpoint, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
        text = re.sub(r"^```json|```$", "", resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()).strip()
        parsed = json.loads(text)
        if parsed.get("relevant") is False:
            return "IRRELEVANT", ""
        return parsed.get("category", "Goa News"), parsed.get("summary", fallback)
    except Exception:
        return "Goa News", fallback

def main():
    today = datetime.date.today().isoformat()
    seen_titles, articles = set(), []

    for feed_cfg in FEEDS:
        try:
            feed = feedparser.parse(requests.get(feed_cfg["url"], headers=HEADERS, timeout=15).content)
        except Exception as e:
            print(f"Warning: could not fetch {feed_cfg['name']}: {e}")
            continue

        added_for_source = 0
        for entry in feed.entries[:25]:
            if added_for_source >= 6:
                break
            title = clean_html(entry.get("title", ""))
            link = entry.get("link", "").strip()
            raw_summary = clean_html(entry.get("summary", "") or entry.get("description", ""))
            if not title or not link or not is_recent(entry) or not is_relevant(title, raw_summary):
                continue

            norm_key = re.sub(r"\W+", "", title.lower())[:60]
            if norm_key in seen_titles:
                continue
            seen_titles.add(norm_key)

            category, summary = summarize_with_gemini(title, raw_summary)
            if category == "IRRELEVANT":
                continue
            if category == "Goa News" and feed_cfg["default_cat"] != "Goa News":
                category = feed_cfg["default_cat"]

            image_url = extract_thumbnail(entry, link, category)

            articles.append({
                "id": hashlib.sha1(link.encode()).hexdigest()[:12],
                "title": title,
                "source": entry.get("source", {}).get("title") or feed_cfg["name"],
                "published": entry.get("published", today),
                "category": category,
                "summary": summary,
                "image": image_url,
                "url": link,
            })
            added_for_source += 1

    edition = {"date": today, "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "count": len(articles), "articles": articles}
    out_file = DATA_DIR / f"{today}.json"
    out_file.write_text(json.dumps(edition, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "latest.json").write_text(json.dumps(edition, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(articles)} stories with thumbnails to {out_file}")

if __name__ == "__main__":
    main()
