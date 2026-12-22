# How Ember was built with AI agents

## Case study: one person, one spec, two agents

Ember plans League of Legends series under Fearless Draft. One person built it with coding agents that wrote nearly all of the
code. What made that work was a written spec, a stop after every phase, and a human who said no.

**Tools**

- **PyCharm:** the whole project, Python and React, from running to reviewing.
- **JetBrains AI Assistant, Claude Agent:** the data layer, the model, its backtest and the start of the frontend.
- **Claude Code, in the PyCharm terminal:** everything after that.
- **`CLAUDE.md`:** the spec both agents read first.

**Five moments that mattered**

1. **Picks that belonged to another game.** In the GRID feed, a game's draft arrives *before* the event that starts the
   game. Read in order, every draft goes to the wrong game. The answer, taking the game from the state inside each event, went
   into the spec, and the agent built the parser on it: 1,680 of 1,697 drafts are complete.
2. **A backtest that ignored Fearless.** Accuracy fell from 61% in game 1 to 23% in game 5. In review, the human saw why:
   the model was still proposing champions already burned. With burned champions removed, for the baselines too, game 5 rose to
   60%. This became the core of the product.
3. **"It looks like every AI app."** The first interface was a dark dashboard. The human rejected it and wrote a new
   concept, The Scouting Sheet: printed paper, where burned champions are crossed off in red marker. The agent rebuilt
   every screen.
4. **A good idea that did not work.** Giving more weight to the current patch sounded obvious. The agent tested seven
   weights. The best one changed accuracy by −0.02 points where it was chosen and +0.07 on later series. It was
   dropped, and the app shows the result.
5. **Out of credits halfway.** The AI Assistant credits ran out in the middle of phase 3. Claude Code picked the
   work up, because the spec was in the repository and the approved plan could be recovered.

**What the human decided**

- What to build, and what not to: no winner predictions, no counter-pick tables.
- How to test: only on later series, against real baselines, with sample sizes.
- The design, and that red means only a burned champion.
- That scrims stay private and unknown to the simulated opponent.
- What to admit: weak results and untested parts are on screen.

**Result.** During the draft, the real pick is in Ember's top 5 74.8% of the time, against 59.6% for each player's
most-played champions (8,850 picks).

**What we would repeat.** Write the rules down where every agent reads them. Ask for evidence, not confidence: a late check
from a fresh clone found that the tuned settings existed only on the author's computer.

---

The full log follows: what the agent did in each phase, what a human corrected and which mistakes were found.

## Setup

| Tool | Used for |
|---|---|
| PyCharm | The whole project: Python, the React frontend, Git, running and reviewing |
| JetBrains AI Assistant, with its Claude Agent | Phases 1 and 2, and the start of phase 3, until the AI credits ran out |
| Claude Code (the author's own Claude subscription), in the PyCharm terminal | The rest of phase 3 and everything after it |
| `CLAUDE.md` | The spec both agents read first: product, design system, model, data licence rules, phases |

**Working method.** One phase at a time. The agent proposes a plan, the human changes or approves it, the agent builds and
tests, and the human reviews the result before the next phase. The agent wrote nearly all of the code. The human decided
what to build, rejected what was not good enough and set the rules on data and honesty. `CLAUDE.md` and `.gitignore`
keep GRID data out of the repository.

## Log

### 2026-12-21 — Phase 1: Foundation
- **Agent / model:** Claude Agent (Opus 4.6) in JetBrains AI Assistant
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

### 2026-12-21 — Phase 2: Model
- **Agent / model:** Claude Agent (Opus 4.6) in JetBrains AI Assistant
- **Task given:** Build champion propensity model with recency weighting + Dirichlet smoothing, tune hyperparameters, draft simulator with official tournament order, vectorized Monte Carlo series simulator (target <3s for 5000 Bo5), Save/Burn/Ban recommendations, and backtest (holdout + walk-forward) with two baselines and 95% bootstrap CIs.
- **What the agent produced:**
  - `ember_model/propensity.py` — Ember model (recency-weighted + Dirichlet), GlobalPopularity baseline, PlayerMostPlayed baseline, side-aware BanModel
  - `ember_model/tuning.py` — grid search over half_life x alpha on chronological validation split
  - `ember_model/draft_sim.py` — full 20-step draft simulator with official order, Fearless, role constraints
  - `ember_model/series_sim.py` — vectorized Monte Carlo (batched numpy operations across all N sims), recommendations with plain-language reasons
  - `ember_model/backtest.py` — holdout + walk-forward (refit every 2 weeks), top-1/3/5 hit rates, log-loss, calibration, bootstrap CI by series, results split by game number
  - `ember_model/__main__.py` — CLI for tuning, backtest, timing benchmark
  - Updated `backend/` with `POST /simulate` and `GET /backtest` endpoints, 15 new Pydantic models
  - 30 new unit tests (propensity math, draft constraints, determinism, metric calculations)
- **What the human corrected or decided:**
  - Required walk-forward evaluation (not just holdout) with refit every 2 weeks
  - Required 95% bootstrap CIs resampled by series, not by player-game
  - Required results split by game number (G1..G5) for the Fearless story
  - Required side-aware ban model (blue/red) with sample-size fallback
  - Required role fallback counting and reporting
  - Required all random processes seeded and reproducible
- **Key results:**
  - Best tuned params: half_life=30 days, alpha=20.0 (1.4s tuning)
  - Holdout backtest (train<2026-03-01, test=298 games, 2980 player-games):
    - Ember: Top-1 9.9% [8.9-10.9], Top-5 43.3% [41.9-44.8], LogLoss 3.609
    - Global popularity: Top-1 2.7%, Top-5 8.8%, LogLoss 4.821
    - Player most-played: Top-1 8.5%, Top-5 37.0%, LogLoss 6.867
  - Walk-forward (355 series from 2025-07-01, 20 refits, 8850 player-games):
    - Ember: Top-1 13.4% [12.8-14.0], Top-5 52.5% [51.5-53.6], LogLoss 3.099
    - Global popularity: Top-1 2.8%, Top-5 11.2%, LogLoss 4.594
    - Player most-played: Top-1 10.7%, Top-5 43.3%, LogLoss 5.675
  - By game number (walk-forward Ember Top-5): G1 61.4%, G2 53.7%, G3 41.0%, G4 33.2%, G5 22.6% — clear Fearless decay visible
  - Simulation timing: 5000 Bo5 in 0.84s (target was <3s) — 21x speedup from vectorization
  - 72 tests pass, ruff clean

### 2026-12-21 — Phase 2b: Fearless-aware backtest predictions
- **Agent / model:** Claude Agent (Opus 4.6) in JetBrains AI Assistant
- **Task given:** The backtest predictions were not Fearless-aware — late-game hit rates dropped because the model still proposed champions already burned in the series. Add series-aware masking (remove champions picked in earlier games), in-draft masking (also remove earlier bans/picks in the current game's draft), apply to all three models fairly, compare all three modes.
- **What the agent produced:**
  - `_build_series_burn_map()`: builds `{series_id: {game_id: burned_set}}` from rosters
  - `_build_in_draft_map()`: builds `{game_id: [draft_actions]}` sorted by seq
  - `mask_proba()`: zeroes out unavailable champions and renormalises
  - Updated `_evaluate_model()` with `mode` parameter ("naive" / "series_aware" / "in_draft")
  - All three models (Ember, global popularity, player most-played) use the same masking — fair comparison
  - 13 new unit tests covering mask math, burn map construction, in-draft state, and rank improvement
  - Updated `__main__.py` to print side-by-side comparison of all three modes
- **Key before/after numbers (walk-forward, Ember Top-5):**

  | Game | naive | series_aware | in_draft |
  |---:|---:|---:|---:|
  | G1 | 61.4% | 61.4% | 73.2% |
  | G2 | 53.7% | 64.2% | 76.3% |
  | G3 | 41.0% | 61.5% | 76.1% |
  | G4 | 33.2% | 65.8% | 76.2% |
  | G5 | 22.6% | 60.0% | 69.5% |

  G5 jumps from 22.6% to 60.0% (series_aware) to 69.5% (in_draft). The Fearless decay almost vanishes: once you remove the impossible champions, the model's remaining predictions are nearly as good in G5 as in G1.

  Overall walk-forward (Ember): naive Top-5 52.5% → series_aware 62.5% → in_draft 74.9%
- **What the human identified:** The gap was the single most critical model flaw — it inflated the difficulty of late-game prediction by including champions that couldn't legally be picked.
- **Impact:** The model now honestly reflects what it knows given the game state. Series-aware is the new default for all API responses and the simulator.

### 2026-12-21 — Phase 3: Frontend core
- **Agent / model:** Started with the Claude Agent (Opus 4.6) in JetBrains AI Assistant, whose credits ran out halfway through the scouting components. Finished in Claude Code (Opus 5.6) in the PyCharm terminal, which recovered the approved plan and the human's changes from the first session.
- **Task given:** React frontend with Series Setup, Scouting Report and Our Pool on the real API, following the design system in `CLAUDE.md`.
- **What the agent produced:**
  - `frontend/`: Vite, React, TypeScript, Tailwind v4 tokens, shadcn-style components on Radix, Framer Motion, Recharts. Skeleton, empty and error states on every data view; tooltips with the sample size behind each number
  - Scouting Report and Our Pool: one card per player of the current lineup with pool depth, next game prediction (top 5), comfort champions, signature and recently burned markers; draft habits and Fearless spend curve
  - "Burned this series" bar: add the champions already played and every prediction drops them and re-ranks
  - API: all routes under `/api`; new `/api/champions`, `/api/teams/{id}/predictions`, `/api/meta/model-quality`
  - `scripts/dev.ps1` starts API, frontend and browser together; picks another API port when 8000 is taken
  - 17 new backend tests, 5 frontend unit tests, Playwright smoke test at 1440x900 and 1280x800 that fails on any console error or horizontal overflow
- **What the human corrected or decided:**
  - Data Dragon keys come from the API and are never derived from names (Wukong is `MonkeyKing`, LeBlanc is `Leblanc`). All 173 icon URLs were checked
  - Asked for the next game prediction, the accuracy badge and visible but disabled "Coming soon" screens
- **What the agent found and fixed along the way:**
  - The badge was specified as "62.5% vs 43% baseline", but 43.3% is the baseline *without* Fearless masking. The like-for-like figure is **62.5% vs 50.1%** (n=8,850), and that is what the UI shows
  - Cards for Cloud9 would have led with Zven and APA (most games) instead of Tactical and Loki, who played the last series. Lineups now come from each team's latest game, and `/api/simulate` uses them too
  - `.gitignore` had a Python `lib/` rule that silently excluded `frontend/src/lib/`
  - `dev.ps1` did not run on Windows PowerShell 5.1, and a "to" date left out the games of that day
  - Demo teams reported games as series

### 2026-12-21 — Phase 3b: "The Scouting Sheet" redesign (approved)
- **Agent / model:** Claude Code (Opus 5.6)
- **Why:** the human rejected the dark dashboard because it looked like every AI-generated app, and wrote a new design system in `CLAUDE.md` section 6: a printed scouting sheet where burned champions are crossed off in red marker.
- **What the agent produced:** new visual language on every screen, one ruled table for the lineup instead of five cards, binder tabs, ink-stamp initials, red cross-out, print stylesheet (A4 and Letter), US-format dates. Filled bars are counts, hatched bars are model estimates, sparse dashed bars are samples under 10 games.
- **What the human corrected or decided:** red only for Fearless burns (a clock now marks "played last series"), baseline named in the accuracy line, low samples labelled, and how much of the probability the five picks cover. Setup and Scouting are reviewed before the rest is polished.

### 2026-12-21 — Phase 3c: refinements after the design review
- **Agent / model:** Claude Code (Opus 5.6)
- **What the agent produced:** margin notes built from the player's own games (streaks, side, late-game saves, dropped champions, bans aimed at the player, win-rate contrasts) or from the model's before/after when a champion burns; a head-to-head panel on Setup; bars scaled to each player's top pick; the wordmark underline.
- **What the human corrected:** the first notes were generic ("X is a regular pick") and had to say something a coach would not already know. A player with nothing unusual now gets no note.
- **What the agent found on the way:** three Phase 2 faults that no screen shows yet. Burn probabilities add up past 100%, locked picks are ignored by the simulator, and the calibration table compares the wrong two numbers. They are first in line for Phase 4.

### 2026-12-21 — Patch awareness
- **Agent / model:** Claude Code (Opus 5.6)
- **What the human asked:** use the unused `patch` column: weigh the current patch more if it helps, show what moved in the meta, and say how recent the data is.
- **What the agent produced:** an experiment with 7 weights, tuned on series before Mar 1, 2026 and checked on later ones; a "What moved on patch X" table with sample sizes; patch-based margin notes; the patch in the header.
- **What we learned:** the patch weight did not help (best case −0.02 points where it was chosen, +0.07 after), so it is not in the model. The result is shown on Credibility anyway.

### 2026-12-21 — Phase 4: Hero screens
- **Agent / model:** Claude Code (Opus 5.6)
- **Task given:** Series Simulator with what-ifs, Live Series Mode with the red marker, full Model Credibility, and the coach's "Patch changes" panel.
- **What the agent produced:**
  - A rewritten series simulator: burn chances that never pass 100%, locks that always happen, map side per game, official ban order. The unused single-game simulator (`draft_sim.py`) was removed
  - Burn / Save / Ban plan per game. Each reason quotes the simulation, and the page says how much the plan helps inside the simulation
  - War plan (one sheet per game, pool health, what-if drawer), Live (enter ten champions, watch them get crossed off, undo, survives a reload), Credibility (three modes, three methods, by game, calibration, coverage, limitations)
  - `docs/METHODOLOGY.md`, new simulator and API tests, and end-to-end tests of both new screens
- **What the human corrected or decided:** marker red stays exclusive to burns and the wordmark, so map side is a text label and the "Burn" tag is graphite; the headline is the in-draft figure, with the later-series figure labelled as a part of it; refitting before every series is only mentioned in the methodology; patch changes are labelled as unvalidated coach input.
- **What the agent found on the way:**
  - The approved headline of 74.9% was a double rounding. The measured value is 74.847%, so the app says **74.8%**
  - The first plan "saved" champions the opponent rarely picks but often bans, and one that was not a comfort champion. Candidates now have to be comfort champions, and "can we still get it" counts bans too
  - Pool health as a share of usual picks came out almost the same for every player. Counting comfort champions shows who is really shallow

### 2026-12-21 — Phase 4b: final touches
- **Agent / model:** Claude Code (Opus 5.6)
- **What the human asked:** a margin note for the player whose comfort pool runs out first in each team, where the plan helps most, game sheets of equal height, and a clip of the red marker for the README.
- **What the agent produced:** the notes, which also say when a second player is close behind; the game with the biggest gain and its sample size, with every game in the tooltip; `frontend/e2e/record-live.mjs`, which plays Live mode in a real browser and writes the GIF, so it can be recorded again after any design change.

### 2026-12-22 — Phase 5: Scrim ledger
- **Agent / model:** Claude Code (Opus 5.6)
- **Task given:** a private scrim ledger in Our pool that changes the predictions and the plan, weighted by comfort and unknown to the simulated opponent.
- **What the agent produced:**
  - Two clicks to add a scrim, with edit, remove and undo; CSV import with a preview that explains each bad row, a template, and an export that can be imported again without repeats
  - Official pool against scrim pool per champion, with the chance to pick before and after, and "Never shown on stage" picks in the war plan
  - A local SQLite ledger, separate for demo data, and an API that now refuses requests from other websites
- **What the human corrected or decided:** comfort scales the weight; scrims stay hidden from the opponent; the plan must say in the margin when it costs something in a game, not only in a tooltip; the ledger can be exported.
- **What the agent found on the way:**
  - Until this phase the API accepted requests from any website, so any page open in the browser could have read the scrims
  - Champions nobody had played on stage were missing from the simulator, and those are the ones a scrim pick is likely to be
  - Scrims rated 1 or 2 do not make a comfort champion: the rating says the player is not there yet
- **Honesty:** the weight is a guess, labelled as such in the app. The backtest does not include scrims. Screenshots use invented scrims on fictional teams.

### 2026-12-22 — Phase 6: Polish
- **Agent / model:** Claude Code (Opus 5.6)
- **Task given:** install from a fresh clone following only the README, a README for judges, a licence check of the whole Git history, a last pass on every screen, and documents with the real numbers.
- **What the agent produced:** accessibility tests of every screen and of its loading, empty and error states at two sizes; a war plan that prints on landscape paper; clear messages when the match data, Python or Node.js is missing; `docs/ARCHITECTURE.md`, a new README and a new video script.
- **What the human corrected or decided:**
  - The scrim ledger's "12% to 13%" did not say what the two figures were
  - This log credited tools that were never used: JetBrains Air, Junie and WebStorm. The table above is what was really used, and the entries for phases 1 to 3 now name the right one
- **What the agent found on the way:**
  - The README never said how to get the code, and its command is blocked by default on a new Windows
  - A fresh clone used other model settings than the published ones. The tuned values only existed in the author's cache, so a judge would have seen different predictions. They are now the defaults, and a fresh clone measures the same 74.8% and 71.2%
  - If one request failed at start, the simulator said "Simulating" for ever, with no error and no way to retry
  - Printed upright, the war plan cut player names down to one letter
  - Loading and error screens had no title, so a screen reader could not say which screen it was
  - No GRID data files, identifiers or secrets in any commit

## Lessons learned
- Compare models under identical conditions, including in the marketing line: a masked model against an unmasked baseline looks 7 points better than it is.
- An interrupted agent session is recoverable if the plan and the human's corrections are written down. Keep them in the repo, not only in the chat.
- The GRID draft-order gotcha (events arrive before `series-started-game`) is the single hardest data engineering detail — having it documented in CLAUDE.md and in the reference scripts saved multiple debugging cycles.
- Synthetic data that respects Fearless constraints is non-trivial: need to track burned champions across games within a series, ensure champion pools don't exhaust, and generate realistic frequency distributions.
- Fingerprint-based cache invalidation prevents silent stale-data bugs when the GRID data repo is updated.
- Vectorization is the difference between 18s and 0.84s for 5000 Bo5 simulations. The key insight: batch all N simulations at each draft step using numpy broadcasting + cumulative-distribution sampling, instead of looping over individual sims.
- Walk-forward evaluation gives higher hit rates than holdout (13.4% vs 9.9% Top-1) because the model always trains on more data for later series. It's also a more honest evaluation since the holdout only tests on 2026 Spring/Summer data.
- Short half-life (30 days) won tuning — in competitive LoL, champion pools shift fast between patches. The high alpha (20.0) means heavy role-prior smoothing, which prevents the model from over-concentrating on a player's recent picks.
- Fearless-aware evaluation is essential: naive backtest inflates difficulty in late games by including impossible picks. Series-aware masking eliminates the artificial Fearless decay (G5 jumps from 22.6% to 60.0%). This was a human-caught insight that the agent wouldn't have flagged on its own.

### 2026-12-22 — Final fixes before submission
- **Agent / model:** Claude Code (Opus 5.6)
- **Task given:** start on macOS and Linux too, an example series in one click, the measured accuracy visible in the demo, the case study at the top of this file, and no lint warnings.
- **What the agent produced:** `scripts/dev.sh`; "Try an example series" on Setup; the published figures on the demo's Credibility screen, labelled as measured on GRID data, with a test that compares them with the real backtest; end-to-end tests that run in Edge or Chromium.
- **What the human decided:** all five points, after reviewing the finished app.
- **What was tested, and what was not:** `dev.sh` ran on Ubuntu 24.04 from a fresh clone, with demo data and with GRID data, and stopping it left nothing running. It has not been tried on a Mac.

### 2026-12-22 — Last UI refinements
- **Agent / model:** Claude Code (Sonnet 5.6)
- **Task given:** six refinements: fill game 1 of the example series in one click, say why the war plan names only some players, lead Setup with the example, whole numbers in pool health with each team's lowest marked, solid bars with hatching only for low samples, and a sturdier Python search in `dev.ps1`.
- **What the agent produced:** all six, with unit and end-to-end tests for the new behaviour, and new screenshots and GIF.
- **What the human decided:** all six points. Solid bars replace the hatched estimate bars described in CLAUDE.md.
- **What the agent found on the way:** its first version of the Python search passed `-3.13` one character at a time, so `py` waited for input for ever. Testing the function against several PATH settings caught it before the commit.
