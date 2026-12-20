"""Live scrapers for Egyptian job boards (Wuzzuf, Bayt).

Design rules, in order of importance:

1. ``robots.txt`` is fetched first and every URL is checked against it before
   the request is made. If a URL is disallowed, it is skipped and logged.
2. Requests are slow (default 4s + jitter) and identified with a real
   User-Agent that points at the repository.
3. A block is never worked around. HTTP 401/403/429/503, or a Cloudflare /
   captcha interstitial, raises :class:`src.utils.BlockedError`; the caller
   records it in ``reports/collection_log.json`` and the pipeline falls back to
   the public dataset.

Selectors are the only brittle part: they follow the public HTML of each board
at the time of writing and are checked with ``--dump-html`` when a board changes
its markup.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

from src import config
from src.utils import BlockedError, PoliteSession, RobotsGate, get_logger

LOGGER = get_logger()


@dataclass
class JobRecord:
    """One posting, before cleaning."""

    source: str
    title: str
    company: str = ""
    location: str = ""
    posted_date: str = ""
    url: str = ""
    description: str = ""
    raw_skills: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict:
        return asdict(self)


@dataclass
class SourceResult:
    source: str
    status: str  # ok | blocked | robots_disallowed | error
    records: List[JobRecord] = field(default_factory=list)
    requests: int = 0
    note: str = ""

    def as_dict(self) -> Dict:
        return {
            "source": self.source,
            "status": self.status,
            "postings_collected": len(self.records),
            "http_requests": self.requests,
            "note": self.note,
        }


class BaseScraper:
    """Shared behaviour for the HTML adapters."""

    name = "base"
    base_url = ""

    def __init__(self) -> None:
        self.session = PoliteSession(self.name)
        self.robots = RobotsGate(self.base_url)

    def search_url(self, keyword: str, page: int) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    def parse(self, html: str, page_url: str) -> List[JobRecord]:  # pragma: no cover
        raise NotImplementedError

    def collect(self, keywords: List[str], max_pages: int = config.MAX_PAGES_PER_KEYWORD) -> SourceResult:
        records: List[JobRecord] = []
        seen = set()
        for keyword in keywords:
            for page in range(1, max_pages + 1):
                url = self.search_url(keyword, page)
                if not self.robots.allowed(url):
                    status = "robots_disallowed" if self.robots.status == "loaded" else "robots_unavailable"
                    note = f"{self.robots.reason}; skipped {url} without requesting it"
                    LOGGER.warning("%s: %s", self.name, note)
                    return SourceResult(self.name, status, records,
                                        self.session.request_count, note)
                try:
                    response = self.session.get(url)
                except BlockedError as exc:
                    LOGGER.warning("%s: %s", self.name, exc)
                    return SourceResult(self.name, "blocked", records,
                                        self.session.request_count, str(exc))
                except Exception as exc:  # noqa: BLE001 - log and stop this source
                    LOGGER.warning("%s: %s", self.name, exc)
                    return SourceResult(self.name, "error", records,
                                        self.session.request_count, str(exc))

                page_records = self.parse(response.text, url)
                if not page_records:
                    LOGGER.info("%s: no cards on %s (end of results or new markup)", self.name, url)
                    break
                for record in page_records:
                    key = (record.title.lower(), record.company.lower())
                    if key not in seen:
                        seen.add(key)
                        records.append(record)
                LOGGER.info("%s: %-22s page %d -> %d cards", self.name, keyword, page, len(page_records))
        return SourceResult(self.name, "ok", records, self.session.request_count, "")


class WuzzufScraper(BaseScraper):
    name = "wuzzuf"
    base_url = "https://wuzzuf.net"

    def search_url(self, keyword: str, page: int) -> str:
        params = {"q": keyword, "a": "Egypt"}
        if page > 1:
            params["p"] = page - 1
        return f"{self.base_url}/search/jobs/?{urlencode(params)}"

    def parse(self, html: str, page_url: str) -> List[JobRecord]:
        soup = BeautifulSoup(html, "html.parser")
        records: List[JobRecord] = []
        # Every result card links to /jobs/p/<id>/...
        for link in soup.select('a[href*="/jobs/p/"]'):
            title = link.get_text(" ", strip=True)
            if not title:
                continue
            card = link.find_parent("div") or link
            company_el = card.select_one('a[href*="/companies/"]')
            location_el = card.select_one('span[class*="location"], span.css-5wys0k')
            record = JobRecord(
                source=self.name,
                title=title,
                company=company_el.get_text(" ", strip=True) if company_el else "",
                location=location_el.get_text(" ", strip=True) if location_el else "",
                url=urljoin(page_url, link.get("href", "")),
            )
            records.append(record)
        return records


class BaytScraper(BaseScraper):
    name = "bayt"
    base_url = "https://www.bayt.com"

    def search_url(self, keyword: str, page: int) -> str:
        query = urlencode({"q": keyword})
        if page > 1:
            return f"{self.base_url}/en/egypt/jobs/?{query}&page={page}"
        return f"{self.base_url}/en/egypt/jobs/?{query}"

    def parse(self, html: str, page_url: str) -> List[JobRecord]:
        soup = BeautifulSoup(html, "html.parser")
        records: List[JobRecord] = []
        for card in soup.select("li[data-job-id], div.has-details"):
            title_el = card.select_one("h2 a, h2")
            if not title_el:
                continue
            company_el = card.select_one('[data-js-aid="company"] , .t-default b, b')
            location_el = card.select_one('[data-js-aid="location"], .t-mute')
            link = title_el.get("href") if title_el.name == "a" else None
            records.append(
                JobRecord(
                    source=self.name,
                    title=title_el.get_text(" ", strip=True),
                    company=company_el.get_text(" ", strip=True) if company_el else "",
                    location=location_el.get_text(" ", strip=True) if location_el else "",
                    url=urljoin(page_url, link) if link else page_url,
                )
            )
        return records


SCRAPERS = {"wuzzuf": WuzzufScraper, "bayt": BaytScraper}


def collect_live(
    sources: Optional[List[str]] = None,
    keywords: Optional[List[str]] = None,
    max_pages: int = config.MAX_PAGES_PER_KEYWORD,
    out_dir: Path = Path("data/raw/live"),
    log_path: Path = Path("reports/collection_log.json"),
) -> Dict:
    """Run every configured source once and write records + a collection log."""
    sources = sources or config.LIVE_SOURCES
    keywords = keywords or config.SEARCH_KEYWORDS
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    results: List[SourceResult] = []
    all_records: List[JobRecord] = []
    for source in sources:
        scraper_cls = SCRAPERS.get(source)
        if scraper_cls is None:
            LOGGER.warning("unknown source %s", source)
            continue
        LOGGER.info("collecting from %s", source)
        result = scraper_cls().collect(keywords, max_pages=max_pages)
        results.append(result)
        all_records.extend(result.records)

    payload = {
        "started_at": started,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "keywords": keywords,
        "sources": [result.as_dict() for result in results],
        "postings_collected": len(all_records),
        "policy": (
            "robots.txt checked before every request; 4s+ delay between requests; "
            "blocks are logged and never bypassed."
        ),
    }
    log_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if all_records:
        import pandas as pd

        frame = pd.DataFrame([record.as_dict() for record in all_records])
        frame.drop_duplicates(subset=["title", "company"], inplace=True)
        frame.to_csv(out_dir / "live_postings_raw.csv", index=False, encoding="utf-8")
        LOGGER.info("wrote %d live postings to %s", len(frame), out_dir / "live_postings_raw.csv")

    return payload


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Collect live postings from Egyptian job boards.")
    parser.add_argument("--sources", nargs="*", default=config.LIVE_SOURCES)
    parser.add_argument("--keywords", nargs="*", default=config.SEARCH_KEYWORDS)
    parser.add_argument("--max-pages", type=int, default=config.MAX_PAGES_PER_KEYWORD)
    args = parser.parse_args()
    summary = collect_live(args.sources, args.keywords, args.max_pages)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
