# undervisited-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lkapi0819-cli/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lkapi0819-cli/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for make.fun's "Undervisited Radar: Rank the Next Roblox Breakout" bounty. `main.py` (Python 3.13, standard library only, deterministic, ~0.05 s per snapshot) reads one snapshot of game records per input file and writes a ranked shortlist of the games with under 25,000 total visits that it expects to pass 100,000 visits within the following 30 days.

## How it works

**First, classify the week.** The snapshot does not say what kind of week it is, but the established games (25,000+ visits) give it away: take each one's ratio of second-half to first-half daily visits over the 14-day window and use the median as a platform drift. In the practice data the week kinds separate cleanly (nothing-breaks-out ≈ 0.84–0.87, quiet ≈ 0.92–0.97, normal ≈ 1.00, viral ≈ 1.20–1.25). The drift sets the answer:

| Drift | Reading | Shortlist |
|---|---|---|
| < 0.89 | nothing breaks out | empty list |
| < 0.985 | quiet week | 3 picks |
| < 1.10 | normal week | 6 picks |
| ≥ 1.10 | viral week | 10 picks |

An empty answer matters: on a week where nothing breaks out it is the only answer that scores, and on breakout weeks every extra wrong pick dilutes the score, so the list length follows the expected number of breakouts.

**Then score every candidate.** Each eligible game gets a weighted sum of within-snapshot percentile ranks (position in a stable ascending sort, scaled to [0, 1]) of eleven features:

| Feature | Weight | What it captures |
|---|---|---|
| log-linear growth slope of daily visits | 2.63 | sustained growth, fitted from the first positive day on |
| up-day fraction | 2.38 | how steadily the days climb |
| damped 30-day projection ratio | 2.05 | projected 30-day visits vs. the gain still needed for 100k |
| recent level (last-3-day mean, log) | 1.00 | current scale |
| last day (log) | 1.00 | freshest scale |
| calm (largest day's share of the window, reversed) | 1.04 | one-day spikes fade; steady games win |
| closeness to 100k (total visits) | 0.65 | less far to travel |
| youth (days since release, reversed) | 0.62 | new launches have headroom |
| favourites / visits share | 0.54 | staying power, part one |
| staying blend (favourites share × session) | 0.12 | staying power, combined |
| average session minutes | 0.09 | staying power, part two |

The projection deserves a note: the slope implies a daily growth factor, clipped to [0.85, 1.25] and decaying toward 1 by ×0.92 per day, which compounds the recent level for 30 days; the resulting total is divided by the visits the game still needs to reach 100,000. Names, creators, ids and dates are ignored — the rules state they carry no signal. The weights and drift bands are the settled model for this entry, chosen under leave-one-snapshot-out cross-validation over the labelled practice snapshots during development.

## Results on the practice snapshots

Scored with the official DCG-style formula against the kit's published references:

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
| p10 | none | 1.000 | yes |
| p11 | none | 1.000 | yes |
| p12 | none | 1.000 | yes |

11 of 13 pass; the mean over p01–p12 is 0.678. The two misses are the quiet weeks p01/p02, whose breakouts are dominated by games that sit flat in the snapshot and only rise afterwards — no snapshot feature identifies them reliably. Runtime is 0.04–0.06 s per practice case including interpreter start (cap 2 s), 0.045 s on a synthetic 340-game snapshot, and repeated runs produce byte-identical output.

## Run it

```sh
python3 main.py /input /output   # defaults are /input and /output
```

For every `<id>.in` in the input directory it writes `{"ranked": [...]}` to `<id>.out` in the output directory.

---

<sub>Entered on [make.fun](https://make.fun/?ref=wm1ywgss&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
