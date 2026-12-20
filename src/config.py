"""Project configuration: role families, skill dictionary, and collection settings.

Everything a reviewer might want to tune lives here so the pipeline modules stay
free of hard-coded strings.
"""

from __future__ import annotations

# --------------------------------------------------------------------------- #
# Collection settings
# --------------------------------------------------------------------------- #

# Search terms used when collecting live postings from a job board.
SEARCH_KEYWORDS = [
    "data analyst",
    "business intelligence",
    "bi analyst",
    "data engineer",
    "analytics engineer",
    "power bi",
    "data scientist",
]

# Be polite: one request every N seconds (plus jitter) and never more than
# MAX_PAGES_PER_KEYWORD result pages per keyword.
REQUEST_DELAY_SECONDS = 4.0
REQUEST_JITTER_SECONDS = 1.5
MAX_PAGES_PER_KEYWORD = 3
REQUEST_TIMEOUT_SECONDS = 25
MAX_RETRIES = 3

# Identify the crawler honestly. Keep the contact URL in sync with the repo.
USER_AGENT = (
    "egypt-data-jobs-research/1.0 "
    "(+https://github.com/mustafa-mohamed-51151b252/egypt-data-jobs-market; educational project)"
)

# --------------------------------------------------------------------------- #
# Role families
# --------------------------------------------------------------------------- #

# Ordered: the first pattern that matches the job title wins.
ROLE_PATTERNS = [
    ("Analytics Engineer", r"analytics?\s+engineer|bi\s+engineer|etl\s+developer"),
    ("Data Engineer", r"data\s+engineer|big\s+data|database\s+developer|dwh|warehouse\s+developer"),
    ("BI Analyst", r"business\s+intelligence|\bbi\b|power\s*bi|tableau\s+developer|reporting\s+analyst"),
    ("Data Scientist", r"data\s+scientist|machine\s+learning|ml\s+engineer|ai\s+engineer"),
    ("Data Analyst", r"data\s+analyst|analytics\s+analyst|data\s+specialist|bi\s+developer"),
    ("Business Analyst", r"business\s+analyst|product\s+analyst|functional\s+analyst"),
]

# Families kept for the market analysis (others are dropped as out of scope).
CORE_ROLE_FAMILIES = [
    "Data Analyst",
    "BI Analyst",
    "Data Engineer",
    "Analytics Engineer",
    "Data Scientist",
]

SENIORITY_PATTERNS = [
    ("Senior", r"\bsenior\b|\bsr\.?\b|\blead\b|\bprincipal\b|\bstaff\b|\bhead\b|\bdirector\b|\bmanager\b"),
    ("Junior", r"\bjunior\b|\bjr\.?\b|\bentry\b|\bgraduate\b|\bintern\b|\btrainee\b|\bfresh\b"),
]

# --------------------------------------------------------------------------- #
# Skill dictionary
# --------------------------------------------------------------------------- #
# canonical name -> regex aliases. Order inside the list does not matter; the
# extractor scans description text and normalises raw skill tags with the same
# dictionary, so both paths produce identical labels.

SKILL_DICTIONARY: dict[str, list[str]] = {
    # languages / query
    "SQL": [r"\bsql\b", r"\bt-sql\b", r"\btsql\b", r"\bpl/sql\b", r"\bansi sql\b"],
    "Python": [r"\bpython\b"],
    "R": [r"\br\b(?=\s*(?:,|/|&|and|programming|language))", r"\brstudio\b", r"\br\s+programming\b"],
    "VBA": [r"\bvba\b", r"\bmacros?\b"],
    "SAS": [r"\bsas\b"],
    "SPSS": [r"\bspss\b"],
    "MATLAB": [r"\bmatlab\b"],
    # BI / visualisation tools
    "Power BI": [r"\bpower\s*bi\b", r"\bpbi\b"],
    "Tableau": [r"\btableau\b"],
    "Looker": [r"\blooker\b", r"\blooker\s+studio\b"],
    "Qlik": [r"\bqlik(?:view|sense)?\b"],
    "Excel": [r"\bexcel\b", r"\bspreadsheets?\b", r"\bpower\s+query\b"],
    "Google Sheets": [r"\bgoogle\s+sheets?\b"],
    "Data Studio": [r"\bdata\s+studio\b", r"\blooker\s+studio\b"],
    "DAX": [r"\bdax\b"],
    "Power Query": [r"\bpower\s+query\b"],
    # data engineering
    "ETL": [r"\betl\b", r"\belt\b", r"\bextract[,\s]+transform"],
    "dbt": [r"\bdbt\b"],
    "Airflow": [r"\bairflow\b"],
    "SSIS": [r"\bssis\b"],
    "SSAS": [r"\bssas\b"],
    "SSRS": [r"\bssrs\b"],
    "Informatica": [r"\binformatica\b"],
    "Talend": [r"\btalend\b"],
    "DataStage": [r"\bdatastage\b"],
    "Azure Data Factory": [r"\bazure\s+data\s+factory\b", r"\badf\b"],
    "Kafka": [r"\bkafka\b"],
    "Spark": [r"\bspark\b", r"\bpyspark\b"],
    "Hadoop": [r"\bhadoop\b", r"\bhive\b"],
    "Databricks": [r"\bdatabricks\b"],
    "Snowflake": [r"\bsnowflake\b"],
    "BigQuery": [r"\bbigquery\b"],
    "Redshift": [r"\bredshift\b"],
    "Data Modeling": [r"\bdata\s+model(?:ing|ling)?\b", r"\bdimensional\s+model"],
    "Data Warehousing": [r"\bdata\s+warehous", r"\bdwh\b", r"\bstar\s+schema\b", r"\bkimball\b"],
    # databases
    "SQL Server": [r"\bsql\s+server\b", r"\bmssql\b"],
    "Oracle": [r"\boracle\b"],
    "PostgreSQL": [r"\bpostgres(?:ql)?\b"],
    "MySQL": [r"\bmysql\b"],
    "MongoDB": [r"\bmongo(?:db)?\b"],
    # analytics practice
    "Statistics": [r"\bstatistic", r"\bregression\b", r"\bhypothesis\s+test"],
    "A/B Testing": [r"\ba/?b\s+test", r"\bexperimentation\b"],
    "Data Visualization": [r"\bdata\s+visuali[sz]", r"\bdashboard"],
    "Data Cleaning": [r"\bdata\s+clean", r"\bdata\s+quality\b", r"\bdata\s+wrangl"],
    "Reporting": [r"\breporting\b", r"\bkpi\b"],
    "Business Intelligence": [r"\bbusiness\s+intelligence\b"],
    # ML / python stack
    "Machine Learning": [r"\bmachine\s+learning\b", r"\bml\b(?!\s*l/)", r"\bpredictive\s+model"],
    "scikit-learn": [r"\bscikit[-\s]?learn\b", r"\bsklearn\b"],
    "pandas": [r"\bpandas\b"],
    "NumPy": [r"\bnumpy\b"],
    "TensorFlow": [r"\btensorflow\b"],
    "PyTorch": [r"\bpytorch\b"],
    "NLP": [r"\bnlp\b", r"\bnatural\s+language"],
    "Deep Learning": [r"\bdeep\s+learning\b", r"\bneural\s+net"],
    # cloud / ops
    "AWS": [r"\baws\b", r"\bamazon\s+web\s+services\b"],
    "Azure": [r"\bazure\b"],
    "GCP": [r"\bgcp\b", r"\bgoogle\s+cloud\b", r"\bbigquery\b"],
    "Docker": [r"\bdocker\b", r"\bcontainer"],
    "Git": [r"\bgit\b", r"\bgithub\b", r"\bgitlab\b", r"\bversion\s+control\b"],
    "Linux": [r"\blinux\b", r"\bbash\b", r"\bshell\s+script"],
    "Jira": [r"\bjira\b", r"\bagile\b", r"\bscrum\b"],
}

# Raw skill tags in public datasets are lower-case and often abbreviated; this
# maps the ones we care about onto the canonical labels above.
RAW_SKILL_ALIASES: dict[str, str] = {
    "sql": "SQL",
    "nosql": "MongoDB",
    "python": "Python",
    "r": "R",
    "excel": "Excel",
    "power bi": "Power BI",
    "tableau": "Tableau",
    "looker": "Looker",
    "qlik": "Qlik",
    "sas": "SAS",
    "spss": "SPSS",
    "matlab": "MATLAB",
    "spark": "Spark",
    "pyspark": "Spark",
    "hadoop": "Hadoop",
    "airflow": "Airflow",
    "kafka": "Kafka",
    "databricks": "Databricks",
    "snowflake": "Snowflake",
    "bigquery": "BigQuery",
    "redshift": "Redshift",
    "aws": "AWS",
    "azure": "Azure",
    "gcp": "GCP",
    "docker": "Docker",
    "kubernetes": "Docker",
    "git": "Git",
    "github": "Git",
    "gitlab": "Git",
    "oracle": "Oracle",
    "sql server": "SQL Server",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "pandas": "pandas",
    "numpy": "NumPy",
    "scikit-learn": "scikit-learn",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "nlp": "NLP",
    "statistics": "Statistics",
    "statistical analysis": "Statistics",
    "data analysis": "Data Cleaning",
    "data visualization": "Data Visualization",
    "dax": "DAX",
    "vba": "VBA",
    "etl": "ETL",
    "dbt": "dbt",
    "data modeling": "Data Modeling",
    "data warehouse": "Data Warehousing",
    "business intelligence": "Business Intelligence",
    "jira": "Jira",
    "confluence": "Jira",
    "matplotlib": "Data Visualization",
    "seaborn": "Data Visualization",
    "plotly": "Data Visualization",
    "jupyter": "pandas",
}

# Role family used for the Egypt-vs-global comparison (largest comparable set).
COMPARISON_FAMILY = "Data Analyst"

# Skills shown in the headline chart (kept short so labels stay readable).
HEADLINE_SKILLS = [
    "SQL", "Python", "Excel", "Power BI", "Tableau", "Data Visualization",
    "Statistics", "ETL", "Data Warehousing", "Data Modeling", "Azure", "AWS",
    "Machine Learning", "Spark", "Snowflake", "dbt",
]

# Public dataset used when live collection is blocked. Egypt rows only.
PUBLIC_DATASET = {
    "name": "lukebarousse/data_jobs",
    "url": "https://huggingface.co/datasets/lukebarousse/data_jobs/resolve/main/data_jobs.csv",
    "licence": "Apache-2.0",
    "description": (
        "Public dataset of data/analytics job postings collected in 2023 "
        "(785,741 rows worldwide, 2,932 rows for Egypt)."
    ),
    "country_filter": "Egypt",
}

# Boards the scraper targets. `robots_allowed` is filled at runtime.
LIVE_SOURCES = ["wuzzuf", "bayt"]
