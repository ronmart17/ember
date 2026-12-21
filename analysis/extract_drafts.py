"""Ember - extrae el draft (bans y picks en orden) de cada serie de LoL de GRID.

Uso: python extract_drafts.py <ruta_starter> <salida.csv>
Lee solo las líneas con eventos de draft para ir rápido.
La salida es DERIVADA de los datos de GRID: no subirla al repo (.gitignore).
"""
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import zstandard

KEYS = ("team-picked-character", "team-banned-character", "series-started-game", "series-!started-game")


def parse_series(path: str):
    """El draft ocurre ANTES de series-started-game, así que el id de partida se toma
    del estado parcial del propio evento (seriesState.games[-1]), no del orden."""
    rows, rolled_back, seen = [], set(), set()
    with zstandard.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if not any(k in line for k in KEYS):
                continue
            env = json.loads(line)
            for e in env["events"]:
                t = e["type"]
                if t == "series-!started-game":
                    rolled_back.add(e["target"]["id"])
                elif t in KEYS[:2]:
                    games = (e.get("seriesState") or {}).get("games") or []
                    if not games:
                        continue
                    g = games[-1]
                    acts = g.get("draftActions") or []
                    seq = acts[-1].get("sequenceNumber") if acts else None
                    key = (g["id"], seq, e["target"]["id"])
                    if key in seen:  # evita duplicados por reenvíos del feed
                        continue
                    seen.add(key)
                    rows.append({
                        "series_id": env["seriesId"], "game_id": g["id"], "seq": seq,
                        "action": "pick" if "picked" in t else "ban",
                        "team_id": e["actor"]["id"], "team_name": e["actor"]["state"].get("name"),
                        "champion": e["target"].get("state", {}).get("name"),
                    })
    return [r for r in rows if r["game_id"] not in rolled_back]


def main(root: str, out: str):
    files = [str(Path(root) / r["file"]) for r in csv.DictReader(open(Path(root) / "lol/series.csv", encoding="utf-8"))]
    with ProcessPoolExecutor() as ex, open(out, "w", newline="", encoding="utf-8") as fo:
        w = None
        for rows in ex.map(parse_series, files, chunksize=8):
            for r in rows:
                if w is None:
                    w = csv.DictWriter(fo, fieldnames=list(r))
                    w.writeheader()
                w.writerow(r)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
