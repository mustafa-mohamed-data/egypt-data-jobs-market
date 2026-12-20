"""Shared helpers: logging, polite HTTP session, and a robots.txt gate."""

from __future__ import annotations

import logging
import random
import time
import urllib.robotparser
from dataclasses import dataclass
from typing import Optional

import requests

from src import config

LOGGER_NAME = "egypt_data_jobs"


def get_logger(name: str = LOGGER_NAME) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%H:%M:%S")
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


class BlockedError(RuntimeError):
    """Raised when a site refuses automated access.

    We never try to work around this: the caller logs the block and moves on to
    a different source.
    """

    def __init__(self, source: str, status: Optional[int], reason: str) -> None:
        super().__init__(f"{source} blocked the request (status={status}): {reason}")
        self.source = source
        self.status = status
        self.reason = reason


BLOCK_MARKERS = (
    "just a moment",
    "attention required",
    "cf-browser-verification",
    "captcha",
    "access denied",
    "enable javascript and cookies",
)


@dataclass
class RobotsGate:
    """Answers 'may I fetch this URL?' using the site's own robots.txt.

    ``status`` records what actually happened, so the collection log can tell
    "the site forbids this URL" apart from "the site would not even serve
    robots.txt". Both end in a skip: we never crawl a site we cannot verify.
    """

    base_url: str
    user_agent: str = config.USER_AGENT

    def __post_init__(self) -> None:
        self._parser = urllib.robotparser.RobotFileParser()
        self._loaded = False
        self.status = "unchecked"
        self.reason = ""

    def _load(self) -> None:
        if self._loaded:
            return
        robots_url = self.base_url.rstrip("/") + "/robots.txt"
        try:
            response = requests.get(
                robots_url,
                headers={"User-Agent": self.user_agent},
                timeout=config.REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            self.status = "unreachable"
            self.reason = f"robots.txt unreachable ({exc})"
            self._parser.disallow_all = True
            self._loaded = True
            return

        if response.status_code == 200:
            self._parser.parse(response.text.splitlines())
            self.status = "loaded"
            self.reason = "robots.txt loaded"
        else:
            self.status = f"http_{response.status_code}"
            self.reason = f"robots.txt returned HTTP {response.status_code}"
            self._parser.disallow_all = True
        self._loaded = True

    def allowed(self, url: str) -> bool:
        self._load()
        if self._parser.disallow_all:
            return False
        try:
            return self._parser.can_fetch(self.user_agent, url)
        except Exception:
            return False

    def crawl_delay(self) -> Optional[float]:
        self._load()
        try:
            delay = self._parser.crawl_delay(self.user_agent)
        except Exception:
            delay = None
        return float(delay) if delay else None


class PoliteSession:
    """requests session that sleeps between calls and retries with backoff."""

    def __init__(
        self,
        source: str,
        delay: float = config.REQUEST_DELAY_SECONDS,
        jitter: float = config.REQUEST_JITTER_SECONDS,
        max_retries: int = config.MAX_RETRIES,
    ) -> None:
        self.source = source
        self.delay = delay
        self.jitter = jitter
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": config.USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9",
            }
        )
        self._last_request_at = 0.0
        self.request_count = 0

    def _wait(self) -> None:
        elapsed = time.time() - self._last_request_at
        pause = self.delay + random.uniform(0, self.jitter) - elapsed
        if pause > 0:
            time.sleep(pause)

    def get(self, url: str) -> requests.Response:
        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            self._wait()
            try:
                response = self.session.get(url, timeout=config.REQUEST_TIMEOUT_SECONDS)
                self._last_request_at = time.time()
                self.request_count += 1
                if response.status_code in (401, 403, 429, 503):
                    body = response.text[:2000].lower()
                    marker = next((m for m in BLOCK_MARKERS if m in body), None)
                    raise BlockedError(
                        self.source,
                        response.status_code,
                        marker or "request rejected",
                    )
                response.raise_for_status()
                return response
            except BlockedError:
                raise
            except requests.RequestException as exc:
                last_error = exc
                get_logger().warning(
                    "%s: attempt %d/%d failed (%s)", self.source, attempt, self.max_retries, exc
                )
                time.sleep(2 ** attempt)
        raise RuntimeError(f"{self.source}: giving up after {self.max_retries} attempts: {last_error}")
