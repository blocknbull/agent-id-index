"""Small read-only helpers for BNB Smart Chain. Standard library only. No keys, no signing."""
import json
import urllib.request

RPC = "https://bsc-dataseed.bnbchain.org"
REGISTRY = "0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F"  # docs.space.id/agent-id


def rpc(method, params, url=RPC, headers=None, timeout=20):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    head = {"content-type": "application/json", "user-agent": "agent-id-index"}
    head.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, body, head), timeout=timeout) as r:
        res = json.load(r)
    if "error" in res:
        raise RuntimeError(res["error"])
    return res["result"]


def read_uint(to, data):
    """The first 32-byte word an eth_call returns, as an integer. None if it returns nothing."""
    res = rpc("eth_call", [{"to": to, "data": data}, "latest"])
    return int(res[:66], 16) if res and len(res) >= 66 else None
