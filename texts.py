"""Download the full text of every priority 1-2 contract.   Usage: python texts.py   (resumable)

Reads output/documents.csv, writes cache/text/<id>.txt.gz (readable text, paragraphs kept).
A missing document (404) is stored as an empty file so reruns skip it; other failures are listed, not hidden.
"""
import csv, gzip, hashlib, html, re, sys
from concurrent.futures import ThreadPoolExecutor

import sec
from scraper import CACHE, OUT

TEXTS = CACHE / "text"
BLOCK = re.compile(r"(?i)</?(p|div|br|tr|table|h[1-6]|li|ul|ol|hr|page)\b[^>]*>")


def path(doc_id):
    return TEXTS / (hashlib.sha1(doc_id.encode()).hexdigest()[:16] + ".txt.gz")


def clean(raw):
    """HTML -> text. Block tags become line breaks so clauses stay separate paragraphs."""
    raw = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?is)<ix:header>.*?</ix:header>", " ", raw)
    raw = re.sub(r"<[^>]+>", " ", BLOCK.sub("\n", raw))
    lines = (re.sub(r"[ \t\xa0\u200b\r\f\v]+", " ", x).strip() for x in html.unescape(raw).split("\n"))
    return "\n".join(x for x in lines if x)


def load(doc_id):
    p = path(doc_id)
    if not p.exists():
        return None
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return f.read()


def contracts():
    with open(OUT / "documents.csv", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["priority"] in ("1", "2")]


def decode(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:                         # older filings use Windows-1252 quotes and dashes
        return raw.decode("cp1252", "replace")


def save(row):
    try:
        raw = sec.fetch(row["url"])
    except RuntimeError as e:
        return str(e)
    p = path(row["doc_id"])
    tmp = p.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        f.write(clean(decode(raw)) if raw else "")
    tmp.replace(p)


def download(rows):
    """Fetch every row not already in cache/text. Stops early if the SEC starts refusing."""
    TEXTS.mkdir(parents=True, exist_ok=True)
    todo = [r for r in rows if not path(r["doc_id"]).exists()]
    print(f"{len(rows)} contracts, {len(todo)} to download", flush=True)
    failed = []
    with ThreadPoolExecutor(8) as ex:
        for i, err in enumerate(ex.map(save, todo), 1):
            if err:
                failed.append(err)
                if len(failed) >= 25:
                    ex.shutdown(cancel_futures=True)
                    sys.exit("25 failures, stopping: SEC may be throttling.\n" + "\n".join(failed[-3:]))
            if i % 250 == 0:
                print(f"{i}/{len(todo)}", flush=True)
    print(f"done, {len(failed)} failed", *failed, sep="\n")


if __name__ == "__main__":
    sec.require_contact()
    download([r for r in contracts() if not r["url"].endswith("-index.htm")])
