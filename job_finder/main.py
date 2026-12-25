"""Fetch -> filter -> score -> dedupe -> digest.

Usage:
    python -m job_finder.main            # full run
    python -m job_finder.main --digest   # only regenerate digest from DB
"""
from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import config, scoring, sources

log = logging.getLogger("job_finder")


def get_db() -> sqlite3.Connection:
    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id            INTEGER PRIMARY KEY,
            source        TEXT NOT NULL,
            external_id   TEXT NOT NULL,
            title         TEXT,
            company       TEXT,
            location      TEXT,
            url           TEXT,
            salary        TEXT,
            job_type      TEXT,
            published_at  TEXT,
            score         INTEGER,
            geo_reason    TEXT,
            first_seen    TEXT,
            UNIQUE(source, external_id)
        )
    """)
    return conn


def run() -> None:
    conn = get_db()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    stats = {}
    for fetcher in sources.ALL_SOURCES:
        name = fetcher.__name__.replace("fetch_", "")
        fetched = fetcher()
        kept = 0
        for job in fetched:
            job = scoring.evaluate(job)
            if not job:
                continue
            cur = conn.execute(
                """INSERT OR IGNORE INTO jobs
                   (source, external_id, title, company, location, url,
                    salary, job_type, published_at, score, geo_reason, first_seen)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (job["source"], job["external_id"], job["title"], job["company"],
                 job["location"], job["url"], job["salary"], job["job_type"],
                 job["published_at"], job["score"], job["geo_reason"], now),
            )
            kept += cur.rowcount
        stats[name] = (len(fetched), kept)
        log.info("%-15s fetched=%4d  new_matches=%d", name, len(fetched), kept)

    conn.commit()
    write_digest(conn)
    log.info("done: %s", stats)


def write_digest(conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT * FROM jobs ORDER BY score DESC, published_at DESC"
    ).fetchall()
    lines = [f"# Remote job digest — {datetime.now():%Y-%m-%d %H:%M}\n",
             f"{len(rows)} matching jobs\n"]
    for r in rows:
        lines.append(
            f"## [{r['score']:2d}] {r['title']}\n"
            f"- **{r['company'] or '?'}** · {r['location']} · {r['job_type'] or 'n/a'}\n"
            f"- {r['salary'] or 'salary n/a'} · posted {r['published_at'] or '?'} "
            f"· source: {r['source']}\n"
            f"- {r['url']}\n"
            f"- _{r['geo_reason']}_\n"
        )
    Path(config.DIGEST_PATH).write_text("\n".join(lines), encoding="utf-8")
    log.info("digest -> %s (%d jobs)", config.DIGEST_PATH, len(rows))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--digest", action="store_true")
    args = ap.parse_args()
    if args.digest:
        write_digest(get_db())
    else:
        run()
