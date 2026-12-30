"""Daily AI, tech & viral news fetcher for Moja Shorts (zero extra dependencies).

Pulls live stories from free RSS/Atom feeds (TechCrunch AI, The Verge Tech,
and Hacker News front page), extracts key metrics/GitHub stars, ranks the top
story + related cards, and writes structured JSON for Remotion and metadata.json
for YouTube upload.

Usage:
    python fetch_news.py --output news_data.json --metadata-output metadata.json
"""

import argparse
from datetime import datetime, timezone
import difflib
from email.utils import parsedate_to_datetime
import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DEFAULT_POSTED_HISTORY = "data/posted_history.json"
LEGACY_POSTED_HISTORY = "data/posted_stories.json"
TITLE_STOPWORDS = {
    "the", "a", "an", "to", "of", "in", "for", "on", "and", "or", "is", "are",
    "this", "that", "has", "have", "its", "by", "at", "with", "from", "into",
    "your", "my", "our", "new", "just", "now", "about", "how", "why", "what",
}


FEEDS = [
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("The Verge Tech", "https://www.theverge.com/rss/tech/index.xml"),
    ("Hacker News", "https://hnrss.org/frontpage"),
]

KEYWORDS = {
    "ai": 4,
    "llm": 5,
    "gpt": 4,
    "claude": 5,
    "gemini": 5,
    "openai": 4,
    "anthropic": 4,
    "open source": 5,
    "open-source": 5,
    "free": 5,
    "agent": 4,
    "agents": 4,
    "github": 4,
    "release": 3,
    "launch": 3,
    "model": 3,
    "benchmark": 4,
    "viral": 4,
    "app": 2,
    "tool": 3,
    "robot": 3,
    "chip": 2,
    "developer": 3,
    "api": 2,
    "browser": 2,
    "video": 2,
    "code": 3,
    "coding": 3,
}

USER_AGENT = "MojaDailyShortsBot/1.0 (+https://github.com/Aftaf1/Moja)"
REQUEST_TIMEOUT = 12
MIN_ARTICLE_WORDS = 250

BLOCKED_SOCIAL_DOMAINS = {
    "twitter.com", "x.com", "t.co", "reddit.com", "youtube.com", "youtu.be",
    "tiktok.com", "instagram.com", "facebook.com", "linkedin.com",
    "threads.net", "bsky.app", "news.ycombinator.com",
}
PAYWALL_DOMAINS = {
    "wsj.com", "ft.com", "nytimes.com", "bloomberg.com",
    "theinformation.com", "economist.com", "barrons.com", "washingtonpost.com",
}
RAW_COUNT_RE = re.compile(
    r"\b\d[\d,.]*[kKmM]?\+?\s*[-–]?\s*"
    r"(?:comments?|repl(?:y|ies)|points?|upvotes?|downvotes?|pts|"
    r"likes?|reposts?|retweets?|shares?|bookmarks?|reactions?|votes?|views?|"
    r"hearts?|fav(?:ou)?rites?|hn\s+points?|hn\s+upvotes?|hn\s+comments?|hn\s+replies)\b",
    re.IGNORECASE,
)
RAW_COUNT_LABEL_RE = re.compile(
    r"(?:#\s*)?(?:comments?|repl(?:y|ies)|points?|upvotes?|downvotes?|pts|"
    r"likes?|reposts?|retweets?|shares?|bookmarks?|reactions?|votes?|views?|"
    r"hearts?|fav(?:ou)?rites?)\s*:\s*\d[\d,.]*[kKmM]?\+?",
    re.IGNORECASE,
)
BARE_DOMAIN_RE = re.compile(
    r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|ai|dev|co|news|app|tv|me)\b",
    re.IGNORECASE,
)
PAYWALL_PHRASES = (
    "subscribe to continue reading",
    "this article is for subscribers",
    "subscribers only",
    "already a subscriber",
    "unlock this article",
    "you've reached your article limit",
    "reached your free article limit",
    "become a member to read",
    "register to continue reading",
    "continue reading with a subscription",
)
LOGIN_GATE_PHRASES = (
    "sign in to read",
    "sign in to continue",
    "log in to continue",
    "log in to read",
    "create a free account to continue",
    "login required",
    "please log in to view",
    "sign in to view this",
)
BOT_BLOCK_PHRASES = (
    "cf-browser-verification",
    "<title>just a moment",
    "verify you are human",
    "attention required! | cloudflare",
    "enable javascript and cookies",
    "access to this page has been denied",
)


def fetch_url(url: str, accept: str = "*/*") -> bytes:
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": accept}
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        return resp.read()


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()


def parse_date(raw: str) -> datetime:
    if not raw:
        return datetime.now(timezone.utc)
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    try:
        iso = raw.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def extract_domain(url: str) -> str:
    try:
        netloc = urllib.parse.urlparse(url).netloc.lower()
        return re.sub(r"^www\.", "", netloc) or "news"
    except Exception:
        return "news"


def parse_feed(source_name: str, xml_bytes: bytes):
    root = ET.fromstring(xml_bytes)
    stories = []

    for elem in root.iter():
        tag = local_tag(elem.tag)
        if tag not in ("item", "entry"):
            continue

        title = ""
        link = ""
        summary = ""
        pub_raw = ""
        raw_desc = ""
        story_id = ""

        for child in elem:
            ctag = local_tag(child.tag)
            ctext = (child.text or "").strip()
            if not ctext and ctag in ("content", "encoded", "summary", "description"):
                ctext = " ".join(t.strip() for t in child.itertext() if t and t.strip())
            if ctag == "title" and not title:
                title = clean_html(ctext)
            elif ctag == "link" and not link:
                href = child.attrib.get("href", "").strip()
                if href:
                    link = href
                elif ctext.startswith("http"):
                    link = ctext
            elif ctag in ("guid", "id") and not story_id and ctext:
                story_id = ctext
            elif ctag in ("encoded", "content", "description", "summary"):
                cleaned_cand = clean_html(ctext)
                if len(cleaned_cand) > len(summary):
                    raw_desc = ctext
                    summary = cleaned_cand
            elif ctag in ("pubdate", "published", "updated") and not pub_raw:
                pub_raw = ctext

        if not title or not link:
            continue

        # Ban raw Hacker News self-post formats ("Tell HN:", "Ask HN:") and strip prefixes cleanly
        if re.match(r"^(?:tell|ask)\s+hn\s*:", title, re.I):
            continue
        title = re.sub(r"^(?:show|launch)\s+hn\s*:\s*", "", title, flags=re.I).strip()
        if not title or len(title) < 12:
            continue

        # Parse HN engagement stats and item ID from hnrss description/guid/link
        points = 0
        comments = 0
        hn_id = ""
        if source_name == "Hacker News":
            if raw_desc:
                m_pts = re.search(r"Points:\s*(\d+)", raw_desc, re.I)
                m_cmt = re.search(r"#\s*Comments:\s*(\d+)", raw_desc, re.I)
                m_hn_desc = re.search(r"ycombinator\.com/item\?id=(\d{5,})", raw_desc, re.I)
                if m_pts:
                    points = int(m_pts.group(1))
                if m_cmt:
                    comments = int(m_cmt.group(1))
                if m_hn_desc:
                    hn_id = m_hn_desc.group(1)
            if not hn_id:
                for cand_src in (story_id, link):
                    m_hn_src = re.search(r"ycombinator\.com/item\?id=(\d{5,})", cand_src, re.I)
                    if m_hn_src:
                        hn_id = m_hn_src.group(1)
                        break

        # Remove raw URLs, HN RSS boilerplate, raw comment counts, and bare domains from summary text
        summary = strip_raw_metadata(summary)
        domain = extract_domain(link)
        if len(summary) < 20:
            summary = ""

        # Keep richer prose so the creative director can write specific breakdowns
        raw_sents = [
            s.strip(" .;-–|")
            for s in re.split(r"(?<=[.!?])\s+", summary)
            if len(s.strip()) >= 18 and not re.match(r"^(?:tell|ask|show|launch)\s+hn\b", s.strip(), re.I)
        ]
        summary_numbers = re.findall(
            r"(?:\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|m|b|k|million|billion))?|\b\d{1,3}(?:\.\d+)?%|\b\d+(?:\.\d+)?x\b|\b\d{2,}(?:,\d{3})*\b)",
            f"{title} {summary}",
            re.I,
        )

        stories.append(
            {
                "id": story_id or (f"hn:{hn_id}" if hn_id else ""),
                "hnId": hn_id,
                "title": title[:160],
                "summary": summary[:1600],
                "articleBody": summary[:6500],
                "summarySentences": raw_sents[:10],
                "numbers": list(dict.fromkeys(n.strip() for n in summary_numbers))[:8],
                "sourceName": source_name,
                "sourceDomain": domain,
                "url": link,
                "publishedAt": parse_date(pub_raw).isoformat(),
                "points": points,
                "comments": comments,
                "stars": 0,
                "_published_dt": parse_date(pub_raw),
            }
        )
    return stories


def fetch_github_stars(url: str) -> int:
    m = re.match(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", url)
    if not m:
        return 0
    owner, repo = m.group(1), re.sub(r"\.git$", "", m.group(2))
    if owner.lower() in ("topics", "explore", "features", "trending", "blog"):
        return 0
    try:
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        data = json.loads(fetch_url(api_url, accept="application/vnd.github+json").decode("utf-8"))
        stars = int(data.get("stargazers_count", 0))
        if stars > 0:
            return stars
    except Exception:
        pass
    try:
        page_html = fetch_url(f"https://github.com/{owner}/{repo}", accept="text/html").decode("utf-8", errors="ignore")
        for pat in (
            r'"stargazerCount"\s*:\s*(\d+)',
            r'id=["\']repo-stars-counter-star["\'][^>]*title=["\']([0-9,]+)["\']',
            r'([0-9,]+)\s+users starred this repository',
        ):
            mh = re.search(pat, page_html, re.I)
            if mh:
                return int(mh.group(1).replace(",", ""))
    except Exception:
        pass
    return 0


def _domain_matches(domain: str, domain_set: set) -> bool:
    d = (domain or "").strip().lower().lstrip(".")
    if not d:
        return False
    return any(d == blocked or d.endswith("." + blocked) for blocked in domain_set)


def strip_raw_metadata(text: str) -> str:
    """Strip URLs, HN RSS boilerplate, raw comment/reply/point counts, and bare domains from prose/card copy."""
    if not text:
        return ""
    s = html.unescape(text)
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(
        r"(?:Article URL:|Comments URL:|^(?:tell|ask|show|launch)\s+hn\s*:\s*)",
        " ",
        s,
        flags=re.I,
    )
    s = RAW_COUNT_LABEL_RE.sub(" ", s)
    s = re.sub(r"\bTrending on Hacker News with \d+ points[^.!?]*[.!?]?", " ", s, flags=re.I)
    s = re.sub(
        r"\b(?:over|with|has|got|reached|drew|sparked|garnered|received)\s+" + RAW_COUNT_RE.pattern,
        " ",
        s,
        flags=re.I,
    )
    s = RAW_COUNT_RE.sub(" ", s)
    s = re.sub(r"\b(?:on|at|via|from|source:)\s+" + BARE_DOMAIN_RE.pattern, " ", s, flags=re.I)
    s = BARE_DOMAIN_RE.sub(" ", s)
    s = re.sub(r"\(\s*[,.;:–-]*\s*\)", " ", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"\b(?:on|at|via|from|with|and|or)\s*([,.;:!?]|$)", r"\1", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" .;-–|:,")
    return s


def extract_article_body(raw_html: str, url: str = "") -> dict:
    """Lightweight HTML reader/stripper returning clean article body text, word count, and gate flags."""
    domain = extract_domain(url) if url else ""
    result = {
        "articleBody": "",
        "summary": "",
        "summarySentences": [],
        "wordCount": 0,
        "paywalled": False,
        "loginGated": False,
        "botBlocked": False,
        "blockedReason": "",
    }
    if not raw_html:
        result["blockedReason"] = "empty_html"
        return result

    raw_low = raw_html.lower()
    if any(m in raw_low for m in BOT_BLOCK_PHRASES):
        result["botBlocked"] = True
        result["blockedReason"] = "bot_blocked"
        return result

    # Detect schema.org paywall marker before stripping scripts/JSON-LD
    schema_paywall = bool(re.search(r'"isAccessibleForFree"\s*:\s*(?:false|"false")', raw_html, re.I))

    # Prioritize article / main / GitHub README container over surrounding page chrome
    search_html = raw_html
    is_github_repo = "github.com/" in (url or "").lower()
    if is_github_repo and "markdown-body" in raw_low:
        mb = re.search(r'<article[^>]*class=["\'][^"\']*markdown-body[^"\']*["\'][^>]*>(.*?)</article>', raw_html, re.I | re.S)
        if mb:
            search_html = mb.group(1)
    else:
        for container_pat in (
            r"(?is)<article\b[^>]*>(.*?)</article>",
            r"(?is)<main\b[^>]*>(.*?)</main>",
        ):
            matches = re.findall(container_pat, raw_html)
            if matches:
                best = max(matches, key=len)
                if len(best) >= 350:
                    search_html = best
                    break

    # Strip non-article chrome & embedded code
    cleaned_html = re.sub(r"(?is)<(script|style|noscript|svg|iframe|nav|footer|aside|form|button)\b.*?>.*?</\1>", " ", search_html)
    # Remove outer page text for paywall/login check cleanly
    visible_all = clean_html(
        re.sub(r"(?is)<(script|style|noscript|svg)\b.*?>.*?</\1>", " ", raw_html)
    ).lower()

    bio_noise = (
        "cookie", "all rights reserved", "enable javascript", "privacy policy",
        "technologist", "proactivist", "philanthropist", "follow me on",
        "bluesky", "mastodon", "rss feed", "email me", "terms of service",
        "image credits", "most popular", "creating an account on github",
        "skip to content", "copyright ©",
        "contributing.md", "security.md", "code of conduct", "license.md",
        "changelog.md", "readme.md", "vulnerability disclosure", "eval_results/",
        ".github/workflows", "pull request", "issue template", "dockerfile",
    )

    pieces = []
    seen_prefixes = set()
    for m in re.finditer(r"(?is)<(p|h2|h3|li)\b[^>]*>(.*?)</\1>", cleaned_html):
        tag_name = m.group(1).lower()
        p = clean_html(m.group(2))
        p = re.sub(
            r"^.*?\b\d{1,2}:\d{2}\s*(?:AM|PM)\s*[A-Z]{2,4}\s*[·•\-]\s*[A-Za-z]+\s+\d{1,2},\s*\d{4}\s*",
            "",
            p,
            flags=re.I,
        ).strip()
        min_len = 24 if tag_name in ("h2", "h3") else 40
        if len(p) < min_len or len(p) > 900:
            continue
        pl = p.lower()
        if any(b in pl for b in bio_noise):
            continue
        if re.search(r"\b[a-z0-9_-]+/[a-z0-9_.-]+\b", p) and re.search(r"\.(?:md|json|ya?ml|py|sh)\b", pl):
            continue
        if any(cmd in pl for cmd in ("curl -", "export path=", "npm install", "pip install", "cargo add", "git clone ")):
            continue
        if tag_name == "li" and len(p.split()) < 6:
            continue
        if " & " in p and len(p.split()) <= 6:
            continue
        key = re.sub(r"[^a-z0-9]", "", pl)[:50]
        if not key or key in seen_prefixes:
            continue
        seen_prefixes.add(key)
        pieces.append(p)
        if len(" ".join(pieces)) >= 6500:
            break

    body_text = re.sub(r"\s+", " ", " ".join(pieces)).strip()[:6500]
    body_words = len(strip_raw_metadata(body_text).split())

    # Flag paywall or login gate when strong gate phrases appear (or schema paywall + short body)
    has_paywall_phrase = any(ph in visible_all for ph in PAYWALL_PHRASES)
    has_login_phrase = any(ph in visible_all for ph in LOGIN_GATE_PHRASES)
    if schema_paywall or (has_paywall_phrase and body_words < 450) or (_domain_matches(domain, PAYWALL_DOMAINS) and body_words < 400):
        result["paywalled"] = True
        result["blockedReason"] = "paywalled"
    elif has_login_phrase and body_words < 450:
        result["loginGated"] = True
        result["blockedReason"] = "login_gated"

    # Extract concise meta description solely as supplementary lead summary when body is valid
    meta_desc = ""
    if not result["paywalled"] and not result["loginGated"]:
        for pat in (
            r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']{30,500})["\']',
            r'<meta[^>]+content=["\']([^"\']{30,500})["\'][^>]+property=["\']og:description["\']',
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']{30,500})["\']',
        ):
            mm = re.search(pat, raw_html, re.I)
            if mm:
                txt = clean_html(mm.group(1))
                txt = re.sub(r"\s*Contribute to [^\s]+ development by creating an account on GitHub\.?$", "", txt, flags=re.I).strip()
                if txt and len(txt) >= 24 and not any(b in txt.lower() for b in bio_noise):
                    meta_desc = txt
                    break

    clean_body = strip_raw_metadata(body_text)
    if not clean_body and meta_desc and not result["paywalled"] and not result["loginGated"]:
        clean_body = strip_raw_metadata(meta_desc)

    sents = [
        s.strip(" .;-–|")
        for s in re.split(r"(?<=[.!?])\s+", clean_body)
        if len(s.strip()) >= 22
    ]
    summary_parts = []
    cur_len = 0
    for s in sents[:8]:
        piece = s.strip()
        if not piece:
            continue
        if piece[-1] not in ".!?":
            piece += "."
        add_len = len(piece) + (1 if summary_parts else 0)
        if summary_parts and cur_len + add_len > 1600:
            break
        summary_parts.append(piece)
        cur_len += add_len
    summary_text = re.sub(r"\s+", " ", " ".join(summary_parts)).strip()
    if not summary_text and meta_desc:
        summary_text = strip_raw_metadata(meta_desc)[:600]

    result["articleBody"] = clean_body
    result["summary"] = summary_text
    result["summarySentences"] = sents[:10]
    result["wordCount"] = len(clean_body.split()) if clean_body else 0
    return result


def fetch_full_article(url: str) -> dict:
    """Fetch a web article URL and extract clean full body text + gate flags."""
    domain = extract_domain(url)
    if _domain_matches(domain, BLOCKED_SOCIAL_DOMAINS):
        return {
            "articleBody": "",
            "summary": "",
            "summarySentences": [],
            "wordCount": 0,
            "paywalled": False,
            "loginGated": False,
            "botBlocked": False,
            "blockedReason": f"social_or_bare_domain:{domain}",
        }
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
            },
        )
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "html" not in ctype and "text" not in ctype:
                return {
                    "articleBody": "",
                    "summary": "",
                    "summarySentences": [],
                    "wordCount": 0,
                    "paywalled": False,
                    "loginGated": False,
                    "botBlocked": False,
                    "blockedReason": f"non_html:{ctype[:40]}",
                }
            raw = resp.read(750_000).decode("utf-8", errors="ignore")
    except Exception as exc:
        return {
            "articleBody": "",
            "summary": "",
            "summarySentences": [],
            "wordCount": 0,
            "paywalled": False,
            "loginGated": False,
            "botBlocked": False,
            "blockedReason": f"fetch_error:{type(exc).__name__}",
        }
    return extract_article_body(raw, url=url)


def fetch_hn_top_comments(hn_id: str, max_comments: int = 3) -> list:
    """Fetch top 2-3 substantive Hacker News comments via the public Firebase API."""
    clean_id = re.sub(r"\D+", "", str(hn_id or ""))
    if not clean_id:
        return []
    try:
        item_url = f"https://hacker-news.firebaseio.com/v0/item/{clean_id}.json"
        req = urllib.request.Request(item_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            story_item = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
    except Exception:
        return []

    kids = (story_item.get("kids") or [])[:10] if isinstance(story_item, dict) else []
    comments = []
    for kid in kids:
        try:
            kurl = f"https://hacker-news.firebaseio.com/v0/item/{kid}.json"
            kreq = urllib.request.Request(kurl, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(kreq, timeout=5) as kresp:
                cobj = json.loads(kresp.read().decode("utf-8", errors="ignore") or "{}")
        except Exception:
            continue
        if not isinstance(cobj, dict) or cobj.get("deleted") or cobj.get("dead"):
            continue
        if cobj.get("type") != "comment":
            continue
        txt = strip_raw_metadata(clean_html(str(cobj.get("text") or "")))
        if len(txt.split()) < 18:
            continue
        comments.append(txt[:420])
        if len(comments) >= max_comments:
            break
    return comments


def evaluate_story_context_gate(story: dict, min_words: int = MIN_ARTICLE_WORDS) -> tuple:
    """Pre-flight context gate rejecting hollow, short (<min_words), paywalled, login-gated, or bare-social stories."""
    s = story or {}
    url = str(s.get("url") or "")
    domain = extract_domain(url) if url else str(s.get("sourceDomain") or "")
    if _domain_matches(domain, BLOCKED_SOCIAL_DOMAINS):
        return False, f"social_or_bare_domain:{domain}"
    if s.get("paywalled"):
        return False, "paywalled"
    if s.get("loginGated"):
        return False, "login_gated"
    if s.get("botBlocked"):
        return False, "bot_blocked"

    headline = strip_raw_metadata(str(s.get("title") or s.get("headline") or ""))
    body = strip_raw_metadata(str(s.get("articleBody") or s.get("summary") or ""))
    word_count = len(body.split()) if body else 0
    if word_count < int(min_words):
        return False, f"body_too_short:{word_count}<{int(min_words)}"

    hl_words = {w for w in re.findall(r"[a-z0-9]{3,}", headline.lower()) if w not in TITLE_STOPWORDS}
    body_words = {w for w in re.findall(r"[a-z0-9]{3,}", body.lower()) if w not in TITLE_STOPWORDS}
    novel_words = body_words - hl_words
    if len(novel_words) < 12:
        return False, f"hollow_low_novel_words:{len(novel_words)}"
    if headline and difflib.SequenceMatcher(None, headline.lower(), body.lower()[:len(headline) + 80]).ratio() >= 0.78:
        return False, "hollow_mirrors_headline"
    return True, "ok"


def safe_fetch_article_snippet(url: str) -> str:
    """Backwards-compatible helper returning extracted article body text."""
    return fetch_full_article(url).get("articleBody", "")


def format_compact(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _normalize_stat(raw: str) -> str:
    if not raw:
        return ""
    s = re.sub(r"\s+", "", raw.strip())
    s = re.sub(r"(billion|b)$", "B", s, flags=re.I)
    s = re.sub(r"(million|m)$", "M", s, flags=re.I)
    s = re.sub(r"(thousand|k)$", "K", s, flags=re.I)
    s = re.sub(r"/mo$", "/MO", s, flags=re.I)
    return s


def extract_story_signals(story):
    blob = f"{story['title']} {story['summary']}"
    low = blob.lower()

    price_match = re.search(r"\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|month|b|m|k|million|billion))?", blob, re.I)
    pct_match = re.search(r"\b\d{1,3}(?:\.\d+)?%", blob)
    mult_match = re.search(r"\b\d+(?:\.\d+)?x\b", blob, re.I)
    is_free = bool(re.search(r"\b(free|open[- ]source|mit license|apache 2\.0)\b", low))

    return {
        "price": _normalize_stat(price_match.group(0)) if price_match else "",
        "percent": pct_match.group(0) if pct_match else "",
        "multiplier": mult_match.group(0).upper() if mult_match else "",
        "is_free": is_free,
    }


def score_story(story) -> float:
    blob = f"{story['title']} {story['summary']}".lower()
    score = 0.0

    for kw, weight in KEYWORDS.items():
        if re.search(rf"\b{re.escape(kw)}\b", blob):
            score += weight

    sig = extract_story_signals(story)
    if sig["price"]:
        score += 3.0
    if sig["percent"]:
        score += 3.0
    if sig["multiplier"]:
        score += 2.5
    if sig["is_free"]:
        score += 2.5

    if story["points"] > 0:
        score += min(10.0, story["points"] / 40.0)
    if story["comments"] > 0:
        score += min(5.0, story["comments"] / 35.0)

    # Freshness boost (within last 48 hours)
    age_hours = max(
        0.0, (datetime.now(timezone.utc) - story["_published_dt"]).total_seconds() / 3600.0
    )
    if age_hours <= 12:
        score += 5.0
    elif age_hours <= 24:
        score += 3.5
    elif age_hours <= 48:
        score += 2.0

    if story["sourceName"] == "TechCrunch AI":
        score += 1.5
    return score


def normalize_story_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urllib.parse.urlparse(raw)
        if not parsed.netloc:
            return raw.lower().rstrip("/")
        netloc = re.sub(r"^www\.", "", parsed.netloc.lower())
        path = re.sub(r"/+", "/", parsed.path).rstrip("/")
        q_pairs = []
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False):
            kl = k.lower()
            if kl.startswith("utm_") or kl in ("ref", "source", "fbclid", "gclid", "mc_cid", "mc_eid"):
                continue
            q_pairs.append((kl, v))
        q_pairs.sort()
        query = urllib.parse.urlencode(q_pairs)
        return f"{netloc}{path}" + (f"?{query}" if query else "")
    except Exception:
        return raw.lower().rstrip("/")


def extract_story_id(item: dict) -> str:
    hn_raw = str((item or {}).get("hnId") or (item or {}).get("hn_id") or "").strip()
    if hn_raw and re.fullmatch(r"\d{5,}", hn_raw):
        return f"hn:{hn_raw}"
    explicit = str((item or {}).get("id") or (item or {}).get("story_id") or (item or {}).get("guid") or "").strip()
    if explicit:
        m_hn_exp = re.search(r"ycombinator\.com/item\?id=(\d{5,})", explicit, re.I)
        if m_hn_exp:
            return f"hn:{m_hn_exp.group(1)}"
        if explicit.startswith("http"):
            norm = normalize_story_url(explicit)
            if norm:
                return f"url:{norm}"
        else:
            return explicit.lower() if ":" in explicit else f"id:{explicit.lower()}"
    url = str((item or {}).get("url") or "").strip()
    if not url:
        return ""
    m_hn = re.search(r"[?&]id=(\d{5,})", url)
    if "ycombinator.com" in url.lower() and m_hn:
        return f"hn:{m_hn.group(1)}"
    m_gh = re.match(r"https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", url, re.I)
    if m_gh:
        repo = re.sub(r"\.git$", "", m_gh.group(2).lower())
        return f"gh:{m_gh.group(1).lower()}/{repo}"
    m_num = re.search(r"/(\d{5,})(?:/|$)", urllib.parse.urlparse(url).path)
    if m_num:
        dom = re.sub(r"^www\.", "", urllib.parse.urlparse(url).netloc.lower())
        return f"{dom}:{m_num.group(1)}"
    return ""


def normalize_story_key(title: str) -> str:
    s = (title or "").replace("\u2019", "'").replace("\u2018", "'").replace("…", " ")
    s = re.sub(r"\s+#shorts\b", "", s, flags=re.I)
    s = re.sub(r"^(?:tell|show|ask|launch)\s+hn\s*:\s*", "", s.strip(), flags=re.I)
    s = re.sub(r"\s+(?:and|\.\.\.)\s*$", "", s.strip(), flags=re.I)
    return re.sub(r"[^a-z0-9]", "", s.lower())[:64]


def tokenize_title(title: str) -> set:
    s = (title or "").replace("\u2019", "'").replace("\u2018", "'").replace("…", " ")
    s = re.sub(r"\s+#shorts\b", "", s, flags=re.I)
    s = re.sub(r"^(?:tell|show|ask|launch)\s+hn\s*:\s*", "", s.strip(), flags=re.I)
    tokens = re.findall(r"[a-z0-9]+", s.lower())
    return {t for t in tokens if t not in TITLE_STOPWORDS and (len(t) > 1 or t.isdigit())}


def load_posted_stories(path: str = DEFAULT_POSTED_HISTORY) -> list:
    if not path or not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception as exc:
        print(f"WARN: failed to read posted history {path}: {exc}")
        return []


def is_story_posted(candidate: dict, posted_entries: list) -> tuple:
    cand_url = normalize_story_url(candidate.get("canonical_url") or candidate.get("url", ""))
    cand_id = extract_story_id(candidate)
    cand_hn = str(candidate.get("hnId") or candidate.get("hn_id") or "").strip()
    cand_title = candidate.get("title") or candidate.get("headline") or ""
    cand_key = normalize_story_key(candidate.get("normalized_key") or cand_title)
    cand_tokens = tokenize_title(cand_title)

    for entry in posted_entries or []:
        if not isinstance(entry, dict):
            continue
        ent_url = normalize_story_url(entry.get("canonical_url") or entry.get("url", ""))
        ent_id = extract_story_id(entry)
        ent_hn = str(entry.get("hnId") or entry.get("hn_id") or "").strip()
        ent_title = entry.get("title") or ""
        ent_key = normalize_story_key(entry.get("normalized_key") or ent_title)
        ent_tokens = tokenize_title(ent_title)

        if cand_hn and ent_hn and cand_hn == ent_hn:
            return True, f"hn_id match ({cand_hn})"
        if cand_url and ent_url and cand_url == ent_url:
            return True, f"url match ({cand_url})"
        if cand_id and ent_id and cand_id == ent_id:
            return True, f"id match ({cand_id})"
        if cand_key and ent_key:
            if cand_key == ent_key:
                return True, f"normalized_key match ({ent_key})"
            if min(len(cand_key), len(ent_key)) >= 24 and (cand_key.startswith(ent_key) or ent_key.startswith(cand_key)):
                return True, f"prefix key match ({ent_key[:32]})"
            if min(len(cand_key), len(ent_key)) >= 16:
                ratio = difflib.SequenceMatcher(None, cand_key, ent_key).ratio()
                if ratio >= 0.80:
                    return True, f"fuzzy title match ({ratio:.2f} vs '{ent_title[:42]}')"
        if len(cand_tokens) >= 4 and len(ent_tokens) >= 4:
            overlap = len(cand_tokens & ent_tokens)
            jaccard = overlap / float(len(cand_tokens | ent_tokens))
            contain = overlap / float(min(len(cand_tokens), len(ent_tokens)))
            if jaccard >= 0.72 or contain >= 0.85:
                return True, f"token overlap match (j={jaccard:.2f}, c={contain:.2f} vs '{ent_title[:42]}')"

    return False, ""


def filter_posted_stories(stories: list, posted_entries: list) -> tuple:
    fresh = []
    skipped = []
    for s in stories:
        matched, reason = is_story_posted(s, posted_entries)
        if matched:
            skipped.append((s, reason))
        else:
            fresh.append(s)
    return fresh, skipped


def record_posted_story(
    path: str = DEFAULT_POSTED_HISTORY,
    url: str = "",
    title: str = "",
    posted_at: str = "",
    story_id: str = "",
    hn_id: str = "",
    youtube_video_id: str = "",
) -> bool:
    clean_title = re.sub(r"\s+#shorts\b", "", (title or "").strip(), flags=re.I).strip()
    clean_url = (url or "").strip()
    clean_hn = str(hn_id or "").strip()
    if not clean_title and not clean_url and not story_id and not clean_hn:
        return False

    entries = load_posted_stories(path)
    candidate = {"id": story_id, "hnId": clean_hn, "url": clean_url, "title": clean_title}
    matched, _ = is_story_posted(candidate, entries)
    if matched:
        return False

    canon_id = story_id.strip() or extract_story_id(candidate)
    entry = {
        "id": canon_id,
        "hn_id": clean_hn,
        "url": clean_url,
        "canonical_url": normalize_story_url(clean_url),
        "title": clean_title,
        "normalized_key": normalize_story_key(clean_title),
        "posted_at": posted_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "youtube_video_id": str(youtube_video_id or "").strip(),
    }
    entries.append(entry)
    write_json(path, entries)
    return True


def deduplicate(stories):
    seen = set()
    unique = []
    for s in stories:
        key = normalize_story_key(s["title"])
        norm_url = normalize_story_url(s["url"])
        sid = extract_story_id(s)
        if (key and key in seen) or (norm_url and norm_url in seen) or (sid and sid in seen):
            continue
        if key:
            seen.add(key)
        if norm_url:
            seen.add(norm_url)
        if sid:
            seen.add(sid)
        unique.append(s)
    return unique


def short_headline(title: str, max_words: int = 8) -> str:
    clean = re.sub(r"\s*[\|\-–—:]\s*(TechCrunch|The Verge|Hacker News).*$", "", title, flags=re.I).strip()
    words = clean.split()
    return " ".join(words[:max_words]) + ("…" if len(words) > max_words else "")


def choose_highlight(text: str) -> str:
    words = [w.strip(".,!?:;\"'()") for w in text.split()]
    priority = [
        "free", "open", "ai", "new", "stars", "github", "launches", "breaks",
        "beats", "faster", "model", "agent", "agents", "million", "billion",
    ]
    for w in words:
        if any(ch.isdigit() for ch in w) or "$" in w or "%" in w:
            return w
    for p in priority:
        for w in words:
            if w.lower() == p:
                return w
    return max(words, key=len) if words else ""


def split_summary_steps(summary: str, title: str):
    if summary:
        raw_parts = [
            p.strip(" .;-–")
            for p in re.split(r"(?<=[.!?])\s+|;\s+", summary)
            if len(p.strip()) > 14
        ]
    else:
        raw_parts = []

    defaults = [
        "Live story spotted",
        "Core tech shift",
        "Why builders care",
        "Try or track it",
    ]
    heights = [34, 56, 78, 96]
    steps = []
    for idx in range(4):
        if idx < len(raw_parts):
            words = raw_parts[idx].split()
            label = " ".join(words[:3]).upper()
            desc = " ".join(words[:7])
        else:
            label = defaults[idx].upper()
            desc = defaults[idx] if idx > 0 else short_headline(title, 5)
        steps.append(
            {
                "num": idx + 1,
                "label": label[:18],
                "desc": desc[:42],
                "heightPct": heights[idx],
            }
        )
    return steps


def short_source_label(source_name: str) -> str:
    low = source_name.lower()
    if "hacker" in low:
        return "HN"
    if "techcrunch" in low:
        return "TC AI"
    if "verge" in low:
        return "VERGE"
    return source_name.split()[0].upper()


def build_metrics_and_comparison(lead):
    sig = extract_story_signals(lead)
    metrics = []

    if lead["stars"] > 0:
        metrics.append({"label": "GITHUB STARS", "value": format_compact(lead["stars"]), "tone": "emerald"})
    if lead["points"] > 0:
        metrics.append({"label": "HN POINTS", "value": str(lead["points"]), "tone": "blue"})
    if lead["comments"] > 0:
        metrics.append({"label": "DISCUSSIONS", "value": str(lead["comments"]), "tone": "yellow"})
    if sig["percent"]:
        metrics.append({"label": "KEY CHANGE", "value": sig["percent"], "tone": "emerald"})
    if sig["multiplier"]:
        metrics.append({"label": "SPEED / SCALE", "value": sig["multiplier"], "tone": "emerald"})
    if sig["price"] and not sig["is_free"]:
        metrics.append({"label": "REPORTED PRICE", "value": sig["price"], "tone": "yellow"})

    price_low = (sig["price"] or "").lower()
    is_funding_amt = bool(
        re.search(r"(m|b|million|billion|k)\b", price_low)
        and "/mo" not in price_low
        and "month" not in price_low
    )
    if sig["is_free"] and not is_funding_amt:
        comparison = {
            "title": "COST VS ALTERNATIVES",
            "leftLabel": "TYPICAL PAID",
            "leftValue": sig["price"] or "$20/mo",
            "rightLabel": "THIS RELEASE",
            "rightValue": "FREE",
            "badge": "$0 • FREE",
            "footnote": "Open / free access highlighted in today's report",
        }
    elif sig["is_free"] and is_funding_amt:
        comparison = {
            "title": "FUNDING & ACCESS",
            "leftLabel": "SEED / FUNDING",
            "leftValue": sig["price"].upper(),
            "rightLabel": "LICENSE",
            "rightValue": "FREE",
            "badge": f"{sig['price'].upper()} • OPEN",
            "footnote": f"Open-source launch reported by {lead['sourceName']}",
        }
    elif sig["price"]:
        comparison = {
            "title": "PRICE & IMPACT SNAPSHOT",
            "leftLabel": "HEADLINE COST",
            "leftValue": sig["price"],
            "rightLabel": "SOURCE SIGNAL",
            "rightValue": (
                f"{format_compact(lead['stars'])} ★"
                if lead["stars"] > 0
                else (f"{lead['points']} PTS" if lead["points"] > 0 else "TRENDING")
            ),
            "badge": sig["price"].upper(),
            "footnote": f"Reported via {lead['sourceName']}",
        }
    elif lead["stars"] > 0:
        comparison = {
            "title": "GITHUB REPO TRACTION",
            "leftLabel": "HN UPVOTES" if lead["points"] > 0 else "LICENSE",
            "leftValue": f"{lead['points']} PTS" if lead["points"] > 0 else "OPEN SOURCE",
            "rightLabel": "GITHUB STARS",
            "rightValue": f"{format_compact(lead['stars'])} ★",
            "badge": "OPEN SOURCE",
            "footnote": f"Live star count from {lead['sourceDomain']}",
        }
    else:
        comparison = {
            "title": "TODAY'S SIGNAL CHECK",
            "leftLabel": "SOURCE",
            "leftValue": short_source_label(lead["sourceName"]),
            "rightLabel": "MOMENTUM",
            "rightValue": (
                f"{lead['points']} PTS"
                if lead["points"] > 0
                else (sig["percent"] or "LIVE REPORT")
            ),
            "badge": "DAILY BRIEF",
            "footnote": f"Tracked across {lead['sourceDomain']}",
        }

    # Ensure at least 2 clean stat items for card layout
    if len(metrics) < 2:
        metrics.append({"label": "SOURCE", "value": short_source_label(lead["sourceName"]), "tone": "blue"})
    if len(metrics) < 2:
        metrics.append({"label": "ACCESS", "value": "FREE" if sig["is_free"] else "REPORTED", "tone": "emerald"})

    return metrics[:3], comparison, sig


def build_captions(lead, comparison, sig):
    short_title = short_headline(lead["title"], max_words=6)
    clean_sum = strip_raw_metadata(lead.get("summary") or lead.get("articleBody") or lead["title"])
    summary_words = [
        w for w in clean_sum.split() if not w.startswith("http")
    ]
    mid_phrase = " ".join(summary_words[:6]).rstrip(".,;:") if summary_words else short_title

    beat2_text = (
        f"It shifts access to {comparison['rightValue']}"
        if sig["is_free"] or lead["stars"] > 0
        else mid_phrase
    )
    beat3_text = f"Reported by {lead['sourceName']} today"
    beat4_text = "How it works in 4 steps"
    beat5_text = "Follow for daily AI breakdowns"

    raw_beats = [
        (0.5, 4.4, short_title),
        (5.0, 8.8, beat3_text),
        (9.5, 13.6, beat2_text),
        (14.3, 18.6, beat4_text),
        (19.3, 23.0, f"Covered by {lead['sourceName']}"),
        (23.5, 25.7, beat5_text),
    ]
    captions = []
    for start, end, text in raw_beats:
        cleaned = " ".join(strip_raw_metadata(text).split()[:7]).strip()
        captions.append(
            {
                "start": start,
                "end": end,
                "text": cleaned,
                "highlight": choose_highlight(cleaned),
            }
        )
    return captions


def fallback_payload():
    now_iso = datetime.now(timezone.utc).isoformat()
    return {
        "generatedAt": now_iso,
        "lead": {
            "headline": "Open-Source AI Agents Hit Major Free Milestone",
            "summary": "Builders now have a free open-source stack that rivals $20/mo tools. Setup takes minutes with local models, automation hooks, and live GitHub templates.",
            "sourceName": "TechCrunch AI",
            "sourceDomain": "techcrunch.com",
            "url": "https://techcrunch.com/category/artificial-intelligence/",
            "publishedAt": now_iso,
            "points": 412,
            "comments": 138,
            "stars": 14200,
            "metrics": [
                {"label": "GITHUB STARS", "value": "14.2K", "tone": "emerald"},
                {"label": "HN POINTS", "value": "412", "tone": "blue"},
                {"label": "COST", "value": "FREE", "tone": "emerald"},
            ],
            "comparison": {
                "title": "COST VS ALTERNATIVES",
                "leftLabel": "TYPICAL PAID",
                "leftValue": "$20/mo",
                "rightLabel": "THIS RELEASE",
                "rightValue": "FREE",
                "badge": "$0 • FREE",
                "footnote": "Fallback demo story (live RSS unreachable)",
            },
            "badges": ["$0 • FREE", "STEP 1/4", "TECHCRUNCH AI"],
            "steps": [
                {"num": 1, "label": "PICK MODEL", "desc": "Grab open weights", "heightPct": 34},
                {"num": 2, "label": "CONNECT API", "desc": "Wire live data", "heightPct": 56},
                {"num": 3, "label": "AUTOMATE", "desc": "Schedule daily runs", "heightPct": 78},
                {"num": 4, "label": "PUBLISH", "desc": "Ship crisp Shorts", "heightPct": 96},
            ],
            "captions": [
                {"start": 0.5, "end": 4.4, "text": "Free open-source AI agents are here", "highlight": "Free"},
                {"start": 5.0, "end": 8.8, "text": "Trending across TechCrunch and HN", "highlight": "Trending"},
                {"start": 9.5, "end": 13.6, "text": "Skip the $20/mo subscription wall", "highlight": "$20/mo"},
                {"start": 14.3, "end": 18.6, "text": "How it works in 4 steps", "highlight": "4"},
                {"start": 19.3, "end": 23.0, "text": "Over 14.2K developers starred it", "highlight": "14.2K"},
                {"start": 23.5, "end": 25.7, "text": "Follow for daily AI breakdowns", "highlight": "daily"},
            ],
        },
        "relatedStories": [
            {
                "headline": "New Benchmark Tracks Real-World Agent Reliability",
                "sourceName": "The Verge Tech",
                "sourceDomain": "theverge.com",
                "url": "https://www.theverge.com/tech",
                "metric": "TRENDING",
            },
            {
                "headline": "Local Inference Speeds Jump Across Consumer CPUs",
                "sourceName": "Hacker News",
                "sourceDomain": "news.ycombinator.com",
                "url": "https://news.ycombinator.com",
                "metric": "328 PTS",
            },
        ],
        "video": {
            "title": "Free Open-Source AI Agents Just Beat $20/mo Tools #Shorts",
            "description": "Today's top AI & tech story breakdown.",
            "tags": ["shorts", "ai", "opensource", "technews", "automation"],
            "hashtags": ["#Shorts", "#AI", "#TechNews"],
            "durationSeconds": 26,
            "stageLoopSeconds": 12,
        },
    }


def pick_diverse_related(ranked_stories, lead_source: str, count: int = 2):
    chosen = []
    seen_sources = {lead_source}
    # First pass: prefer different RSS sources for visual variety on side cards
    for s in ranked_stories[1:]:
        if s["sourceName"] not in seen_sources:
            chosen.append(s)
            seen_sources.add(s["sourceName"])
            if len(chosen) >= count:
                return chosen
    # Fill remaining slots from top ranked if needed
    for s in ranked_stories[1:]:
        if s not in chosen:
            chosen.append(s)
            if len(chosen) >= count:
                return chosen
    return chosen


def select_story_with_context_gate(ranked_stories, min_words: int = MIN_ARTICLE_WORDS):
    """Walk ranked candidates, extract full article body (+ HN comments), and return the first passing candidate."""
    rejected = []
    for raw_cand in ranked_stories:
        cand = dict(raw_cand)
        url = str(cand.get("url") or "")
        domain = extract_domain(url) if url else str(cand.get("sourceDomain") or "")
        if _domain_matches(domain, BLOCKED_SOCIAL_DOMAINS):
            reason = f"social_or_bare_domain:{domain}"
            rejected.append({"title": cand.get("title", ""), "url": url, "reason": reason})
            print(f"[ContextGate] REJECTED '{cand.get('title', '')}' ({reason}) — trying next candidate.")
            continue

        fetched = fetch_full_article(url)
        rss_body = strip_raw_metadata(str(cand.get("articleBody") or cand.get("summary") or ""))
        fetched_body = strip_raw_metadata(str(fetched.get("articleBody") or ""))

        cand["paywalled"] = bool(fetched.get("paywalled"))
        cand["loginGated"] = bool(fetched.get("loginGated"))
        cand["botBlocked"] = bool(fetched.get("botBlocked"))

        if not cand["paywalled"] and not cand["loginGated"] and not cand["botBlocked"]:
            if len(fetched_body.split()) >= len(rss_body.split()) and fetched_body:
                best_body = fetched_body
                cand["contextSource"] = "full_article_html"
            else:
                best_body = rss_body
                cand["contextSource"] = "rss_full_text"
            repo_meta_toks = (
                "contributing.md", "security.md", "code of conduct", "license.md",
                "changelog.md", "readme.md", "vulnerability disclosure", "eval_results/",
                ".github/workflows", "pull request", "issue template", "dockerfile",
            )
            sents = [
                s.strip(" .;-–|")
                for s in re.split(r"(?<=[.!?])\s+", best_body)
                if len(s.strip()) >= 22 and not any(rt in s.lower() for rt in repo_meta_toks)
            ]
            clean_best_body = " ".join((s if s[-1] in ".!?" else s + ".") for s in sents).strip()
            cand["articleBody"] = clean_best_body
            cand["articleWordCount"] = len(clean_best_body.split()) if clean_best_body else 0
            cand["summarySentences"] = sents[:10]
            cand["summary"] = " ".join(sents[:8])[:1600] if sents else clean_best_body[:1600]
            extra_nums = re.findall(
                r"(?:\$\s?\d+(?:\.\d+)?(?:\s?(?:/mo|mo|m|b|k|million|billion))?|\b\d{1,3}(?:\.\d+)?%|\b\d+(?:\.\d+)?x\b|\b\d{2,}(?:,\d{3})*\b)",
                f"{cand.get('title', '')} {best_body}",
                re.I,
            )
            cand["numbers"] = list(dict.fromkeys(n.strip() for n in extra_nums))[:8]
        else:
            cand["articleBody"] = ""
            cand["articleWordCount"] = 0

        passed, reason = evaluate_story_context_gate(cand, min_words=min_words)
        if not passed:
            rejected.append({"title": cand.get("title", ""), "url": url, "reason": reason})
            print(f"[ContextGate] REJECTED '{cand.get('title', '')}' ({reason}) — trying next candidate.")
            continue

        top_comments = fetch_hn_top_comments(cand.get("hnId", ""), max_comments=3) if cand.get("hnId") else []
        cand["topComments"] = top_comments
        cand["commentsText"] = " | ".join(top_comments)
        cand["contextGatePassed"] = True
        print(
            f"[ContextGate] ACCEPTED '{cand.get('title', '')}' "
            f"(words={cand.get('articleWordCount', 0)}, hn_comments={len(top_comments)}, rejected_before={len(rejected)})"
        )
        return cand, rejected

    summary_reasons = "; ".join(f"{r['title'][:40]}={r['reason']}" for r in rejected[:6])
    raise RuntimeError(
        f"All {len(ranked_stories)} candidate stories failed pre-flight context gate "
        f"(min_words={min_words}): {summary_reasons}"
    )


def build_payload(ranked_stories, min_words: int = MIN_ARTICLE_WORDS):
    lead, rejected = select_story_with_context_gate(ranked_stories, min_words=min_words)
    if "github.com/" in lead["url"].lower():
        lead["stars"] = fetch_github_stars(lead["url"])

    metrics, comparison, sig = build_metrics_and_comparison(lead)
    steps = split_summary_steps(lead["summary"], lead["title"])
    captions = build_captions(lead, comparison, sig)

    badges = [
        comparison["badge"],
        "STEP 1/4",
        lead["sourceName"].upper(),
    ]

    remaining = [s for s in ranked_stories if normalize_story_url(s.get("url", "")) != normalize_story_url(lead.get("url", ""))]
    related = []
    for s in pick_diverse_related([lead] + remaining, lead["sourceName"], count=2):
        metric_lbl = (
            f"{s['points']} PTS"
            if s["points"] > 0
            else short_source_label(s["sourceName"])
        )
        related.append(
            {
                "headline": short_headline(s["title"], 7),
                "sourceName": s["sourceName"],
                "sourceDomain": s["sourceDomain"],
                "url": s["url"],
                "metric": metric_lbl,
            }
        )

    title = short_headline(lead["title"], max_words=10)
    if "#Shorts" not in title and len(title) <= 91:
        video_title = f"{title} #Shorts"
    else:
        video_title = title[:100]

    desc_parts = [
        lead["summary"] or lead["title"],
        f"Source ({lead['sourceName']}): {lead['url']}",
    ]
    if related:
        desc_parts.append(
            "Also trending: " + " | ".join(r["headline"] for r in related)
        )

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "contextRejectedCandidates": rejected,
        "lead": {
            "id": lead.get("id", ""),
            "hnId": lead.get("hnId", ""),
            "headline": lead["title"],
            "summary": lead["summary"] or lead["title"],
            "articleBody": lead.get("articleBody", ""),
            "articleWordCount": int(lead.get("articleWordCount") or 0),
            "contextSource": lead.get("contextSource", ""),
            "contextGatePassed": bool(lead.get("contextGatePassed", True)),
            "topComments": lead.get("topComments", []),
            "commentsText": lead.get("commentsText", ""),
            "summarySentences": lead.get("summarySentences", []),
            "numbers": lead.get("numbers", []),
            "sourceName": lead["sourceName"],
            "sourceDomain": lead["sourceDomain"],
            "url": lead["url"],
            "publishedAt": lead["publishedAt"],
            "points": lead["points"],
            "comments": lead["comments"],
            "stars": lead["stars"],
            "metrics": metrics,
            "comparison": comparison,
            "badges": badges,
            "steps": steps,
            "captions": captions,
        },
        "relatedStories": related,
        "video": {
            "title": video_title,
            "description": "\n\n".join(desc_parts)[:4500],
            "tags": ["shorts", "ai", "technews", "facts", "viral"],
            "hashtags": ["#Shorts", "#AI", "#TechNews"],
            "durationSeconds": 26,
            "stageLoopSeconds": 12,
        },
    }


def write_json(path: str, payload: dict):
    out_abs = os.path.abspath(path)
    out_dir = os.path.dirname(out_abs)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_abs, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Wrote {out_abs}")


def main():
    parser = argparse.ArgumentParser(description="Fetch daily AI & tech RSS stories.")
    parser.add_argument("--output", default="news_data.json", help="Path for news JSON")
    parser.add_argument(
        "--metadata-output",
        default="metadata.json",
        help="Path for YouTube upload metadata JSON",
    )
    parser.add_argument(
        "--posted-history",
        default=DEFAULT_POSTED_HISTORY,
        help="Path to persistent posted stories history JSON",
    )
    parser.add_argument(
        "--min-article-words",
        type=int,
        default=MIN_ARTICLE_WORDS,
        help="Minimum extracted article body word count required by the pre-flight context gate",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if all RSS feeds fail instead of using fallback data",
    )
    args = parser.parse_args()

    all_stories = []
    for source_name, url in FEEDS:
        try:
            raw = fetch_url(url, accept="application/rss+xml, application/atom+xml, application/xml, text/xml")
            parsed = parse_feed(source_name, raw)
            print(f"Fetched {len(parsed)} stories from {source_name}")
            all_stories.extend(parsed)
        except Exception as exc:
            print(f"WARN: failed to fetch {source_name} ({url}): {exc}")

    unique = deduplicate(all_stories)
    if not unique:
        if args.strict:
            raise RuntimeError("No stories fetched from any RSS feed.")
        print("WARN: all RSS feeds failed; using fallback story payload.")
        payload = fallback_payload()
    else:
        posted = load_posted_stories(args.posted_history)
        fresh, skipped = filter_posted_stories(unique, posted)
        for s, reason in skipped:
            print(f"Skipped already-posted story: {s['title']} ({reason})")
        if posted:
            print(
                f"History filter ({args.posted_history}): {len(skipped)} skipped, {len(fresh)} fresh candidate(s)."
            )
        if not fresh:
            raise RuntimeError(
                f"No fresh unposted stories available after filtering {args.posted_history}; "
                "aborting render to prevent duplicate upload."
            )
        ranked = sorted(fresh, key=score_story, reverse=True)
        payload = build_payload(ranked, min_words=args.min_article_words)
        print(f"Selected lead story: {payload['lead']['headline']} ({payload['lead']['sourceName']})")

    write_json(args.output, payload)

    metadata = {
        "title": payload["video"]["title"],
        "description": payload["video"]["description"],
        "tags": payload["video"]["tags"],
        "hashtags": payload["video"]["hashtags"],
        "sourceUrl": payload["lead"].get("url", ""),
        "storyId": payload["lead"].get("id", ""),
        "hnId": payload["lead"].get("hnId", ""),
        "categoryId": "28",
        "privacyStatus": "public",
    }
    write_json(args.metadata_output, metadata)


if __name__ == "__main__":
    main()
