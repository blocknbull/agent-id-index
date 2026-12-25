#!/usr/bin/env python3
"""Count Agent ID registrations per day from the registry's own events.

  python3 tools/registrations.py            # full history, needs a PublicNode token
  python3 tools/registrations.py --recent   # last ~9,000 blocks, needs no token (a test)

The registry has no total. Its docs (docs.space.id/agent-id) say to index two events,
Registered and AdminRegistered, from block 127950748, and that a registration is final.
So the number of Agent IDs is the number of those events.

Old blocks need a free personal token from PublicNode. Put it on one line in the file
.publicnode-token next to README.md. Git ignores that file. The token only reads.

Progress is saved in .cache/ as it goes, so a stopped run carries on. The first run takes several minutes.
Writes data/registrations.json: totals per UTC day. No names or addresses are kept.
"""
import collections
import datetime
import json
import os
import sys
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor

from chain import REGISTRY, rpc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache", "registrations.json")
URL = "https://bsc-rpc.publicnode.com"
START = 127950748
SPAN = 9000    # the node allows 10,000 blocks a call
FINAL = 50     # stay this far behind the head
WORKERS = 4
TOPICS = {
    "0x663d34a86c6277aafbd5c6912c96cc5df091e6702ea3ea91b8f378adcbd8a5e5": "Registered",
    "0x30eec1fe44831cb1c3184c97424b7cc3ce97a1140c19f9e7bcb591019d215976": "AdminRegistered",
}


def token():
    path = os.path.join(ROOT, ".publicnode-token")
    return open(path).read().strip() if os.path.exists(path) else ""


def count(lo, hi, url):
    """Registrations in blocks lo to hi: {day: {event: n}}. Waits and tries again if the node is busy."""
    ask = [{"address": REGISTRY, "topics": [list(TOPICS)], "fromBlock": hex(lo), "toBlock": hex(hi)}]
    for attempt in range(7):
        try:
            found = rpc("eth_getLogs", ask, url, timeout=60)
            break
        except urllib.error.HTTPError as ex:
            if ex.code not in (429, 500, 502, 503, 504):
                raise SystemExit(f"PublicNode answered {ex.code} for block {lo}. Run again to carry on.") from None
            time.sleep(float(ex.headers.get("Retry-After") or 2 ** attempt))
        except (OSError, ValueError):  # a dropped connection or a cut-off answer
            time.sleep(2 ** attempt)
    else:
        raise SystemExit(f"No answer for block {lo}. Run again to carry on.")
    days = {}
    for e in found:
        if e.get("removed"):
            continue
        day = datetime.datetime.fromtimestamp(int(e["blockTimestamp"], 16), datetime.timezone.utc).date().isoformat()
        kind = TOPICS[e["topics"][0]]
        days.setdefault(day, {})[kind] = days.setdefault(day, {}).get(kind, 0) + 1
    return days


def main():
    recent = "--recent" in sys.argv
    tok = token()
    if not recent and not tok:
        sys.exit("No token. Old blocks need a free PublicNode token in .publicnode-token (see the top of this file).")
    head = int(rpc("eth_blockNumber", [], URL), 16) - FINAL
    if recent:
        got = count(head - SPAN + 1, head, URL)
        return print("last", SPAN, "blocks:", got, "| test only, nothing written")

    done = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    todo = [lo for lo in range(START, head + 1, SPAN) if str(lo) not in done]
    tail = {}
    with ThreadPoolExecutor(WORKERS) as pool:
        for i in range(0, len(todo), 40):
            part = todo[i:i + 40]
            for lo, days in zip(part, pool.map(lambda x: count(x, min(x + SPAN - 1, head), URL + "/" + tok), part)):
                # an unfinished last range is counted but not saved, so the next run reads it in full
                (done if lo + SPAN - 1 <= head else tail)[str(lo)] = days
            json.dump(done, open(CACHE, "w"))
            print(f"{min(i + 40, len(todo))} of {len(todo)} ranges", flush=True)

    per_day, kinds = collections.Counter(), collections.Counter()
    for days in list(done.values()) + list(tail.values()):
        for day, n in days.items():
            per_day[day] += sum(n.values())
            kinds.update(n)
    out = {"registry": REGISTRY, "from_block": START, "to_block": head, "total": sum(per_day.values()),
           "by_event": dict(kinds), "per_day_utc": dict(sorted(per_day.items())),
           "note": "One event is one Agent ID. The registry never removes or changes one. The last day may be incomplete."}
    with open(os.path.join(ROOT, "data", "registrations.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print("total:", out["total"], out["by_event"], "to block", head)


if __name__ == "__main__":
    main()
