"""Junior fejlesztői állások gyűjtése több forrásból -> jobs.json.

Források:
  - JobSpy: Indeed HU, LinkedIn és Google Jobs (Budapest)
  - Arbeitnow (nyilvános API): magyarországi vagy távmunkás állások
  - Remotive (nyilvános API): Európából/világszerte végezhető távmunka

A GitHub Actions futtatja (lásd .github/workflows/scrape.yml), az iPhone-widget
a repó jobs.json fájlját olvassa a raw.githubusercontent.com címről.
"""
import json
import math
import re
from datetime import date, datetime, timezone

import requests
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
JOBSPY_SITES = ["indeed", "linkedin", "google"]
LOCATION = "Budapest, Hungary"
RESULTS_PER_SEARCH = 30
HOURS_OLD = 24 * 14          # az elmúlt 2 hét hirdetései
MAX_JOBS = 250               # a fájl maradjon kicsi (a widget 512 KB-ig olvas)
DESCRIPTION_CHARS = 900      # a leírásból ennyi kell a technológiák felismeréséhez
TIMEOUT = 30
HEADERS = {"User-Agent": "junior-allasok-feed (github.com/AndorkaDominik/just)"}

DEV_TITLE = re.compile(
    r"develop|engineer|programm|fejleszt|programoz|software|front.?end|back.?end|full.?stack|"
    r"devops|\bsre\b|\bqa\b|tester|tesztel|test autom|data scien|machine learning|\bml\b|"
    r"\bios\b|android|mobile|web dev|coder", re.I)
NOT_DEV = re.compile(
    r"lawyer|legal|sales|marketing|recruit|assistant|accountant|customer|writer|tutor|"
    r"annotat|trainer|e-?commerce|support specialist|\bhr\b|finance|könyvel|értékesít", re.I)
SENIOR = re.compile(r"senior|\bsr\.?\b|lead|principal|staff|head of|architect|manager|director", re.I)
OPEN_FROM_HU = re.compile(r"hungary|magyarorsz|budapest|europe|emea|\beu\b|\bcet\b|worldwide|anywhere|global", re.I)
TAGS = re.compile(r"<[^>]+>")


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


def plain(html):
    return re.sub(r"\s+", " ", TAGS.sub(" ", html or "")).strip()


def job(**kw):
    kw.setdefault("level", "")
    kw.setdefault("type", "")
    for k in ("min", "max", "currency", "interval"):
        kw.setdefault(k, None)
    kw["text"] = (kw.get("text") or "")[:DESCRIPTION_CHARS]
    return kw


# --- JobSpy: Indeed, LinkedIn, Google ------------------------------------------------
def from_jobspy():
    out = []
    for term in SEARCH_TERMS:
        try:
            df = scrape_jobs(
                site_name=JOBSPY_SITES,
                search_term=term,
                google_search_term=f"{term} jobs near Budapest, Hungary since last week",
                location=LOCATION,
                country_indeed="Hungary",
                results_wanted=RESULTS_PER_SEARCH,
                hours_old=HOURS_OLD,
                linkedin_fetch_description=False,
                verbose=0,
            )
            print(f"JobSpy {term!r}: {len(df)} találat")
        except Exception as exc:  # egy oldal letiltása ne állítsa le az egészet
            print(f"JobSpy {term!r}: hiba - {exc}")
            continue
        for row in df.to_dict("records"):
            row = {k: clean(v) for k, v in row.items()}
            url = row.get("job_url") or row.get("job_url_direct")
            out.append(job(
                id=str(row.get("id") or url), title=(row.get("title") or "").strip(),
                company=row.get("company") or "", url=url,
                location=row.get("location") or "Budapest, Hungary",
                remote=bool(row.get("is_remote")), site=row.get("site") or "",
                posted=row.get("date_posted"), level=row.get("job_level") or "",
                type=row.get("job_type") or "", min=row.get("min_amount"),
                max=row.get("max_amount"), currency=row.get("currency"),
                interval=row.get("interval"), text=row.get("description") or ""))
    return out


# --- Arbeitnow: https://www.arbeitnow.com/api/job-board-api -------------------------
def from_arbeitnow(pages=3):
    out = []
    for page in range(1, pages + 1):
        try:
            r = requests.get("https://www.arbeitnow.com/api/job-board-api",
                             params={"page": page}, headers=HEADERS, timeout=TIMEOUT)
            r.raise_for_status()
            data = r.json().get("data", [])
        except Exception as exc:
            print(f"Arbeitnow {page}. oldal: hiba - {exc}")
            break
        for j in data:
            loc, remote = j.get("location") or "", bool(j.get("remote"))
            if not (remote or re.search(r"hungary|budapest", loc, re.I)):
                continue
            created = j.get("created_at")
            out.append(job(
                id="an-" + str(j.get("slug")), title=j.get("title") or "",
                company=j.get("company_name") or "", url=j.get("url"),
                location=loc if not remote else (loc + ", Europe" if loc else "Europe"),
                remote=remote, site="arbeitnow",
                posted=datetime.fromtimestamp(created, timezone.utc).date().isoformat() if created else None,
                type=", ".join(j.get("job_types") or []),
                text=" ".join(j.get("tags") or []) + " " + plain(j.get("description"))))
        print(f"Arbeitnow {page}. oldal: {len(data)} hirdetés")
    return out


# --- Remotive: https://remotive.com/api/remote-jobs (napi pár lekérés engedélyezett) ---
def from_remotive():
    try:
        r = requests.get("https://remotive.com/api/remote-jobs",
                         params={"category": "software-dev", "limit": 150},
                         headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json().get("jobs", [])
    except Exception as exc:
        print(f"Remotive: hiba - {exc}")
        return []
    print(f"Remotive: {len(data)} hirdetés")
    out = []
    for j in data:
        where = j.get("candidate_required_location") or "Worldwide"
        if not OPEN_FROM_HU.search(where):
            continue
        out.append(job(
            id="rm-" + str(j.get("id")), title=j.get("title") or "",
            company=j.get("company_name") or "", url=j.get("url"), location=where,
            remote=True, site="remotive", posted=(j.get("publication_date") or "")[:10] or None,
            type=j.get("job_type") or "",
            text=" ".join(j.get("tags") or []) + " " + plain(j.get("description"))))
    return out


def main():
    jobs, seen = [], set()
    for j in from_jobspy() + from_arbeitnow() + from_remotive():
        title = (j.get("title") or "").strip()
        if not title or not j.get("url") or not DEV_TITLE.search(title) or NOT_DEV.search(title):
            continue
        # A jobspy-n kívüli forrásokból csak a nem szenior állások kellenek.
        if j["site"] in ("arbeitnow", "remotive") and SENIOR.search(title):
            continue
        key = (title.lower(), (j.get("company") or "").lower())
        if j["url"] in seen or key in seen:
            continue
        seen.update({j["url"], key})
        j["title"] = title
        jobs.append(j)

    jobs.sort(key=lambda j: j["posted"] or "", reverse=True)
    jobs = jobs[:MAX_JOBS]
    by_site = {}
    for j in jobs:
        by_site[j["site"]] = by_site.get(j["site"], 0) + 1
    out = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(jobs),
        "sites": by_site,
        "jobs": jobs,
    }
    with open("jobs.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"jobs.json: {len(jobs)} állás {by_site}")


if __name__ == "__main__":
    main()
