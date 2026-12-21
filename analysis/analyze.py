"""Ember - análisis base: pools por jugador y tendencias de draft por equipo.

Uso: python analyze.py <ruta_starter> <drafts.csv> [equipo]
"""
import csv
import collections
import statistics
import sys
from pathlib import Path

root, drafts_csv = Path(sys.argv[1]), sys.argv[2]
team_q = sys.argv[3] if len(sys.argv) > 3 else "Cloud9"

games = {g["game_id"]: g for g in csv.DictReader(open(root / "meta/games.csv", encoding="utf-8"))
         if g["title"] == "lol" and g["session_valid"] == "True"}
rosters = [r for r in csv.DictReader(open(root / "meta/rosters.csv", encoding="utf-8"))
           if r["title"] == "lol" and r["game_id"] in games]
drafts = [d for d in csv.DictReader(open(drafts_csv, encoding="utf-8")) if d["game_id"] in games]
for d in drafts:
    d["seq"] = int(d["seq"])

# ---------- 1. Efecto Fearless a nivel liga ----------
by_game = collections.defaultdict(list)
for d in drafts:
    by_game[d["game_id"]].append(d)
pick_rate = collections.Counter(d["champion"] for d in drafts if d["action"] == "pick")
ban_rate = collections.Counter(d["champion"] for d in drafts if d["action"] == "ban")
presence = {c: pick_rate[c] + ban_rate[c] for c in set(pick_rate) | set(ban_rate)}
top20 = {c for c, _ in sorted(presence.items(), key=lambda x: -x[1])[:20]}
share_by_gn = collections.defaultdict(list)
for gid, acts in by_game.items():
    picks = [a["champion"] for a in acts if a["action"] == "pick"]
    if len(picks) == 10:
        share_by_gn[int(games[gid]["game_number"])].append(sum(p in top20 for p in picks) / 10)
print("== Efecto Fearless: % de picks que son del top-20 del meta, según nº de partida ==")
for gn in sorted(share_by_gn):
    print(f"  Partida {gn}: {statistics.mean(share_by_gn[gn]) * 100:5.1f} %  (n={len(share_by_gn[gn])})")

# ---------- 2. Equipo elegido ----------
team_ids = {r["team_id"] for r in rosters if team_q.lower() in r["team_name"].lower()}
names = {r["team_name"] for r in rosters if r["team_id"] in team_ids}
print(f"\n== Equipo: {', '.join(sorted(names))} ==")
tg = {r["game_id"] for r in rosters if r["team_id"] in team_ids}
wins = sum(games[g]["winner_team_id"] in team_ids for g in tg)
print(f"  Partidas: {len(tg)}  Victorias: {wins} ({wins / max(len(tg), 1) * 100:.0f} %)")

own = [d for d in drafts if d["team_id"] in team_ids]
bans = collections.Counter(d["champion"] for d in own if d["action"] == "ban")
first_rot = collections.Counter(d["champion"] for d in own if d["action"] == "pick" and d["seq"] <= 9)
banned_vs = collections.Counter(d["champion"] for d in drafts
                                if d["game_id"] in tg and d["team_id"] not in team_ids and d["action"] == "ban")
print("  Bans más frecuentes:", ", ".join(f"{c} {n}" for c, n in bans.most_common(8)))
print("  Prioridad en 1ª rotación de picks:", ", ".join(f"{c} {n}" for c, n in first_rot.most_common(8)))
print("  Lo que más les banean los rivales:", ", ".join(f"{c} {n}" for c, n in banned_vs.most_common(8)))

# ---------- 3. Pools por jugador ----------
print("\n== Pools por jugador (últimos 365 días de datos del equipo) ==")
last = max(games[g]["started_at"] for g in tg)
cut = f"{int(last[:4]) - 1}{last[4:]}"
pool = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
for r in rosters:
    if r["team_id"] in team_ids and games[r["game_id"]]["started_at"] >= cut:
        s = pool[r["player_name"]][r["character_name"]]
        s[0] += 1
        s[1] += games[r["game_id"]]["winner_team_id"] == r["team_id"]
for pl, champs in sorted(pool.items(), key=lambda x: -sum(v[0] for v in x[1].values())):
    tot = sum(v[0] for v in champs.values())
    ordered = sorted(champs.items(), key=lambda x: -x[1][0])
    comfort = [c for c, v in ordered if v[0] >= 3]  # "cómodo": jugado 3+ veces
    top = ", ".join(f"{c} {v[0]}({v[1] / v[0] * 100:.0f}%)" for c, v in ordered[:6])
    print(f"  {pl:10s} partidas {tot:3d} | únicos {len(champs):2d} | cómodos(3+) {len(comfort):2d} | {top}")

# ---------- 4. Cómo gastan el pool en la serie ----------
print("\n== Orden de gasto en series Fearless (picks propios por nº de partida) ==")
by_gn = collections.defaultdict(collections.Counter)
for d in own:
    if d["action"] == "pick":
        by_gn[int(games[d["game_id"]]["game_number"])][d["champion"]] += 1
for gn in sorted(by_gn):
    print(f"  Partida {gn}: " + ", ".join(f"{c} {n}" for c, n in by_gn[gn].most_common(6)))
