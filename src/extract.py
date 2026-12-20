"""Field extraction: skills, experience, city, seniority, company type.

Two entry points feed the same canonical skill labels:

* ``extract_skills(text)`` - scans free text (a live job description) with the
  regex dictionary in :mod:`src.config`.
* ``normalise_skill_tags(tags)`` - maps the lower-case skill tags that public
  datasets ship with onto the same labels.

Both return sorted, de-duplicated lists so downstream code never cares which
path produced them.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Optional

from src import config

# Pre-compile once: ~70 skills x a few aliases each.
_COMPILED_SKILLS: List[tuple[str, List[re.Pattern[str]]]] = [
    (name, [re.compile(alias, re.IGNORECASE) for alias in aliases])
    for name, aliases in config.SKILL_DICTIONARY.items()
]

_COMPILED_ROLES = [(name, re.compile(pat, re.IGNORECASE)) for name, pat in config.ROLE_PATTERNS]
_COMPILED_SENIORITY = [(name, re.compile(pat, re.IGNORECASE)) for name, pat in config.SENIORITY_PATTERNS]

EGYPT_CITIES = [
    "Cairo", "Giza", "Alexandria", "Nasr City", "Maadi", "New Cairo", "6th of October",
    "Heliopolis", "Dokki", "Mohandessin", "Zamalek", "Smart Village", "Sheikh Zayed",
    "Port Said", "Suez", "Ismailia", "Mansoura", "Tanta", "Zagazig", "Assiut",
    "Aswan", "Luxor", "Fayoum", "Beni Suef", "Shibin El Kom", "Hurghada", "Damietta",
]

COMPANY_TYPE_PATTERNS = {
    "Multinational": r"\bmultinational\b|\bglobal\b|\binternational\b",
    "Bank / Financial": r"\bbank\b|\bfinancial\b|\bcapital\b|\binsurance\b",
    "Telecom": r"\btelecom|\bvodafone\b|\borange\b|\betisalat\b",
    "Consultancy": r"\bconsult|\badvisory\b|\bdeloitte\b|\bpwc\b|\bkpmg\b",
    "Tech / Software": r"\bsoftware\b|\btech\b|\bdigital\b|\bdata\b|\bcloud\b|\bsystems\b",
    "Agency": r"\bagency\b|\bmedia\b|\bmarketing\b",
    "Startup": r"\bstartup|\bstart-up\b",
}


def extract_skills(text: Optional[str]) -> List[str]:
    """Return canonical skill names found in free text."""
    if not text:
        return []
    found = set()
    for name, patterns in _COMPILED_SKILLS:
        if any(pattern.search(text) for pattern in patterns):
            found.add(name)
    return sorted(found)


def normalise_skill_tags(tags: Iterable[str]) -> List[str]:
    """Map raw dataset skill tags (lower-case) onto canonical labels."""
    found = set()
    for tag in tags:
        if not tag:
            continue
        key = str(tag).strip().lower()
        if key in config.RAW_SKILL_ALIASES:
            found.add(config.RAW_SKILL_ALIASES[key])
            continue
        for name, patterns in _COMPILED_SKILLS:
            if any(pattern.fullmatch(key) or pattern.match(key) for pattern in patterns):
                found.add(name)
                break
    return sorted(found)


def classify_role(title: str) -> str:
    """Map a job title onto one of the configured role families."""
    if not isinstance(title, str) or not title.strip():
        return "Other"
    for name, pattern in _COMPILED_ROLES:
        if pattern.search(title):
            return name
    return "Other"


def classify_seniority(title: str) -> str:
    """Senior / Junior / Mid, inferred from the title."""
    if not isinstance(title, str) or not title.strip():
        return "Unspecified"
    for name, pattern in _COMPILED_SENIORITY:
        if pattern.search(title):
            return name
    return "Mid"


_EXP_PATTERNS = [
    re.compile(r"(\d{1,2})\s*(?:\+|plus)?\s*(?:-|to|–)\s*(\d{1,2})\s*(?:\+)?\s*(?:years?|yrs?)", re.I),
    re.compile(r"(\d{1,2})\s*\+\s*(?:years?|yrs?)", re.I),
    re.compile(r"(?:minimum|at least|min\.?)\s*(?:of\s*)?(\d{1,2})\s*(?:years?|yrs?)", re.I),
    re.compile(r"(\d{1,2})\s*(?:years?|yrs?)\s*(?:of\s*)?(?:experience|exp)", re.I),
    re.compile(r"(?:experience|exp)\s*:?\s*(\d{1,2})\s*(?:years?|yrs?)", re.I),
]


def parse_experience_years(text: Optional[str]) -> Optional[float]:
    """Return the minimum years of experience a posting asks for, if stated."""
    if not text:
        return None
    lowered = text.lower()
    for pattern in _EXP_PATTERNS:
        match = pattern.search(lowered)
        if match:
            try:
                return float(match.group(1))
            except (TypeError, ValueError):
                continue
    if re.search(r"\bfresh\s+grad|\bno\s+experience|\bentry[- ]level\b", lowered):
        return 0.0
    return None


def extract_city(location: Optional[str]) -> Optional[str]:
    """Pull a known Egyptian city out of a free-form location string."""
    if not location:
        return None
    # Longest name first so "New Cairo" wins over "Cairo".
    for city in sorted(EGYPT_CITIES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(city)}\b", location, re.IGNORECASE):
            return city
    first = re.split(r"[,/|-]", location)[0].strip()
    return first or None


def classify_company_type(company: Optional[str]) -> str:
    """Rough company-type label from the company name (documented limitation)."""
    if not company:
        return "Unknown"
    for label, pattern in COMPANY_TYPE_PATTERNS.items():
        if re.search(pattern, company, re.IGNORECASE):
            return label
    return "Other"
