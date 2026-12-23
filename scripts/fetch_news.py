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
    path = "/rss/search?q="
    return f"{host}{path}{quote_plus(query)}&hl=en-{gl}&gl={gl}&ceid={ceid}"

FEEDS = [
    {
        "name": "O Heraldo",
        "url": gnews_rss("site:heraldgoa.in", "IN", "IN:en"),
        "default_cat": "Goa News",
    },
    {
        "name": "Gomantak Times",
        "url": gnews_rss("site:gomantaktimes.com", "IN", "IN:en"),
        "default_cat": "Goa News",
    },
    {
        "name": "The Navhind Times",
        "url": "https://www." + "navhindtimes.in" + "/feed/",
        "default_cat": "Goa News",
    },
    {
        "name": "Times of India - Goa",
        "url": "https://timesofindia." + "indiatimes.com" + "/rssfeeds/3012535.cms",
        "default_cat": "Goa News",
    },
    {
        "name": "Google News - Goa",
        "url": gnews_rss("Goa news", "IN", "IN:en"),
        "default_cat": "Goa News",
    },
    {
        "name": "Google News - Goan Diaspora",
        "url": gnews_rss('"Goan" OR "Goans"', "CA", "CA:en"),
        "default_cat": "Diaspora",
    },
]

KEYWORDS = [
    "goa", "goan", "goans", "panaji", "panjim", "margao", "mapusa",
    "vasco", "ponda", "calangute", "candolim", "anjuna", "bicholim",
    "quepem", "canacona", "aldona", "saligao", "verna", "mopa", "dabolim",
    "konkani", "mandovi", "zuari", "tiatr", "shigmo", "sao joao",
    "fc goa", "churchill brothers", "feni", "goan association", "goan convention"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

DATA_DIR = Path("data/editions")
DATA_DIR.mkdir(parents=True, exist_ok=True)

def clean_html(raw_html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    return re.sub(r"\s+", " ", text).strip()

def is_relevant(title: str, summary: str, source_name: str) -> bool:
    # Always trust dedicated Goa newspapers; filter broader feeds by keyword
    if source_name in {"O Heraldo", "Gomantak Times", "The Navhind Times"}:
        return True
    blob = f"{title} {summary}".lower()
    return any(re.search(rf"\b{re.escape(kw)}\b", blob) for kw in KEYWORDS)

def summarize_with_gemini(title: str, raw_summary: str) -> tuple[str, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    fallback_summary = (raw_summary[:260].rsplit(" ", 1)[0] + "...") if len(raw_summary) > 260 else raw_summary
    if not api_key:
        return "Goa News", fallback_summary or "Click through to read the full report from the original publisher."

    prompt = (
        "You are an editor for 'The Goa Wire', a neutral daily Goa news digest. "
        "Given the headline and snippet below, return ONLY valid JSON with two keys: "
        "'category' (one of: Top Stories, Goa News, Environment & Heritage, Diaspora, Culture & Sports) "
        "and 'summary' (a crisp, neutral 2-sentence summary without copying verbatim).\n\n"
        f"Headline: {title}\nSnippet: {raw_summary}"
    )
    endpoint = "https://generativelanguage." + "googleapis.com" + f"/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    try:
        resp = requests.post(
            endpoint,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=15,
        )
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        text = re.sub(r"^```json|```$", "", text.strip()).strip()
        parsed = json.loads(text)
        return parsed.get("category", "Goa News"), parsed.get("summary", fallback_summary)
    except Exception:
        return "Goa News", fallback_summary

def main():
    today = datetime.date.today().isoformat()
    seen_titles = set()
    articles = []

    for feed_cfg in FEEDS:
        try:
            resp = requests.get(feed_cfg["url"], headers=HEADERS, timeout=15)
            feed = feedparser.parse(resp.content)
        except Exception as e:
            print(f"Warning: could not fetch {feed_cfg['name']}: {e}")
            continue

        print(f"Fetched {len(feed.entries)} entries from {feed_cfg['name']}")
        for entry in feed.entries[:10]:
            title = clean_html(entry.get("title", ""))
            link = entry.get("link", "").strip()
            raw_summary = clean_html(entry.get("summary", "") or entry.get("description", ""))
            if not title or not link or not is_relevant(title, raw_summary, feed_cfg["name"]):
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

    edition = {
        "date": today,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "count": len(articles),
        "articles": articles[:35],
    }

    out_file = DATA_DIR / f"{today}.json"
    out_file.write_text(json.dumps(edition, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "latest.json").write_text(json.dumps(edition, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(edition['articles'])} stories to {out_file}")

if __name__ == "__main__":
    main()
