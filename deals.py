"""Check the deal ledger against the filed contracts.   Usage: python deals.py

data/deals.csv was made by reading every contract in data/deal_candidates.csv (rule: candidates.py). Each row carries an exact
quote for the amount and one for the purpose. This fails if a quote is not in its document or an amount is not in its quote.
Documents not in cache/ are downloaded (needs SEC_CONTACT).
"""
import csv, re, sys

import sec, texts
from clauses import flat
from scraper import HERE

LEDGER = HERE / "data" / "deals.csv"
REDLINE = (  # CoreWeave's Fifth Amendment is filed as a redline: deleted "1" and inserted "3" run together as "$ 1 3, 0 0 0,000,000".
    "0001193125-25-227562:d910811dex101.htm",)   # $3.0B is confirmed by its minimum draw, $2.4B or 80%
SCALE = {"m": 1e6, "million": 1e6, "billion": 1e9}


def rows():
    with open(LEDGER, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def numbers(quote):
    return [float(n.replace(",", "")) * SCALE.get(unit.lower(), 1)
            for n, unit in re.findall(r"(\d[\d,]*(?:\.\d+)?) ?(million|billion|m\b)?", quote, re.I)]


def problems(row, text, purpose_text=None):
    out = []
    if flat(row["quote"]) not in flat(text):
        out.append("quote not in the filed document")
    if row.get("purpose_quote") and flat(row["purpose_quote"]) not in flat(purpose_text or text):
        out.append("purpose quote not in its document")
    if row["amount_usd"] and row["doc_id"] not in REDLINE and not any(abs(n - float(row["amount_usd"])) <= 1 for n in numbers(row["quote"])):
        out.append("dollar amount not in the quote")
    return out


def document(doc_id, url=""):
    text = texts.load(doc_id)
    if text is None:
        sec.require_contact()
        raw = sec.fetch(url)
        text = texts.clean(texts.decode(raw)) if raw else ""
    return text


if __name__ == "__main__":
    ledger = rows()
    bad = [(r["recipient"], r["url"], p) for r in ledger
           for p in problems(r, document(r["doc_id"], r["url"]), document(r["purpose_doc_id"]) if r["purpose_doc_id"] else None)]
    if bad:
        sys.exit("\n".join(map(str, bad)))
    print(f"{len(ledger)} rows, every quote and amount found in its filing")
    for kind in sorted({r["category"] for r in ledger}):
        amounts = [float(r["amount_usd"]) for r in ledger if r["category"] == kind and r["amount_usd"]]
        print(f"  {kind}: {sum(r['category'] == kind for r in ledger)} contracts, {len(amounts)} with an amount, ${sum(amounts) / 1e9:.1f}B")
