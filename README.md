# Egypt Data & Analytics Job Market — Skills Demand Analysis

A Python pipeline that collects data/analytics job postings for Egypt, cleans them into an
analysis-ready table, extracts the skills each posting asks for, and answers one question:
**what does the Egyptian market actually want from a data person?**

Built as a portfolio project: scraping, cleaning, feature extraction, analysis and charts, all
reproducible from one command.

![Most requested skills](reports/figures/02_top_skills.png)

---

## Key findings (2023 snapshot, 1,664 postings)

| # | Finding | Number |
|---|---|---|
| 1 | Python and SQL are effectively mandatory | **68.0%** and **65.3%** of postings |
| 2 | The market is engineering-heavy, not dashboard-heavy | Data Engineer **35.3%**, Data Scientist **28.9%**, Data Analyst **27.5%**, BI Analyst **6.4%** |
| 3 | The junior-friendly core stack is Python + SQL + one BI tool | Python **67.7%**, SQL **61.4%**, Tableau **28.0%**, Excel **24.3%**, Power BI **23.1%** in non-senior postings |
| 4 | Egypt over-indexes on Power BI and Python inside Data Analyst roles | **+10.9pp** Power BI, **+8.9pp** Python vs the global market for the same role |
| 5 | Hiring is concentrated in Cairo and in a few large employers | Cairo **723** postings; Vodafone **59**, IBM **24**, Henkel **23** |

Full numbers, tables and caveats: [`reports/findings.md`](reports/findings.md).

---

## Figures

| | |
|---|---|
| ![Role mix](reports/figures/01_role_family_mix.png) | ![Skills by role](reports/figures/07_skills_by_role.png) |
| ![Junior vs senior](reports/figures/03_skills_junior_vs_senior.png) | ![Egypt vs global](reports/figures/05_egypt_vs_global.png) |
| ![Co-occurrence](reports/figures/04_skill_cooccurrence.png) | ![Monthly volume](reports/figures/06_postings_by_month.png) |

---

## How the data was collected

The project ships **two collection paths** and documents exactly what each one produced.

### 1. Live scrapers (Wuzzuf, Bayt) — code included, blocked at collection time

`src/scraper.py` implements polite scrapers for the two largest Egyptian job boards:

* `robots.txt` is fetched first and **every URL is checked before it is requested**;
* requests are spaced by 4s + jitter, retried with exponential backoff, and identify the crawler
  honestly in the User-Agent;
* a block is **never worked around**: HTTP 401/403/429/503 or a Cloudflare/captcha interstitial
  raises `BlockedError`, which is written to `reports/collection_log.json` and ends that source.

What actually happened on the collection date (2026-12-20):

| Source | robots.txt | Result |
|---|---|---|
| Wuzzuf | served, `User-agent: * → Allow: /` | search request returned **HTTP 403 (Cloudflare "Just a moment…")** → skipped |
| Bayt | **HTTP 403** (Cloudflare) | could not verify crawl permission → skipped without requesting any page |

The log is committed: [`reports/collection_log.json`](reports/collection_log.json).

### 2. Public dataset fallback — what the analysis runs on

Because both boards refused automated access, the pipeline falls back to an open dataset of job
postings and filters it to Egypt:

* **Dataset:** [`lukebarousse/data_jobs`](https://huggingface.co/datasets/lukebarousse/data_jobs) —
  785,741 postings collected in 2023, Apache-2.0.
* **Egypt subset:** **2,932 postings**, of which **1,664** are data/analytics roles after the
  scope filter (Data Analyst, BI Analyst, Data Engineer, Analytics Engineer, Data Scientist).
* **Skills coverage:** 76.8% of those postings list at least one recognised skill (median 3 skills
  per posting).

The same cleaner and the same skill dictionary handle both paths, so swapping the input source
does not change anything downstream.

---

## Pipeline

```
                    ┌─────────────────────┐
  live scrape  ───► │ src/scraper.py      │──► data/raw/live/*.csv ──┐
  (robots-aware)    │ Wuzzuf · Bayt       │   + collection_log.json  │
                    └─────────────────────┘                          │
                                                                     ▼
                    ┌─────────────────────┐              ┌────────────────────┐
  public dataset ─► │ src/load_dataset.py │─────────────►│ src/clean.py       │
  (Hugging Face)    │ filter + baseline   │              │ normalise + extract│
                    └─────────────────────┘              └─────────┬──────────┘
                                                                   ▼
                                                         data/processed/jobs_clean.csv
                                                                   ▼
                                                         ┌────────────────────┐
                                                         │ src/analyze.py     │
                                                         │ metrics + charts   │
                                                         └─────────┬──────────┘
                                                                   ▼
                                                    reports/findings.md + figures/*.png
```

### Repository layout

```
.
├── run_pipeline.py            # one command: collect → clean → analyse
├── src/
│   ├── config.py              # keywords, role families, 70-skill dictionary, sources
│   ├── utils.py               # polite HTTP session, robots.txt gate, block detection
│   ├── scraper.py             # Wuzzuf + Bayt adapters
│   ├── load_dataset.py        # public dataset download + Egypt filter + global baseline
│   ├── extract.py             # skills / experience / city / seniority / company type
│   ├── clean.py               # raw → analysis-ready table
│   └── analyze.py             # metrics, charts, findings.md
├── tests/test_extract.py      # unit tests for the extraction rules
├── data/
│   ├── raw/                   # Egypt extract + global skill baseline (committed)
│   └── processed/             # jobs_clean.csv + job_skills.csv (committed)
├── reports/
│   ├── findings.md            # generated report
│   ├── collection_log.json    # what the live scrapers actually got
│   └── figures/*.png
└── ملخص-المشروع.md             # Arabic summary of the whole project
```

---

## How to run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python run_pipeline.py                 # dataset path: download (231 MB, cached) → clean → analyse
python run_pipeline.py --skip-download # reuse the cached dataset
python run_pipeline.py --live          # try the live scrapers first, fall back if blocked
python -m src.scraper                  # only run the scrapers and write the collection log
python -m pytest -q                    # unit tests
```

Everything is deterministic: the Egypt extract, the global baseline and every number in
`reports/findings.md` are regenerated from the cached dataset.

---

## Method notes

**Skill extraction.** `src/extract.py` scans text with a 70-entry dictionary (`config.SKILL_DICTIONARY`)
of regex aliases — e.g. `T-SQL`, `tsql` and `ansi sql` all normalise to `SQL`; `power bi`, `pbi` to
`Power BI`; `sklearn` to `scikit-learn`. The dataset ships lower-case skill tags, which go through the
same canonical labels via `RAW_SKILL_ALIASES`, so a live description and a dataset tag produce the
same output. Unit tests cover the dictionary, role classification and experience parsing.

**Role families.** Titles are mapped to five families with ordered regex rules (Analytics Engineer →
Data Engineer → BI Analyst → Data Scientist → Data Analyst). Everything else (software engineer,
cloud engineer, business analyst) is dropped so the market numbers are about data roles only.

**Denominators.** Skill shares are computed over postings that list at least one recognised skill
(1,278 of 1,664), not over all postings — stated in every table in `findings.md`.

**Egypt vs global.** Comparing raw shares across markets would mostly measure a different role mix.
The comparison is therefore held inside a single role family (**Data Analyst**: 315 Egypt postings vs
26,813 global postings from the same dataset, every 5th posting sampled), and reported as a
percentage-point gap.

**De-duplication.** Postings are de-duplicated on (title, company, posted date) — 6 duplicates removed.

---

## Limitations (read these before quoting a number)

1. **The dataset is a 2023 snapshot**, not today's market. The scrapers exist precisely so the same
   analysis can be re-run on fresh data; they were blocked on the collection date.
2. **Skills are pre-tagged in the dataset**, so the analysis inherits its extraction. The dictionary
   normalises and groups them, it does not re-read full descriptions here.
3. **Salary is unusable**: only 20 of 2,932 Egypt postings carry a salary figure, so no pay analysis
   is reported.
4. **Seniority comes from the title** (`Senior`, `Junior`, `Mid`), not from years of experience.
   `parse_experience_years()` exists and is tested, but the dataset has no description text to run it on.
5. **Company type is a heuristic** based on the company name, and is kept out of the headline findings.
6. **`job_country = Egypt` is the dataset's own field**; it includes remote postings listed for Egypt.
   Only 6.6% of postings advertise remote work.
7. Wuzzuf and Bayt blocks mean **no live Egyptian board data is included**. Nothing here was obtained
   by circumventing a block.

## What I would do next

* Re-run `--live` from a normal residential connection, or apply for the boards' partner/API access.
* Add job descriptions to the live path so skills come from text rather than tags, and use
  `parse_experience_years()` on them.
* Track the same metrics monthly to turn the snapshot into a trend.
* Add a salary dimension once a source with salary coverage is available.

---

## Data attribution

Posting data: `lukebarousse/data_jobs` (Hugging Face, Apache-2.0), 2023 collection.
Wuzzuf and Bayt are referenced only as scrape targets; no data from them is redistributed here.
Code: MIT (see `LICENSE`).
