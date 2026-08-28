"""One fetch policy for every metadata API call in this project.

audit-v02 F003 established the rule: **an API failure is never a negative
observation.** It was applied to `retrieval_tests_v19.py` and to nothing else,
and on 2026-08-27 the omission cost three artifacts. OpenAlex returned 429 to
`draw_strata_v11`, `screen_strata_v11` and `draw_sample_v04`; each has its own
`get()` returning `None` on failure, and each caller does

    page = get(url)
    if not page or not page.get("results"):
        break

so a rate limit silently ends the draw. The crash that followed --
`IndexError: list index out of range` when writing zero rows -- was the lucky
case. **Had the limit arrived one page later the script would have written a
smaller sample and exited 0**, and a truncated stratified draw is
indistinguishable from a complete one once it is in a CSV.

Two copies of a policy is how the original defect propagated, so there is now
one. Every caller that reads metadata should import from here.

PDF retrieval is deliberately NOT covered. A publisher refusing an automated
download is a real observation there, recorded as an exclusion and not
circumvented (DATA_PROVENANCE.md §2), and making it raise would convert a
documented limitation into a crash.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

DEFAULT_UA = "T3-audited-guarantees (mailto:hkbigdream@gmail.com)"
PACE_SECONDS = 0.15          # be a polite client of a free public index
MAX_BACKOFF = 30.0

# Separate budgets, because the two failures want opposite treatment.
#
# A rate limit is temporary and worth waiting out. A hung or unreachable host is
# not, and patience there is expensive: the first version of this module gave
# every failure five attempts at a 60-second timeout, so ONE unreachable URL
# could occupy five minutes. Across a regeneration that is the difference
# between a run finishing and a run being abandoned -- and an abandoned run is
# how the receipt goes stale, which is how the whole gate stops meaning
# anything. Measured, not assumed: a probe of a nonexistent endpoint sat for
# over two minutes before this split existed.
RATE_LIMIT_ATTEMPTS = 5      # 429/503 -- back off and wait
ERROR_ATTEMPTS = 2           # timeouts, DNS, resets -- try twice, then stop
DEFAULT_TIMEOUT = 30


class RetrievalError(RuntimeError):
    """A metadata lookup did not succeed. NEVER a negative observation."""


def get_json(url: str, *, ua: str = DEFAULT_UA,
             timeout: int = DEFAULT_TIMEOUT) -> dict:
    """Fetch and parse JSON, or raise.

    Honours Retry-After on 429/503; fails fast on any other 4xx; retries a
    transport error once. The implementations this replaces retried three times
    with **no delay**, which is three more requests a rate limiter has already
    refused, and then returned None so the caller treated it as data.
    """
    last: Exception | None = None
    attempt = rate_limited = errors = 0
    while True:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode()
            time.sleep(PACE_SECONDS)
            return json.loads(body)
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 503):
                rate_limited += 1
                if rate_limited >= RATE_LIMIT_ATTEMPTS:
                    break
                wait = float(e.headers.get("Retry-After") or 0) or 2 ** attempt
                time.sleep(min(wait, MAX_BACKOFF))
                attempt += 1
                continue
            break                     # any other 4xx/5xx: not worth retrying
        except Exception as e:        # noqa: BLE001 -- re-raised below
            last = e
            errors += 1
            if errors >= ERROR_ATTEMPTS:
                break
            time.sleep(2 ** attempt)
            attempt += 1
    n = rate_limited or errors
    raise RetrievalError(f"lookup failed after {n} attempt(s): {url} :: {last}")


def require_rows(rows: list, what: str, produced_by: str) -> list:
    """Refuse to write an empty result set.

    An empty draw is not a draw. Writing one produces a CSV that looks like a
    completed run, and the IndexError that used to happen instead was luck
    rather than a check.
    """
    if not rows:
        raise RetrievalError(
            f"{what} is empty. Nothing was collected, so there is no result to "
            f"write. If this followed a rate limit, the run must be repeated, "
            f"not recorded. Producer: {produced_by}")
    return rows
