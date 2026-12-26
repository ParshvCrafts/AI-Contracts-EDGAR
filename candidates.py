"""List every contract that must be read for the deal ledger.   Usage: python candidates.py   (offline)

A fixed rule replaces picking deals by hand. A unique EX-10 contract filed since 2023 qualifies if
(a) it uses computing terms (GPU, NVIDIA, high-performance computing ...) 10+ times, or 3+ times and at least once per 1,000 words, or
(b) it matched a search for an AI company's name and names an amount of $100 million or more.
Each one was read; data/deal_candidates.csv records the decision. This script checks the rule still gives the same list.
"""
import csv, sys

from scraper import HERE, OUT

LIST = HERE / "data" / "deal_candidates.csv"


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def qualifies(r, party):
    compute = int(r["compute"])
    return compute >= 10 or (compute >= 3 and float(r["compute_per_1k"]) >= 1) or (r["doc_id"] in party and float(r["max_dollars"]) >= 1e8)


if __name__ == "__main__":
    names = {q["query_id"] for q in read(OUT / "queries.csv") if q["family"] == "PARTY"}
    party = {m["doc_id"] for m in read(OUT / "matches.csv") if m["query_id"] in names}
    due = {r["doc_id"] for r in read(OUT / "features.csv") if r["doc_type"] == "Contract exhibit" and r["filed"] >= "2023"
           and not r["copy_of"] and qualifies(r, party)}
    done = {r["doc_id"] for r in read(LIST) if r["found_by"] == "rule"}
    print(f"{len(due)} contracts qualify, {len(due - done)} not read yet, {len(done - due)} no longer qualify")
    sys.exit(due != done)
