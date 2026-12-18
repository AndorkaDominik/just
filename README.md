# Junior állások feed

A GitHub Actions 6 óránként lefuttatja a `scrape.py`-t, ami a [JobSpy](https://github.com/speedyapply/JobSpy)
könyvtárral junior fejlesztői állásokat gyűjt az Indeed HU-ról, a LinkedInről és a Google Jobsból (Budapest),
valamint az Arbeitnow és a Remotive nyilvános API-jából,
és az eredményt a `jobs.json` fájlba menti. Az iPhone-widget ezt a fájlt olvassa:

    https://raw.githubusercontent.com/<felhasználónév>/<repó>/main/jobs.json

## Beállítás

1. Hozz létre egy **nyilvános** repót a GitHubon (a widget csak nyilvános fájlt tud olvasni).
2. Töltsd fel ennek a mappának a tartalmát (a `.github` mappával együtt).
3. Az **Actions** fülön engedélyezd a workflow-kat, majd a „Junior állások frissítése”
   workflow-nál nyomd meg a **Run workflow** gombot.
4. Pár perc múlva megjelenik a `jobs.json` a repóban.

Kézi futtatás a gépen: `pip install -r requirements.txt` majd `python scrape.py`.

A keresőszavakat és a helyszínt a `scrape.py` elején tudod átírni.
