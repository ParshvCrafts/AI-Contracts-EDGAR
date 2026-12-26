"""Build the complete set of acquisition agreements filed with the SEC since 2020.   Usage: python corpus.py list|fetch

list   Ask the search API, month by month, for every document matching any query in QUERIES and keep the EX-2
       exhibits (the slot for acquisition agreements). Output: data/corpus.csv, one row per filed exhibit.
fetch  Download the text of each one into cache/text (needs SEC_CONTACT).
Both steps are resumable. No AI term is used to choose documents, so AI wording cannot bias what is included.
"""
import calendar, csv, gzip, json, sys
from concurrent.futures import ThreadPoolExecutor

import sec, texts
from scraper import CACHE, HERE
from trend import LAST, is_exhibit, list_hits

FIRST_YEAR = 2020
CORPUS = HERE / "data" / "corpus.csv"
LISTS = CACHE / "corpus"
SIGNED = '"in witness whereof"'
QUERIES = (  # chosen on a test week: together they returned every acquisition agreement that nine broader queries found
    '"agreement and plan of merger"', '"business combination agreement"', f'"purchase agreement" {SIGNED}',
    f'"closing" {SIGNED}', '"representations and warranties" "purchaser"')
WEEKS = ((1, 8), (9, 16), (17, 24), (25, 31))


def slim(doc_id, s):
    cik, folder = int((s.get("ciks") or ["0"])[0]), doc_id.split(":")[0].replace("-", "")
    return {"doc_id": doc_id, "filed": s["file_date"], "company": (s.get("display_names") or [""])[0].split("  (")[0].strip(),
            "cik": cik, "sic": (s.get("sics") or [""])[0], "form": s.get("form") or "", "exhibit": s.get("file_type") or "",
            "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{doc_id.split(':', 1)[1]}"}


def part(job):
    y, m, (d1, d2), n = job
    p = LISTS / f"{y}-{m:02d}-{d1:02d}-q{n}.json.gz"
    if not p.exists():
        hits = list_hits(QUERIES[n], y, m, d1, min(d2, calendar.monthrange(y, m)[1]))
        keep = [slim(k, s) for k, s in hits.items() if is_exhibit(s, "EX-2")]
        tmp = p.with_suffix(".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            json.dump(keep, f)
        tmp.replace(p)
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def cmd_list():
    LISTS.mkdir(parents=True, exist_ok=True)
    jobs = [(y, m, w, n) for y in range(FIRST_YEAR, LAST[0] + 1) for m in range(1, 13) if (y, m) <= LAST
            for w in WEEKS for n in range(len(QUERIES))]
    docs = {}
    with ThreadPoolExecutor(8) as ex:
        for i, rows in enumerate(ex.map(part, jobs), 1):
            docs.update((r["doc_id"], r) for r in rows)
            if i % 100 == 0:
                print(f"{i}/{len(jobs)} searches, {len(docs)} exhibits", flush=True)
    rows = sorted(docs.values(), key=lambda r: (r["filed"], r["doc_id"]))
    with open(CORPUS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "exhibits")


def rows():
    with open(CORPUS, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cmd_fetch():
    sec.require_contact()
    texts.download(rows())


if __name__ == "__main__":
    cmds = {"list": cmd_list, "fetch": cmd_fetch}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]]()
