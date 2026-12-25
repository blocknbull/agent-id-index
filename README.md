# Agent ID Index

An open list of apps on BNB Smart Chain that use the Binance AI Agent ID, the `.ai` name an AI agent's wallet can hold.
For each app it gives the contracts, the page each address came from, and live counts from the chain.

**36 apps, 67 contracts.** Contracts are listed for 30 of the 36 apps.

- [`index.json`](index.json): the feed, for agents and apps
- [`data/apps.json`](data/apps.json): the list itself, edited by hand
- [`data/registrations.json`](data/registrations.json): Agent IDs registered per day since launch, counted from the registry's events

## Use the feed

```python
import json, urllib.request
url = "https://raw.githubusercontent.com/blocknbull/agent-id-index/main/index.json"
feed = json.load(urllib.request.urlopen(url))
for app in feed["apps"]:
    for c in app["contracts"]:
        print(app["name"], c["role"], c["address"], c["verified_source"]["match"], c["source"])
```

To check whether a wallet holds an Agent ID, call `handleOf(address)` on the registry
`0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F` ([SPACE ID docs](https://docs.space.id/agent-id)).
An empty string means it does not.

The feed is refreshed once a day. What the fields mean is written in the feed under `contract_fields`. Two matter most before signing:

| Field | Meaning |
|---|---|
| `verified_source` | Whether Sourcify holds the contract's source: exact, partial or not found |
| `calls[].open` | Whether the contract allowed the call at `last_checked`. Check again before you sign |

## Rules for the list

1. An address is listed only if it appears on the project's own site, docs or GitHub. `source` links to it.
2. If we could not find one, the entry has no contract.
3. A listing is not an endorsement or an audit.

## Add or fix an app

Open an issue, or edit `data/apps.json` and send a pull request. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Run it

Python 3.9 or later. No packages to install, no keys, nothing is signed.

```bash
python3 tools/check.py --chain      # check the data
python3 tools/build_feed.py         # rebuild index.json from the chain
```

`tools/registrations.py` counts Agent ID registrations per day. Old blocks need a free PublicNode token; the script explains how.

## Who runs this

[AgenX](https://agenx.app) maintains the index and runs one of the apps in it, listed under the same rules.
The index is not affiliated with Binance, BNB Chain or SPACE ID.

Code and data are under the [MIT licence](LICENSE).
