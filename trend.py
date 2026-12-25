"""How fast did AI language spread through ordinary US deal paperwork?   Usage: python trend.py [merger|contract]

For each month, list EVERY exhibit of one kind that EDGAR full-text search returns for a base query, then the
subset that also contains an AI phrase. Both sides are complete lists, not samples, so each share is exact for
its definition. "open source" is a control: a tech phrase that should not surge if only the deal mix changed.
Output: output/trend_<kind>.csv (month, phrase, exhibits).
"""
import calendar, csv, sys
from concurrent.futures import ThreadPoolExecutor

import sec
from scraper import FOREIGN, OUT

SIGNED = '"in witness whereof"'                       # signature-block wording: keeps signed documents
KINDS = {  # kind: (base query, exhibit prefix, months of the year to list, first year)
    "merger": (f'"agreement and plan of merger" {SIGNED}', "EX-2", range(1, 13), 2012),
    "contract": (SIGNED, "EX-10", (2, 5, 8), 2015),    # ~5,000 exhibits a month, so three months a year
}
PHRASES = ("", "artificial intelligence", "machine learning", "generative AI", "open source")
LAST = (2026, 10)


def is_exhibit(src, prefix):
    """EX-2 must not match EX-21; foreign forms number their exhibits differently."""
    ft = (src.get("file_type") or "").upper()
    return (ft == prefix or ft.startswith((prefix + ".", prefix + "("))) \
        and (src.get("form") or "").split("/")[0] not in FOREIGN


def list_hits(q, y, m, d1, d2):
    first = sec.search(q, f"{y}-{m:02d}-{d1:02d}", f"{y}-{m:02d}-{d2:02d}")
    total = first["hits"]["total"]
    if total["relation"] != "eq":                      # over the API's 10,000-hit cap: split the dates
        if d1 == d2:
            raise RuntimeError(f"{q} {y}-{m}-{d1}: more than 10,000 hits in one day")
        mid = (d1 + d2) // 2
        return {**list_hits(q, y, m, d1, mid), **list_hits(q, y, m, mid + 1, d2)}
    pages = [first] + [sec.search(q, f"{y}-{m:02d}-{d1:02d}", f"{y}-{m:02d}-{d2:02d}", f)
                       for f in range(100, total["value"], 100)]
    return {h["_id"]: h["_source"] for p in pages for h in p["hits"]["hits"]}


def count(job):
    kind, y, m, phrase = job
    base, prefix, _, _ = KINDS[kind]
    hits = list_hits(f'{base} "{phrase}"' if phrase else base, y, m, 1, calendar.monthrange(y, m)[1])
    return [f"{y}-{m:02d}", phrase or "all", sum(is_exhibit(s, prefix) for s in hits.values())]


if __name__ == "__main__":
    for kind in sys.argv[1:] or KINDS:
        _, _, months, first_year = KINDS[kind]
        jobs = [(kind, y, m, p) for y in range(first_year, LAST[0] + 1) for m in months for p in PHRASES
                if (y, m) <= LAST]
        with ThreadPoolExecutor(6) as ex:
            rows = list(ex.map(count, jobs))
        with open(OUT / f"trend_{kind}.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([["month", "phrase", "exhibits"], *rows])
        print(kind, len(rows), "rows")
