# Methodology

How Ember gets its numbers, how good they are, and where they stop being useful. Accuracy figures come from
`python -m ember_model --backtest` on GRID data (1,697 games, 728 series, Jan 15, 2025 to Oct 13, 2026).

## Who plays what

For each player, `P(champion) = (recent games on it + 20 × role prior) / (recent games + 20)`.

- A game's weight halves every 30 days.
- The role prior is how often everyone in that role plays the champion.
- Both settings were tuned on games before Mar 1, 2026.
- Champions burned earlier in the series are removed and the rest rescaled.

Counting games on the current patch more was tested and did not help, so it is not in the model. The result is on the
Credibility screen.

## Simulating a series

Ember drafts every remaining game 5,000 times in the official ban and pick order, under hard Fearless.

- **Picks** are drawn from the player's chances. Which player picks in which turn is random.
- **Bans** follow the team's own ban habits on that side, weighted by what the opposing five usually pick.
- **Sides** alternate, starting on blue, unless the coach changes them.
- **Winners** are not predicted. Every remaining game is assumed to be played, so a figure for game 5 means "if there is
  a game 5".
- **Locks** always happen, and a locked pick is kept out of earlier games.

A comfort champion is one with 3 or more official games. Our own scrims can count too, see below.

## Burn, save and ban

Only comfort champions are planned. For each one Ember measures how often it is still playable in the last game if we
wait: not picked by them earlier, and not banned by them in that game.

- **Burn:** strong picks with below-median odds of lasting. Use them early.
- **Save:** strong picks with the best odds of lasting. Held for the last games.
- **Ban:** the opposing players' likeliest picks in that game.

The series is then simulated again with the plan, and the page shows the share of our picks that are comfort champions
with and without it. When the plan lowers that share in one game to keep champions for later ones, the game says so. That is a result inside the simulation. The plan has not been checked against real series.

## Patch changes

The coach can mark a champion as buffed or nerfed. Its chances are multiplied by 1.15 (light) or 1.30 (strong), or
divided by the same for a nerf, then rescaled. After `n` games on the patch with the champion picked or banned,
`10 / (n + 10)` of the adjustment is left. These sizes are judgement, not measurement.

## Scrims

Scrims are the coach's own input, kept in a SQLite file on their computer. The API answers only pages served from that same computer.

- **Weight.** A scrim counts as half an official game, times comfort / 3: comfort 1 is worth 0.17 games, 3 is worth 0.5 and 5 is worth 0.83. The coach can change the half to nothing, a quarter or one. It halves every 30 days, counted back from the newest scrim or official game, whichever is later. Official games keep the weight they were tuned with.
- **Comfort champions.** Scrims rated 3 or more count toward the three games. Those rated 1 or 2 do not.
- **What the opponent knows.** Scrims change what we pick, never what the simulated opponent expects: its bans use our official games only. They are never counted when a team is being scouted, only when it is ours.
- **Not validated.** We have no real scrims to test this on, so the weight is a judgement and no accuracy figure includes scrims.

## Accuracy

Walk-forward: every pick since Jul 1, 2025 is predicted from earlier games only, refitting every 14 days
(8,850 picks, 355 series). The figure is how often the real pick was in the top 5.

| What the model knows | Ember | Most played by the player | Most popular overall |
|---|---|---|---|
| During the draft: burns, and earlier picks and bans | **74.8%** | 59.6% | 20.5% |
| Before the draft: burns only | 62.6% | 50.1% | 14.2% |
| Ignoring Fearless | 52.5% | 43.3% | 11.2% |

Other cuts of the during-the-draft figure:

| Cut | Ember | Most played | Picks |
|---|---|---|---|
| Only series from Mar 1, 2026, after the data the settings were tuned on | 71.2% | 54.6% | 2,980 |
| Refitting before every series instead of every 14 days | 77.9% | 61.9% | 8,850 |
| Fitted once before Mar 1, 2026 and never updated | 60.1% | 48.9% | 2,980 |

Refitting before every series is the closest to using Ember with fresh data the night before a match. The headline stays
with the slower 14-day refit, which is the more cautious figure.

**Calibration.** Before the draft, chances up to about 20% match reality; above that Ember is too sure (it says 35% and
24% happens, n=262). During the draft it is the other way round: it says 35% and 40% happens (n=1,077).

## Limitations

- The settings were tuned on data that overlaps the start of the walk-forward test. The series since Mar 1, 2026 do not
  overlap, and give 71.2%.
- The during-the-draft figure assumes we know which player is picking.
- Champion roles come from a fixed map.
- Synergies, counters and teams changing plan mid-series are not modelled.
- No LPL, MSI, Worlds or solo queue. Scrims are only what the coach enters, and their weight is not validated.
- The simulated opponent never suspects a hidden pick. A real one may have heard about it.

## Data and attribution

Match data by GRID, provided by Cloud9 for the hackathon and not included in this repository. Champion names, classes and
icons come from Riot Data Dragon. Nothing is taken from solo queue, betting or scraped sites.
