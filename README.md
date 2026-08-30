# betclic-api

> **Unofficial** Python client for the Betclic sports-betting offering API.  
> Not affiliated with or endorsed by Betclic Everest Group.

Betclic's web application communicates with a gRPC-web backend at `offering.begmedia.com`. This library wraps that API so you can query live and upcoming matches, odds, and markets from Python without a browser.

No authentication is required — the endpoint is public and responds with `Access-Control-Allow-Origin: *`.

---

## Features

- List matches by sport (football, tennis, basketball, and 20+ more)
- Get full market details for any match (1X2, Over/Under, BTTS, correct score, goalscorers, handicap…)
- Search by team name, player, or competition
- Filter live matches
- Clean typed dataclass models (`Match`, `Market`, `Selection`)
- Zero dependencies beyond `requests` and `rich`
- CLI included (`betclic` command)

---

## Installation

```bash
pip install betclic-api
```

Or from source:

```bash
git clone https://github.com/TapsHTS/betclic-api.git
cd betclic-api
pip install -e .
```

**Requirements:** Python 3.10+

---

## Quick start

```python
from betclic_api import BetclicClient

client = BetclicClient()

# List upcoming football matches
result = client.get_matches("football")
for match in result["matches"]:
    print(match)
# France - Sénégal [Coupe du Monde 2026] — 16/06 19:00 [LIVE]
# Vikingur Reykjavik - KR Reykjavik [Islande Úrvalsdeild] — 16/06 19:15

# Get all markets and odds for a match
match = client.get_match(969343184683008)
print(match.name)          # France - Sénégal
for market in match.markets:
    print(f"  {market.name}")
    for sel in market.selections:
        print(f"    {sel.name}: {sel.odds}")

# Get a specific market category
from betclic_api import MARKET_CODES
match = client.get_match(969343184683008, market_code=MARKET_CODES["goals"])

# Search
matches = client.search("PSG")
for m in matches:
    print(m, m.id)

# Live matches only
live = client.get_live("tennis")
```

---

## CLI

```bash
betclic matches football
betclic live tennis
betclic search "Medvedev"
betclic detail 969343184683008
betclic odds 969343184683008 goals
betclic sports
```

**Available market codes for `odds`:** `result`, `goals`, `score_handicap`, `top`, `goalscorers`, `props`

---

## Scripts

`scripts/fetch_1x2_odds.py` fetches 1X2 (match result) odds for every football match on a given day and exports them to CSV and JSON:

```bash
python scripts/fetch_1x2_odds.py                          # today's matches
python scripts/fetch_1x2_odds.py --date 2026-08-30         # specific date
python scripts/fetch_1x2_odds.py --sport football --output out/odds --sleep 0.5
```

---

## Supported sports

| Key | Sport |
|-----|-------|
| `football` | Football / Soccer |
| `tennis` | Tennis |
| `basketball` | Basketball |
| `rugby` | Rugby XV |
| `handball` | Handball |
| `hockey` | Ice Hockey |
| `baseball` | Baseball |
| `volleyball` | Volleyball |
| `mma` | Mixed Martial Arts |
| `american_football` | American Football |
| `formula_1` | Formula 1 |
| `cycling` | Cycling |
| `golf` | Golf |
| `nascar` | NASCAR |
| `snooker` | Snooker |
| `boxing` | Boxing |
| `biathlon` | Biathlon |
| `table_tennis` | Table Tennis |
| `sailing` | Sailing |
| `rugby_league` | Rugby League |
| `australian_rules` | Australian Rules Football |

---

## API reference

### `BetclicClient(locale="fr", timeout=(5, 8))`

| Method | Description |
|--------|-------------|
| `get_matches(sport, offset=0)` | Returns `{"matches": [Match], "total": int}` |
| `get_match(match_id, market_code=None)` | Returns `Match` with `.markets` populated |
| `search(query)` | Returns `[Match]` |
| `get_live(sport)` | Returns `[Match]` filtered to live only |

### Models

```python
@dataclass
class Match:
    id: int
    name: str          # "France - Sénégal"
    date: str          # ISO 8601
    competition: str
    is_live: bool
    teams: list[Team]
    markets: list[Market]

@dataclass
class Market:
    name: str
    suspended: bool
    selections: list[Selection]

@dataclass
class Selection:
    name: str
    odds: float        # decimal odds, e.g. 1.85
```

---

## How it works

Betclic's frontend uses gRPC-web (binary protobuf over HTTP/2) to fetch odds in real-time. This library:

1. Manually encodes protobuf request messages (no `.proto` files needed)
2. Wraps them in gRPC-web frames (`0x00` flag + 4-byte length prefix)
3. POSTs to `https://offering.begmedia.com/web/offering.access.api/…`
4. Reads the streaming response until the trailer frame (`0x80` flag)
5. Decodes the binary protobuf response into Python dataclasses

The server keeps the connection open for live-update pushes; the client reads only the initial data frame then closes the connection.

---

## Disclaimer

This project is **not affiliated with, authorized, maintained, sponsored or endorsed by Betclic** or any of its affiliates or subsidiaries.

Use of this library is subject to [Betclic's Terms of Service](https://www.betclic.fr). In particular:

- Do **not** use this for automated betting or commercial services without Betclic's explicit permission.
- Respect reasonable rate limits — do not hammer the API with concurrent requests.
- This library is intended for **personal, educational, and research use only**.

The authors accept no liability for any misuse of this software.

---

## License

MIT © [TapsHTS](https://github.com/TapsHTS)
