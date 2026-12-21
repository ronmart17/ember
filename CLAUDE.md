# Ember — Fearless Series War Room

> Master spec for every coding agent working in this repo (Claude Agent, Junie, Codex in JetBrains Air).
> Read this file fully before any task. Follow the phase you are asked to do, stop at its checkpoint, and report.

## 1. What we are building and why it must win

Hackathon: **Cloud9 x JetBrains "Sky's The Limit" 2026**, Category 2 (League of Legends): *Macro Scouting & Draft Management System*, featured blueprint "Modular Draft Organizer supporting Fearless Draft".
Deadline: **12 Jan 2027, 20:00 CET**. Judges include Cloud9's LoL Head Coach, Cloud9 CEO/GM/VP Tech/AI engineers, and JetBrains engineers.

**Problem.** Under Fearless Draft, every champion played in a series is locked for both teams for the rest of the series. Coaches no longer prepare one draft: they must manage champion pools across a whole Bo3/Bo5. Today this lives in scrim spreadsheets, VOD notes and gut feeling. Our own GRID analysis shows the share of top-20 meta champions picked drops from ~46% in Game 1 to ~20% in Game 5: by the end of a series, teams play what is left of their pools.

**Product promise.** *"Ember tells you which champions to burn, which to save, and what your opponent will have left by Game 5 — and shows how accurate it is on real series."*

**Judging criteria → what we do about each:**
| Criterion | How Ember answers it |
|---|---|
| Technological implementation (JetBrains use) | Built in PyCharm/WebStorm with JetBrains Air + agents; `.idea` shared config, `.air`/`.junie` committed; `AI_SHOWCASE.md` log of agent work |
| Design (complete product, not a PoC) | 5 polished screens, coherent design system, empty/loading/error states, one-command run, demo mode |
| Potential impact (demonstrated, real audience) | **Backtest panel** with real hit-rates vs baseline on held-out 2026 series; workflow built around a coach's real prep night |
| Quality of the idea (novel) | Series-level Fearless planning + Monte Carlo simulation + pool-health economics; nobody else simulates whole series |
| Presentation | The red-marker cross-out on the series sheet gives an instantly readable wow moment for the 3-min video |

**Non-goals (do NOT build):** predicting match winners, generic counter-pick tables, chatbots, crypto, anything that needs live Riot API keys.

## 2. Hard rules

1. **GRID data licence:** data is for this hackathon only. Never commit raw or derived GRID data (zst, jsonl, csv, parquet, sqlite, json caches, pickles, screenshots of raw dumps) to this repo. Data root = env var `STL_DATA_DIR`, default `../stl-hackathon-2026-grid-starter`. Derived caches go to `~/.ember_cache/` (outside the repo). Read the starter's `AGENTS.md` and `README.md` before touching data.
2. **Demo mode without GRID data:** the app must also run on a small **synthetic** dataset (`ember_data/synthetic.py`, fictional teams/players, real champion names allowed) so anyone can open it. Clearly label it "Demo data".
3. **Riot assets:** champion icons/splashes only from Riot Data Dragon CDN (`https://ddragon.leagueoflegends.com`), fetched at runtime, never committed. Show the Riot legal boilerplate in the footer/about. No Riot logos, no Cloud9 logo files committed (use text "Cloud9" only).
4. **Honesty in numbers:** every probability shown must come from the model; show sample sizes; never invent accuracy figures. If a metric is weak, show it anyway with context.
5. **No secrets** in the repo. No telemetry.
6. Windows is the main dev OS (PowerShell). Paths via `pathlib`.
7. Never commit or push unless the user explicitly asks. Never delete user files.

## 2b. Data sources: allowed, conditional, forbidden

| Source | Status | What it adds | Conditions |
|---|---|---|---|
| **GRID starter (LoL)** | ✅ core | drafts in order, rosters, per-game stats, objectives | Licence in `../stl-hackathon-2026-grid-starter/LICENSE.md`: hackathon period only, non-commercial, never redistribute raw or derived data; outputs/charts/screenshots/aggregates may be shown to judges and committed. Load from the local clone. |
| **Riot Data Dragon** (`ddragon.leagueoflegends.com`: `versions.json`, `champion.json`, icons) | ✅ | champion ids/names/icons, class tags (Fighter, Mage, Tank…), patch list | Fetch at runtime, cache outside repo; show Riot "not endorsed" notice; no Riot logos. |
| **User's own scrim data** (Scrim Ledger) | ✅ | the coach's private edge | Stored locally only. |
| **Synthetic demo data** | ✅ | lets anyone run the app | Fictional teams/players; label "Demo data". |
| **Leaguepedia Cargo API** (`lol.fandom.com`) | ⚠️ optional, later | LPL / MSI / Worlds picks & bans GRID lacks | CC BY-SA: attribute "Data from Leaguepedia (CC BY-SA)"; respect rate limits (identify User-Agent, cache, no hammering); keep in a separate, clearly labelled source. Only add after core phases are done. |
| **Riot Games API** (solo queue) | ❌ not for this project | — | Needs registered product/key; little value for the deadline. |
| op.gg / u.gg / gol.gg / Oracle's Elixir / any scraping | ❌ | — | Terms forbid scraping or are unverified. Do not use. |
| Betting odds, crypto | ❌ | — | Forbidden by GRID licence and Riot policy. |

**AI tools clause (GRID licence §4c):** processing data with AI tools is allowed only if the tool's option to exclude inputs from training/retention is enabled. Never paste large raw data dumps into chats; send code and small samples.

## 3. Data facts already verified (GRID starter)

- LoL: 745 series / 1,741 games, 2025–2026, LCK, LEC, LTA North/South, LCS. No LPL, no MSI/Worlds, no scrims, no solo queue.
- Files: `meta/games.csv`, `meta/rosters.csv` (player, team, champion per game), `lol/series.csv`, `lol/events_<id>_grid.jsonl.zst` (event feed).
- **Draft gotcha:** `team-picked-character` / `team-banned-character` events arrive **before** `series-started-game`. Take the game id from the event's `seriesState.games[-1].id` and the order from `draftActions[-1].sequenceNumber`. Drop games rolled back by `series-!started-game`. Dedupe by `(game_id, sequenceNumber, champion)`. Keep only games with `session_valid == True` in `meta/games.csv`. Result: ~1,725 complete drafts (20 actions each).
- Fearless is effectively used in all multi-game series in the data (~570 series, only 5 repeats).
- Existing scripts: `analysis/extract_drafts.py`, `analysis/analyze.py` (reference implementation, refactor into the package).
- Also available per game: player stats, objectives (dragons, barons, grubs, towers), items, positions — optional for a later "macro" add-on.

## 4. Architecture

```
ember/
  ember_data/        # pure Python: loading, parsing, caching, synthetic data
  ember_model/       # propensity models, draft simulator, Monte Carlo, backtest
  backend/           # FastAPI app (thin layer over ember_data/ember_model)
  frontend/          # React + TypeScript + Vite + Tailwind + Framer Motion
  tests/             # pytest (backend) ; frontend: vitest + Playwright smoke
  docs/              # METHODOLOGY.md, ARCHITECTURE.md (+ mermaid), screenshots/
  analysis/          # original exploration scripts
  scripts/           # dev.ps1 (one-command run), build_cache.py
  AI_SHOWCASE.md     # bonus prize: log of how Air/agents built Ember
```
- Python 3.13, type hints everywhere, `ruff` clean, pytest. Pydantic models for every API response.
- Cache: build once (`python -m ember_data.build_cache`) → parquet/pickle in `~/.ember_cache/`; API loads in < 2 s.
- Frontend talks only to the API. API base URL from env. Vite dev proxy.
- One command to run everything on Windows: `scripts/dev.ps1` (creates venv if missing, installs deps, builds cache, starts API + frontend, opens browser). Also `--demo` flag for synthetic data.
- Optional static demo: frontend build with synthetic JSON for GitHub Pages (only synthetic data, never GRID).

## 5. The model (keep it explainable)

**Champion propensity per player** `P(player p plays champion c)`:
- Recency-weighted counts (exponential decay, half-life 90 days, configurable) from official games.
- Bayesian smoothing toward the player's role prior (role-level champion frequency in the same split/region) with Dirichlet strength α (tune on backtest).
- Optional scrim boost: scrim ledger entries add weighted pseudo-counts (weight configurable, default 0.5 of an official game) — this is the coach's private edge.
- "Comfort" = champion with ≥3 games and win rate shown with n.

**Team ban/priority model:** recency-weighted frequency of bans and first-rotation picks, by side (blue/red) when available.

**Draft simulator (one game):** follows the official tournament draft order (B1 R1 B2 R2 B3 R3 bans; B1 / R1 R2 / B2 B3 / R3 picks; R4 B4 R5 B5 bans; R4 / B4 B5 / R5 picks). At each step sample from the acting team's distribution restricted to: not banned this game, not picked this game, **not burned earlier in the series (Fearless)**, and one champion per role.

**Series simulator (Monte Carlo):** simulate N (default 5,000, adjustable) full Bo3/Bo5 series under hard Fearless. Outputs:
- Per player: probability of still having ≥k comfort champions available at game g ("pool health").
- Per champion: probability it is burned by game g, and by whom.
- Recommended **Save / Burn / Ban** per game: champions whose early use most reduces our late-series comfort (save) vs those likely to be taken or burned anyway (burn early); bans that maximise opponent comfort loss. Each recommendation shows its **why** in plain language and the numbers behind it.
- Fast: vectorised numpy or numba; target < 3 s for 5,000 Bo5 sims on a laptop. Fixed seed option for reproducible demos.

**Backtest (credibility panel, mandatory):**
- Time split: fit on data before a cutoff (e.g. 2026-03-01), evaluate on all later series.
- Metrics per player-game: top-1/top-3/top-5 hit rate of the real pick; ban top-5 hit rate per team-game; calibration (reliability) plot; log-loss.
- Baselines: global popularity, player's all-time most played. Show Ember vs baselines side by side with sample sizes.
- Persist results in cache; UI shows them in the "Model Credibility" screen.

## 6. Product: screens and UX

Primary user: a pro team's head coach/analyst preparing a Bo3/Bo5 the night before, and between games on match day. Desktop first (1440×900), still usable at 1280.

1. **Series Setup** — pick "Our team" and "Opponent" (search, logos = coloured initials), format Bo3/Bo5, data window, demo/GRID badge. Big primary CTA "Build war plan".
2. **Scouting Report (opponent)** — one card per enemy player: role, pool depth gauge, comfort champions (Data Dragon icons, games, WR, last played), predicted top picks with probability bars, "signature" picks. Team panel: ban tendencies, first-rotation priorities, **Fearless spend curve** (what they play in G1 vs G4–5). Every number has a tooltip with n.
3. **Our Pool / Scrim Ledger** — same cards for our team; add scrim results in 2 clicks (champion, role, W/L, comfort 1–5) or CSV import; stored locally (SQLite in `~/.ember_cache`). Visual diff "official vs scrim pool".
4. **Series Simulator (hero screen)** — 3 or 5 columns (games). Champions are cards. Recommended plan per game (Save / Burn / Ban chips). **Pool health bars** per player across games. "What if" drawer: lock a pick or a ban in game N and re-simulate instantly.
5. **Live Series Mode** — between games, mark what was played; played champions get **crossed out with a red marker stroke** (animated SVG stroke, then the row moves to the burned list; respects reduced-motion), columns re-rank, plan recalculates, pool bars drain. This is the video wow moment.
6. **Model Credibility** — backtest results vs baselines, calibration chart, data coverage, limitations written honestly.
7. **About** — what Ember is, data sources, Riot legal notice, JetBrains tools used.

**Design system — "The Scouting Sheet" (replaces the earlier dark dashboard; do not reuse it):**

Concept: Ember looks like a precise, printed scouting sheet that a pro coaching staff works on before and during a series. Under Fearless Draft coaches literally cross champions off a list; Ember does exactly that with a red marker stroke. One memorable thing (the red cross-out), everything else quiet, dense and exact like a technical drawing.

Palette (light only, no dark theme):
- Desk `#E6EAEE` (page background, cool grey, not cream)
- Sheet `#FBFCFD` (the paper the data sits on)
- Rule `#D3DAE2` (grid and row rules, 1px) · Rule strong `#AEB8C4`
- Graphite `#2A2E35` (all body text and opponent data) · Graphite soft `#5E6671` (secondary text)
- Ballpoint blue `#1E4FD6` (our team, links, focus)
- Marker red `#D3262B` — ONLY for Fearless burns (cross-outs, burned counts) and the single hand-drawn underline of the "Ember" wordmark. Never decorative, never for errors, never for the red map side (use the text labels "Blue side" / "Red side" with a neutral tint).
- Highlighter `#FFE36E` used at ~55% behind text, ONLY for the model's top prediction / signature picks.
- Pencil green `#2F7D4F` for success states only.

Type:
- Headings and team/player names: Archivo (600–800, semi-condensed width). Big, tight tracking, sentence case.
- Body and data: IBM Plex Sans with `font-variant-numeric: tabular-nums`. No monospace for labels.
- Coach annotations only (recommendation reasons, scrim notes, "why" lines): Kalam, small, ballpoint blue, slightly rotated (-0.5deg) as if written in the margin. Notes may quote numbers from the data or the model. Never for UI controls or table figures.

Layout and surfaces:
- Sheets, not cards: square corners (radius 0–2px), 1px graphite or rule border, no shadows except a single 1px offset "paper" shadow on the sheet itself.
- A faint 8px grid on the sheet background (rule colour at ~35%); a thin red-pink margin line on the left of each sheet, like a scouting pad.
- Dense tables with row rules instead of grids of identical cards. Player sections are rows/columns of a sheet, separated by rules, left-aligned.
- Probability bars are pencil-hatched (diagonal hatch pattern in graphite), not solid rounded pills.
- Team identity: colored initials in a stamped square (ink-stamp look: 2px border, slight rotation), never logos.
- Navigation: left tabs styled like sheet dividers/tabs in a binder, not a dark sidebar.

Motion (only when it shows what changed):
- Burn: an SVG red marker stroke draws across the champion name (~350 ms, slight wobble path), then the icon desaturates and the row drops to the "burned" list. Respect prefers-reduced-motion (instant strike-through).
- No fade-up entrances, no hover lifts on every element, no count-up animations.

Must have:
- "Print scouting sheet" button with a print stylesheet (A4/Letter, black & white friendly).
- Sentence case everywhere. No ALL-CAPS labels, no eyebrow labels above headings, no "A · B · C" meta strings, no arrows appended to buttons, no gradients, no glow, no neon, no glassmorphism.
- Every number keeps its tooltip with sample size; empty, loading (pencil-sketch skeleton lines) and error states stay.
- Keyboard accessible, WCAG AA contrast, looks right at 1440×900 and 1280×800.

## 7. Quality bar (definition of done for the whole project)

- `scripts/dev.ps1` works on a clean Windows machine with Python 3.13 + Node 20+; `--demo` works with no GRID data.
- Backend tests (parsing, Fearless constraints, simulator invariants, API contracts) pass; frontend type-check, lint, and a Playwright smoke test pass.
- README: one-paragraph pitch, GIF of the burning board, features, screenshots, quick start (demo + GRID), architecture diagram, methodology summary with real backtest numbers, JetBrains tools used and what each did, licence, Riot notice.
- `docs/METHODOLOGY.md` (approach, model, backtest, limitations) — also used for the Devpost write-up.
- `AI_SHOWCASE.md` — dated log of significant agent sessions: task, agent, what it produced, what the human corrected. Update it at the end of every phase.
- `.idea` shared project files committed (not `workspace.xml`), `.air` / `.junie` folders committed if present.
- MIT LICENSE at root (already there).

## 8. Phases (stop after each one, summarise, update AI_SHOWCASE.md, wait for OK)

| Phase | Scope | Checkpoint |
|---|---|---|
| 1. Foundation | `ember_data` package (refactor scripts), cache builder, synthetic data, FastAPI with `/teams`, `/teams/{id}/pools`, `/teams/{id}/draft-tendencies`, `/meta/fearless-effect`, tests, `dev.ps1` backend part | API returns real numbers for Cloud9 Kia (≈142 games); tests green |
| 2. Model | propensity model, draft simulator, Monte Carlo series sim, recommendations with reasons, backtest + baselines, endpoints `/simulate`, `/backtest` | Backtest table printed with Ember vs baselines; sim < 3 s |
| 3. Frontend core | Vite/React/TS/Tailwind/shadcn setup, design tokens, layout, Series Setup, Scouting Report, Our Pool | Screens wired to API, states handled |
| 4. Hero screens | Series Simulator, Live Series Mode with burn animation, What-if, Model Credibility | Full flow demoable end-to-end |
| 5. Scrim ledger | local SQLite, quick-add, CSV import, scrim weighting in the model | Scrims change predictions visibly |
| 6. Polish | accessibility, performance, empty/error states, Playwright smoke, README/METHODOLOGY/ARCHITECTURE, screenshots, demo build | Definition of done met |

Work in small, reviewable steps. Before each phase: show a 5–10 bullet plan and the files you will touch, then wait for the user's OK.
