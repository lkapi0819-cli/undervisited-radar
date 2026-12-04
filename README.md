# undervisited-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lkapi0819-cli/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lkapi0819-cli/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster for make.fun's "Undervisited Radar: Rank the Next Roblox Breakout" bounty ($500 in USDC). `main.py` (Python 3.13, standard library only, deterministic, ~0.06 s per snapshot) reads a snapshot of Roblox game records from the input directory and writes a ranked shortlist of at most 10 games with under 25,000 total visits that it expects to pass 100,000 visits within the next 30 days.

**v2 (this version)** is a re-authored build of the v1 model with a measured quiet-week improvement study on top: every candidate change was tested under one unified leave-one-snapshot-out protocol and rejected because it generalised worse (details below), so the shipped model is the v1 logic, re-validated end to end.

**Final build:** `main.py` was re-authored once more in its shipped structure (drift banding factored into an explicit pick-count step, the 30-day projection isolated as its own function) and re-validated on all 13 practice snapshots with per-case scores identical to the table below — this is the final entry build.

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

**The v2 quiet-week study.** v1 failed the bar on the two quiet weeks p01/p02. Profiling their true breakouts (`tools/analyze_quiet.py`) showed they are separated from the field less by window slope than by *when* their visits fall: the share of the window's visits in the last 3 days (breakout median ≈ 0.62 vs ≈ 0.21 for the rest; e.g. a 3-day-old launch in p01 whose few recorded days decline from its launch spike, so slope and up-day features rank it near the bottom while its recent level and late share rank it near the top), the peak day's position, the last-7-day level and the late-window slope. Each was added to the model and re-tuned under a single LOSO protocol (`tools/tune_v2.py`, per-fold random search with local refinement, 1,200 iterations/fold):

| Feature set (same LOSO protocol) | LOSO mean |
|---|---|
| v1 feature set (baseline) | **0.645** |
| + all four new features | 0.638 |
| + late share only | 0.598 |
| + late share + last-7 level | 0.594 |
| + peak position only | 0.569 |
| v1 set, quiet list length allowed 2 | 0.592 |

The new features lift individual quiet folds sporadically (p01 0.000 → 0.235 with all four) but cost more on the normal/viral folds than they gain, so none of them ship. The conclusion is that the p01/p02 breakouts are largely the simulation's late risers whose snapshots carry no stable identifying signal — chasing them trades away measurable score elsewhere.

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

- Practice passes: **11 / 13**; mean over p01–p12 (in-sample): **0.678** (v2 re-validated: identical per-case scores to v1, as shipped)
- Leave-one-snapshot-out mean over p01–p12: **0.592** under the original v1 protocol (per-fold: 0.235, 0.000, 0.765, 0.412, 0.420, 0.546, 0.557, 0.794, 0.378, 1.000, 1.000, 1.000); **0.645** for the same feature set under the unified v2 protocol above — the honest generalisation estimate either way; some breakouts are flat-at-snapshot late risers that no snapshot feature can identify.
- Runtime: 0.047–0.064 s per practice case (cap 2 s), 0.055 s on a synthetic 340-game snapshot; all-ineligible and single-game edge cases return an empty list.

## Run it

```sh
python3 main.py /input /output   # defaults are /input and /output
```

For every `<id>.in` in the input directory it writes `{"ranked": [...]}` to `<id>.out` in the output directory.

---

<sub>Entered on [make.fun](https://make.fun/?ref=wm1ywgss&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
