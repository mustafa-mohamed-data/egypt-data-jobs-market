"""Cleaning and normalisation: raw postings -> analysis-ready table.

The cleaner accepts either path the pipeline can produce:

* the public dataset extract (``data/raw/egypt_postings_raw.csv``), and
* live scraped records (``data/raw/live/live_postings_raw.csv``).

Both end up in the same schema, so ``analyze.py`` never needs to know where the
data came from.
"""

from __future__ import annotations

from pathlib import Path
from typing import List

import pandas as pd

from src import config
from src.extract import (
    classify_company_type,
    classify_role,
    classify_seniority,
    extract_city,
    extract_skills,
    normalise_skill_tags,
    parse_experience_years,
)
from src.load_dataset import parse_skill_cell
from src.utils import get_logger

LOGGER = get_logger()

CLEAN_COLUMNS = [
    "job_id",
    "title",
    "role_family",
    "seniority",
    "company",
    "company_type",
    "location",
    "city",
    "work_from_home",
    "schedule_type",
    "source",
    "posted_date",
    "posted_month",
    "min_experience_years",
    "skills",
    "skill_count",
]


def _explode_skills(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for job_id, skills in zip(frame["job_id"], frame["skills"]):
        for skill in skills:
            rows.append({"job_id": job_id, "skill": skill})
    return pd.DataFrame(rows, columns=["job_id", "skill"])


def clean_dataset(raw_path: Path) -> pd.DataFrame:
    """Clean the public-dataset extract."""
    raw = pd.read_csv(raw_path)
    LOGGER.info("cleaning %d raw dataset rows", len(raw))

    frame = pd.DataFrame(
        {
            "job_id": [f"DS-{i:05d}" for i in range(len(raw))],
            "title": raw["job_title"].astype(str).str.strip(),
            "company": raw["company_name"].astype(str).str.strip(),
            "location": raw["job_location"].astype(str).str.strip(),
            "work_from_home": raw["job_work_from_home"].astype(str).str.lower().eq("true"),
            "schedule_type": raw["job_schedule_type"].fillna("Unspecified").astype(str),
            "source": raw["job_via"].fillna("unknown").astype(str),
            "posted_date": pd.to_datetime(raw["job_posted_date"], errors="coerce"),
        }
    )

    frame["skills"] = [
        normalise_skill_tags(parse_skill_cell(cell)) for cell in raw["job_skills"]
    ]
    frame["role_family"] = frame["title"].map(classify_role)
    frame["seniority"] = frame["title"].map(classify_seniority)
    frame["company_type"] = frame["company"].map(classify_company_type)
    frame["city"] = frame["location"].map(extract_city)
    frame["min_experience_years"] = frame["title"].map(parse_experience_years)

    return _finalise(frame)


def clean_live(raw_path: Path) -> pd.DataFrame:
    """Clean records produced by ``src.scraper``."""
    raw = pd.read_csv(raw_path).fillna("")
    LOGGER.info("cleaning %d live postings", len(raw))

    frame = pd.DataFrame(
        {
            "job_id": [f"LV-{i:05d}" for i in range(len(raw))],
            "title": raw["title"].astype(str).str.strip(),
            "company": raw["company"].astype(str).str.strip(),
            "location": raw["location"].astype(str).str.strip(),
            "work_from_home": raw["location"].astype(str).str.contains("remote", case=False),
            "schedule_type": "Unspecified",
            "source": raw["source"].astype(str),
            "posted_date": pd.to_datetime(raw.get("posted_date"), errors="coerce"),
        }
    )

    descriptions: List[str] = [
        f"{row.title} {row.description}" for row in raw.itertuples(index=False)
    ]
    frame["skills"] = [extract_skills(text) for text in descriptions]
    frame["role_family"] = frame["title"].map(classify_role)
    frame["seniority"] = frame["title"].map(classify_seniority)
    frame["company_type"] = frame["company"].map(classify_company_type)
    frame["city"] = frame["location"].map(extract_city)
    frame["min_experience_years"] = [
        parse_experience_years(text) for text in descriptions
    ]

    return _finalise(frame)


def _finalise(frame: pd.DataFrame) -> pd.DataFrame:
    """Shared post-processing: scope filter, de-duplication, derived columns."""
    frame["posted_date"] = pd.to_datetime(frame["posted_date"], errors="coerce")
    frame["posted_month"] = frame["posted_date"].dt.to_period("M").astype(str)
    frame["skill_count"] = frame["skills"].map(len)

    # De-duplicate the same advert posted under slightly different rows.
    before = len(frame)
    frame = frame.drop_duplicates(subset=["title", "company", "posted_date"]).copy()
    if len(frame) != before:
        LOGGER.info("dropped %d duplicate postings", before - len(frame))

    # Scope: keep the data / analytics role families the project is about.
    frame = frame[frame["role_family"].isin(config.CORE_ROLE_FAMILIES)].copy()
    LOGGER.info("%d postings left after the role-family filter", len(frame))

    frame = frame.sort_values("posted_date").reset_index(drop=True)
    return frame[CLEAN_COLUMNS]


def save(frame: pd.DataFrame, out_path: Path = Path("data/processed/jobs_clean.csv")) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    to_write = frame.copy()
    # Store skills as a pipe-separated string so the CSV stays readable.
    to_write["skills"] = to_write["skills"].map(lambda skills: "|".join(skills))
    to_write.to_csv(out_path, index=False, encoding="utf-8")
    skills = _explode_skills(frame)
    skills.to_csv(out_path.parent / "job_skills.csv", index=False, encoding="utf-8")
    LOGGER.info("wrote %s (%d rows) and %d skill rows", out_path, len(frame), len(skills))
    return out_path


if __name__ == "__main__":
    cleaned = clean_dataset(Path("data/raw/egypt_postings_raw.csv"))
    save(cleaned)
