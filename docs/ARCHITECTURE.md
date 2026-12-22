# Architecture

One command (`scripts/dev.ps1` on Windows, `scripts/dev.sh` on macOS and Linux) starts two local processes: a Python API and a React app that talks only to it.

```mermaid
flowchart TB
  subgraph computer["The coach's computer"]
    grid[("GRID starter repository<br/>STL_DATA_DIR")]
    subgraph data["ember_data"]
      loader["loader, drafts, pools"]
      synthetic["synthetic"]
      ledger["scrims"]
    end
    cache[("~/.ember_cache<br/>parsed matches, backtest results")]
    sqlite[("~/.ember_cache/scrims.sqlite")]
    subgraph model["ember_model"]
      propensity["propensity<br/>who plays what"]
      sim["series_sim<br/>whole series"]
      rec["recommendations<br/>burn, save, ban"]
      back["backtest"]
    end
    api["backend: FastAPI"]
    ui["frontend: React, TanStack Query"]
  end
  riot["Riot Data Dragon"]
  grid --> loader --> cache --> propensity
  synthetic --> propensity
  sqlite <--> ledger --> propensity
  propensity --> sim --> rec --> api
  cache --> back --> cache
  api <--> ui
  riot --> api
  riot -- icons --> ui
```

| Part | What it does | Worth knowing |
|---|---|---|
| `ember_data` | Reads the GRID files into drafts and champion pools | Draft events arrive before the game starts, so a pick belongs to the last game listed in its own event. The cache is rebuilt when the source files change |
| `ember_model` | Pick chances, simulation, plan, accuracy | All simulated series advance together, one draft step at a time, in numpy: 5,000 Bo5 take about a second |
| `backend` | Thin API over both | Everything is loaded once at start. Only answers requests from this computer, because scrims are private |
| `frontend` | The seven screens | The series being prepared is kept in the browser, so Live mode survives a reload |

## Asking for a plan

```mermaid
sequenceDiagram
  participant C as Coach
  participant F as Frontend
  participant A as API
  participant M as ember_model
  C->>F: Crosses off game 1
  F->>A: POST /api/simulate (teams, burned, sides, what-ifs)
  A->>M: Our chances with scrims, theirs without
  M->>M: Simulate, choose the plan, simulate again with it
  M-->>A: Plan, pool health, burn chances
  A-->>F: JSON
  F-->>C: Next game replanned
```

## Where data lives

- **Matches:** in the starter repository and in `~/.ember_cache`, never in this one. `.gitignore` blocks their formats.
- **Scrims:** in one SQLite file, separate for the demo. Rebuilding the cache does not touch it.
- **Accuracy:** computed by `python -m ember_model --backtest` and saved in the cache. The app shows it as it is, and says
  so when there is none.
