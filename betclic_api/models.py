"""Data models returned by BetclicClient."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Selection:
    name: str
    odds: float


@dataclass
class Market:
    name: str
    suspended: bool = False
    selections: list[Selection] = field(default_factory=list)


@dataclass
class Team:
    name: str
    short: Optional[str] = None


@dataclass
class Match:
    id: Optional[int] = None
    name: Optional[str] = None
    date: Optional[str] = None
    competition: Optional[str] = None
    competition_id: Optional[int] = None
    is_live: bool = False
    teams: list[Team] = field(default_factory=list)
    markets: list[Market] = field(default_factory=list)

    def __str__(self):
        live = " [LIVE]" if self.is_live else ""
        comp = f" [{self.competition}]" if self.competition else ""
        date = f" — {self.date[:10]}" if self.date else ""
        return f"{self.name}{comp}{date}{live}"
