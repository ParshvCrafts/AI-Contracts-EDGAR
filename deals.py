"""Check the hand-built deal ledger against the filed contracts.   Usage: python deals.py

Every row of data/deals.csv carries an exact quote. This fails if any quote is missing from its document, so no
number in the ledger rests on memory or a summary. Documents not in cache/ are downloaded (needs SEC_CONTACT).
"""
import csv, re, sys
from collections import defaultdict

import sec, texts
from scraper import HERE

LEDGER = HERE / "data" / "deals.csv"


def rows():
    with open(LEDGER, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def flat(s):
    return re.sub(r"\s+", " ", s)


def numbers(quote):
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", quote)]


def problems(row, text):
    out = []
    if flat(row["exact_quote"]) not in flat(text):
        out.append("quote not in the filed document")
    if row["max_usd"] and not any(abs(n - float(row["max_usd"])) <= 1 for n in numbers(row["exact_quote"])):
        out.append("dollar amount not in the quote")
    return out


def document(row):
    text = texts.load(row["doc_id"])
    if text is None:
        sec.require_contact()
        raw = sec.fetch(row["url"])
        text = texts.clean(texts.decode(raw)) if raw else ""
    return text


if __name__ == "__main__":
    ledger = rows()
    bad = [(r["recipient"], r["url"], p) for r in ledger for p in problems(r, document(r))]
    if bad:
        sys.exit("\n".join(map(str, bad)))
    print(f"{len(ledger)} rows, every quote and amount found in its filing")
    loans = defaultdict(list)
    for r in ledger:
        if r["type"] == "GPU loan":
            loans[r["recipient"]].append(int(r["max_usd"]))
    for who, v in loans.items():
        print(f"{who}: {len(v)} GPU loans, ${sum(v) / 1e9:.2f}B")
    print(f"total: {sum(map(len, loans.values()))} loans, ${sum(map(sum, loans.values())) / 1e9:.2f}B maximum commitments")
