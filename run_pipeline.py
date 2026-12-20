"""End-to-end pipeline: collect -> clean -> analyze.

Examples
--------
    python run_pipeline.py                 # dataset path (default)
    python run_pipeline.py --live          # try the live scrapers first
    python run_pipeline.py --skip-download # reuse the cached dataset
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src import analyze, clean, config, load_dataset, scraper
from src.utils import get_logger

LOGGER = get_logger()

RAW_DIR = Path("data/raw")
PROCESSED = Path("data/processed/jobs_clean.csv")
CACHE = Path("data/cache/data_jobs.csv")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="try the live scrapers first")
    parser.add_argument("--skip-download", action="store_true", help="reuse the cached dataset")
    parser.add_argument("--skip-live", action="store_true", help="skip live collection entirely")
    args = parser.parse_args()

    frame = None

    if args.live and not args.skip_live:
        LOGGER.info("step 1/3: live collection")
        summary = scraper.collect_live()
        LOGGER.info("live collection summary: %s", json.dumps(summary["sources"], indent=2))
        live_path = RAW_DIR / "live" / "live_postings_raw.csv"
        if summary["postings_collected"] and live_path.exists():
            frame = clean.clean_live(live_path)
            LOGGER.info("using %d live postings", len(frame))

    if frame is None or frame.empty:
        LOGGER.info("step 1/3: public dataset fallback")
        if not args.skip_download:
            load_dataset.download_dataset(CACHE)
        load_dataset.extract_country_rows(CACHE)
        frame = clean.clean_dataset(RAW_DIR / "egypt_postings_raw.csv")

    LOGGER.info("step 2/3: cleaning")
    clean.save(frame, PROCESSED)

    LOGGER.info("step 3/3: analysis")
    metrics = analyze.run(PROCESSED, RAW_DIR / "global_skill_baseline.csv")

    print("\nDone.")
    print(f"  postings analysed : {metrics['postings']:,}")
    print(f"  distinct companies: {metrics['companies']:,}")
    print(f"  skills coverage   : {metrics['skills_coverage']}%")
    print("  top 5 skills      : " + ", ".join(
        f"{skill} ({share}%)" for skill, share in metrics["overall"].head(5).items()
    ))
    print("  report            : reports/findings.md")
    print("  figures           : reports/figures/")


if __name__ == "__main__":
    main()
