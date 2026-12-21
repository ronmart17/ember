# AI-Powered Workflow Story — how Ember was built with JetBrains Air

> Bonus prize entry for the Cloud9 x JetBrains "Sky's The Limit" Hackathon 2026.
> This is a running log: every phase adds an entry. Screenshots and short clips live in `docs/ai-showcase/`.

## Setup

| Tool | Role in the project |
|---|---|
| PyCharm 2026.1 (Pro) | Main IDE: Python data pipeline, model, FastAPI backend, debugger, test runner |
| WebStorm | React/TypeScript frontend |
| JetBrains Air (Agent Sessions) | Orchestrating coding agents on scoped tasks, reviewing their diffs next to the code |
| Claude Agent (in Air) | Main coding agent for each phase |
| Junie | Second agent for reviews, refactors and test generation |
| `CLAUDE.md` | Single source of truth that every agent reads first: product, design system, model, data licence rules, phases |

**Working method.** One phase at a time. The agent proposes a plan and the files it will touch, a human reviews and corrects it, the agent implements, then a second agent reviews the diff ("Review with…") before the human accepts. Data licence rules are enforced in `CLAUDE.md` and `.gitignore`, so no agent can commit GRID data.

## Log

### 2026-12-21 — Phase 1: Foundation
- **Agent / model:** Claude Agent (Opus 4.6, 1M context) via Claude Code
- **Task given:** Build the `ember_data` package (data loading, parsing, caching, synthetic data), champion name mapping, FastAPI backend with Phase 1 endpoints, tests, and `dev.ps1` backend launcher. Refactor the exploration scripts (`analysis/extract_drafts.py`, `analysis/analyze.py`) into a clean package. Respect the GRID draft-order gotcha.
- **What the agent produced:**
  - `ember_data/` package: `config.py` (paths/constants), `loader.py` (CSV/zst readers, fingerprinting), `drafts.py` (draft extraction with the games[-1] gotcha, deduplication, rollback handling), `pools.py` (player pools, team tendencies with blue/red side, Fearless effect), `champions.py` (GRID-to-Data Dragon name mapping + champion role inference), `cache.py` + `__main__.py` (cache builder with fingerprint-based invalidation), `synthetic.py` (8 fictional teams, 40 players, 60 Fearless-valid Bo3/Bo5 series)
  - `backend/` FastAPI app: `models.py` (Pydantic response schemas), `app.py` with `/teams`, `/teams/{id}/pools`, `/teams/{id}/draft-tendencies`, `/meta/fearless-effect`, `/meta/info`, all with optional `date_from`/`date_to` query params, CORS middleware, demo mode via `EMBER_DEMO=1`
  - `tests/` — 34 unit tests (hand-made fixtures, synthetic data integrity, API contracts) + 8 integration tests (auto-skipped without GRID data)
  - `scripts/dev.ps1` — one-command backend launcher (venv, deps, cache, uvicorn)
  - `pyproject.toml` with deps and ruff/pytest config
- **What the human corrected or decided:**
  - Required 8 teams (not 2) in synthetic data with distinct pool depths
  - Required blue/red side, game number, patch, and player roles per game
  - Required keying by GRID IDs, not display names
  - Required champion name mapping to Data Dragon
  - Required date window filtering on all endpoints
  - Required cache fingerprint invalidation
  - Required unit tests with hand-made fixtures only; integration tests in separate directory
- **Key numbers verified:**
  - Cloud9 Kia: 142 games (Thanatos/Blaber/Vulcan at 142 each; Zven 110, APA 102, Loki 96, Tactical 32 — roster changes visible)
  - Fearless effect: Game 1 46.4% → Game 2 35.2% → Game 3 27.2% → Game 4 22.4% → Game 5 20.0% (matches CLAUDE.md prediction)
  - 1,697 valid games, 33,916 draft actions, 1,680 complete drafts (98.9%), 17 incomplete
  - Champion mapping: 173 Data Dragon champions mapped, only unmapped name is empty string (data artifact)
  - Cache build: 22.7s; all 42 tests pass; ruff clean
- **Time saved / impact:** Agent wrote 17 files (~1,800 lines) in one session, including the tricky draft parsing with the GRID gotcha, Fearless-valid synthetic data generation, and a complete API layer. Manual estimate: 6–10 hours.

## Lessons learned
- The GRID draft-order gotcha (events arrive before `series-started-game`) is the single hardest data engineering detail — having it documented in CLAUDE.md and in the reference scripts saved multiple debugging cycles.
- Synthetic data that respects Fearless constraints is non-trivial: need to track burned champions across games within a series, ensure champion pools don't exhaust, and generate realistic frequency distributions.
- Fingerprint-based cache invalidation prevents silent stale-data bugs when the GRID data repo is updated.
