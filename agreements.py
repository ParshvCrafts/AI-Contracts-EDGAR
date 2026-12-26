"""Reduce the filed exhibits in data/corpus.csv to unique acquisition agreements.   Usage: python agreements.py   (offline)

A filed exhibit is not a deal: the same agreement is filed by both sides, attached again to later reports, and amended.
This keeps full-length original agreements, removes copies, merges the two sides' versions and later restatements, and dates each
one by its signing date.
Output: output/agreements.csv, one row per unique agreement, and output/corpus_flow.json, how many exhibits each step removed.
"""
import csv, datetime as dt, json, re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import corpus, texts
from features import SKETCH, copies, shingles, similarity, words
from scraper import OUT

MIN_WORDS = 5000                 # shorter exhibits are letters, plans and side agreements
SAME_DEAL = 0.5                  # same signing date, or a restated title, and this much shared text = one deal
MONTHS = "January February March April May June July August September October November December".split()
_M, _Y = "|".join(MONTHS), r"(?:19|20)\d\d"
DATE = re.compile(rf"\b(?P<m1>{_M})\s+(?P<d1>\d{{1,2}})\s*(?:st|nd|rd|th)?\s*,?\s+(?P<y1>{_Y})\b"                       # January 22, 2025
                  rf"|\b(?P<d2>\d{{1,2}})\s*(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(?P<m2>{_M})\s*,?\s+(?P<y2>{_Y})\b", re.I)   # 22nd day of January, 2025
SPLIT_WORD = re.compile(r"\b([A-Z]) (?=[A-Z]{2,}\b)")   # "A GREEMENT" (small caps in HTML) -> "AGREEMENT"
KIND = re.compile(
    r"(?P<merger>agreements? and plans? of (?:merger|reorganization)|plan of merger|\bmerger agreement|agreement of merger|"
    r"scheme implementation (?:agreement|deed)|(?:transaction|arrangement|amalgamation|combination|reorganization) agreement(?! and plan))"
    r"|(?P<spac>business combination agreement)"
    r"|(?P<asset>\basset(?:s)? (?:purchase|sale|acquisition)[\w ]{0,20}agreement|purchase and sale agreement|purchase and assumption agreement|(?:agreement|contract) of (?:purchase|sale))"
    r"|(?P<equity>\b(?:stock|share|equity|unit|interests?|securities|membership)[\w ]{0,25}(?:purchase|sale|exchange|acquisition)[\w ]{0,20}agreement"
    r"|\bpurchase agreement|\bsale agreement|\bsale deed|\bacquisition agreement|contribution and exchange agreement)", re.I)
RELATED = re.compile(             # documents about a deal that are not the deal; their openings often name the merger agreement
    r"\b(?:(?:voting|support|lock-?up|contingent value rights|registration rights|investor rights|standby equity|receivables|loan|credit|license|"
    r"escrow|employment|employee matters|tax (?:matters|sharing|receivable)|transition services|indemni\w+|separation|distribution)"
    r"[\w ,&’']{0,30}\bagreement|plan of conversion)", re.I)
RESTATED = re.compile(r"\bamended\s+and\s+restated\b", re.I)
AMENDMENT = re.compile(r"\b(?:amendment (?:no|number|to)\b|(?:first|second|third|fourth|fifth|sixth) amendment|joinder|waiver|"
                       r"letter agreement|side letter|consent and)", re.I)


def opening(text):
    """The first lines without the filing header, where the title, parties and date are."""
    head = SPLIT_WORD.sub(r"\1", re.sub(r"\s+", " ", text[:9000]))
    return re.sub(r"^.{0,160}?\bexhibit\s+2[.\w()-]*", "", head, count=1, flags=re.I)


def classify(head):
    """(kind, is_amendment) from the first instrument named in the opening."""
    m, related = KIND.search(head[:2500]), RELATED.search(head[:2500])
    if not m or related and related.start() <= m.start():
        return "other", False
    return m.lastgroup, bool(AMENDMENT.search(head[:m.start() + 60]))


def signed(head, filed):
    """Latest date on the cover page that is not after filing ("originally dated" and trust dates come earlier);
    failing that, the first such date in the opening; '' if none."""
    def dates(part):
        for m in DATE.finditer(part):
            month, day, year = m["m1"] or m["m2"], m["d1"] or m["d2"], m["y1"] or m["y2"]
            try:
                d = dt.date(int(year), MONTHS.index(month.capitalize()) + 1, int(day)).isoformat()
            except ValueError:
                continue
            if d <= filed:
                yield d
    return max(dates(head[:2000]), default="") or next(dates(head[:6000]), "")


def final(d, first):
    """Follow copy -> other side -> earlier version to the one agreement that is kept."""
    while d in first:
        d = first[d]
    return d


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
                if b["doc_id"] in kept or len(set(a["_sketch"]) & set(b["_sketch"])) < SKETCH * SAME_DEAL / 2:
                    continue
                if similarity(a["doc_id"], b["doc_id"]) >= SAME_DEAL:
                    kept[a["doc_id"]] = b["doc_id"]
                    break
    return kept


def restatements(rows):
    """{restated version: earlier version}. The first signed version stands for the deal."""
    order, kept = sorted(rows, key=lambda r: (r["signed"] or r["filed"], r["doc_id"])), {}
    for i, a in enumerate(order):
        if not a["restated"]:
            continue
        shared = {b["doc_id"]: len(set(a["_sketch"]) & set(b["_sketch"])) for b in order[:i] if b["doc_id"] not in kept}
        for b in sorted(shared, key=shared.get, reverse=True)[:3]:
            if shared[b] >= SKETCH * SAME_DEAL / 2 and similarity(a["doc_id"], b) >= SAME_DEAL:
                kept[a["doc_id"]] = b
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
    return {**row, "kind": kind, "signed": date, "words": len(ws), "drop": drop, "restated": bool(RESTATED.search(head[:KIND.search(head).end()])) if not drop else False,
            "_sketch": [] if drop else sorted(shingles(ws))[:SKETCH]}


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as ex:
        found = list(ex.map(measure, corpus.rows(), chunksize=20))
    print("measured", len(found), flush=True)
    keep = {r["doc_id"]: r for r in found if not r["drop"]}
    dup = copies({d: r["_sketch"] for d, r in keep.items()}, rank=lambda d: (keep[d]["filed"], d))
    deal = same_deal([r for d, r in keep.items() if d not in dup])
    again = restatements([r for d, r in keep.items() if d not in dup and d not in deal])
    first = {**dup, **deal, **again}
    dup = {d: final(k, first) for d, k in first.items()}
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
            "copies": len(dup) - len(deal) - len(again), "same_deal_other_filer": len(deal), "restated": len(again), "unique_agreements": len(out), "by_kind": dict(Counter(r["kind"] for r in out)),
            "dated_from_agreement": sum(r["date_from"] == "agreement" for r in out)}
    (OUT / "corpus_flow.json").write_text(json.dumps(flow, indent=2))
    print(json.dumps(flow, indent=2))
