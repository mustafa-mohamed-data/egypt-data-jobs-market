"""Analysis + charts for the Egypt data-jobs dataset.

Every number quoted in ``reports/findings.md`` is produced here, so the report
can be regenerated from the cleaned data with one command.
"""

from __future__ import annotations

import itertools
from pathlib import Path
from typing import Dict, List

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import config
from src.utils import get_logger

LOGGER = get_logger()

FIG_DIR = Path("reports/figures")
REPORT_PATH = Path("reports/findings.md")

PRIMARY = "#1f4e79"
ACCENT = "#c55a11"
NEUTRAL = "#8faadc"
GRID = "#d9d9d9"

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "savefig.dpi": 150,
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.edgecolor": "#bfbfbf",
        "axes.labelcolor": "#333333",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.autolayout": True,
    }
)


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #


def skill_share(skills: pd.Series) -> pd.Series:
    """Share of postings that mention each skill (0-100)."""
    counter: Dict[str, int] = {}
    for row in skills:
        for skill in row:
            counter[skill] = counter.get(skill, 0) + 1
    total = max(len(skills), 1)
    series = pd.Series(counter).sort_values(ascending=False)
    return (series / total * 100).round(1)


def cooccurrence(skills: pd.Series, top: int = 12) -> pd.DataFrame:
    """Co-occurrence matrix (share of postings, 0-100) for the top N skills."""
    ranked = skill_share(skills).head(top).index.tolist()
    counts = {skill: 0 for skill in ranked}
    pairs = {tuple(sorted((a, b))): 0 for a, b in itertools.combinations(ranked, 2)}
    total = max(len(skills), 1)
    for row in skills:
        present = set(row) & set(ranked)
        for skill in present:
            counts[skill] += 1
        for pair in itertools.combinations(sorted(present), 2):
            if pair in pairs:
                pairs[pair] += 1
    matrix = pd.DataFrame(0.0, index=ranked, columns=ranked)
    for skill, value in counts.items():
        matrix.loc[skill, skill] = round(value / total * 100, 1)
    for (a, b), value in pairs.items():
        matrix.loc[a, b] = matrix.loc[b, a] = round(value / total * 100, 1)
    return matrix


def top_pairs(skills: pd.Series, top: int = 12, limit: int = 8) -> pd.DataFrame:
    matrix = cooccurrence(skills, top=top)
    rows = []
    for a, b in itertools.combinations(matrix.index, 2):
        rows.append({"pair": f"{a} + {b}", "share": matrix.loc[a, b]})
    pairs = pd.DataFrame(rows).sort_values("share", ascending=False).head(limit)
    return pairs[pairs["share"] > 0]


def build_metrics(frame: pd.DataFrame, baseline_path: Path) -> Dict:
    with_skills = frame[frame["skill_count"] > 0].copy()
    overall = skill_share(with_skills["skills"])

    junior_mask = with_skills["seniority"] != "Senior"
    senior_mask = with_skills["seniority"] == "Senior"
    junior = skill_share(with_skills.loc[junior_mask, "skills"])
    senior = skill_share(with_skills.loc[senior_mask, "skills"])

    role_skills = {}
    for family in config.CORE_ROLE_FAMILIES:
        subset = with_skills[with_skills["role_family"] == family]
        if len(subset) >= 20:
            role_skills[family] = skill_share(subset["skills"]).head(8)

    metrics: Dict = {
        "postings": len(frame),
        "postings_with_skills": len(with_skills),
        "skills_coverage": round(len(with_skills) / max(len(frame), 1) * 100, 1),
        "companies": frame["company"].nunique(),
        "date_min": frame["posted_date"].min(),
        "date_max": frame["posted_date"].max(),
        "remote_share": round(frame["work_from_home"].mean() * 100, 1),
        "role_mix": frame["role_family"].value_counts(),
        "seniority_mix": frame["seniority"].value_counts(),
        "city_mix": frame["city"].value_counts().head(8),
        "company_mix": frame["company"].value_counts().head(10),
        "source_mix": frame["source"].value_counts().head(6),
        "overall": overall,
        "junior": junior,
        "senior": senior,
        "role_skills": role_skills,
        "pairs": top_pairs(with_skills["skills"]),
        "monthly": frame.groupby("posted_month").size(),
        "median_skills": float(frame["skill_count"].median()),
        "mean_skills": round(float(frame["skill_count"].mean()), 1),
    }

    if baseline_path.exists():
        baseline = pd.read_csv(baseline_path)
        baseline["global_share"] = (
            baseline["postings"] / baseline["family_postings"].clip(lower=1) * 100
        ).round(1)

        # Compare inside one role family so the comparison is not driven by the
        # different role mix of the two markets.
        family = config.COMPARISON_FAMILY
        egypt_family = with_skills[with_skills["role_family"] == family]
        egypt_share = skill_share(egypt_family["skills"])
        global_family = baseline[baseline["role_family"] == family]
        merged = (
            pd.DataFrame({"skill": egypt_share.index, "egypt_share": egypt_share.values})
            .merge(global_family[["skill", "global_share"]], on="skill", how="left")
            .fillna({"global_share": 0.0})
        )
        merged["gap"] = (merged["egypt_share"] - merged["global_share"]).round(1)
        metrics["comparison"] = merged.sort_values("egypt_share", ascending=False)
        metrics["comparison_family"] = family
        metrics["comparison_family_postings"] = len(egypt_family)
        metrics["baseline_postings"] = int(
            global_family["family_postings"].max() if len(global_family) else 0
        )
    else:
        metrics["comparison"] = None
        metrics["comparison_family"] = config.COMPARISON_FAMILY
        metrics["comparison_family_postings"] = 0
        metrics["baseline_postings"] = 0

    return metrics


# --------------------------------------------------------------------------- #
# Charts
# --------------------------------------------------------------------------- #


def _save(fig: plt.Figure, name: str) -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    path = FIG_DIR / name
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    LOGGER.info("figure -> %s", path)
    return path


def plot_role_mix(metrics: Dict) -> Path:
    mix = metrics["role_mix"].sort_values()
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    bars = ax.barh(mix.index, mix.values, color=PRIMARY, height=0.62)
    for bar, value in zip(bars, mix.values):
        ax.text(value + max(mix.values) * 0.01, bar.get_y() + bar.get_height() / 2,
                f"{value:,}", va="center", fontsize=9, color="#333333")
    ax.set_xlabel("Postings")
    ax.set_title("Egypt data-role postings by family (2023)")
    ax.set_xlim(0, max(mix.values) * 1.12)
    ax.grid(axis="x", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    return _save(fig, "01_role_family_mix.png")


def plot_top_skills(metrics: Dict, top: int = 15) -> Path:
    overall = metrics["overall"].head(top).sort_values()
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    bars = ax.barh(overall.index, overall.values, color=ACCENT, height=0.68)
    for bar, value in zip(bars, overall.values):
        ax.text(value + 0.6, bar.get_y() + bar.get_height() / 2,
                f"{value:.1f}%", va="center", fontsize=9, color="#333333")
    ax.set_xlabel("% of postings that mention the skill")
    ax.set_title("Most requested skills in Egypt data roles")
    ax.set_xlim(0, max(overall.values) * 1.15)
    ax.grid(axis="x", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    return _save(fig, "02_top_skills.png")


def plot_junior_vs_senior(metrics: Dict, top: int = 10) -> Path:
    junior = metrics["junior"]
    senior = metrics["senior"]
    skills = junior.head(top).index.tolist()
    data = pd.DataFrame(
        {
            "Junior / mid-level": [junior.get(skill, 0.0) for skill in skills],
            "Senior": [senior.get(skill, 0.0) for skill in skills],
        },
        index=skills,
    ).iloc[::-1]

    fig, ax = plt.subplots(figsize=(7.8, 5.0))
    y = np.arange(len(data))
    height = 0.38
    ax.barh(y + height / 2, data["Junior / mid-level"], height, color=PRIMARY,
            label="Junior / mid-level")
    ax.barh(y - height / 2, data["Senior"], height, color=NEUTRAL, label="Senior")
    ax.set_yticks(y)
    ax.set_yticklabels(data.index)
    ax.set_xlabel("% of postings that mention the skill")
    ax.set_title("Skills: junior / mid-level postings vs senior postings")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="x", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    return _save(fig, "03_skills_junior_vs_senior.png")


def plot_cooccurrence(metrics: Dict) -> Path:
    matrix = cooccurrence(metrics["_skills"], top=12)
    fig, ax = plt.subplots(figsize=(7.6, 6.4))
    im = ax.imshow(matrix.values, cmap="Blues", vmin=0, vmax=matrix.values.max())
    ax.set_xticks(range(len(matrix)), matrix.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(matrix)), matrix.index)
    for i in range(len(matrix)):
        for j in range(len(matrix)):
            value = matrix.values[i, j]
            if i == j:
                continue
            ax.text(j, i, f"{value:.0f}", ha="center", va="center", fontsize=7,
                    color="white" if value > matrix.values.max() * 0.6 else "#333333")
    ax.set_title("Skill co-occurrence (% of postings mentioning both)")
    fig.colorbar(im, ax=ax, shrink=0.75, label="% of postings")
    return _save(fig, "04_skill_cooccurrence.png")


def plot_egypt_vs_global(metrics: Dict, top: int = 12) -> Path | None:
    comparison = metrics.get("comparison")
    if comparison is None:
        return None
    subset = comparison.head(top).sort_values("gap")
    fig, ax = plt.subplots(figsize=(7.8, 4.8))
    colors = [PRIMARY if gap >= 0 else ACCENT for gap in subset["gap"]]
    ax.barh(subset["skill"], subset["gap"], color=colors, height=0.62)
    ax.axvline(0, color="#7f7f7f", linewidth=0.9)
    for value, skill in zip(subset["gap"], subset["skill"]):
        offset = 0.7 if value >= 0 else -0.7
        label = f"{value:+.1f}" if value else "0.0"
        ax.text(value + offset, skill, label, va="center",
                ha="left" if value >= 0 else "right", fontsize=8.5, color="#333333")
    ax.set_xlim(subset["gap"].min() - 2.2, subset["gap"].max() + 2.2)
    ax.set_xlabel("Percentage points: Egypt share minus global share")
    ax.set_title(f"{metrics.get('comparison_family', 'Data Analyst')} skills: Egypt vs global")
    ax.grid(axis="x", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    return _save(fig, "05_egypt_vs_global.png")


def plot_monthly(metrics: Dict) -> Path:
    monthly = metrics["monthly"]
    fig, ax = plt.subplots(figsize=(7.8, 3.6))
    ax.plot(range(len(monthly)), monthly.values, marker="o", color=PRIMARY, linewidth=1.8)
    ax.fill_between(range(len(monthly)), monthly.values, color=NEUTRAL, alpha=0.35)
    ax.set_xticks(range(len(monthly)), [m[2:] for m in monthly.index], rotation=0, fontsize=8)
    ax.set_ylabel("Postings")
    ax.set_title("Egypt data-role postings per month (2023)")
    ax.grid(axis="y", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    return _save(fig, "06_postings_by_month.png")


def plot_skills_by_role(metrics: Dict, top: int = 7) -> Path | None:
    role_skills = metrics["role_skills"]
    if len(role_skills) < 2:
        return None
    families = list(role_skills)
    if len(families) > 4:
        sizes = metrics["role_mix"]
        families = sorted(families, key=lambda name: -sizes.get(name, 0))[:4]
    skills = list(metrics["overall"].head(14).index)
    skills = [skill for skill in skills if any(skill in role_skills[f] for f in families)][:top]

    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    width = 0.8 / len(families)
    x = np.arange(len(skills))
    palette = [PRIMARY, ACCENT, NEUTRAL, "#7f7f7f"]
    for i, family in enumerate(families):
        values = [role_skills[family].get(skill, 0.0) for skill in skills]
        ax.bar(x + i * width - 0.4 + width / 2, values, width, label=family, color=palette[i])
    ax.set_xticks(x, skills, rotation=20, ha="right")
    ax.set_ylabel("% of postings")
    ax.set_title("Top skills by role family")
    ax.legend(frameon=False, ncol=len(families), fontsize=8.5)
    ax.grid(axis="y", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    return _save(fig, "07_skills_by_role.png")


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #


def _md_table(frame: pd.DataFrame, index_name: str = "", value_name: str = "") -> str:
    value_name = value_name or str(frame.name or "value")
    header = f"| {index_name or frame.index.name or ''} | {value_name} |"
    lines = [header, "|---|---|"]
    for key, value in frame.items():
        lines.append(f"| {key} | {value} |")
    return "\n".join(lines)


def write_report(metrics: Dict, out_path: Path = REPORT_PATH) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines: List[str] = []
    add = lines.append

    add("# Findings - Egypt data & analytics job market\n")
    add(
        f"Generated from {metrics['postings']:,} cleaned postings "
        f"({metrics['date_min']:%b %Y} - {metrics['date_max']:%b %Y}). "
        f"{metrics['skills_coverage']}% of them list at least one skill.\n"
    )

    add("## 1. Role mix\n")
    mix = metrics["role_mix"]
    for family, count in mix.items():
        add(f"- **{family}**: {count:,} postings ({count / metrics['postings'] * 100:.1f}%)")
    add("")

    add("## 2. Most requested skills\n")
    add(_md_table(metrics["overall"].head(15).rename("share of postings (%)"), "skill"))
    add("")

    add("## 3. Junior / mid-level demand\n")
    add("Skills ranked by share of postings that are not senior-titled:\n")
    add(_md_table(metrics["junior"].head(12).rename("share of postings (%)"), "skill"))
    add("")

    add("## 4. Skills that come together\n")
    add(_md_table(metrics["pairs"].set_index("pair")["share"].rename("share (%)"), "skill pair"))
    add("")

    if metrics.get("comparison") is not None:
        add("## 5. Egypt vs global demand\n")
        add(
            f"Comparison held inside one role family (**{metrics['comparison_family']}**), "
            f"so it is not driven by the two markets having a different role mix. "
            f"Egypt: {metrics['comparison_family_postings']:,} postings; global baseline: "
            f"{metrics['baseline_postings']:,} postings from the same dataset.\n"
        )
        comparison = metrics["comparison"].head(12).set_index("skill")
        add(_md_table(comparison["gap"].rename("Egypt minus global (pp)"), "skill"))
        add("")

    add("## 6. Volume over time\n")
    monthly = metrics["monthly"]
    add(
        f"Median monthly volume: {monthly.median():.0f} postings. "
        f"Busiest month: {monthly.idxmax()} ({monthly.max():,}). "
        f"Quietest month: {monthly.idxmin()} ({monthly.min():,}).\n"
    )

    add("## 7. Companies and places\n")
    add(_md_table(metrics["company_mix"].rename("postings"), "company"))
    add("")
    add("Cities:\n")
    add(_md_table(metrics["city_mix"].rename("postings"), "city"))
    add("")
    add(f"- Postings advertising remote work: {metrics['remote_share']}%")
    add(f"- Median skills listed per posting: {metrics['median_skills']:.0f}")
    add(f"- Distinct companies: {metrics['companies']:,}")
    add("")
    add("Sources the postings were published on:\n")
    add(_md_table(metrics["source_mix"].rename("postings"), "source"))
    add("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    LOGGER.info("report -> %s", out_path)
    return out_path


def run(
    clean_path: Path = Path("data/processed/jobs_clean.csv"),
    baseline_path: Path = Path("data/raw/global_skill_baseline.csv"),
) -> Dict:
    frame = pd.read_csv(clean_path)
    frame["skills"] = frame["skills"].fillna("").map(
        lambda cell: [skill for skill in str(cell).split("|") if skill]
    )
    frame["posted_date"] = pd.to_datetime(frame["posted_date"], errors="coerce")

    metrics = build_metrics(frame, baseline_path)
    metrics["_skills"] = frame.loc[frame["skill_count"] > 0, "skills"]

    plot_role_mix(metrics)
    plot_top_skills(metrics)
    plot_junior_vs_senior(metrics)
    plot_cooccurrence(metrics)
    plot_egypt_vs_global(metrics)
    plot_monthly(metrics)
    plot_skills_by_role(metrics)
    write_report(metrics)
    return metrics


if __name__ == "__main__":
    run()
