# undervisited-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lkapi0819-cli/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lkapi0819-cli/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster for make.fun's "Undervisited Radar: Rank the Next Roblox Breakout" bounty ($500 in USDC). `main.py` (Python 3.13, standard library only, deterministic, ~0.06 s per snapshot) reads a snapshot of Roblox game records from the input directory and writes a ranked shortlist of at most 10 games with under 25,000 total visits that it expects to pass 100,000 visits within the next 30 days.

## Method

**Week classification first.** A snapshot-level platform drift — the median second-half / first-half daily-visits ratio of established games (≥25,000 visits) — separates the simulated week kinds cleanly in the practice data (no-breakout ≈ 0.84–0.87, quiet ≈ 0.92–0.97, normal ≈ 1.00, viral ≈ 1.20–1.25). Below 0.89 the program answers an empty list (a no-breakout week scores 1 only for an empty answer); the list length adapts to the band: 3 picks on quiet weeks, 6 on normal weeks, 10 on viral weeks.

**Per-game scoring.** Each eligible game is scored by a weighted sum of within-snapshot percentile ranks of:

- recent level: last-3-day mean and last day (log-scaled);
- growth: log-linear slope of daily visits, and the up-day fraction;
- a damped 30-day projection: the slope-implied daily growth factor (clipped to 0.85–1.25, decaying toward 1) compounds the recent level for 30 days, divided by the gain still needed to reach 100,000;
- staying power: favourites/visits ratio and average session minutes (small weights — the signal is noisy, as the rules warn);
- youth (days since release, reversed), closeness to the 100k line, and a spike penalty (largest single day's share of the window, reversed — one-day spikes fade).

Names, creators, ids and dates are ignored: the rules state they carry no signal.

**Validation discipline.** All weights and the list-length policy were tuned only with leave-one-snapshot-out cross-validation over the 12 labelled practice snapshots (each fold re-searched weights on the other 11). Analysis and tuning scripts live in `tools/`.

## Results on the practice snapshots

Official score formula (DCG-style, as in the kit checker; checker spot-verified on ex1 and p03):

| Case | Kind | Score | Pass (bar 0.4, ex1 bar 1.0) |
|---|---|---|---|
| ex1 | example | 1.000 | yes |
| p01 | quiet | 0.296 | no |
| p02 | quiet | 0.235 | no |
| p03 | quiet | 0.765 | yes |
| p04 | normal | 0.571 | yes |
| p05 | normal | 0.433 | yes |
| p06 | normal | 0.546 | yes |
| p07 | viral | 0.643 | yes |
| p08 | viral | 0.927 | yes |
| p09 | viral | 0.726 | yes |
| p10–p12 | none | 1.000 each | yes |

- Practice passes: **11 / 13**; mean over p01–p12 (in-sample): **0.678**
- Leave-one-snapshot-out mean over p01–p12: **0.592** (per-fold: 0.235, 0.000, 0.765, 0.412, 0.420, 0.546, 0.557, 0.794, 0.378, 1.000, 1.000, 1.000) — the honest generalisation estimate; some breakouts are flat-at-snapshot late risers that no snapshot feature can identify.
- Runtime: 0.045–0.068 s per practice case (cap 2 s), 0.061 s on a synthetic 340-game snapshot.

## Run it

```sh
python3 main.py /input /output   # defaults are /input and /output
```

For every `<id>.in` in the input directory it writes `{"ranked": [...]}` to `<id>.out` in the output directory.

---

<sub>Entered on [make.fun](https://make.fun/?ref=wm1ywgss&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
