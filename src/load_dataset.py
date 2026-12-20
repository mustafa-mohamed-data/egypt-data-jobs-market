"""Fallback collection path: pull Egypt postings out of a public dataset.

Wuzzuf and Bayt both refuse automated access from many networks (see
``reports/collection_log.json``). Rather than fight a block, the pipeline can
work from a public, openly licensed dataset of job postings and filter it down
to Egypt. The download is streamed and only the Egypt rows are kept, so the
repository stays small.
"""

from __future__ import annotations

import ast
import csv
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import requests

from src import config
from src.extract import classify_role, normalise_skill_tags
from src.utils import get_logger

LOGGER = get_logger()

RAW_COLUMNS = [
    "job_title_short",
    "job_title",
    "job_location",
    "job_via",
    "job_schedule_type",
    "job_work_from_home",
    "job_posted_date",
    "job_country",
    "company_name",
    "job_skills",
]
# Every Nth qualifying posting worldwide is kept for the global baseline.
BASELINE_EVERY = 5


def download_dataset(cache_path: Path, url: str = config.PUBLIC_DATASET["url"]) -> Path:
    """Stream the public CSV to the local cache (skipped if it is already there)."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.exists() and cache_path.stat().st_size > 10_000_000:
        LOGGER.info("dataset already cached at %s", cache_path)
        return cache_path

    LOGGER.info("downloading %s", url)
    with requests.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        total = int(response.headers.get("content-length", 0))
        written = 0
        with cache_path.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1 << 20):
                handle.write(chunk)
                written += len(chunk)
                if total and written % (20 << 20) < (1 << 20):
                    LOGGER.info("  %.0f%% (%d MB)", 100 * written / total, written >> 20)
    LOGGER.info("cached %.1f MB at %s", cache_path.stat().st_size / 1e6, cache_path)
    return cache_path


def parse_skill_cell(value: str) -> List[str]:
    """Public datasets store skill lists as a Python-literal string."""
    if not isinstance(value, str) or not value.strip():
        return []
    try:
        parsed = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return []
    return [str(item) for item in parsed] if isinstance(parsed, (list, tuple, set)) else []


def extract_country_rows(
    csv_path: Path,
    country: str = config.PUBLIC_DATASET["country_filter"],
    out_path: Path = Path("data/raw/egypt_postings_raw.csv"),
    baseline_path: Path = Path("data/raw/global_skill_baseline.csv"),
    baseline_sample: Optional[int] = None,
    seed: int = 42,
) -> Dict[str, int]:
    """Filter the cached CSV to one country and build a global skill baseline."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    kept_frames = []
    baseline_total = 0
    baseline_skill_counts: Dict[tuple, int] = {}
    baseline_family_total: Dict[str, int] = {}
    baseline_seen: Dict[str, int] = {}
    rows_seen = 0

    reader = pd.read_csv(csv_path, usecols=RAW_COLUMNS, chunksize=150_000, low_memory=False)
    for chunk in reader:
        rows_seen += len(chunk)
        kept_frames.append(chunk[chunk["job_country"] == country])

        # Global baseline per role family. Only postings that carry at least one
        # recognised skill count towards the denominator, so the comparison with
        # Egypt (where we also divide by postings that list skills) is like for
        # like. Every 5th qualifying posting is sampled to keep the run quick.
        for record in chunk.itertuples(index=False):
            family = classify_role(record.job_title)
            if family not in config.CORE_ROLE_FAMILIES:
                continue
            baseline_seen[family] = baseline_seen.get(family, 0) + 1
            if baseline_seen[family] % BASELINE_EVERY != 0:
                continue
            skills = normalise_skill_tags(parse_skill_cell(record.job_skills))
            if not skills:
                continue
            baseline_total += 1
            baseline_family_total[family] = baseline_family_total.get(family, 0) + 1
            for skill in skills:
                key = (family, skill)
                baseline_skill_counts[key] = baseline_skill_counts.get(key, 0) + 1

    egypt = pd.concat(kept_frames, ignore_index=True)
    egypt.to_csv(out_path, index=False, encoding="utf-8")

    with baseline_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["role_family", "skill", "postings", "family_postings"])
        for (family, skill), count in sorted(
            baseline_skill_counts.items(), key=lambda item: (item[0][0], -item[1])
        ):
            writer.writerow([family, skill, count, baseline_family_total[family]])

    LOGGER.info("scanned %d rows, kept %d %s rows -> %s", rows_seen, len(egypt), country, out_path)
    LOGGER.info("global baseline: %d postings -> %s", baseline_total, baseline_path)
    return {"rows_scanned": rows_seen, "rows_kept": len(egypt), "baseline_postings": baseline_total}


if __name__ == "__main__":
    cache = Path("data/cache/data_jobs.csv")
    download_dataset(cache)
    print(extract_country_rows(cache))
