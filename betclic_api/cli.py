"""Command-line interface for betclic-api."""

import sys
from datetime import datetime

from .client import BetclicClient, SPORTS, MARKET_CODES
from .models import Match


def _fmt_date(date_str: str | None) -> str:
    if not date_str:
        return ""
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%d/%m %H:%M")
    except Exception:
        return date_str[:16]


def _fmt_match(match: Match, show_odds: bool = False) -> str:
    name = match.name or " - ".join(t.name for t in match.teams) or "?"
    comp = f" [{match.competition}]" if match.competition else ""
    mid = f" (#{match.id})" if match.id else ""
    date = f" — {_fmt_date(match.date)}" if match.date else ""
    live = " 🔴 LIVE" if match.is_live else ""
    line = f"  {name}{comp}{mid}{date}{live}"

    if show_odds and match.markets:
        for mkt in match.markets[:3]:
            sels_str = " | ".join(f"{s.name}: {s.odds}" for s in mkt.selections)
            line += f"\n    └ {mkt.name}: {sels_str}"
    return line


def main():
    try:
        from rich.console import Console
        from rich.panel import Panel
        console = Console()
        _print = console.print
        def panel(txt): console.print(Panel.fit(txt, border_style="red"))
    except ImportError:
        _print = print
        def panel(txt): print(txt)

    panel("[bold red]betclic-api[/bold red] — Unofficial CLI\n[dim]offering.begmedia.com gRPC-web client[/dim]")

    args = sys.argv[1:]
    if not args:
        _print("\nUsage: betclic <command> [args]\n")
        _print("Commands:")
        _print("  matches <sport>      List matches for a sport (default: football)")
        _print("  live [sport]         Show live matches")
        _print("  search <query>       Search by team / player / competition")
        _print("  detail <id>          Main markets for a match")
        _print("  odds <id> [code]     All markets for a match")
        _print("  sports               List available sports")
        _print("\nMarket codes: " + ", ".join(MARKET_CODES.keys()))
        _print("\nExamples:")
        _print("  betclic matches football")
        _print("  betclic search PSG")
        _print("  betclic odds 969343184683008 goals")
        return

    cmd = args[0].lower()
    client = BetclicClient()

    if cmd == "sports":
        _print("\n[bold]Available sports:[/bold]")
        for k in sorted(SPORTS):
            _print(f"  • {k}")

    elif cmd in ("matches", "live"):
        sport = args[1] if len(args) > 1 else "football"
        if cmd == "live":
            matches = client.get_live(sport)
            _print(f"\n[bold red]LIVE — {sport}[/bold red]")
        else:
            result = client.get_matches(sport)
            matches = result["matches"]
            _print(f"\n[bold]Matches — {sport}[/bold] [dim]({result['total']} total)[/dim]")
        if matches:
            for m in matches:
                _print(_fmt_match(m))
        else:
            _print("[dim]No matches found.[/dim]")

    elif cmd == "search":
        if len(args) < 2:
            _print("Usage: betclic search <query>")
            return
        query = " ".join(args[1:])
        _print(f"\n[bold]Search:[/bold] {query}")
        matches = client.search(query)
        if matches:
            for m in matches:
                _print(_fmt_match(m))
        else:
            _print("[dim]No results.[/dim]")

    elif cmd == "detail":
        if len(args) < 2:
            _print("Usage: betclic detail <match_id>")
            return
        match = client.get_match(int(args[1]))
        _print(f"\n{_fmt_match(match, show_odds=True)}")
        if match.markets:
            _print(f"\n[bold]Markets ({len(match.markets)}):[/bold]")
            for mkt in match.markets:
                tag = " [red](SUSPENDED)[/red]" if mkt.suspended else " [green](OPEN)[/green]"
                _print(f"\n  [bold]{mkt.name}{tag}[/bold]")
                for sel in mkt.selections:
                    _print(f"    • {sel.name}: [cyan]{sel.odds}[/cyan]")

    elif cmd == "odds":
        if len(args) < 2:
            _print("Usage: betclic odds <match_id> [market_code]")
            return
        match_id = int(args[1])
        codes_to_fetch = [MARKET_CODES[args[2]]] if len(args) > 2 and args[2] in MARKET_CODES else list(MARKET_CODES.values())

        all_markets = []
        match_name = ""
        for code in codes_to_fetch:
            m = client.get_match(match_id, code)
            if not match_name and m.name:
                match_name = m.name
                _print(f"\n[bold]{m.name}[/bold]")
                comp = f"{m.competition} — " if m.competition else ""
                _print(f"[dim]{comp}{_fmt_date(m.date)}[/dim]\n")
            for mkt in m.markets:
                if not any(em.name == mkt.name for em in all_markets):
                    all_markets.append(mkt)

        _print(f"[bold green]{len(all_markets)} markets available:[/bold green]\n")
        for i, mkt in enumerate(all_markets, 1):
            tag = " [red](SUSPENDED)[/red]" if mkt.suspended else ""
            _print(f"  [bold]{i}. {mkt.name}{tag}[/bold]")
            for sel in mkt.selections[:8]:
                _print(f"     {sel.name}: [cyan]{sel.odds}[/cyan]")
            if len(mkt.selections) > 8:
                _print(f"     [dim]... +{len(mkt.selections) - 8} more[/dim]")

    else:
        _print(f"Unknown command: {cmd}. Run 'betclic' for help.")
