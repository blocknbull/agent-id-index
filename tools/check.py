#!/usr/bin/env python3
"""Check data/apps.json before it is merged. Exits with an error if anything is wrong.

  python3 tools/check.py            # the shape of the data
  python3 tools/check.py --chain    # also that every address holds code on BNB Smart Chain
"""
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from chain import rpc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATEGORIES = {"launchpad", "token", "game", "market", "payments", "social", "identity", "tools"}


def main():
    apps = json.load(open(os.path.join(ROOT, "data", "apps.json"), encoding="utf-8"))
    bad, names, seen = [], set(), {}
    for a in apps:
        n = a.get("name", "?")
        for k in ("name", "category", "what_en", "what_zh"):
            if not a.get(k):
                bad.append(f"{n}: '{k}' is missing")
        if n.lower() in names:
            bad.append(f"{n}: listed twice")
        names.add(n.lower())
        if a.get("category") not in CATEGORIES:
            bad.append(f"{n}: unknown category {a.get('category')}")
        if a.get("site") and not a["site"].startswith("https://"):
            bad.append(f"{n}: the site must start with https://")
        for c in a.get("contracts", []):
            addr = c.get("address", "")
            if not re.fullmatch(r"0x[0-9a-fA-F]{40}", addr):
                bad.append(f"{n}: bad address {addr}")
                continue
            if not str(c.get("source_url", "")).startswith("https://"):
                bad.append(f"{n}: {addr} has no source link")
            if not c.get("role"):
                bad.append(f"{n}: {addr} has no role")
            if seen.setdefault(addr.lower(), n) != n:
                print(f"note: {addr} is listed by {seen[addr.lower()]} and {n}")
    if "--chain" in sys.argv:
        with ThreadPoolExecutor(6) as pool:
            codes = pool.map(lambda x: rpc("eth_getCode", [x, "latest"]), list(seen))
        bad += [f"{seen[x]}: {x} holds no code on BNB Smart Chain" for x, code in zip(seen, codes) if code in ("0x", None)]
    if bad:
        sys.exit("\n".join(bad))
    print("ok:", len(apps), "apps,", sum(len(a.get("contracts", [])) for a in apps), "contracts")


if __name__ == "__main__":
    main()
