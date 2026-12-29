#!/usr/bin/env python3
"""
The Goa Wire — newspaper aggregator
Replacement script preserving the existing JSON edition format.

Dependencies:
    python3 -m pip install requests beautifulsoup4 feedparser

Optional (recommended for Google News RSS links):
    python3 -m pip install googlenewsdecoder

Environment:
    export GEMINI_API_KEY="your-key"
    python3 the_goa_wire.py
"""

from __future__ import annotations

import calendar
import hashlib
import html
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MAX_AGE_DAYS = 7
MAX_ARTICLES_PER_SOURCE = 5
PREVIOUS_EDITIONS_TO_CHECK = 7
REQUEST_TIMEOUT = (10, 25)
GEMINI_DELAY_SECONDS = 1.2
GEMINI_MODEL = "gemini-2.5-flash-lite"

DATA_DIR = Path("data/editions")
DATA_DIR.mkdir(parents=True, exist_ok=True)

def gnews_rss(query: str, gl: str = "IN", ceid: str = "IN:en") -> str:
    from urllib.parse import quote_plus
    return (
        "https://news.google.com/rss/search?q="
        + quote_plus(query)
        + f"&hl={gl}&gl={gl}&ceid={ceid}"
    )

RSS_FEEDS = {
    "The Navhind Times": gnews_rss("site:navhindtimes.in Goa when:7d"),
    "Times of India - Goa": "https://timesofindia.indiatimes.com/rssfeeds/3012535.cms",
}

DIRECT_SITES = {
    "The Goan": {
        "type": "html",
        "url": "https://www.thegoan.net/",
        "base_url": "https://www.thegoan.net/",
    },
    "O Heraldo": {
        "type": "html",
        "url": "https://www.heraldgoa.in/goa",
        "base_url": "https://www.heraldgoa.in/",
    },
}

# Keep these mappings aligned with the categories used by your front end.
CATEGORY_THUMBS = {
    "Politics": "https://images.unsplash.com/photo-1529107386315-e1a2ed48a620?w=900",
    "Crime": "https://images.unsplash.com/photo-1453873531674-2151bcd01707?w=900",
    "Business": "https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=900",
    "Tourism": "https://images.unsplash.com/photo-1500375592092-40eb2168fd21?w=900",
    "Environment": "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?w=900",
    "Sports": "https://images.unsplash.com/photo-1461896836934-ffe607ba8211?w=900",
    "Education": "https://images.unsplash.com/photo-1503676260728-1c00da094a0b?w=900",
    "Health": "https://images.unsplash.com/photo-1576091160399-112ba8d25d1d?w=900",
    "Culture": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=900",
    "General": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?w=900",
}

KEYWORDS = [
    "goa", "goan", "panaji", "panjim", "margao", "vasco", "mapusa",
    "ponda", "bicholim", "pernem", "canacona", "que pem", "salcete",
    "tourism", "beach", "mining", "ferry", "konkan", "coastal",
    "government", "minister", "assembly", "election", "police", "court",
    "high court", "crime", "accident", "traffic", "road", "infrastructure",
    "business", "industry", "hotel", "hospitality", "education",
    "school", "college", "university", "health", "environment",
    "wildlife", "forest", "river", "village", "panchayat", "municipal",
    "heritage", "festival", "culture", "football", "cricket", "sports",
]

EXCLUDE_KEYWORDS = [
    "horoscope", "astrology", "daily horoscope", "lottery result",
    "stock market prediction", "celebrity gossip", "tv serial",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("the-goa-wire")

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ---------------------------------------------------------------------------
# General helpers
# ---------------------------------------------------------------------------

def clean_html(raw: Any) -> str:
    if raw is None:
        return ""
    soup = BeautifulSoup(str(raw), "html.parser")
    text = soup.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def normalize_url(url: str) -> str:
    url = html.unescape((url or "").strip())
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    return url


def parse_date(value: Any) -> datetime | None:
    """Parse ISO dates, common publisher formats, and Quintype epoch-ms dates."""
    if value is None or value == "":
        return None

    if isinstance(value, (int, float)):
        stamp = float(value)
        if stamp > 10_000_000_000:  # milliseconds
            stamp /= 1000
        try:
            return datetime.fromtimestamp(stamp, tz=timezone.utc)
        except (ValueError, OSError, OverflowError):
            return None

    text = str(value).strip()
    if not text:
        return None

    if text.isdigit():
        return parse_date(int(text))

    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    formats = (
        "%a, %d %b %Y %H:%M:%S %z",
        "%d %b %Y %H:%M:%S %z",
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%B %d, %Y",
        "%b %d, %Y",
    )
    for fmt in formats:
        try:
            dt = datetime.strptime(text, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def is_recent_date(value: Any, max_days: int = MAX_AGE_DAYS) -> bool:
    dt = parse_date(value)
    if not dt:
        return False
    now = datetime.now(timezone.utc)
    return now - timedelta(days=max_days) <= dt <= now + timedelta(hours=12)


GOA_TERMS = [
    "goa", "goan", "goans", "the goan", "panaji", "panjim", "margao", "vasco", "mapusa",
    "ponda", "bicholim", "pernem", "canacona", "quepem", "salcete", "bardez",
    "tiswadi", "mormugao", "sanguem", "dharbandora", "sattari", "calangute",
    "baga", "anjuna", "candolim", "colva", "benaulim", "porvorim", "dabolim",
    "mopa", "manohar international", "zuari", "mandovi", "mhadei", "konkani",
    "sawant", "heraldo", "chinchinim", "assolna", "velim", "cuncolim",
    "navelim", "orlim", "betul", "verna", "varca", "betalbatim", "nuvem",
    "parra"
]

def is_relevant(title: str, summary: str = "") -> bool:
    text = f"{title} {summary}".lower()
    if any(term in text for term in EXCLUDE_KEYWORDS):
        return False
    if not any(term in text for term in GOA_TERMS):
        return False
    return any(term in text for term in KEYWORDS)


def stable_id(source: str, title: str, url: str) -> str:
    raw = f"{source}|{title.strip().lower()}|{url.strip().lower()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def category_from_text(text: str) -> str:
    t = text.lower()
    rules = [
        ("Politics", ["government", "minister", "assembly", "election", "politic", "bjp", "congress"]),
        ("Crime", ["police", "crime", "murder", "arrest", "court", "accident", "fraud"]),
        ("Business", ["business", "industry", "investment", "company", "economy", "trade", "startup"]),
        ("Tourism", ["tourism", "tourist", "hotel", "beach", "travel", "hospitality"]),
        ("Environment", ["environment", "forest", "wildlife", "river", "pollution", "green", "climate"]),
        ("Sports", ["football", "cricket", "sport", "match", "tournament", "player"]),
        ("Education", ["school", "college", "university", "education", "student", "exam"]),
        ("Health", ["health", "hospital", "doctor", "medical", "disease"]),
        ("Culture", ["culture", "festival", "heritage", "music", "art", "konkani"]),
    ]
    for category, words in rules:
        if any(word in t for word in words):
            return category
    return "General"


def category_image(category: str) -> str:
    return CATEGORY_THUMBS.get(category, CATEGORY_THUMBS["General"])


# ---------------------------------------------------------------------------
# Article page extraction
# ---------------------------------------------------------------------------

def fetch_article_meta(article_url: str) -> dict[str, Any]:
    """Extract publisher image, description, publication date and body text."""
    result = {"image": "", "description": "", "published": None, "body": ""}
    article_url = normalize_url(article_url)
    if not article_url:
        return result

    try:
        response = SESSION.get(article_url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        def meta(*names: str) -> str:
            for name in names:
                tag = soup.find("meta", attrs={"property": name})
                if not tag:
                    tag = soup.find("meta", attrs={"name": name})
                if tag and tag.get("content"):
                    return str(tag["content"]).strip()
            return ""

        result["image"] = normalize_url(meta(
            "og:image", "twitter:image", "twitter:image:src"
        ))
        result["description"] = clean_html(meta(
            "og:description", "twitter:description", "description"
        ))

        published = meta(
            "article:published_time", "datePublished", "pubdate",
            "publishdate", "date", "DC.date",
        )
        if not published:
            time_tag = soup.find("time")
            if time_tag:
                published = time_tag.get("datetime") or time_tag.get_text(" ", strip=True)

        # JSON-LD often contains the most reliable publication date and article body.
        for script_tag in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script_tag.string or script_tag.get_text())
            except (json.JSONDecodeError, TypeError):
                continue
            objects = data if isinstance(data, list) else [data]
            for obj in objects:
                if not isinstance(obj, dict):
                    continue
                published = published or obj.get("datePublished") or obj.get("dateCreated")
                body = obj.get("articleBody")
                if body and not result["body"]:
                    result["body"] = clean_html(body)

        result["published"] = parse_date(published)

        if not result["body"]:
            article = soup.find("article") or soup
            paragraphs = [
                p.get_text(" ", strip=True)
                for p in article.find_all("p")
                if len(p.get_text(" ", strip=True)) > 45
            ]
            result["body"] = " ".join(paragraphs[:12])[:7000]

    except requests.RequestException as exc:
        log.warning("Could not fetch article page %s: %s", article_url, exc)
    except Exception:
        log.exception("Article metadata extraction failed for %s", article_url)

    return result


# ---------------------------------------------------------------------------
# Google News URL resolution (Navhind Times feed)
# ---------------------------------------------------------------------------

def resolve_google_news_url(url: str) -> str:
    """Resolve Google News RSS links to the publisher's article URL."""
    url = normalize_url(url)
    if "news.google.com" not in url:
        return url

    # The maintained decoder package is more resilient to Google's changing markup.
    try:
        from googlenewsdecoder import gnewsdecoder  # type: ignore
        decoded = gnewsdecoder(url, interval=1)
        if isinstance(decoded, dict):
            candidate = decoded.get("decoded_url") or decoded.get("url")
            if candidate and "news.google.com" not in candidate:
                return candidate
    except Exception as exc:
        log.debug("Optional Google News decoder did not resolve link: %s", exc)

    # Fallback to Google's article page metadata and batchexecute endpoint.
    try:
        page = SESSION.get(url, timeout=REQUEST_TIMEOUT)
        page.raise_for_status()
        soup = BeautifulSoup(page.text, "html.parser")
        article_id = ""
        match = re.search(r"/(?:rss/)?articles/([^?/#]+)", url)
        if match:
            article_id = match.group(1)

        sig = ""
        ts = ""
        node = soup.find(attrs={"data-n-a-sg": True})
        if node:
            sig = str(node.get("data-n-a-sg", ""))
            ts = str(node.get("data-n-a-ts", ""))
        if not (article_id and sig and ts):
            return url

        inner = [
            "garturlreq",
            [
                ["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1,
                 None, None, None, None, None, 0, 1],
                "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0,
            ],
            article_id,
            int(ts),
            sig,
        ]
        payload = {
            "f.req": json.dumps([[["Fbv4je", json.dumps(inner), None, "generic"]]])
        }
        endpoint = "https://news.google.com/_/DotsSplashUi/data/batchexecute"
        response = SESSION.post(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        raw = response.text
        raw = raw[raw.find("\n") + 1:] if raw.startswith(")]}'") else raw
        for line in raw.splitlines():
            try:
                outer = json.loads(line)
                for item in outer:
                    if isinstance(item, list) and len(item) > 2 and item[0] == "wrb.fr":
                        decoded_data = json.loads(item[2])
                        candidate = decoded_data[1]
                        if isinstance(candidate, str) and candidate.startswith("http"):
                            return candidate
            except (json.JSONDecodeError, TypeError, IndexError):
                continue
    except Exception as exc:
        log.warning("Google News URL could not be resolved (%s): %s", url, exc)

    return url


# ---------------------------------------------------------------------------
# Gemini summaries
# ---------------------------------------------------------------------------

def summarize_with_gemini(title: str, source_text: str) -> str:
    """Generate a grounded short summary; fall back to publisher text if needed."""
    source_text = clean_html(source_text)
    # Strip redundant trailing "- Source Name" from Google News descriptions
    cleaned_source = re.sub(r"\s+[-–|]\s+[^-–|]+$", "", source_text).strip()
    cleaned_title = re.sub(r"\s+[-–|]\s+[^-–|]+$", "", title).strip()
    if cleaned_source.lower() == cleaned_title.lower():
        source_text = ""

    fallback = source_text[:650].strip()
    if not GEMINI_API_KEY:
        return fallback

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    )
    if source_text:
        prompt = (
            "Write a neutral, factual news summary in 2 or 3 concise sentences. "
            "Use only facts explicitly present in the supplied article text. "
            "Do not infer or invent details. Return plain text only.\n\n"
            f"HEADLINE: {title}\n\nARTICLE TEXT:\n{source_text[:7000]}"
        )
    else:
        prompt = (
            "Write a neutral, factual 2-sentence news brief for Goa readers explaining what this headline reports "
            "and its local context. Do not invent unverified statistics or quotes. Return plain text only.\n\n"
            f"HEADLINE: {title}"
        )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 180},
    }
    try:
        response = SESSION.post(endpoint, json=payload, timeout=(10, 35))
        response.raise_for_status()
        data = response.json()
        candidates = data.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        summary = " ".join(
            part.get("text", "").strip() for part in parts if part.get("text")
        ).strip()
        summary = re.sub(r"^\s*```(?:text)?|```\s*$", "", summary).strip()
        return summary or fallback or "Summary unavailable."
    except Exception as exc:
        log.warning("Gemini summary failed for %r: %s", title, exc)
        return fallback or "Summary unavailable: AI summary could not be generated."


# ---------------------------------------------------------------------------
# Gomantak Times Quintype API
# ---------------------------------------------------------------------------

def walk_story_objects(obj: Any):
    """Recursively find Quintype story objects inside collection responses."""
    if isinstance(obj, dict):
        if obj.get("content-type") == "story":
            yield obj
        for value in obj.values():
            yield from walk_story_objects(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from walk_story_objects(value)


def gomantak_image_url(story: dict[str, Any]) -> str:
    image_key = (
        story.get("hero-image-s3-key")
        or story.get("hero_image_s3_key")
        or story.get("hero-image-key")
    )
    if not image_key:
        metadata = story.get("metadata") or {}
        social = metadata.get("social-share") or metadata.get("social_share") or {}
        image_obj = social.get("image") or {}
        if isinstance(image_obj, dict):
            image_key = image_obj.get("key") or image_obj.get("s3-key")

    if not image_key:
        return ""

    image_key = str(image_key).lstrip("/")
    # Quintype's documented image delivery pattern uses the S3 key as the path.
    return f"https://quintype-01.imgix.net/{image_key}"


def scrape_gomantak() -> list[dict[str, Any]]:
    cfg = DIRECT_SITES["Gomantak Times"]
    try:
        response = SESSION.get(cfg["url"], timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        log.error("Gomantak Times API request failed: %s", exc)
        return []

    found = []
    seen_urls = set()
    for story in walk_story_objects(payload):
        title = clean_html(story.get("headline") or story.get("title"))
        slug = str(story.get("slug") or "").strip()
        url = normalize_url(story.get("url") or "")
        if not url and slug:
            url = urljoin(cfg["base_url"], slug.lstrip("/"))
        if not title or not url or slug.startswith("web-stories/"):
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)

        published = parse_date(
            story.get("first-published-at")
            or story.get("published-at")
            or story.get("last-published-at")
        )
        if not published or not is_recent_date(published):
            continue

        found.append({
            "title": title,
            "url": url,
            "published": published,
            "image": gomantak_image_url(story),
            "summary": clean_html(story.get("summary") or story.get("subheadline") or ""),
        })

    log.info("Gomantak Times API: %d recent story candidates", len(found))
    return found


# ---------------------------------------------------------------------------
# HTML direct-site discovery
# ---------------------------------------------------------------------------

def scrape_html_site(source: str, cfg: dict[str, str]) -> list[dict[str, Any]]:
    found = []
    seen = set()
    try:
        response = SESSION.get(cfg["url"], timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
    except Exception as exc:
        log.error("%s page request failed: %s", source, exc)
        return found

    for anchor in soup.select("a[href]"):
        href = normalize_url(urljoin(cfg["base_url"], anchor.get("href", "")))
        title = clean_html(anchor.get_text(" ", strip=True))
        if not title or len(title) < 18 or not href:
            continue
        host = urlparse(href).netloc.lower()
        if host and not (
            host.endswith(urlparse(cfg["base_url"]).netloc.lower())
        ):
            continue
        if href in seen or any(x in href.lower() for x in (
            "/tag/", "/category/", "/author/", "/video/", "/photo-gallery/"
        )):
            continue
        seen.add(href)
        found.append({
            "title": title,
            "url": href,
            "published": None,
            "image": "",
            "summary": "",
        })

    log.info("%s page: %d article links discovered", source, len(found))
    return found


# ---------------------------------------------------------------------------
# RSS discovery
# ---------------------------------------------------------------------------

def scrape_rss_source(source: str, feed_url: str) -> list[dict[str, Any]]:
    try:
        response = SESSION.get(feed_url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        feed = feedparser.parse(response.content)
    except Exception as exc:
        log.error("%s RSS request failed: %s", source, exc)
        return []

    found = []
    for entry in feed.entries:
        title = clean_html(entry.get("title", ""))
        raw_link = normalize_url(entry.get("link", ""))
        if not title or not raw_link:
            continue

        published = None
        for key in ("published_parsed", "updated_parsed"):
            parsed = entry.get(key)
            if parsed:
                try:
                    published = datetime(*parsed[:6], tzinfo=timezone.utc)
                    break
                except (TypeError, ValueError):
                    pass
        if not published:
            published = parse_date(entry.get("published") or entry.get("updated"))
        if not published or not is_recent_date(published):
            continue

        summary = clean_html(entry.get("summary", "") or entry.get("description", ""))
        link = resolve_google_news_url(raw_link) if "news.google.com" in raw_link else raw_link
        image = ""
        media = entry.get("media_content") or []
        if media and isinstance(media, list):
            image = normalize_url(media[0].get("url", ""))
        if not image:
            for enclosure in entry.get("enclosures", []):
                if "image" in enclosure.get("type", ""):
                    image = normalize_url(enclosure.get("href") or enclosure.get("url", ""))
                    break

        found.append({
            "title": title,
            "url": link,
            "published": published,
            "image": image,
            "summary": summary,
        })

    log.info("%s RSS: %d recent candidates", source, len(found))
    return found


# ---------------------------------------------------------------------------
# Duplicate detection and edition output
# ---------------------------------------------------------------------------

def load_previous_seen(today: str) -> tuple[set[str], set[str]]:
    seen_titles: set[str] = set()
    seen_urls: set[str] = set()
    for offset in range(1, PREVIOUS_EDITIONS_TO_CHECK + 1):
        day = (datetime.now().date() - timedelta(days=offset)).isoformat()
        path = DATA_DIR / f"{day}.json"
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            for article in data.get("articles", []):
                title = clean_html(article.get("title", "")).lower()
                url = normalize_url(article.get("url", "")).rstrip("/")
                if title:
                    seen_titles.add(title)
                if url:
                    seen_urls.add(url)
        except Exception as exc:
            log.warning("Could not read previous edition %s: %s", path, exc)
    return seen_titles, seen_urls


def article_text_for_summary(candidate: dict[str, Any], meta: dict[str, Any]) -> str:
    # Prefer article body, then page description, then RSS/API snippet.
    return (
        meta.get("body")
        or meta.get("description")
        or candidate.get("summary")
        or ""
    )


def process_source(
    source: str,
    candidates: list[dict[str, Any]],
    seen_titles: set[str],
    seen_urls: set[str],
) -> list[dict[str, Any]]:
    output = []
    source_titles = set()
    source_urls = set()

    # Prefer newest items first where publication dates are available.
    candidates.sort(
        key=lambda item: item.get("published") or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )

    for candidate in candidates:
        if len(output) >= MAX_ARTICLES_PER_SOURCE:
            break

        title = clean_html(candidate.get("title", ""))
        url = normalize_url(candidate.get("url", ""))
        if not title or not url:
            continue

        title_key = title.lower()
        url_key = url.rstrip("/")
        if title_key in seen_titles or title_key in source_titles:
            continue
        if url_key in seen_urls or url_key in source_urls:
            continue
        if "/page/" in url_key or re.search(r"\bpage\s+\d+\b", title_key):
            continue
        if not is_relevant(title, candidate.get("summary", "")):
            continue

        meta = fetch_article_meta(url)
        published = candidate.get("published") or meta.get("published")
        if not published or not is_recent_date(published):
            continue

        # Publisher metadata wins over an RSS/category placeholder image.
        image = normalize_url(candidate.get("image", "")) or normalize_url(meta.get("image", ""))
        category = category_from_text(
            f"{title} {candidate.get('summary', '')} {meta.get('description', '')}"
        )
        source_text = article_text_for_summary(candidate, meta)
        summary = summarize_with_gemini(title, source_text)

        article = {
            "id": stable_id(source, title, url),
            "title": title,
            "source": source,
            "published": published.astimezone(timezone.utc).isoformat(),
            "category": category,
            "summary": summary,
            "image": image or category_image(category),
            "url": url,
        }
        output.append(article)
        source_titles.add(title_key)
        source_urls.add(url_key)
        seen_titles.add(title_key)
        seen_urls.add(url_key)
        log.info("Added [%s] %s", source, title)

        if GEMINI_API_KEY:
            time.sleep(GEMINI_DELAY_SECONDS)

    log.info("%s: added %d/%d articles", source, len(output), MAX_ARTICLES_PER_SOURCE)
    return output


def main() -> None:
    today = datetime.now().date().isoformat()
    seen_titles, seen_urls = load_previous_seen(today)
    all_articles = []

    # Direct sites
    for source, cfg in DIRECT_SITES.items():
        if cfg["type"] == "gomantak_api":
            candidates = scrape_gomantak()
        else:
            candidates = scrape_html_site(source, cfg)
        all_articles.extend(
            process_source(source, candidates, seen_titles, seen_urls)
        )

    # RSS sources
    for source, feed_url in RSS_FEEDS.items():
        candidates = scrape_rss_source(source, feed_url)
        all_articles.extend(
            process_source(source, candidates, seen_titles, seen_urls)
        )

    all_articles.sort(key=lambda item: item.get("published", ""), reverse=True)
    edition = {
        "date": today,
        "articles": all_articles,
    }

    dated_path = DATA_DIR / f"{today}.json"
    latest_path = DATA_DIR / "latest.json"
    serialized = json.dumps(edition, ensure_ascii=False, indent=2)

    dated_path.write_text(serialized, encoding="utf-8")
    latest_path.write_text(serialized, encoding="utf-8")

    counts = {}
    for article in all_articles:
        counts[article["source"]] = counts.get(article["source"], 0) + 1

    log.info("Edition saved: %s (%d articles)", dated_path, len(all_articles))
    for source, count in counts.items():
        log.info("  %s: %d", source, count)
    log.info("Latest edition: %s", latest_path)


if __name__ == "__main__":
    main()