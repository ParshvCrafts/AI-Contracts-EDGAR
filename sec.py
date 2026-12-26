"""One polite HTTP client for every SEC request: shared rate limit, retries, clear failures."""
import json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request

SEARCH = "https://efts.sec.gov/LATEST/search-index"
MIN_GAP = 0.15                   # seconds between requests across all threads (SEC allows 10/s)
RETRIES = 8                      # the search API fails at random (~10% HTTP 500), so retry soon, then back off
_lock, _next = threading.Lock(), 0.0


def contact():
    return os.environ.get("SEC_CONTACT", "").strip()


def require_contact():
    if not contact():
        sys.exit("Set SEC_CONTACT to your email: sec.gov refuses document downloads without a contact.")


def _wait_turn():
    global _next
    with _lock:
        now = time.monotonic()
        turn = max(now, _next)
        _next = turn + MIN_GAP
    time.sleep(turn - now)


def fetch(url):
    """Body bytes, or None on 404. Raises RuntimeError after repeated failures."""
    agent = f"ai-contracts-edgar research {contact()}".strip()
    err = ""
    for attempt in range(RETRIES):
        _wait_turn()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = repr(e)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = repr(e)
        time.sleep(2 ** attempt / 2)
    raise RuntimeError(f"failed after {RETRIES} tries: {url} ({err})")


def search(q, start, end, frm=0):
    """One page (100 hits) of EDGAR full-text search. The API reports some errors as JSON with HTTP 200."""
    url = SEARCH + "?" + urllib.parse.urlencode(
        {"q": q, "dateRange": "custom", "startdt": start, "enddt": end, "from": frm})
    for attempt in range(RETRIES):
        body = fetch(url)
        try:
            data = json.loads(body or b"{}")
        except json.JSONDecodeError:
            data = {}
        if "hits" in data:
            return data
        time.sleep(2 ** attempt / 2)
    raise RuntimeError(f"search returned no result object: {url}")


FOREIGN_FORMS = ("20-F", "40-F", "6-K", "F-1", "F-4")   # these number their exhibits differently


def is_exhibit(src, prefix):
    """EX-2 must not match EX-21; foreign forms number their exhibits differently."""
    ft = (src.get("file_type") or "").upper()
    return (ft == prefix or ft.startswith((prefix + ".", prefix + "("))) \
        and (src.get("form") or "").split("/")[0] not in FOREIGN_FORMS


def list_hits(q, y, m, d1, d2):
    first = search(q, f"{y}-{m:02d}-{d1:02d}", f"{y}-{m:02d}-{d2:02d}")
    total = first["hits"]["total"]
    if total["relation"] != "eq":                      # over the API's 10,000-hit cap: split the dates
        if d1 == d2:
            raise RuntimeError(f"{q} {y}-{m}-{d1}: more than 10,000 hits in one day")
        mid = (d1 + d2) // 2
        return {**list_hits(q, y, m, d1, mid), **list_hits(q, y, m, mid + 1, d2)}
    pages = [first] + [search(q, f"{y}-{m:02d}-{d1:02d}", f"{y}-{m:02d}-{d2:02d}", f)
                       for f in range(100, total["value"], 100)]
    return {h["_id"]: h["_source"] for p in pages for h in p["hits"]["hits"]}
