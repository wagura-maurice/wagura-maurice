"""Configuration: role keywords, geo rules, scoring weights.

Tune these to match the roles you actually want. Everything here is
plain lists of strings — no code knowledge needed to adjust.
"""

# ---- Role matching -------------------------------------------------------
# A job scores on how many of these appear in title + description.
# Grouped so you can weight "core stack" hits higher than "adjacent".
ROLE_KEYWORDS = {
    # weight 3 — your core stack
    "core": [
        "python", "django", "flask", "fastapi",
        "php", "laravel", "livewire",
        "node", "node.js", "react", "javascript", "typescript",
        "ruby on rails", "rails",
        "postgresql", "mysql", "mongodb",
        "rest api", "graphql", "api integration",
    ],
    # weight 2 — things you do but aren't titled after
    "strong": [
        "llm", "ai agent", "openai", "langchain", "rag",
        "automation", "selenium", "playwright", "scraping", "puppeteer",
        "data pipeline", "etl", "power bi",
        "docker", "ci/cd", "ansible", "aws", "azure", "gcp",
        "wordpress", "woocommerce",
        "qa automation", "test automation",
    ],
    # weight 1 — titles / seniority you'd accept
    "titles": [
        "software engineer", "full stack", "full-stack", "backend",
        "integration", "solutions engineer", "platform engineer",
        "automation engineer", "ai engineer", "senior",
        "consultant", "contract", "part-time", "part time", "fractional",
    ],
}

# Title words that should EXCLUDE a job regardless of score
# (things you don't do).
EXCLUDE_TITLE = [
    "intern", "internship", "junior ", "entry level", "entry-level",
    "sales", "account executive", "recruiter", "marketing manager",
    "customer success", "customer support", "data scientist",
    "ios developer", "android developer", "mobile developer",
    "game ", "unity ", "unreal ",
]

# ---- Geo / remote eligibility -------------------------------------------
# Location strings that mean "Kenya is fine".
GEO_ALLOW = [
    "anywhere", "worldwide", "world wide", "global", "globally",
    "any location", "any timezone", "any time zone", "all timezones",
    "100% remote", "fully remote", "remote", "work from anywhere",
    "emea", "kenya", "nairobi",
    "international", "distributed",
]

# Location strings that almost certainly exclude Kenyan applicants.
# Applied to the location field AND to location-ish lines in the text.
GEO_DENY = [
    "us only", "usa only", "united states only", "u.s. only",
    "us-based", "us based", "u.s.-based", "must be in the us",
    "united states", "usa,", " us,", "north america only",
    "canada only", "us/canada", "us & canada", "us or canada",
    "americas only", "americas timezone", "us timezones", "us time zones",
    "eu only", "europe only", "eea only", "uk only", "united kingdom only",
    "australia only", "emea only",
    "must reside in", "must be located in", "must live in",
    "authorized to work in the us", "us work authorization",
    "us citizens", "us citizenship", "security clearance",
    "hybrid", "on-site", "onsite", "in-office", "in office",
    "remote (us", "remote - us", "los angeles", "bay area",
    "must be based in the us", "kenya not in eligible",
]

# ---- Employment types ----------------------------------------------------
JOB_TYPES = ["full-time", "part-time", "contract", "freelance"]

# ---- Scoring -------------------------------------------------------------
WEIGHTS = {"core": 3, "strong": 2, "titles": 1}
MIN_SCORE = 6          # minimum score to keep a job
MAX_DIGEST_AGE_DAYS = 30

# ---- Output --------------------------------------------------------------
DB_PATH = "job_finder/out/jobs.db"
DIGEST_PATH = "job_finder/out/digest.md"
