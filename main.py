#!/usr/bin/env python3
"""Undervisited Radar: rank the small games most likely to break out.

Reads every snapshot in an input directory (one ``<id>.in`` JSON file per
snapshot) and writes a ranked shortlist of at most 10 game ids per snapshot
to ``<id>.out`` in the output directory.  A game is a pick candidate when
its total visits are under 25,000; it "breaks out" when the visits it adds
over the 30 days after the snapshot carry it to 100,000.

Method, in two stages:

1.  Week classification.  Established games (25,000+ visits) reveal the
    kind of week: the median of their second-half / first-half daily
    visit ratios is the platform drift.  A strongly falling platform
    (drift < 0.89) is a no-breakout week and gets an empty answer; the
    shortlist length then grows with the drift band (quiet 3, normal 6,
    viral 10).

2.  Per-game scoring.  Each candidate is scored by a weighted sum of
    within-snapshot percentile ranks of eleven features: log-linear
    growth slope, up-day fraction, a damped 30-day projection of the
    recent level relative to the visits still needed, recent level
    (last-3-day mean and last day, log-scaled), a spike penalty (the
    largest single day's share of the window, reversed), closeness to
    the 100,000 line, youth, favourites share, session length, and a
    staying-power blend of the last two.

Python 3.13, standard library only, deterministic, no network.
"""

import json
import math
import os
import sys

VISITS_CAP = 25000          # candidates must sit under this many visits
BREAKOUT_LINE = 100000      # ... and be able to reach this within 30 days
HORIZON_DAYS = 30

# Feature weights for the percentile-rank sum, in scoring order.
WEIGHTS = (
    ("slope", 2.63),
    ("up_days", 2.38),
    ("projection", 2.05),
    ("level_recent", 1.00),
    ("level_last", 1.00),
    ("calm", 1.04),
    ("closeness", 0.65),
    ("youth", 0.62),
    ("fav_share", 0.54),
    ("session", 0.09),
    ("staying", 0.12),
)


def _rank_positions(values):
    """Percentile of each value: its position in a stable ascending sort,
    scaled to [0, 1].  Tied values take consecutive positions in input
    order (no tie averaging)."""
    n = len(values)
    if n == 1:
        return [0.5]
    order = sorted(range(n), key=lambda i: values[i])
    pct = [0.0] * n
    for pos, idx in enumerate(order):
        pct[idx] = pos / (n - 1)
    return pct


def _growth_slope(daily):
    """Least-squares slope of log daily visits against the day index,
    over the days from the first positive day onward (days before a
    game's release are recorded as zeros and carry no growth signal)."""
    start = 0
    while start < len(daily) and daily[start] == 0:
        start += 1
    idx = list(range(start, len(daily)))
    if len(idx) < 2:
        return 0.0
    ys = [math.log(max(1, daily[i])) for i in idx]
    m = len(idx)
    mean_x = sum(idx) / m
    mean_y = sum(ys) / m
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(idx, ys))
    den = sum((x - mean_x) ** 2 for x in idx)
    return num / den if den else 0.0


def _projected_ratio(slope, recent, visits):
    """Damped 30-day projection, relative to the visits still needed.

    The slope-implied daily growth factor, clipped to [0.85, 1.25] and
    decaying toward 1 by x0.92 per day, compounds the recent level for
    30 days; the projected total is divided by the gain still needed to
    reach the breakout line.
    """
    factor = min(1.25, max(0.85, math.exp(slope)))
    level = recent
    total = 0.0
    for t in range(HORIZON_DAYS):
        level *= 1.0 + (factor - 1.0) * (0.92 ** t)
        total += level
    return total / max(1.0, BREAKOUT_LINE - visits)


def _features(game):
    """The eleven raw feature values for one candidate game."""
    daily = game["daily_visits"] or [0]
    n = len(daily)
    visits = game["visits"]

    slope = _growth_slope(daily)
    up_days = (sum(1 for i in range(n - 1) if daily[i + 1] > daily[i]) / (n - 1)
               if n > 1 else 0.0)

    recent = sum(daily[-3:]) / min(3, n)
    last_day = daily[-1]
    projection = _projected_ratio(slope, recent, visits)

    window_total = sum(daily)
    spike_share = (max(daily) / window_total) if window_total > 0 else 0.0
    fav_share = (game["favorites"] / visits) if visits > 0 else 0.0
    session = game["avg_session_min"]

    return {
        "slope": slope,
        "up_days": up_days,
        "projection": projection,
        "level_recent": math.log1p(recent),
        "level_last": math.log1p(last_day),
        "calm": -spike_share,
        "closeness": visits,
        "youth": -game["days_since_release"],
        "fav_share": fav_share,
        "session": session,
        "staying": fav_share * session,
    }


def _platform_drift(games):
    """Median second-half / first-half daily-visits ratio over the
    established games (25,000+ visits)."""
    ratios = []
    for game in games:
        if game["visits"] >= VISITS_CAP:
            daily = game["daily_visits"]
            half = len(daily) // 2
            first = sum(daily[:half])
            second = sum(daily[half:])
            if first > 0:
                ratios.append(second / first)
    if not ratios:
        return 1.0
    ratios.sort()
    mid = len(ratios) // 2
    if len(ratios) % 2:
        return ratios[mid]
    return 0.5 * (ratios[mid - 1] + ratios[mid])


def _shortlist_size(drift):
    if drift < 0.89:
        return 0
    if drift < 0.985:
        return 3
    if drift < 1.10:
        return 6
    return 10


def rank_snapshot(snapshot):
    """The ranked shortlist of game ids for one snapshot."""
    games = snapshot.get("games", [])
    size = _shortlist_size(_platform_drift(games))
    if size == 0:
        return []
    candidates = [g for g in games if g["visits"] < VISITS_CAP]
    if not candidates:
        return []
    rows = [_features(g) for g in candidates]
    percentiles = {
        name: _rank_positions([row[name] for row in rows])
        for name, _ in WEIGHTS
    }
    scored = []
    for i, game in enumerate(candidates):
        total = 0.0
        for name, weight in WEIGHTS:
            total += weight * percentiles[name][i]
        scored.append((total, game["id"]))
    scored.sort(key=lambda item: -item[0])
    return [game_id for _, game_id in scored[:size]]


def main(argv):
    input_dir = argv[1] if len(argv) > 1 else "/input"
    output_dir = argv[2] if len(argv) > 2 else "/output"
    os.makedirs(output_dir, exist_ok=True)
    for name in sorted(os.listdir(input_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(input_dir, name), encoding="utf-8") as fh:
            snapshot = json.load(fh)
        answer = {"ranked": rank_snapshot(snapshot)}
        out_name = name[:-len(".in")] + ".out"
        with open(os.path.join(output_dir, out_name), "w", encoding="utf-8") as fh:
            json.dump(answer, fh)
            fh.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
