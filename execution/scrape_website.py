"""
Scrape a prospect's company website for personalization research.

Fetches the homepage plus a few high-signal internal pages (about, team,
services, blog, podcast, case studies...), extracts readable text, and saves
it to .tmp/research/<domain>.json. Prints a compact text summary to stdout.

Standard library only: no installs, no API keys, no cost.

Usage:
    python execution/scrape_website.py https://example.com
    python execution/scrape_website.py example.com --max-pages 6 --chars 2500
"""

import argparse
import gzip
import json
import re
import ssl
import sys
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / ".tmp" / "research"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
TIMEOUT = 15

# Higher score = more useful for personalization. First match wins.
PRIORITY_KEYWORDS = [
    (10, ["about", "our-story", "story", "who-we-are", "mission", "meet"]),
    # team pages, incl. niche terms: med spa providers/injectors, PT trainers/coaches, designers
    (9, ["team", "founder", "leadership", "people", "staff", "provider", "injector",
         "trainer", "coach", "designer", "owner"]),
    (8, ["podcast", "episode", "press", "featured", "media", "award", "as-seen"]),
    # proof of work: design portfolios, PT transformations, med spa before/after
    (7, ["portfolio", "project", "case-stud", "results", "transformation",
         "before-after", "gallery", "success", "testimonial", "review", "clients", "work"]),
    (6, ["service", "treatment", "program", "class", "membership", "solution",
         "what-we-do", "offer", "product"]),
    (5, ["blog", "news", "article", "insight", "resource", "show"]),
]
SKIP_PATTERNS = re.compile(
    r"(login|signin|sign-in|cart|checkout|privacy|terms|cookie|legal|"
    r"wp-admin|account|careers/apply|\.(pdf|jpg|jpeg|png|gif|svg|zip|mp4|mp3)$)",
    re.I,
)


class PageParser(HTMLParser):
    """Collects visible text, title, meta description, headings, and links."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "template", "head"}
    BLOCK_TAGS = {"p", "div", "li", "section", "article", "br", "tr", "h1", "h2",
                  "h3", "h4", "h5", "h6", "header", "footer", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.text_parts = []
        self.title = ""
        self.meta_description = ""
        self.headings = []
        self.links = []
        self._in_title = False
        self._heading_tag = None
        self._heading_buf = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            name = (attrs.get("name") or attrs.get("property") or "").lower()
            if name in ("description", "og:description") and not self.meta_description:
                self.meta_description = (attrs.get("content") or "").strip()
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        if tag in self.SKIP_TAGS and tag != "head":
            self.skip_depth += 1
        if tag in ("h1", "h2", "h3"):
            self._heading_tag = tag
            self._heading_buf = []
        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self.SKIP_TAGS and tag != "head" and self.skip_depth > 0:
            self.skip_depth -= 1
        if tag == self._heading_tag:
            h = " ".join("".join(self._heading_buf).split())
            if h and h not in self.headings:
                self.headings.append(h)
            self._heading_tag = None
        if tag in self.BLOCK_TAGS:
            self.text_parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self.skip_depth:
            return
        self.text_parts.append(data)
        if self._heading_tag:
            self._heading_buf.append(data)

    def clean_text(self):
        raw = "".join(self.text_parts)
        lines = [" ".join(l.split()) for l in raw.splitlines()]
        lines = [l for l in lines if len(l) > 2]
        # drop exact duplicate lines (menus, footers repeated)
        seen, out = set(), []
        for l in lines:
            if l not in seen:
                seen.add(l)
                out.append(l)
        return "\n".join(out)


def normalize_url(url):
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url


def fetch(url):
    """Return (final_url, html) or raise. Retries once without SSL verification."""
    req = Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-US,en;q=0.9",
    })
    contexts = [ssl.create_default_context(), ssl._create_unverified_context()]
    last_err = None
    for ctx in contexts:
        try:
            with urlopen(req, timeout=TIMEOUT, context=ctx) as resp:
                ctype = resp.headers.get("Content-Type", "")
                if "html" not in ctype.lower():
                    raise ValueError(f"not HTML ({ctype})")
                body = resp.read(3_000_000)
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    body = gzip.decompress(body)
                elif enc == "deflate":
                    body = zlib.decompress(body)
                charset = resp.headers.get_content_charset() or "utf-8"
                return resp.geturl(), body.decode(charset, errors="replace")
        except ssl.SSLError as e:
            last_err = e
            continue
        except URLError as e:
            if isinstance(getattr(e, "reason", None), ssl.SSLError):
                last_err = e
                continue
            raise
    raise last_err


def score_link(path):
    p = path.lower()
    for score, words in PRIORITY_KEYWORDS:
        if any(w in p for w in words):
            return score
    return 0


def pick_subpages(base_url, links, max_pages):
    base_host = urlparse(base_url).netloc.replace("www.", "")
    candidates = {}
    for href in links:
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        full = urljoin(base_url, href).split("#")[0].rstrip("/")
        parsed = urlparse(full)
        if parsed.netloc.replace("www.", "") != base_host:
            continue
        if not parsed.path or parsed.path == "/" or SKIP_PATTERNS.search(parsed.path):
            continue
        s = score_link(parsed.path)
        if s and full not in candidates:
            # shallower paths first within the same score
            candidates[full] = (s, -parsed.path.count("/"))
    ranked = sorted(candidates, key=lambda u: candidates[u], reverse=True)
    # one page per keyword bucket where possible, for variety
    chosen, buckets = [], set()
    for u in ranked:
        b = candidates[u][0]
        if b not in buckets:
            chosen.append(u)
            buckets.add(b)
        if len(chosen) >= max_pages:
            return chosen
    for u in ranked:
        if u not in chosen:
            chosen.append(u)
        if len(chosen) >= max_pages:
            break
    return chosen


def parse(html):
    p = PageParser()
    try:
        p.feed(html)
    except Exception:
        pass
    return p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="Company website URL or domain")
    ap.add_argument("--max-pages", type=int, default=4, help="Subpages to fetch besides homepage (default 4)")
    ap.add_argument("--chars", type=int, default=2000, help="Max text chars printed per page (default 2000)")
    args = ap.parse_args()

    start = normalize_url(args.url)
    result = {"input": args.url, "pages": [], "errors": []}

    try:
        final_url, html = fetch(start)
    except HTTPError as e:
        print(f"ERROR: homepage returned HTTP {e.code} for {start}", file=sys.stderr)
        sys.exit(2)
    except Exception as e:
        print(f"ERROR: could not fetch {start}: {e}", file=sys.stderr)
        sys.exit(2)

    home = parse(html)
    result["site"] = final_url
    result["pages"].append({
        "url": final_url,
        "title": home.title.strip(),
        "meta_description": home.meta_description,
        "headings": home.headings[:25],
        "text": home.clean_text(),
    })

    for url in pick_subpages(final_url, home.links, args.max_pages):
        try:
            u, h = fetch(url)
            pg = parse(h)
            result["pages"].append({
                "url": u,
                "title": pg.title.strip(),
                "meta_description": pg.meta_description,
                "headings": pg.headings[:25],
                "text": pg.clean_text(),
            })
        except Exception as e:
            result["errors"].append(f"{url}: {e}")

    domain = urlparse(final_url).netloc.replace("www.", "") or "site"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{domain}.json"
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    # Compact summary for the agent to read
    total_chars = sum(len(p["text"]) for p in result["pages"])
    print(f"SITE: {final_url}")
    print(f"SAVED: {out_path.relative_to(ROOT)}  ({len(result['pages'])} pages, {total_chars} chars)")
    if total_chars < 500:
        print("WARNING: very little text extracted; site may be JS-rendered or blocking. "
              "Fall back to the prospect info provided in chat.")
    for pg in result["pages"]:
        print("\n" + "=" * 70)
        print(f"URL: {pg['url']}")
        print(f"TITLE: {pg['title']}")
        if pg["meta_description"]:
            print(f"META: {pg['meta_description']}")
        if pg["headings"]:
            print("HEADINGS: " + " | ".join(pg["headings"][:12]))
        print("-" * 70)
        print(pg["text"][: args.chars])
    if result["errors"]:
        print("\nSUBPAGE ERRORS:")
        for e in result["errors"]:
            print(f"  - {e}")


if __name__ == "__main__":
    main()
