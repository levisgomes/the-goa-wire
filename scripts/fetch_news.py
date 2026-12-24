import time
import html
import calendar, datetime, hashlib, json, os, re
from pathlib import Path
from urllib.parse import quote_plus, urljoin
from bs4 import BeautifulSoup
import feedparser, requests

def gnews_rss(query: str, gl: str = "IN", ceid: str = "IN:en") -> str:
    return f"https://news.{'google.com'}/rss/search?q={quote_plus(query)}&hl=en-{gl}&gl={gl}&ceid={ceid}"

RSS_FEEDS = [
    {"name": "The Navhind Times", "url": gnews_rss("site:navhindtimes.in Goa when:7d", "IN", "IN:en"), "default_cat": "Goa News"},
    {"name": "Times of India - Goa", "url": "https://timesofindia." + "indiatimes.com" + "/rssfeeds/3012535.cms", "default_cat": "Goa News"},
    {"name": "Goa Chronicle", "url": "https://goachronicle." + "com/feed/", "default_cat": "Goa News"},
]

DIRECT_SITES = [
    {"name": "Gomantak Times", "url": "https://www." + "gomantaktimes.com" + "/api/v1/collections/goa", "domain": "gomantaktimes.com", "default_cat": "Goa News"},
    {"name": "O Heraldo", "url": "https://www." + "heraldgoa.in/goa", "domain": "heraldgoa.in", "default_cat": "Goa News"},
    {"name": "The Goan", "url": "https://www." + "thegoan.net/goa-news/", "domain": "thegoan.net", "default_cat": "Goa News"},
]

CATEGORY_THUMBS = {
    "Top Stories": "/images/thumbs/top-stories.jpg", "Goa News": "/images/thumbs/goa-news.jpg",
    "Environment & Heritage": "/images/thumbs/heritage.jpg", "Diaspora": "/images/thumbs/diaspora.jpg",
    "Culture & Sports": "/images/thumbs/culture.jpg",
}

KEYWORDS = [
    "goa", "goan", "goans", "panaji", "panjim", "margao", "mapusa", "vasco", "ponda",
    "calangute", "candolim", "anjuna", "baga", "colva", "bicholim", "quepem", "canacona",
    "aldona", "saligao", "verna", "siolim", "porvorim", "fatorda", "curchorem", "sanquelim",
    "pernem", "mopa", "dabolim", "konkani", "mandovi", "zuari", "tiatr", "shigmo",
    "sao joao", "fc goa", "churchill brothers", "dempos", "salgaocar", "feni",
    "goan association", "goan convention", "goan diaspora"
]

EXCLUDE_KEYWORDS = [
    "epaper", "e-paper", "page_", "horoscope", "zodiac", "tarot", "astrology",
    "easy recipes", "lesser-known dish recipes", "stock market", "sensex",
    "nifty", "bigg boss", "bollywood box office", "crossword", "sudoku"
]

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"}
DATA_DIR = Path("data/editions")
DATA_DIR.mkdir(parents=True, exist_ok=True)
def clean_html(raw_html: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_html or ""))).strip()

def is_recent(entry, max_days: int = 21) -> bool:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed: return True
    pub_dt = datetime.datetime.fromtimestamp(calendar.timegm(parsed), tz=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - pub_dt).days <= max_days

def is_relevant(title: str, summary: str) -> bool:
    blob = f"{title} {summary}".lower()
    if any(re.search(rf"\b{re.escape(bad)}\b", blob) for bad in EXCLUDE_KEYWORDS): return False
    return any(re.search(rf"\b{re.escape(kw)}\b", blob) for kw in KEYWORDS)

def is_fresh_iso(date_str: str, max_days: int = 3) -> bool:
    if not date_str:
        return False
    m = re.search(r"(\d{4}-\d{2}-\d{2})", date_str)
    if not m:
        return False
    try:
        pub_date = datetime.date.fromisoformat(m.group(1))
        return (datetime.date.today() - pub_date).days <= max_days
    except Exception:
        return False

def fetch_article_meta(article_url: str) -> tuple[str, str, bool]:
    if "news." + "google.com" in article_url: return "", "", True
    try:
        resp = requests.get(article_url, headers=HEADERS, timeout=10, allow_redirects=True)
        if resp.status_code == 200 and "text/html" in resp.headers.get("Content-Type", ""):
            html_chunk = resp.text[:90000]
            soup = BeautifulSoup(html_chunk, "html.parser")
            img_url, desc, pub_raw = "", "", ""
            for prop in ("og:image", "twitter:image"):
                tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
                if tag and tag.get("content"):
                    cand = urljoin(resp.url, tag["content"].strip())
                    if cand.startswith("http") and "logo" not in cand.lower():
                        img_url = cand; break
            for prop in ("og:description", "description"):
                tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
                if tag and tag.get("content"):
                    desc = clean_html(tag["content"]); break
            for prop in ("article:published_time", "og:published_time", "publish-date", "date"):
                tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
                if tag and tag.get("content"):
                    pub_raw = tag["content"].strip(); break
            if not pub_raw:
                time_tag = soup.find("time", attrs={"datetime": True})
                if time_tag:
                    pub_raw = time_tag["datetime"].strip()
            if not pub_raw:
                m = re.search(r'"(?:datePublished|published-at|first-published-at)"\s*:\s*"?(\d{4}-\d{2}-\d{2}|\d{13})"?', html_chunk)
                if m:
                    pub_raw = m.group(1)
            og_t = soup.find("meta", attrs={"property": "og:title"})
            if og_t and og_t.get("content"):
                desc = f"{clean_html(og_t['content'])} — {desc}".strip(" —")
            return img_url, desc, is_fresh_iso(pub_raw, max_days=7)
    except Exception: pass
    return "", "", False

def summarize_with_gemini(title: str, raw_summary: str) -> tuple[str, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    clean_title = re.sub(r"\s*-\s*[^-]+$", "", title).strip()
    is_dup = (not raw_summary) or (re.sub(r"\W+", "", raw_summary.lower()) == re.sub(r"\W+", "", clean_title.lower()))
    usable_snippet = "" if is_dup else raw_summary
    fallback = (usable_snippet[:260].rsplit(" ", 1)[0] + "...") if len(usable_snippet) > 260 else usable_snippet
    if not api_key:
        return "Goa News", fallback
    prompt = (
        "You are an editor for The Goa Wire. Decide if this story is about Goa or Goans. "
        "Return ONLY JSON with keys: relevant (boolean), category (one of: Top Stories, Goa News, Environment & Heritage, Diaspora, Culture & Sports), "
        "and summary (a neutral 2-sentence editorial summary based on the headline and snippet).\n"
        f"Headline: {clean_title}\nSnippet: {usable_snippet or 'Summarize the context of this Goa news headline in 2 concise sentences.'}"
    )
    host = "".join(["generativelanguage", ".", "googleapis", ".", "com"])
    url = f"https://{host}/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    try:
        time.sleep(2.5)
        resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=20)
        data = resp.json()
        if "candidates" not in data:
            print("Gemini API notice:", str(data)[:180])
            return "Goa News", fallback
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        raw_text = re.sub(r"^```(?:json)?|```$", "", raw_text).strip()
        parsed = json.loads(raw_text)
        if parsed.get("relevant") is False:
            return "IRRELEVANT", ""
        return parsed.get("category", "Goa News"), parsed.get("summary", fallback)
    except Exception as e:
        print("Gemini summary fallback:", e)
        return "Goa News", fallback
    prompt = f'Return ONLY JSON with keys "relevant" (bool), "category" (Top Stories, Goa News, Environment & Heritage, Diaspora, Culture & Sports), and "summary" (neutral 2 sentences).\nHeadline: {title}\nSnippet: {usable_snippet or 'No snippet provided; summarize context briefly from the headline.'}'
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    try:
        resp = requests.post(endpoint, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=15)
        parsed = json.loads(re.sub(r"^```json|```$", "", resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()).strip())
        if parsed.get("relevant") is False: return "IRRELEVANT", ""
        return parsed.get("category", "Goa News"), parsed.get("summary", fallback)
    except Exception: return "Goa News", fallback

def scrape_direct_site(site_cfg: dict) -> list[dict]:
    items = []
    try:
        raw_text = requests.get(site_cfg["url"], headers=HEADERS, timeout=12).text
        seen = set()
        if "/api/v1/collections/" in site_cfg["url"]:
            data = json.loads(raw_text)
            for item in data.get("items", []):
                story = item.get("story") or item
                t = clean_html(story.get("headline", ""))
                slug = story.get("slug", "").lstrip("/")
                if t and slug:
                    loc = f"https://www.{site_cfg['domain']}/{slug}"
                    if loc not in seen:
                        seen.add(loc)
                        items.append({"title": t, "url": loc})
                        if len(items) >= 10: break
            return items
        if site_cfg["url"].endswith((".xml", "/feed")):
            parsed_feed = feedparser.parse(raw_text)
            for entry in parsed_feed.entries[:15]:
                loc = entry.get("link", "").strip()
                t = clean_html(entry.get("title", ""))
                if loc and t and loc not in seen and "epaper" not in loc.lower():
                    seen.add(loc)
                    items.append({"title": t, "url": loc})
            if items:
                return items
        soup = BeautifulSoup(raw_text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = urljoin(site_cfg["url"], a["href"].strip())
            title = clean_html(a.get_text())
            if site_cfg["domain"] not in href or href in seen or len(title) < 28 or "epaper" in href.lower() or any(s in href.lower() for s in ["/tag/", "/author/", "/category/", "/page/"]): continue
            seen.add(href); items.append({"title": title, "url": href})
            if len(items) >= 12: break
    except Exception as e: print(f"Warning: {site_cfg['name']}: {e}")
    return items

def main():
    today, seen_titles, seen_urls, articles = datetime.date.today().isoformat(), set(), set(), []
    for past_file in sorted(DATA_DIR.glob("20??-??-??.json"), reverse=True)[:4]:
        if past_file.stem == today:
            continue
        try:
            past_data = json.loads(past_file.read_text(encoding="utf-8"))
            for old_a in past_data.get("articles", []):
                seen_urls.add(old_a.get("url", ""))
                seen_titles.add(re.sub(r"\W+", "", old_a.get("title", "").lower())[:60])
        except Exception:
            pass
    for site_cfg in DIRECT_SITES:
        added = 0
        for raw in scrape_direct_site(site_cfg):
            if added >= 5: break
            nk = re.sub(r"\W+", "", raw["title"].lower())[:60]
            if nk in seen_titles or raw["url"] in seen_urls: continue
            img_url, page_desc, is_fresh = fetch_article_meta(raw["url"])
            if not is_fresh or not is_relevant(raw["title"], page_desc): continue
            seen_titles.add(nk)
            cat, summ = summarize_with_gemini(raw["title"], page_desc or raw["title"])
            if cat == "IRRELEVANT": continue
            articles.append({"id": hashlib.sha1(raw["url"].encode()).hexdigest()[:12], "title": raw["title"], "source": site_cfg["name"], "published": today, "category": cat, "summary": summ, "image": img_url or ("/images/thumbs/goa-chronicle.jpg" if "Chronicle" in feed_cfg["name"] else CATEGORY_THUMBS.get(cat, "/images/thumbs/goa-news.jpg")), "url": raw["url"]})
            added += 1
    for feed_cfg in RSS_FEEDS:
        try: feed = feedparser.parse(requests.get(feed_cfg["url"], headers=HEADERS, timeout=15).content)
        except Exception: continue
        added = 0
        sorted_entries = sorted(feed.entries, key=lambda e: e.get('published_parsed') or (0,), reverse=True)
        for entry in sorted_entries[:50]:
            if added >= 5: break
            title, link = clean_html(entry.get("title", "")), entry.get("link", "").strip()
            raw_sum = clean_html(entry.get("summary", "") or entry.get("description", ""))
            if not title or not link or not is_recent(entry) or not is_relevant(title, raw_sum): continue
            nk = re.sub(r"\W+", "", title.lower())[:60]
            if nk in seen_titles or link in seen_urls: continue
            seen_titles.add(nk)
            rss_img = next((m.get("url") or m.get("href") for m in entry.get("media_content", []) + entry.get("media_thumbnail", []) + entry.get("enclosures", []) if (m.get("url") or m.get("href") or "").startswith("http")), "")
            og_img, og_desc, _ = fetch_article_meta(link)
            if "Chronicle" in feed_cfg["name"]: og_img = ""
            cat, summ = summarize_with_gemini(title, og_desc or raw_sum)
            if cat == "IRRELEVANT": continue
            if cat == "Goa News" and feed_cfg["default_cat"] != "Goa News": cat = feed_cfg["default_cat"]
            articles.append({"id": hashlib.sha1(link.encode()).hexdigest()[:12], "title": title, "source": entry.get("source", {}).get("title") or feed_cfg["name"], "published": entry.get("published", today), "category": cat, "summary": summ, "image": rss_img or og_img or ("/images/thumbs/navhind-times.jpg" if "Navhind" in feed_cfg["name"] else "/images/thumbs/gomantak-times.jpg" if "Gomantak" in feed_cfg["name"] else ("/images/thumbs/goa-chronicle.jpg" if "Chronicle" in feed_cfg["name"] else CATEGORY_THUMBS.get(cat, "/images/thumbs/goa-news.jpg"))), "url": link})
            added += 1
    edition = {"date": today, "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "count": len(articles), "articles": articles}
    for fn in (f"{today}.json", "latest.json"): (DATA_DIR / fn).write_text(json.dumps(edition, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(articles)} stories ({sum(1 for a in articles if a['image'].startswith('http'))} with real story photos)")

if __name__ == "__main__": main()
