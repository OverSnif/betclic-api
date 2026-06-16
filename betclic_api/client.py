"""
BetclicClient — main API client.
"""

import requests
from .proto import encode_field_varint, encode_field_string, grpc_frame
from .parser import (
    parse_frames, has_trailer,
    parse_matches_response, parse_match_detail_response, parse_search_response,
)
from .models import Match


_BASE_URL = "https://offering.begmedia.com/web/offering.access.api"

_HEADERS = {
    "Content-Type": "application/grpc-web+proto",
    "Accept": "*/*",
    "x-grpc-web": "1",
    "x-bg-ref-platform": "DESKTOP",
    "x-bg-regulation": "FR",
    "x-bg-ref-brand": "BETCLIC",
    "x-bg-ref-regulator-zone": "FR",
    "Origin": "https://www.betclic.fr",
    "Referer": "https://www.betclic.fr/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9",
}

# Maps friendly names to internal API sport slugs
SPORTS = {
    "football": "football",
    "tennis": "tennis",
    "basketball": "basketball",
    "rugby": "rugby_union",
    "handball": "handball",
    "hockey": "ice_hockey",
    "baseball": "baseball",
    "volleyball": "volleyball",
    "mma": "martial_arts",
    "american_football": "american_football",
    "formula_1": "formula_1",
    "cycling": "cycling",
    "golf": "golf",
    "nascar": "nascar",
    "snooker": "snooker",
    "biathlon": "biathlon",
    "boxing": "boxing",
    "sailing": "sailing",
    "speedway": "speedway",
    "table_tennis": "table_tennis",
    "australian_rules": "australian_rules",
    "rugby_league": "rugby_league",
}

# Market category codes for football (pass to get_match())
MARKET_CODES = {
    "result": "ca_ftb_rslt",
    "goals": "ca_ftb_goa",
    "score_handicap": "ca_ftb_cshcp",
    "top": "ca_ftb_top",
    "goalscorers": "ca_ftb_gsc",
    "props": "ca_ftb_prp",
}


class BetclicClient:
    """
    Unofficial Python client for the Betclic gRPC-web offering API.

    The API is served from offering.begmedia.com and requires no authentication
    for reading public odds data. All methods return typed dataclass instances.

    Example::

        from betclic_api import BetclicClient

        client = BetclicClient()

        # List football matches
        result = client.get_matches("football")
        for match in result["matches"]:
            print(match)

        # Get all markets for a specific match
        match = client.get_match(969343184683008)
        for market in match.markets:
            print(market.name, [(s.name, s.odds) for s in market.selections])

        # Search
        matches = client.search("PSG")
    """

    def __init__(self, locale: str = "fr", timeout: tuple = (5, 8)):
        self.locale = locale
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(_HEADERS)

    def _post(self, service: str, method: str, payload: bytes) -> list[dict]:
        url = f"{_BASE_URL}/{service}/{method}"
        resp = self._session.post(
            url, data=grpc_frame(payload), timeout=self.timeout, stream=True
        )
        resp.raise_for_status()

        raw = bytearray()
        try:
            for chunk in resp.iter_content(chunk_size=65536):
                raw.extend(chunk)
                if len(raw) > 5 and has_trailer(raw):
                    break
                if len(raw) > 200_000:
                    break
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError):
            pass
        finally:
            resp.close()

        if not raw:
            raise RuntimeError("Empty response from server")
        return parse_frames(bytes(raw))

    # ─── Public API ──────────────────────────────────────────────────────────

    def get_matches(self, sport: str = "football", offset: int = 0) -> dict:
        """
        Return upcoming and live matches for a given sport.

        Args:
            sport: Sport name (see ``betclic_api.SPORTS`` for valid values).
            offset: Pagination offset (page size is ~20 matches).

        Returns:
            ``{"matches": [Match, ...], "total": int}``
        """
        slug = SPORTS.get(sport, sport)
        payload = encode_field_string(1, slug)
        payload += encode_field_string(2, self.locale)
        payload += encode_field_varint(4, offset)
        payload += encode_field_varint(5, 40)

        frames = self._post(
            "offering.access.api.MatchService",
            "GetMatchesBySportWithNotifications",
            payload,
        )
        return parse_matches_response(frames)

    def get_match(self, match_id: int, market_code: str | None = None) -> Match:
        """
        Return detailed match data including all available markets and odds.

        Args:
            match_id: Internal Betclic match ID (obtained from ``get_matches``).
            market_code: Optional market category filter (see ``betclic_api.MARKET_CODES``).
                         If omitted, returns the default market bundle.

        Returns:
            ``Match`` dataclass with populated ``markets`` field.
        """
        payload = encode_field_varint(1, match_id)
        payload += encode_field_string(2, self.locale)
        if market_code:
            payload += encode_field_string(3, market_code)

        frames = self._post(
            "offering.access.api.MatchService",
            "GetMatchWithNotification",
            payload,
        )
        return parse_match_detail_response(frames)

    def search(self, query: str) -> list[Match]:
        """
        Search for matches by team name, player name, or competition.

        Args:
            query: Free-text search string (e.g. "PSG", "Medvedev", "Ligue 1").

        Returns:
            List of ``Match`` objects matching the query.
        """
        payload = encode_field_string(1, query)
        payload += encode_field_string(2, self.locale)

        try:
            frames = self._post(
                "offering.access.api.SearchService",
                "SearchMatchesWithNotifications",
                payload,
            )
            return parse_search_response(frames)
        except Exception:
            return []

    def get_live(self, sport: str = "football") -> list[Match]:
        """Return only the currently live matches for a sport."""
        result = self.get_matches(sport)
        return [m for m in result["matches"] if m.is_live]
