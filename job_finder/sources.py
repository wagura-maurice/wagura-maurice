"""Job sources. Each fetcher yields normalized Job dicts:

    {source, external_id, title, company, location, url,
     description, salary, published_at, job_type}

Failures in one source never kill the run — they log and yield nothing.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.request
import urllib.error

log = logging.getLogger(__name__)

HEADERS = {"User-Agent": "job-finder/0.1 (personal job search tool)"}
TIMEOUT = 30


def _get_json(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _strip_html(html: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html or "", flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    for a, b in [("&amp;", "&"),("&lt;","<"),("&gt;",">"),("&quot;",'"'),
                 ("&#39;","'"),("&rsquo;","'"),("&lsquo;","'"),("&ldquo;",'"'),
                 ("&rdquo;",'"'),("&nbsp;"," "),("&hellip;","...")]:
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------------------
def fetch_remotive() -> list[dict]:
    """Free public API: https://remotive.com/api/remote-jobs"""
    jobs = []
    for category in ("software-dev", "devops-sysadmin", "qa"):
        try:
            data = _get_json(
                f"https://remotive.com/api/remote-jobs?category={category}&limit=200"
            )
        except Exception as e:
            log.warning("remotive %s failed: %s", category, e)
            continue
        for j in data.get("jobs", []):
            jobs.append({
                "source": "remotive",
                "external_id": str(j.get("id")),
                "title": j.get("title", ""),
                "company": j.get("company_name", ""),
                "location": j.get("candidate_required_location", "Worldwide"),
                "url": j.get("url", ""),
                "description": _strip_html(j.get("description", "")),
                "salary": j.get("salary", ""),
                "published_at": (j.get("publication_date") or "")[:10],
                "job_type": (j.get("job_type") or "").replace("_", "-"),
            })
        time.sleep(1)
    return jobs


# ---------------------------------------------------------------------------
def fetch_remoteok() -> list[dict]:
    """Unofficial but stable JSON API."""
    try:
        data = _get_json("https://remoteok.com/api")
    except Exception as e:
        log.warning("remoteok failed: %s", e)
        return []
    jobs = []
    for j in data[1:] if isinstance(data, list) else []:
        jobs.append({
            "source": "remoteok",
            "external_id": str(j.get("id")),
            "title": j.get("position", ""),
            "company": j.get("company", ""),
            "location": " ".join(j.get("locations") or ["Worldwide"]) or "Worldwide",
            "url": j.get("url", "") or f"https://remoteok.com/remote-jobs/{j.get('id')}",
            "description": _strip_html(j.get("description", "")),
            "salary": (
                f"{j.get('salary_min','')}-{j.get('salary_max','')}"
                if j.get("salary_min") else ""
            ),
            "published_at": (j.get("date") or "")[:10],
            "job_type": "",
        })
    return jobs


# ---------------------------------------------------------------------------
def fetch_arbeitnow() -> list[dict]:
    """Free job board API (Europe-leaning but has worldwide remote)."""
    jobs = []
    try:
        data = _get_json("https://www.arbeitnow.com/api/job-board-api")
    except Exception as e:
        log.warning("arbeitnow failed: %s", e)
        return []
    for j in data.get("data", []):
        if not j.get("remote"):
            continue
        jobs.append({
            "source": "arbeitnow",
            "external_id": str(j.get("slug")),
            "title": j.get("title", ""),
            "company": j.get("company_name", ""),
            "location": j.get("location", "") or "Remote",
            "url": j.get("url", ""),
            "description": _strip_html(j.get("description", "")),
            "salary": "",
            "published_at": time.strftime(
                "%Y-%m-%d", time.gmtime(j.get("created_at", 0))),
            "job_type": ", ".join(j.get("job_types") or []),
        })
    return jobs


# ---------------------------------------------------------------------------
def fetch_hn_hiring() -> list[dict]:
    """Latest 'Who is hiring' thread on Hacker News via Algolia API."""
    try:
        threads = _get_json(
            "https://hn.algolia.com/api/v1/search_by_date?"
            "query=%22who%20is%20hiring%22&tags=story,author_whoishiring&hitsPerPage=5"
        )
    except Exception as e:
        log.warning("hn search failed: %s", e)
        return []
    hits = [h for h in threads.get("hits", [])
            if "who is hiring" in (h.get("title") or "").lower()]
    if not hits:
        return []
    story = hits[0]  # newest first
    try:
        item = _get_json(f"https://hn.algolia.com/api/v1/items/{story['objectID']}")
    except Exception as e:
        log.warning("hn item failed: %s", e)
        return []

    jobs = []
    for child in item.get("children", []):
        text = _strip_html(child.get("text") or "")
        if len(text) < 80 or "remote" not in text.lower():
            continue
        # skip comments older than ~75 days
        age_days = time.time() - (child.get("created_at_i") or 0)
        if age_days > 75 * 86400:
            continue
        # First line is usually "Company | role | location | ..."
        first_line = text.split(" | ")[0][:120]
        jobs.append({
            "source": "hn_hiring",
            "external_id": str(child.get("id")),
            "title": first_line,
            "company": "",
            "location": "remote",
            "url": f"https://news.ycombinator.com/item?id={child.get('id')}",
            "description": text,
            "salary": "",
            "published_at": (item.get("created_at") or "")[:10],
            "job_type": "",
        })
    return jobs


# ---------------------------------------------------------------------------
def fetch_workingnomads() -> list[dict]:
    """Working Nomads API (tag-filtered)."""
    jobs = []
    for tag in ("python", "php", "javascript"):
        try:
            data = _get_json(f"https://www.workingnomads.com/api/exposed_jobs/?tag={tag}")
        except Exception as e:
            log.warning("workingnomads %s failed: %s", tag, e)
            continue
        for j in data if isinstance(data, list) else []:
            jobs.append({
                "source": "workingnomads",
                "external_id": str(j.get("id") or j.get("url", "")),
                "title": j.get("title", ""),
                "company": j.get("company_name", ""),
                "location": j.get("location", "Worldwide"),
                "url": j.get("url", ""),
                "description": _strip_html(j.get("description", "")),
                "salary": "",
                "published_at": (j.get("pub_date") or "")[:10],
                "job_type": "",
            })
        time.sleep(1)
    return jobs


# ---------------------------------------------------------------------------
def _kenya_verified_location(countries_text: str) -> str:
    """Location string when a source gives an explicit eligible-country list."""
    if not countries_text:
        return "Worldwide"
    if "kenya" in countries_text.lower():
        return "Kenya eligible (country-verified)"
    return "Restricted: Kenya not in eligible list"


def fetch_larajobs() -> list[dict]:
    """LaraJobs JSON API — Laravel/PHP jobs with explicit country lists."""
    try:
        data = _get_json("https://larajobs.com/api/jobs")
    except Exception as e:
        log.warning("larajobs failed: %s", e)
        return []
    jobs = []
    for j in data.get("data", []):
        jobs.append({
            "source": "larajobs",
            "external_id": str(j.get("id")),
            "title": j.get("title", ""),
            "company": j.get("organization", ""),
            "location": _kenya_verified_location(j.get("location", "")),
            "url": (j.get("url") or "").split("?")[0],
            "description": " ".join(t.get("name", "") for t in j.get("tags", [])),
            "salary": j.get("salary", ""),
            "published_at": (j.get("published_at") or "")[:10],
            "job_type": (j.get("type") or "").replace("_", "-").lower(),
        })
    return jobs


# ---------------------------------------------------------------------------
def fetch_weworkremotely() -> list[dict]:
    """WeWorkRemotely RSS — includes <region> and explicit <country> list."""
    import xml.etree.ElementTree as ET
    try:
        req = urllib.request.Request(
            "https://weworkremotely.com/remote-jobs.rss", headers=HEADERS)
        root = ET.fromstring(urllib.request.urlopen(req, timeout=TIMEOUT).read())
    except Exception as e:
        log.warning("weworkremotely failed: %s", e)
        return []
    jobs = []
    for item in root.findall("./channel/item"):
        def t(tag):
            el = item.find(tag)
            return (el.text or "").strip() if el is not None else ""
        title = t("title")
        company = ""
        if ":" in title:
            company, title = (s.strip() for s in title.split(":", 1))
        countries = t("country")
        region = t("region")
        location = (_kenya_verified_location(countries) if countries
                    else (region or "Remote"))
        jobs.append({
            "source": "weworkremotely",
            "external_id": t("guid") or t("link"),
            "title": title,
            "company": company,
            "location": location,
            "url": t("link"),
            "description": _strip_html(t("description")),
            "salary": "",
            "published_at": t("pubDate")[:16],
            "job_type": t("type"),
        })
    return jobs


# ---------------------------------------------------------------------------
BM_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


def fetch_brightermonday() -> list[dict]:
    """BrighterMonday Kenya — scrape listing cards, then JSON-LD per job page."""
    import xml.etree.ElementTree as ET  # noqa: F401 (unused, keeps pattern)

    seeds = [
        "https://www.brightermonday.co.ke/jobs/it-telecoms",
        "https://www.brightermonday.co.ke/jobs/it-telecoms?page=2",
        "https://www.brightermonday.co.ke/jobs?q=software",
        "https://www.brightermonday.co.ke/jobs?q=php",
        "https://www.brightermonday.co.ke/jobs?q=python",
        "https://www.brightermonday.co.ke/jobs?q=developer",
        "https://www.brightermonday.co.ke/jobs?q=ict",
    ]
    urls = set()
    for seed in seeds:
        try:
            req = urllib.request.Request(seed, headers=BM_UA)
            page = urllib.request.urlopen(req, timeout=TIMEOUT).read().decode("utf-8", "replace")
        except Exception as e:
            log.warning("brightermonday seed %s failed: %s", seed, e)
            continue
        for slug in re.findall(r'listings/([a-z0-9-]+)', page):
            urls.add(f"https://www.brightermonday.co.ke/listings/{slug}")
        time.sleep(1)

    jobs = []
    for url in sorted(urls):
        try:
            req = urllib.request.Request(url, headers=BM_UA)
            page = urllib.request.urlopen(req, timeout=TIMEOUT).read().decode("utf-8", "replace")
        except Exception as e:
            log.warning("brightermonday %s failed: %s", url, e)
            continue
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
        if not m:
            continue
        try:
            ld = json.loads(m.group(1))
        except Exception:
            continue
        post = {}
        def walk(o):
            if isinstance(o, dict):
                if o.get("@type") == "JobPosting":
                    post.update(o)
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(ld)
        loc = post.get("jobLocation") or {}
        if isinstance(loc, dict):
            loc = loc.get("address") or {}
        if isinstance(loc, dict):
            loc = loc.get("addressLocality") or loc.get("addressRegion") or "Kenya"
        org = post.get("hiringOrganization") or {}
        if isinstance(org, dict):
            org = org.get("name", "")
        desc = re.sub(r"<[^>]+>", " ", str(post.get("description", "")))
        salary = post.get("baseSalary") or {}
        if isinstance(salary, dict):
            val = (salary.get("value") or {})
            salary = f"{val.get('minValue','')}-{val.get('maxValue','')} {val.get('currency','')}".strip()
        jobs.append({
            "source": "brightermonday",
            "external_id": url.rsplit("/", 1)[-1],
            "title": post.get("title", url.rsplit("/", 1)[-1].replace("-", " ")),
            "company": str(org),
            "location": str(loc) or "Kenya",
            "url": url,
            "description": _strip_html(desc),
            "salary": str(salary or ""),
            "published_at": str(post.get("datePosted", ""))[:10],
            "job_type": str(post.get("employmentType", "")).lower(),
        })
        time.sleep(0.5)
    return jobs


# ---------------------------------------------------------------------------
def fetch_jobwebkenya() -> list[dict]:
    """JobWebKenya RSS — Kenya-based jobs (all fields, scoring filters to dev)."""
    import xml.etree.ElementTree as ET
    try:
        req = urllib.request.Request(
            "https://jobwebkenya.com/feed/", headers=HEADERS)
        root = ET.fromstring(urllib.request.urlopen(req, timeout=TIMEOUT).read())
    except Exception as e:
        log.warning("jobwebkenya failed: %s", e)
        return []
    jobs = []
    for item in root.findall("./channel/item"):
        def t(tag):
            el = item.find(tag)
            return (el.text or "").strip() if el is not None else ""
        jobs.append({
            "source": "jobwebkenya",
            "external_id": t("guid") or t("link"),
            "title": t("title"),
            "company": "",
            "location": "Kenya",
            "url": t("link"),
            "description": _strip_html(t("description")),
            "salary": "",
            "published_at": t("pubDate")[:16],
            "job_type": "",
        })
    return jobs


# ---------------------------------------------------------------------------
def fetch_greenhouse(board: str, source_name: str) -> list[dict]:
    """Generic Greenhouse board fetcher (boards-api.greenhouse.io)."""
    try:
        data = _get_json(
            f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
    except Exception as e:
        log.warning("greenhouse %s failed: %s", board, e)
        return []
    jobs = []
    for j in data.get("jobs", []):
        jobs.append({
            "source": source_name,
            "external_id": str(j.get("id")),
            "title": j.get("title", ""),
            "company": j.get("company_name", board),
            "location": (j.get("location") or {}).get("name", ""),
            "url": j.get("absolute_url", ""),
            "description": _strip_html(j.get("content", "")),
            "salary": "",
            "published_at": (j.get("updated_at") or "")[:10],
            "job_type": "",
        })
    return jobs


def fetch_dimagi() -> list[dict]:
    return fetch_greenhouse("dimagi", "dimagi")


# ---------------------------------------------------------------------------
def fetch_dtglobal() -> list[dict]:
    """DT Global (parent of Development Pathways) Taleo career board."""
    try:
        req = urllib.request.Request(
            "https://lde.tbe.taleo.net/lde01/ats/careers/v2/searchResults"
            "?org=URSAUS&cws=39", headers=HEADERS)
        page = urllib.request.urlopen(req, timeout=TIMEOUT).read().decode(
            "utf-8", "replace")
    except Exception as e:
        log.warning("dtglobal failed: %s", e)
        return []
    jobs = []
    seen = set()
    for m in re.finditer(r"viewRequisition\?org=URSAUS&(?:amp;)?cws=39&(?:amp;)?rid=(\d+)", page):
        rid = m.group(1)
        if rid in seen:
            continue
        seen.add(rid)
        ctx = page[max(0, m.start() - 1500):m.end() + 800]
        frags = [x.strip() for x in re.findall(r">([^<>]{6,120})<", ctx)]
        frags = [x for x in frags if x and not x.startswith(
            ("Toggle", "Click", "Email", "{"))]
        title = frags[0] if frags else f"Requisition {rid}"
        location = ""
        if len(frags) > 1:
            location = frags[1]
        jobs.append({
            "source": "dtglobal",
            "external_id": rid,
            "title": title,
            "company": "DT Global / Development Pathways",
            "location": location,
            "url": ("https://lde.tbe.taleo.net/lde01/ats/careers/v2/"
                    f"viewRequisition?org=URSAUS&cws=39&rid={rid}"),
            "description": " ".join(frags[2:8]),
            "salary": "",
            "published_at": "",
            "job_type": "",
        })
    return jobs


ALL_SOURCES = [
    fetch_remotive,
    fetch_remoteok,
    fetch_arbeitnow,
    fetch_workingnomads,
    fetch_larajobs,
    fetch_weworkremotely,
    fetch_brightermonday,
    fetch_jobwebkenya,
    fetch_dimagi,
    fetch_dtglobal,
    fetch_hn_hiring,
]
