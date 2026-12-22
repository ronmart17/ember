# Ember

![Live mode: the ten champions of a game are crossed off in red marker and the plan for the next game appears](docs/media/live-cross-off.gif)

**In Fearless Draft, every champion you play is gone for both teams for the rest of the series.** Teams start on the
meta and end on whatever is left: in our data, the 20 most contested champions (picked or banned) are 46% of the picks in
game 1 and 20% in game 5. Coaches plan for that with spreadsheets and memory. Ember reads every official game of both teams, simulates
the whole Bo3 or Bo5 5,000 times, and says which champions to burn early, which to save and what to ban. Between games
you cross off what was played and it plans again. It also shows how often it is right.

Built for the Cloud9 x JetBrains "Sky's The Limit" 2026 hackathon, League of Legends category, for the coach preparing
a series the night before and between games.

## How accurate is it?

How often the champion a player really picked was in the model's top 5, always predicted from earlier games only:

| During the draft | Ember | Player's most-played champions | Sample |
|---|---|---|---|
| All tested series, since Jul 1, 2025 | **74.8%** | 59.6% | 8,850 picks, 355 series |
| Of those, only series since Mar 1, 2026 | **71.2%** | 54.6% | 2,980 picks, 108 series |

The model's settings were chosen on games before Mar 1, 2026, so the second row is the cleaner test. "During the
draft" means the model knows the burned champions and the picks and bans already made. Before the draft it gets 62.6%,
against 50.1%. The method, the calibration and what did not work are in [the methodology](docs/METHODOLOGY.md).

## Run it in under 2 minutes

You need [Python 3.13](https://www.python.org) or later, [Node.js 22.12](https://nodejs.org) or later and Git.

```text
git clone https://github.com/ronmart17/ember.git
cd ember
```

Then, on **Windows** (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1 --demo
```

or on **macOS and Linux**:

```bash
scripts/dev.sh --demo
```

This installs everything inside the folder, starts Ember and opens the browser. Choose "Try an example series" to go straight
to a war plan. With nothing cached it took 1 min 44 s on Windows and 1 min 21 s on Ubuntu, on our machine; after the first
time it takes seconds. The macOS script is the same as the Linux one but has not been tried on a Mac. Ctrl+C stops Ember.
The demo has fictional teams and needs no other files.

**With the real matches.** The GRID data is only for hackathon participants, so it is not in this repository. Put the
hackathon's data starter repository next to `ember` and run the same command without `--demo`:

```text
some-folder/
  ember/
  stl-hackathon-2026-grid-starter/     has lol/ and meta/ inside
```

If yours is somewhere else, say so first: `$env:STL_DATA_DIR = "C:\path\to\it"` on Windows, or
`export STL_DATA_DIR=/path/to/it` on macOS and Linux. The first start
reads every match and measures Ember's accuracy on them again, which takes about a minute more. The figures above are
what it gets.

## What it does

**War plan.** What to burn, save and ban in each game, with the reason in the margin, and what the plan costs. "What if"
locks a pick or a ban and simulates again. It prints on landscape paper, with the plan on the first page.

![War plan for Cloud9 Kia against Team Liquid Alienware](docs/screenshots/simulator-1440x900.png)

**Scouting report.** For each opponent: likely next picks, comfort champions and a note only when something stands out.

![Scouting report](docs/screenshots/scouting-report-1440x900.png)

**Scrim ledger.** Your scrims, in two clicks or from a CSV file. They change your side of the plan, and the simulated
opponent does not know them. They stay in a file on your computer. (Fictional teams and invented scrims.)

![Scrim ledger](docs/screenshots/scrim-ledger-1440x900.png)

**Model credibility.** Ember against two baselines, by game of the series, with its limitations.

![Model credibility](docs/screenshots/credibility-1440x900.png)

**Series setup.** Both teams, the format, past meetings and what moved on the latest patch.

![Series setup](docs/screenshots/series-setup-1440x900.png)

## How it works

```mermaid
flowchart LR
  grid[("GRID matches<br/>on your computer")] --> cache["ember_data<br/>drafts, pools, cache"]
  demo["Synthetic matches"] --> cache
  scrims[("Scrim ledger<br/>on your computer")] --> model
  cache --> model["ember_model<br/>who plays what,<br/>5,000 simulated series,<br/>burn, save and ban"]
  model --> api["backend<br/>FastAPI, localhost only"]
  api --> ui["frontend<br/>React"]
  ddragon["Riot Data Dragon<br/>names and icons"] --> ui
```

More in [the architecture notes](docs/ARCHITECTURE.md).

## Limitations

- It does not predict winners, and has no synergies or counters.
- Accuracy is measured one pick at a time. The burn, save and ban plan has not been checked against real series.
- Both teams keep their habits in the simulation. A coach who changes plan after game 1 is not modelled.
- What a scrim or a patch change is worth is our guess, not a measurement.
- The data covers LCK, LEC, LCS and LTA. There is no LPL, MSI, Worlds or solo queue.

## How it was built

In PyCharm. The Claude Agent in JetBrains AI Assistant wrote phases 1 and 2 and part of phase 3; when the AI credits ran out,
Claude Code in the PyCharm terminal took over. [The log](AI_SHOWCASE.md) says what the agent did in each phase, what a
human corrected and which mistakes were found.

## Tests

On macOS and Linux, use `.venv/bin/` instead of `.venv/Scripts/`.

```powershell
.venv/Scripts/python -m pytest      # needs the GRID data for tests/integration, which is skipped without it
.venv/Scripts/ruff check backend ember_data ember_model tests
cd frontend
npm run lint
npm test
npm run test:e2e                    # synthetic data: every flow, plus accessibility on every screen
```

The last one uses Microsoft Edge on Windows. Elsewhere it uses Chromium: run `npx playwright install chromium` once (add
`--with-deps` on Linux). To use Chromium on Windows too, set `PLAYWRIGHT_CHANNEL` to `chromium`.

With the app running on GRID data, `node e2e/screenshots.mjs` (from `frontend/`) regenerates `docs/screenshots/`, and
`node e2e/record-live.mjs` records the clip above, which shows an example game. On demo data the first one takes the
scrim shots instead. It refuses to run if the scrim ledger has anything in it.

## Legal

- **Code:** [MIT licence](LICENSE). It covers Ember's code, not the match data.
- **Match data:** by GRID. Event files © GRID eSports GmbH and Riot Games, Inc.; indexes © Cloud9 Esports, Inc. Used under
  the hackathon's data licence and not included here. The screenshots show results computed from it, for the judges.
- **Champion names and icons:** Riot Data Dragon, loaded when the app runs. They appear in the screenshots.
- Ember isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved
  in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered
  trademarks of Riot Games, Inc.
