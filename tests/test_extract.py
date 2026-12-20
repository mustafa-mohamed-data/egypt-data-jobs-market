"""Unit tests for the extraction helpers. Run with: python -m pytest -q"""

from src.extract import (
    classify_role,
    classify_seniority,
    extract_city,
    extract_skills,
    normalise_skill_tags,
    parse_experience_years,
)


def test_extract_skills_finds_core_bi_stack():
    text = "Strong SQL and Power BI (DAX) skills; Python for automation; Snowflake a plus."
    skills = extract_skills(text)
    assert "SQL" in skills
    assert "Power BI" in skills
    assert "DAX" in skills
    assert "Python" in skills
    assert "Snowflake" in skills


def test_extract_skills_ignores_unrelated_text():
    assert extract_skills("Excellent communication and a friendly attitude.") == []


def test_normalise_skill_tags_maps_aliases():
    tags = ["sql", "power bi", "python", "statistics", "unknown-tool"]
    assert normalise_skill_tags(tags) == ["Power BI", "Python", "SQL", "Statistics"]


def test_classify_role():
    assert classify_role("Senior Data Analyst") == "Data Analyst"
    assert classify_role("BI Developer") == "BI Analyst"
    assert classify_role("Business Intelligence Analyst") == "BI Analyst"
    assert classify_role("Analytics Engineer") == "Analytics Engineer"
    assert classify_role("Data Engineer") == "Data Engineer"
    assert classify_role("Data Scientist") == "Data Scientist"
    assert classify_role("Quran Teacher") == "Other"


def test_classify_seniority():
    assert classify_seniority("Senior Data Analyst") == "Senior"
    assert classify_seniority("Junior BI Analyst") == "Junior"
    assert classify_seniority("Data Analyst") == "Mid"


def test_parse_experience_years():
    assert parse_experience_years("2-4 years of experience in analytics") == 2.0
    assert parse_experience_years("Minimum 3 years experience with SQL") == 3.0
    assert parse_experience_years("5+ years in data engineering") == 5.0
    assert parse_experience_years("Fresh graduate welcome") == 0.0
    assert parse_experience_years("Great team player") is None


def test_extract_city():
    assert extract_city("New Cairo, Egypt") == "New Cairo"
    assert extract_city("Cairo, Egypt") == "Cairo"
    assert extract_city("Remote") == "Remote"
