import calendar
import datetime
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import quote_plus
import feedparser
import requests

def gnews_rss(query: str, gl: str = "IN", ceid: str = "IN:en") -> str:
    host = "https://news." + "google.com"
    return f"{host}/rss/search?q={quote_plus(query)}&hl=en-{gl}&gl={gl}&ceid={ceid}"

FEEDS = [
    {"name": "O Heraldo", "url": gnews_rss("site:heraldgoa.in", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "The Goan", "url": gnews_rss("site:thegoan.net", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "Gomantak Times", "url": gnews_rss("site:gomantaktimes.com", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "The Navhind Times", "url": "https://www." + "navhindtimes.in" + "/feed/", "default_cat": "Goa News"},
    {"name": "Times of India - Goa", "url": "https://timesofindia." + "indiatimes.com" + "/rssfeeds/3012535.cms", "default_cat": "Goa News"},
    {"name": "Google News - Goan Diaspora", "url": gnews_rss('"Goan" OR "Goans"', "CA", "CA:en"), "default_cat": "Diaspora"},
]

KEYWORDS = [
    "goa", "goan", "goans", "panaji", "panjim", "margao", "mapusa",
    "vasco", "ponda", "calangute", "candolim", "anjuna", "bicholim",
    "quepem", "canacona", "aldona", "saligao", "verna", "mopa", "dabolim",
    "konkani", "mandovi", "zuari", "tiatr", "shigmo", "sao joao",
    "fc goa", "churchill brothers", "feni", "goan association", "goan convention"
]

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"}
DATA_DIR = Path("data/editions")
DATA_DIR.mkdir(parents=True, exist_ok=True)

def clean_html(raw_html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_html or "")).strip()

def is_recent(entry, max_days: int = 7) -> bool:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return True
    pub_dt = datetime.datetime.fromtimestamp(calendar.timegm(parsed), tz=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - pub_dt).days <= max_days

def is_relevant(title: str, summary: str, source_name: str) -> bool:
    if source_name in {"O Heraldo", "The Goan", "Gomantak Times", "The Navhind Times"}:
        return True
    blob = f"{title} {summary}".lower()
    return any(re.search(rf"\b{re.escape(kw)}\b", blob) for kw in KEYWORDS)

def summarize_with_gemini(title: str, raw_summary: str) -> tuple[str, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    fallback = (raw_summary[:260].rsplit(" ", 1)[0] + "...") if len(raw_summary) > 260 else raw_summary
    if not api_key:
        return "Goa News", fallback or "Click through to read the full report from the original publisher."
    prompt = (
        "Return ONLY valid JSON with keys 'category' (Top Stories, Goa News, Environment & Heritage, Diaspora, Culture & Sports) "
        "and 'summary' (a neutral 2-sentence summary without copying verbatim).\n"
        f"Headline: {title}\nSnippet: {raw_summary}"
    )
    endpoint = "https://generativelanguage." + "googleapis.com" + f"/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    try:
        resp = requests.post(endpoint, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
        text = re.sub(r"^```json|```$", "", resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()).strip()
        parsed = json.loads(text)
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
            if not title or not link or not is_recent(entry) or not is_relevant(title, raw_summary, feed_cfg["name"]):
                continue

            norm_key = re.sub(r"\W+", "", title.lower())[:60]
            if norm_key in seen_titles:
                continue
            seen_titles.add(norm_key)

            category, summary = summarize_with_gemini(title, raw_summary)
            if category == "Goa News" and feed_cfg["default_cat"] != "Goa News":
                category = feed_cfg["default_cat"]

            articles.append({
                "id": hashlib.sha1(link.encode()).hexdigest()[:12],
                "title": title,
                "source": entry.get("source", {}).get("title") or feed_cfg["name"],
                "published": entry.get("published", today),
                "category": category,
                "summary": summary,
                "url": link,
            })
            added_for_source += 1

    edition = {"date": today, "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "count": len(articles), "articles": articles}
    out_file = DATA_DIR / f"{today}.json"
    out_file.write_text(json.dumps(edition, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "latest.json").write_text(json.dumps(edition, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(articles)} fresh stories to {out_file}")

if __name__ == "__main__":
    main()

