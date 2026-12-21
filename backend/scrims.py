"""Scrim ledger endpoints, and how the rest of the API counts scrims in."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Response

from backend.models import (
    ScrimCsv,
    ScrimCsvRow,
    ScrimEntry,
    ScrimIds,
    ScrimInput,
    ScrimPoolRow,
    ScrimPreview,
    ScrimsResponse,
    ScrimWeight,
)
from ember_data.scrims import CsvRow, Scrim, ScrimLedger, parse_csv, template_csv, to_csv
from ember_model.propensity import EmberPropensityModel
from ember_model.scrim_weight import COMFORT_GAMES, comfortable_scrims, with_scrims


def our_scrims(store: dict[str, Any], team_id: str) -> list[Scrim]:
    """What the model should count. Nothing when the coach set the weight to zero."""
    ledger: ScrimLedger = store["scrims"]
    return ledger.entries(team_id) if ledger.weight > 0 else []


def scrim_model(store: dict[str, Any], scrims: list[Scrim]) -> EmberPropensityModel:
    last_game = max(g["started_at"] for g in store["games"].values())
    return with_scrims(store["model"], scrims, weight=store["scrims"].weight, last_game=last_game)


def _pool_rows(store: dict[str, Any], scrims: list[Scrim], counted: list[Scrim]) -> list[ScrimPoolRow]:
    """Every champion with a scrim, next to its official record."""
    pools, model = store["pools"], store["model"]
    boosted = scrim_model(store, counted)
    index_of = {c: i for i, c in enumerate(model.champion_index)}
    ready = comfortable_scrims(counted)
    groups: dict[tuple[str, str], list[Scrim]] = defaultdict(list)
    for s in scrims:
        groups[s.player_id, s.champion].append(s)

    rows = []
    for (pid, champion), played in groups.items():
        if champion not in index_of:
            continue
        official = next((c for c in pools.get(pid, {}).get("champions", []) if c["champion"] == champion), None)
        games = official["games"] if official else 0
        rows.append(ScrimPoolRow(
            player_id=pid,
            player_name=played[0].player_name,
            champion=champion,
            official_games=games,
            official_wins=official["wins"] if official else 0,
            scrim_games=len(played),
            scrim_wins=sum(s.won for s in played),
            mean_comfort=sum(s.comfort for s in played) / len(played),
            official_probability=float(model.predict_proba(pid)[index_of[champion]]),
            probability=float(boosted.predict_proba(pid)[index_of[champion]]),
            comfort_from_scrims=games < COMFORT_GAMES <= games + ready[pid, champion],
        ))
    return sorted(rows, key=lambda r: -r.probability)


def scrim_router(store: dict[str, Any]) -> APIRouter:
    router = APIRouter(prefix="/api/teams/{team_id}/scrims", tags=["scrims"])

    def roster(team_id: str) -> dict[str, str]:
        if not any(t["team_id"] == team_id for t in store["teams"]):
            raise HTTPException(404, f"Team {team_id} not found")
        return {pid: p["player_name"].strip() for pid, p in store["pools"].items() if p["team_id"] == team_id}

    def to_scrim(team_id: str, entry: ScrimInput, scrim_id: int | None = None) -> Scrim:
        ledger: ScrimLedger = store["scrims"]
        # Someone who has left keeps the scrims they played here
        names = {s.player_id: s.player_name for s in ledger.entries(team_id)} | roster(team_id)
        if entry.player_id not in names:
            raise HTTPException(422, "That player is not in this team")
        if entry.champion not in store["champion_index"]:
            raise HTTPException(422, f"Unknown champion: {entry.champion}")
        if entry.played_on > date.today():
            raise HTTPException(422, "The date is in the future")
        return Scrim(
            entry.player_id, names[entry.player_id], entry.champion, entry.played_on.isoformat(), entry.won,
            entry.comfort, scrim_id,
        )

    def read_csv(team_id: str, text: str) -> list[CsvRow]:
        spellings = {name: name for name in store["champion_index"]}
        spellings |= {key: name for name, key in store["grid_to_ddragon"].items()}  # MonkeyKing is Wukong
        players = roster(team_id)
        try:
            return parse_csv(
                text, players, spellings, store["scrims"].entries(team_id), today=date.today().isoformat()
            )
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    def csv_file(text: str, name: str) -> Response:
        # The mark makes Excel read accents correctly
        return Response(
            "\ufeff" + text, media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    @router.get("", response_model=ScrimsResponse)
    def get_scrims(team_id: str):
        """The ledger, and what it changes for each champion in it."""
        roster(team_id)
        entries = store["scrims"].entries(team_id)
        return ScrimsResponse(
            weight=store["scrims"].weight,
            entries=[ScrimEntry(**vars(s)) for s in entries],
            pool=_pool_rows(store, entries, our_scrims(store, team_id)),
        )

    @router.post("", response_model=ScrimIds, status_code=201)
    def add_scrims(team_id: str, entries: list[ScrimInput]):
        return ScrimIds(ids=store["scrims"].add(team_id, [to_scrim(team_id, e) for e in entries]))

    @router.delete("", response_model=ScrimIds)
    def delete_scrims(team_id: str, ids: Annotated[list[int], Query()]):
        if not store["scrims"].delete(team_id, ids):
            raise HTTPException(404, "Those scrims are no longer in the ledger")
        return ScrimIds(ids=ids)

    @router.put("/weight", response_model=ScrimWeight)
    def set_weight(team_id: str, body: ScrimWeight):
        roster(team_id)
        store["scrims"].weight = body.weight
        return body

    @router.post("/preview", response_model=ScrimPreview)
    def preview_csv(team_id: str, body: ScrimCsv):
        """What an import would do. Saves nothing."""
        return ScrimPreview(rows=[
            ScrimCsvRow(
                line=r.line, text=r.text, error=r.error, duplicate=r.duplicate,
                entry=ScrimInput(**{k: v for k, v in vars(r.scrim).items() if k in ScrimInput.model_fields})
                if r.scrim else None,
                player_name=r.scrim.player_name if r.scrim else None,
            )
            for r in read_csv(team_id, body.csv)
        ])

    @router.post("/import", response_model=ScrimIds, status_code=201)
    def import_csv(team_id: str, body: ScrimCsv):
        """Save the rows without errors. Repeats of what is already there only if asked."""
        rows = read_csv(team_id, body.csv)
        good = [r.scrim for r in rows if r.scrim and (body.include_duplicates or not r.duplicate)]
        return ScrimIds(ids=store["scrims"].add(team_id, good))

    @router.get("/export")
    def export_csv(team_id: str):
        roster(team_id)
        return csv_file(to_csv(store["scrims"].entries(team_id)), f"ember-scrims-{date.today().isoformat()}.csv")

    @router.get("/template")
    def get_template(team_id: str):
        lineup = store["latest_series"].get(team_id, {}).get("lineup", [])
        names = roster(team_id)
        return csv_file(template_csv(names[p] for p in lineup or names), "ember-scrims-template.csv")

    @router.put("/{scrim_id}", response_model=ScrimIds)
    def update_scrim(team_id: str, scrim_id: int, entry: ScrimInput):
        if not store["scrims"].update(team_id, to_scrim(team_id, entry, scrim_id)):
            raise HTTPException(404, "That scrim is no longer in the ledger")
        return ScrimIds(ids=[scrim_id])

    return router
