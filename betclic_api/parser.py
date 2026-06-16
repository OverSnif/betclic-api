"""
Protobuf response parsers for Betclic's gRPC-web API.

Field numbers were determined by inspecting network traffic from
the Betclic web application (www.betclic.fr).
"""

import struct
from .proto import decode_protobuf, try_decode_string, decode_fixed64_as_double
from .models import Match, Team, Market, Selection


def parse_frames(raw: bytes) -> list[dict]:
    """Split raw HTTP response body into gRPC-web frames."""
    frames = []
    pos = 0
    while pos + 5 <= len(raw):
        flags = raw[pos]
        length = struct.unpack(">I", raw[pos + 1 : pos + 5])[0]
        pos += 5
        frame_data = raw[pos : pos + length]
        pos += length
        frames.append({"flags": flags, "data": frame_data})
    return frames


def has_trailer(raw: bytes) -> bool:
    """Return True if the data stream contains a gRPC trailer frame (0x80)."""
    pos = 0
    while pos + 5 <= len(raw):
        flags = raw[pos]
        length = struct.unpack(">I", raw[pos + 1 : pos + 5])[0]
        pos += 5 + length
        if flags == 0x80:
            return True
    return False


def _parse_selection(data: bytes) -> Selection | None:
    f = decode_protobuf(data)
    name = None
    for fn in [10, 11, 2, 3]:
        if fn in f:
            name = try_decode_string(f[fn][0])
            if name:
                break
    if not name:
        return None
    odds = None
    if 12 in f:
        ob = f[12][0]
        if isinstance(ob, (bytes, bytearray)) and len(ob) == 8:
            v = decode_fixed64_as_double(ob)
            if v and 1.0 < v < 10000.0:
                odds = round(v, 2)
    if odds is None:
        return None
    return Selection(name=name, odds=odds)


def _extract_selections(market_data: bytes) -> list[Selection]:
    f = decode_protobuf(market_data)
    selections = []

    # Pattern A: field 16 → direct selections (1X2, moneyline)
    if 16 in f:
        for sel_data in f[16]:
            if isinstance(sel_data, (bytes, bytearray)):
                sel = _parse_selection(sel_data)
                if sel:
                    selections.append(sel)

    # Pattern B: field 10 → groups → items → selections (O/U, handicap)
    if not selections and 10 in f:
        for group_data in f[10]:
            if isinstance(group_data, (bytes, bytearray)):
                gf = decode_protobuf(group_data)
                for item in gf.get(1, []):
                    if isinstance(item, (bytes, bytearray)):
                        item_f = decode_protobuf(item)
                        sub_items = item_f.get(1, [])
                        for sub in sub_items:
                            if isinstance(sub, (bytes, bytearray)):
                                sel = _parse_selection(sub)
                                if sel:
                                    selections.append(sel)
                        if not sub_items:
                            sel = _parse_selection(item)
                            if sel:
                                selections.append(sel)

    # Pattern C: field 13 → sub-markets (correct score, etc.)
    if not selections and 13 in f:
        for sub_mkt in f[13]:
            if isinstance(sub_mkt, (bytes, bytearray)):
                selections.extend(_extract_selections(sub_mkt))

    return selections


def _extract_markets(match_data: bytes) -> list[Market]:
    f = decode_protobuf(match_data)
    markets = []

    for wrapper_data in f.get(11, []):
        if not isinstance(wrapper_data, (bytes, bytearray)):
            continue
        wf = decode_protobuf(wrapper_data)
        sources = wf.get(3, []) + wf.get(1, [])
        for market_data in sources:
            if not isinstance(market_data, (bytes, bytearray)):
                continue
            mf = decode_protobuf(market_data)
            name = None
            for fn in [2, 3]:
                if fn in mf:
                    s = try_decode_string(mf[fn][0])
                    if s and len(s) > 2:
                        name = s
                        break
            if not name:
                continue
            suspended = bool(9 in mf and mf[9][0] == 3)
            sels = _extract_selections(market_data)
            if sels:
                markets.append(Market(name=name, suspended=suspended, selections=sels))

    return markets


def parse_match_from_proto(data: bytes) -> Match:
    f = decode_protobuf(data)
    match = Match()

    if 1 in f:
        v = f[1][0]
        match.id = v if isinstance(v, int) else None

    if 2 in f:
        for v in f[2]:
            s = try_decode_string(v) if isinstance(v, (bytes, bytearray)) else None
            if s and " - " in s:
                match.name = s
                break
            elif s and not match.name:
                match.name = s

    if 3 in f:
        for v in f[3]:
            s = try_decode_string(v) if isinstance(v, (bytes, bytearray)) else None
            if s and ("T" in s or "-" in s):
                match.date = s
                break

    if 6 in f:
        match.is_live = f[6][0] == 1 if isinstance(f[6][0], int) else True

    if 8 in f:
        comp_data = f[8][0]
        if isinstance(comp_data, (bytes, bytearray)):
            cf = decode_protobuf(comp_data)
            if 2 in cf:
                s = try_decode_string(cf[2][0])
                if s:
                    match.competition = s
            if 1 in cf:
                match.competition_id = cf[1][0] if isinstance(cf[1][0], int) else None

    if 12 in f:
        for team_data in f[12]:
            if isinstance(team_data, (bytes, bytearray)):
                tf = decode_protobuf(team_data)
                name = try_decode_string(tf[3][0]) if 3 in tf else None
                short = try_decode_string(tf[4][0]) if 4 in tf else None
                if name:
                    match.teams.append(Team(name=name, short=short))

    return match


def parse_matches_response(frames: list[dict]) -> dict:
    matches = []
    total = 0
    for frame in frames:
        if frame["flags"] == 0x80:
            continue
        root = decode_protobuf(frame["data"])
        if 5 in root and isinstance(root[5][0], int):
            total = root[5][0]
        for wrapper in root.get(1, []):
            if not isinstance(wrapper, (bytes, bytearray)):
                continue
            wf = decode_protobuf(wrapper)
            for match_data in wf.get(3, []):
                if isinstance(match_data, (bytes, bytearray)):
                    m = parse_match_from_proto(match_data)
                    if m.name or m.teams:
                        matches.append(m)
    return {"matches": matches, "total": total}


def parse_match_detail_response(frames: list[dict]) -> Match:
    match = Match()
    for frame in frames:
        if frame["flags"] == 0x80:
            continue
        root = decode_protobuf(frame["data"])
        for wrapper in root.get(1, []):
            if not isinstance(wrapper, (bytes, bytearray)):
                continue
            wf = decode_protobuf(wrapper)
            for match_data in wf.get(1, []):
                if isinstance(match_data, (bytes, bytearray)):
                    match = parse_match_from_proto(match_data)
                    match.markets = _extract_markets(match_data)
    return match


def parse_search_response(frames: list[dict]) -> list[Match]:
    matches = []
    for frame in frames:
        if frame["flags"] == 0x80:
            continue
        root = decode_protobuf(frame["data"])
        for field_num in root:
            for entry in root[field_num]:
                if not isinstance(entry, (bytes, bytearray)):
                    continue
                m = parse_match_from_proto(entry)
                if m.name or m.teams:
                    matches.append(m)
                else:
                    sub = decode_protobuf(entry)
                    for sf in sub:
                        for sub_entry in sub[sf]:
                            if isinstance(sub_entry, (bytes, bytearray)):
                                m2 = parse_match_from_proto(sub_entry)
                                if m2.name or m2.teams:
                                    matches.append(m2)
    return matches
