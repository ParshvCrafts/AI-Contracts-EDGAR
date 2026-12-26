"""Reduce the filed exhibits in data/corpus.csv to unique acquisition agreements.   Usage: python agreements.py   (offline)

A filed exhibit is not a deal: the same agreement is filed by both sides, attached again to later reports, and amended.
This keeps full-length original agreements, removes copies, merges the two sides' versions, and dates each one by its signing date.
Output: output/agreements.csv, one row per unique agreement, and output/corpus_flow.json, how many exhibits each step removed.
"""
import csv, datetime as dt, json, re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import corpus, texts
from features import SKETCH, copies, shingles, similarity, words
from scraper import OUT

MIN_WORDS = 5000                 # shorter exhibits are letters, plans and side agreements
SAME_DAY = 0.5                   # same signing date and this much shared text = one deal (different deals share under 0.3)
MONTHS = "January February March April May June July August September October November December".split()
DATE = re.compile(rf"\b({'|'.join(MONTHS)})\s+(\d{{1,2}})\s*(?:st|nd|rd|th)?\s*,?\s+(20\d\d|19\d\d)\b", re.I)
SPLIT_WORD = re.compile(r"\b([A-Z]) (?=[A-Z]{2,}\b)")   # "A GREEMENT" (small caps in HTML) -> "AGREEMENT"
KIND = re.compile(
    r"(?P<merger>agreements? and plans? of (?:merger|reorganization)|plan of merger|\bmerger agreement|"
    r"(?:transaction|scheme implementation|arrangement|combination) agreement(?! and plan))"
    r"|(?P<spac>business combination agreement)"
    r"|(?P<asset>\basset(?:s)? (?:purchase|sale|acquisition)[\w ]{0,20}agreement|purchase and sale agreement|purchase and assumption agreement)"
    r"|(?P<equity>\b(?:stock|share|equity|unit|interests?|securities|membership)[\w ]{0,25}(?:purchase|sale|exchange|acquisition)[\w ]{0,20}agreement"
    r"|\bpurchase agreement|\bsale agreement|\bsale deed)", re.I)
AMENDMENT = re.compile(r"\b(?:amendment (?:no|number|to)\b|(?:first|second|third|fourth|fifth|sixth) amendment|joinder|waiver|"
                       r"letter agreement|side letter|consent and)", re.I)


def opening(text):
    """The first lines without the filing header, where the title, parties and date are."""
    head = SPLIT_WORD.sub(r"\1", re.sub(r"\s+", " ", text[:9000]))
    return re.sub(r"^.{0,160}?\bexhibit\s+2[.\w()-]*", "", head, count=1, flags=re.I)


def classify(head):
    """(kind, is_amendment) from the first instrument named in the opening."""
    m = KIND.search(head[:2500])
    if not m:
        return "other", False
    return m.lastgroup, bool(AMENDMENT.search(head[:m.start() + 60]))


def signed(head, filed):
    """Latest date on the cover page that is not after filing ("originally dated" and trust dates come earlier);
    failing that, the first such date in the opening; '' if none."""
    def dates(part):
        for month, day, year in DATE.findall(part):
            try:
                d = dt.date(int(year), [m.lower() for m in MONTHS].index(month.lower()) + 1, int(day)).isoformat()
            except ValueError:
                continue
            if d <= filed:
                yield d
    return max(dates(head[:2000]), default="") or next(dates(head[:6000]), "")


def same_deal(rows):
    """{copy: kept} for agreements signed the same day with most of their text in common: one deal filed by both sides,
    whose copies differ too much (headers, schedules, page numbers) for the 95% rule."""
    by_day, kept = defaultdict(list), {}
    for r in rows:
        if r["signed"]:
            by_day[r["signed"]].append(r)
    for day in by_day.values():
        day.sort(key=lambda r: (r["filed"], r["doc_id"]))
        for i, a in enumerate(day):
            for b in day[:i]:
                if b["doc_id"] in kept or len(set(a["_sketch"]) & set(b["_sketch"])) < SKETCH * SAME_DAY / 2:
                    continue
                if similarity(a["doc_id"], b["doc_id"]) >= SAME_DAY:
                    kept[a["doc_id"]] = b["doc_id"]
                    break
    return kept


def measure(row):
    text = texts.load(row["doc_id"])
    if text is None:
        return {**row, "drop": "not downloaded"}
    ws = words(text)
    head = opening(text)
    kind, amendment = classify(head)
    date = signed(head, row["filed"])
    drop = ("no text" if not ws else "short" if len(ws) < MIN_WORDS else "amendment" if amendment else
            "other document" if kind == "other" else "signed before 2020" if date and date < f"{corpus.FIRST_YEAR}" else "")
    return {**row, "kind": kind, "signed": date, "words": len(ws), "drop": drop,
            "_sketch": [] if drop else sorted(shingles(ws))[:SKETCH]}


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as ex:
        found = list(ex.map(measure, corpus.rows(), chunksize=20))
    print("measured", len(found), flush=True)
    keep = {r["doc_id"]: r for r in found if not r["drop"]}
    dup = copies({d: r["_sketch"] for d, r in keep.items()}, rank=lambda d: (keep[d]["filed"], d))
    deal = same_deal([r for d, r in keep.items() if d not in dup])
    dup = {d: deal.get(k, k) for d, k in {**dup, **deal}.items()}
    filings = Counter(dup.values())
    out = []
    for d, r in sorted(keep.items(), key=lambda x: (x[1]["signed"] or x[1]["filed"], x[0])):
        if d not in dup:
            out.append({"doc_id": d, "signed": r["signed"] or r["filed"], "date_from": "agreement" if r["signed"] else "filing",
                        **{k: r[k] for k in ("filed", "company", "cik", "sic", "kind", "words", "form", "url")},
                        "copies": filings[d]})
    with open(OUT / "agreements.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    flow = {"exhibits": len(found), "removed": dict(Counter(r["drop"] for r in found if r["drop"])),
            "copies": len(dup) - len(deal), "same_deal_other_filer": len(deal), "unique_agreements": len(out), "by_kind": dict(Counter(r["kind"] for r in out)),
            "dated_from_agreement": sum(r["date_from"] == "agreement" for r in out)}
    (OUT / "corpus_flow.json").write_text(json.dumps(flow, indent=2))
    print(json.dumps(flow, indent=2))
