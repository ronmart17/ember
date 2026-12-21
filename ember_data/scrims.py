"""Scrim ledger: the coach's private results, in a SQLite file on this computer only.

It lives next to the derived caches but is not one of them: rebuilding never touches it.
"""

from __future__ import annotations

import csv
import io
import os
import re
import sqlite3
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from ember_data import config

DEFAULT_WEIGHT = 0.5  # official games per scrim, at comfort 3
DEFAULT_COMFORT = 3
CSV_COLUMNS = ["date", "player", "champion", "result", "comfort"]
MAX_CSV_ROWS = 5000

_WON = {"w", "win", "won", "1", "true", "yes"}
_LOST = {"l", "loss", "lose", "lost", "0", "false", "no"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scrims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    player_name TEXT NOT NULL,
    champion TEXT NOT NULL,
    played_on TEXT NOT NULL,
    won INTEGER NOT NULL CHECK (won IN (0, 1)),
    comfort INTEGER NOT NULL CHECK (comfort BETWEEN 1 AND 5)
);
CREATE INDEX IF NOT EXISTS scrims_team ON scrims (team_id);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value REAL NOT NULL);
"""


@dataclass(frozen=True)
class Scrim:
    player_id: str
    player_name: str
    champion: str
    played_on: str  # YYYY-MM-DD
    won: bool
    comfort: int = DEFAULT_COMFORT
    id: int | None = None


def ledger_path(demo: bool) -> Path:
    """Demo scrims never mix with real ones. EMBER_SCRIM_DB points tests at a throwaway file."""
    override = os.environ.get("EMBER_SCRIM_DB")
    return Path(override) if override else config.CACHE_DIR / ("scrims-demo.sqlite" if demo else "scrims.sqlite")


class ScrimLedger:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """One connection per operation, saved whole or not at all."""
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def entries(self, team_id: str) -> list[Scrim]:
        """Newest first."""
        with self._connect() as db:
            rows = db.execute("SELECT * FROM scrims WHERE team_id = ? ORDER BY played_on DESC, id DESC", [team_id])
            return [
                Scrim(r["player_id"], r["player_name"], r["champion"], r["played_on"], bool(r["won"]), r["comfort"],
                      r["id"])
                for r in rows
            ]

    def add(self, team_id: str, scrims: Iterable[Scrim]) -> list[int]:
        with self._connect() as db:
            return [
                db.execute(
                    "INSERT INTO scrims (team_id, player_id, player_name, champion, played_on, won, comfort)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [team_id, s.player_id, s.player_name, s.champion, s.played_on, s.won, s.comfort],
                ).lastrowid
                for s in scrims
            ]

    def update(self, team_id: str, scrim: Scrim) -> bool:
        fields = {k: v for k, v in asdict(scrim).items() if k != "id"}
        assignments = ", ".join(f"{k} = ?" for k in fields)
        with self._connect() as db:
            done = db.execute(
                f"UPDATE scrims SET {assignments} WHERE id = ? AND team_id = ?", [*fields.values(), scrim.id, team_id]
            )
            return done.rowcount == 1

    def delete(self, team_id: str, ids: Iterable[int]) -> int:
        with self._connect() as db:
            return sum(
                db.execute("DELETE FROM scrims WHERE id = ? AND team_id = ?", [i, team_id]).rowcount for i in ids
            )

    @property
    def weight(self) -> float:
        with self._connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key = 'weight'").fetchone()
            return row["value"] if row else DEFAULT_WEIGHT

    @weight.setter
    def weight(self, value: float) -> None:
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('weight', ?)", [value])


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CsvRow:
    line: int
    scrim: Scrim | None = None
    error: str | None = None
    duplicate: bool = False
    text: str = ""  # the row as written, to find it in the file


def to_csv(scrims: Iterable[Scrim]) -> str:
    """Oldest first, in the same format the import reads."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for s in sorted(scrims, key=lambda s: (s.played_on, s.id or 0)):
        writer.writerow([s.played_on, s.player_name, s.champion, "W" if s.won else "L", s.comfort])
    return out.getvalue()


def template_csv(player_names: Iterable[str]) -> str:
    """One line per player, to fill in. Lines left without a champion are ignored."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    writer.writerows(["", name, "", "", ""] for name in player_names)
    return out.getvalue()


def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def parse_date(text: str) -> str | None:
    """ISO or US (month/day/year), like the rest of the app."""
    us = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    try:
        return (date(int(us[3]), int(us[1]), int(us[2])) if us else date.fromisoformat(text)).isoformat()
    except ValueError:
        return None


def parse_csv(
    text: str,
    players: dict[str, str],
    champions: dict[str, str],
    existing: Iterable[Scrim] = (),
    *,
    today: str,
) -> list[CsvRow]:
    """Read every row without saving anything. Raises ValueError if the file as a whole makes no sense.

    ``players`` maps id to name and ``champions`` any known spelling to the name Ember uses.
    """
    text = text.lstrip("\ufeff")
    header = text.lstrip().split("\n", 1)[0]
    delimiter = max(",;\t", key=header.count)  # Excel writes ; in many countries
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        rows = [(reader.line_num, [cell.strip() for cell in row]) for row in reader]
    except csv.Error as e:
        raise ValueError(f"This is not a CSV file Ember can read: {e}") from e
    rows = [(line, cells) for line, cells in rows if any(cells)]
    columns = [c.lower() for c in rows[0][1]] if rows else []
    missing = [c for c in CSV_COLUMNS[:4] if c not in columns]
    if missing:
        wanted, absent = ", ".join(CSV_COLUMNS), ", ".join(missing)
        raise ValueError(f"The first line must name the columns {wanted}. Missing: {absent}")
    if len(rows) - 1 > MAX_CSV_ROWS:
        raise ValueError(f"The file has more than {MAX_CSV_ROWS:,} rows. Split it and import the parts")

    by_name = {_plain(name): (pid, name) for pid, name in players.items()}
    by_champion = {_plain(spelling): name for spelling, name in champions.items()}

    def identity(s: Scrim) -> tuple:
        return s.player_id, s.champion, s.played_on, s.won

    # The same result twice in a day is normal, so only as many rows as the ledger has are repeats
    already = Counter(identity(s) for s in existing)
    out = []
    for line, cells in rows[1:]:
        row = dict(zip(columns, cells, strict=False))
        value = {c: row.get(c, "") for c in CSV_COLUMNS}
        if not value["champion"] and not value["result"]:
            continue  # an unused line of the template
        written = ", ".join(c for c in cells if c)

        played_on = parse_date(value["date"])
        player = by_name.get(_plain(value["player"]))
        champion = by_champion.get(_plain(value["champion"]))
        result = value["result"].lower()
        comfort = value["comfort"] or str(DEFAULT_COMFORT)
        errors = []
        if played_on is None:
            errors.append("the date must look like 2026-12-21 or 12/21/2026")
        elif played_on > today:
            errors.append("the date is in the future")
        if player is None:
            errors.append(f"no player called “{value['player']}” in this team")
        if champion is None:
            errors.append(f"no champion called “{value['champion']}”")
        if result not in _WON | _LOST:
            errors.append("the result must be W or L")
        if comfort not in {"1", "2", "3", "4", "5"}:
            errors.append("comfort must be 1 to 5")
        if errors:
            message = "; ".join(errors)
            out.append(CsvRow(line, error=message[0].upper() + message[1:], text=written))
            continue

        scrim = Scrim(player[0], player[1], champion, played_on, result in _WON, int(comfort))
        duplicate = already[identity(scrim)] > 0
        if duplicate:
            already[identity(scrim)] -= 1
        out.append(CsvRow(line, scrim=scrim, duplicate=duplicate, text=written))
    return out
