# Ember

Fearless Draft series war room for League of Legends coaching staff (Cloud9 x JetBrains Sky's The Limit Hackathon 2026).

![Live mode: the ten champions of a game are crossed off in red marker and the plan for the next game appears](docs/media/live-cross-off.gif)

*Live mode after a game: every champion played is crossed off for both teams, pools shrink, and the next game is
planned again. The game shown is an example.*

![Scouting report](docs/screenshots/scouting-report-1440x900.png)

![Scrim ledger](docs/screenshots/scrim-ledger-1440x900.png)

*The scrim ledger, with fictional teams and invented scrims. Real scrims stay in a file on your computer: opponents in
the simulator do not know them, and nothing is uploaded.*

## Quick start (Windows)

Needs Python 3.13 and Node.js 20 or later.

```powershell
scripts/dev.ps1 --demo   # synthetic data, no GRID files needed
scripts/dev.ps1          # GRID data from STL_DATA_DIR (default ../stl-hackathon-2026-grid-starter)
```

This installs what is missing, starts the API and the frontend, and opens the browser. Ctrl+C stops both.

## Tests

```powershell
.venv/Scripts/python -m pytest
cd frontend
npm run lint
npm test
npm run build
npm run test:e2e         # uses Microsoft Edge and synthetic data
```

With the app running on GRID data, `node e2e/screenshots.mjs` (from `frontend/`) regenerates `docs/screenshots/` (run it
again with `--demo` data for the scrim shots; it refuses to run if the scrim ledger has anything in it), and
`node e2e/record-live.mjs` records the GIF above.

## Legal

Ember isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved
in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered
trademarks of Riot Games, Inc. Match data by GRID, used under the hackathon licence and not included in this repository.
