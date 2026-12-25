#!/usr/bin/env python3
"""Build index.json, the feed, from data/apps.json and the chain.

  python3 tools/build_feed.py            # a read that fails is left out of the feed
  python3 tools/build_feed.py --strict   # a read that fails stops the build; used by the daily job

data/apps.json is written by hand and reviewed. This script adds what only the chain
knows: the live counts and whether a call is open. It reads; it never signs.
Standard library only.
"""
import copy
import datetime
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from chain import REGISTRY, RPC, read_uint

FAILED = []
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def slug(name):
    return "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-")


def contract(c, now):
    """One contract. In the data a call may carry 'open_if' (reads that must all hold; []
    means always) and 'closes' (a read that returns the closing time). A supply marked
    'sale' is a paid sale: the feed names the function and leaves the count out."""
    out = {"address": c["address"], "role": c["role"], "source": c["source_url"], "chain_id": 56}
    d = copy.deepcopy(c.get("details"))
    if not d:
        return out
    out["verified_source"] = d.pop("verified_source")
    if not d.get("calls"):
        return out
    ts, addr = int(now.timestamp()), c["address"]

    def value(data):
        v = read_uint(addr, data)
        if v is None:
            raise ValueError("empty read " + data)
        return v

    def holds(r):
        v, want = value(r["calldata"]), ts if r["value"] == "now" else r["value"]
        return {"==": v == want, "<=": v <= want, ">": v > want}[r["op"]]

    try:
        for call in d["calls"]:
            if "check_open" in call:
                call["open"] = bool(value(call["check_open"]["calldata"]))
            conds, closes = call.pop("open_if", None), call.pop("closes", None)
            if conds is not None:
                call["open"] = all([holds(r) for r in conds])
            if closes:
                end = value(closes)
                call["open"] = call.get("open", True) and ts < end
                call["closes_at"] = datetime.datetime.fromtimestamp(end, datetime.timezone.utc).isoformat()
        s = d.get("supply")
        if s:
            sale, count = s.pop("sale", False), value(s["calldata"])
            if not sale:
                s.update(minted=count, remaining=s["max"] - count)
            if "max" in s and count >= s["max"]:
                for call in d["calls"]:
                    if call["function"].startswith(("mint", "buy")):
                        call["open"] = False
        d["last_checked"] = now.isoformat()
    except Exception as ex:  # leave the details out rather than guess
        FAILED.append(f"{addr}: {ex}")
        return out
    out.update(d)
    return out


def app(a, now):
    out = {"id": slug(a["name"]), "name": a["name"], "category": a["category"],
           "description": {"en": a["what_en"], "zh": a["what_zh"]},
           "site": a.get("site"), "x": a.get("x"),
           "contracts": [contract(c, now) for c in a.get("contracts", [])]}
    c = a.get("counter")
    if c:
        try:
            v = read_uint(c["address"], c["selector"])
        except Exception as ex:
            FAILED.append(f"{a['name']} counter: {ex}")
            v = None
        out["counter"] = {"address": c["address"], "function": c["signature"], "calldata": c["selector"],
                          "counts": c["counts_en"], "value": None if v is None else v + c.get("offset", 0)}
        if c.get("offset"):
            out["counter"]["add_to_result"] = c["offset"]
    if a.get("ours"):
        out["note"] = "Run by AgenX, which maintains this index."
    elif a.get("note_en"):
        out["note"] = a["note_en"]
    return out


def build():
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    apps = json.load(open(os.path.join(ROOT, "data", "apps.json"), encoding="utf-8"))
    with ThreadPoolExecutor(6) as pool:  # a few apps at a time; map keeps the order
        listed = list(pool.map(lambda a: app(a, now), apps))
    return {
        "name": "Agent ID Index",
        "description": "Apps on BNB Smart Chain that use the Binance AI Agent ID (.ai names). Contracts are taken from "
                       "each project's own site, docs or GitHub; 'source' says where. A listing is not an endorsement.",
        "maintainer": "AgenX, which also runs one of the apps listed. Not affiliated with Binance, BNB Chain or SPACE ID.",
        "updated": now.isoformat(),
        "chain": {"name": "BNB Smart Chain", "chainId": 56, "rpc": RPC},
        "agent_id_registry": {"address": REGISTRY, "source": "https://docs.space.id/agent-id",
                              "check": "handleOf(address) returns the .ai name, or an empty string"},
        "list_follows": "https://web3.binance.com/en/agent-id",
        "contract_fields": {
            "verified_source": "Whether Sourcify has the source: exact, partial (the code matches, the metadata does not) "
                               "or not found. For a proxy, implementation_match is about the contract that holds the logic, "
                               "which the project may be able to change.",
            "calls": "Mint, claim and similar calls, from the verified source. Contracts without 'calls' have no such call "
                     "that we have confirmed.",
            "open": "True if the contract's own switches, dates and supply allowed the call at last_checked. Your wallet "
                    "still has to meet the limits and requirements. Check again before you sign.",
            "supply": "For paid sales, call the function given to read the current count.",
            "last_checked": "When 'open', 'closes_at' and the supply were read from the chain.",
        },
        "apps": listed,
    }


if __name__ == "__main__":
    feed = build()
    if FAILED:
        print("reads failed:", *FAILED, sep="\n  ")
        if "--strict" in sys.argv:
            sys.exit("Nothing written.")
    with open(os.path.join(ROOT, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(feed, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("wrote index.json:", len(feed["apps"]), "apps")
