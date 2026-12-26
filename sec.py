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
