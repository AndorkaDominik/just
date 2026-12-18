"""Junior fejlesztői állások gyűjtése JobSpy-jal (Indeed HU + LinkedIn) -> jobs.json.

A GitHub Actions futtatja (lásd .github/workflows/scrape.yml), az iPhone-widget
a repó jobs.json fájlját olvassa a raw.githubusercontent.com címről.
"""
import json
import math
import re
from datetime import date, datetime, timezone

from jobspy import scrape_jobs

SEARCH_TERMS = [
    "junior developer",
    "junior software engineer",
    "junior frontend developer",
    "junior backend developer",
    "junior full stack developer",
    "pályakezdő fejlesztő",
    "junior fejlesztő",
]
SITES = ["indeed", "linkedin"]
LOCATION = "Budapest, Hungary"
RESULTS_PER_SEARCH = 30
HOURS_OLD = 24 * 14          # az elmúlt 2 hét hirdetései
MAX_JOBS = 150               # a fájl maradjon kicsi (a widget 512 KB-ig olvas)
DESCRIPTION_CHARS = 900      # a leírásból ennyi kell a technológiák felismeréséhez

DEV_TITLE = re.compile(
    r"develop|engineer|programm|fejleszt|programoz|software|front.?end|back.?end|full.?stack|"
    r"devops|\bsre\b|\bqa\b|tester|tesztel|test autom|data scien|machine learning|\bml\b|"
    r"\bios\b|android|mobile|web dev|coder", re.I)
NOT_DEV = re.compile(
    r"lawyer|legal|sales|marketing|recruit|assistant|accountant|customer|writer|tutor|"
    r"annotat|trainer|e-?commerce|support specialist|\bhr\b|finance|könyvel|értékesít", re.I)


def clean(value):
    """NaN / None / dátum -> JSON-barát érték."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if hasattr(value, "item"):          # numpy-számok
        return value.item()
    return value


def run_search(term):
    try:
        df = scrape_jobs(
            site_name=SITES,
            search_term=term,
            location=LOCATION,
            country_indeed="Hungary",
            results_wanted=RESULTS_PER_SEARCH,
            hours_old=HOURS_OLD,
            linkedin_fetch_description=False,
            verbose=0,
        )
        print(f"{term!r}: {len(df)} találat")
        return df.to_dict("records")
    except Exception as exc:  # egy oldal letiltása ne állítsa le az egészet
        print(f"{term!r}: hiba - {exc}")
        return []


def main():
    jobs, seen = [], set()
    for term in SEARCH_TERMS:
        for row in run_search(term):
            row = {k: clean(v) for k, v in row.items()}
            title = (row.get("title") or "").strip()
            url = row.get("job_url") or row.get("job_url_direct")
            if not title or not url or not DEV_TITLE.search(title) or NOT_DEV.search(title):
                continue
            key = (title.lower(), (row.get("company") or "").lower())
            if url in seen or key in seen:
                continue
            seen.update({url, key})
            jobs.append({
                "id": str(row.get("id") or url),
                "title": title,
                "company": row.get("company") or "",
                "url": url,
                "location": row.get("location") or "",
                "remote": bool(row.get("is_remote")),
                "site": row.get("site") or "",
                "posted": row.get("date_posted"),
                "level": row.get("job_level") or "",
                "type": row.get("job_type") or "",
                "min": row.get("min_amount"),
                "max": row.get("max_amount"),
                "currency": row.get("currency"),
                "interval": row.get("interval"),
                "text": (row.get("description") or "")[:DESCRIPTION_CHARS],
            })

    jobs.sort(key=lambda j: j["posted"] or "", reverse=True)
    out = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(jobs[:MAX_JOBS]),
        "jobs": jobs[:MAX_JOBS],
    }
    with open("jobs.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"jobs.json: {out['count']} állás")


if __name__ == "__main__":
    main()
