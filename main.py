"""Undervisited Radar v2: rank the next Roblox breakout.

For every snapshot file (<id>.in) in the input directory, write
{"ranked": [...]} to <id>.out in the output directory: up to 10 games with
total visits below 25,000 that this program expects to pass 100,000 total
visits within the 30 days after the snapshot, likeliest first.

Method (Python standard library only, fully deterministic):

1. Week classification. The snapshot-level "platform drift" -- the median
   ratio of second-half to first-half daily visits among established
   games (>= 25,000 visits) -- separates the simulated week kinds in the
   practice data (no-breakout ~0.85, quiet ~0.95, normal ~1.00,
   viral ~1.22). Below 0.89 the answer is the empty list (a no-breakout
   week scores 1 only for an empty answer); otherwise the shortlist
   length adapts to the band: 3 picks (quiet), 6 (normal), 10 (viral).

2. Per-game scoring. A weighted sum of within-snapshot percentile ranks
   of: recent level (last-3-day mean, last day), log-linear growth slope,
   up-day fraction, a damped 30-day projection of cumulative visits
   divided by the gain still needed to reach 100,000, favourites ratio,
   session length, youth, closeness to 100k, and a one-day-spike penalty.

v2 note: four extra features suggested by a study of the quiet-week
breakouts (last-7-day level, late-window slope, the share of visits in
the last 3 days, the peak day's position) and a shorter quiet-week list
were all evaluated under the same LOSO protocol and every variant
generalised worse than this feature set (see README.md), so v2 ships
exactly the v1 model logic, re-authored and re-validated.

All weights and the list-length policy are selected only by
leave-one-snapshot-out cross-validation over the 12 labelled practice
snapshots; see README.md for the validation numbers.
"""
import json
import math
import os
import statistics
import sys

ELIGIBLE_BELOW = 25000
TARGET = 100000

WEIGHTS = {
    "level3": 1.05, "lastday": 0.90,
    "slope": 2.63, "favshare": 0.54, "session": 0.09,
    "proj": 2.05, "young": 0.62, "nearness": 0.65, "calm": 1.04,
    "staying": 0.12, "updays": 2.38,
}
DRIFT_NONE_BELOW = 0.89
DRIFT_VIRAL_AT = 1.10
DRIFT_NORMAL_AT = 0.985
PICKS_VIRAL = 10
PICKS_NORMAL = 6
PICKS_QUIET = 3


def percentile_ranks(values):
    """Rank of each value as a fraction in [0, 1]; ties share by position."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    for pos, idx in enumerate(order):
        ranks[idx] = pos / max(1, len(values) - 1)
    return ranks


def log_slope(segment):
    """Least-squares slope of log(visits) against day index (positive days)."""
    pts = [(i, math.log(v)) for i, v in enumerate(segment) if v > 0]
    if len(pts) < 3:
        return 0.0
    mx = statistics.mean(p[0] for p in pts)
    my = statistics.mean(p[1] for p in pts)
    den = sum((p[0] - mx) ** 2 for p in pts)
    if den == 0:
        return 0.0
    return sum((p[0] - mx) * (p[1] - my) for p in pts) / den


def platform_drift(games):
    ratios = []
    for game in games:
        daily = game.get("daily_visits") or []
        half = len(daily) // 2
        if game.get("visits", 0) >= ELIGIBLE_BELOW and half and sum(daily[:half]) > 0:
            ratios.append(sum(daily[half:]) / (sum(daily[:half]) + 1))
    return statistics.median(ratios) if ratios else 1.0


def game_features(game):
    daily = list(game.get("daily_visits") or [0])
    n = len(daily)
    total_window = max(1, sum(daily))
    level3 = sum(daily[-3:]) / min(3, n)
    slope = max(-0.3, min(0.35, log_slope(daily)))
    visits = game.get("visits") or 0
    favshare = (game.get("favorites") or 0) / max(1, visits)
    # Damped projection: compound the recent level at the slope-implied
    # daily factor (clipped), the factor decaying toward 1 each day.
    factor = max(0.85, min(1.25, math.exp(slope)))
    projected = 0.0
    level = max(level3, daily[-1] * 0.7)
    for _ in range(30):
        projected += level
        level *= factor
        factor = 1 + (factor - 1) * 0.92
    return {
        "level3": level3,
        "lastday": daily[-1],
        "slope": slope,
        "favshare": favshare,
        "session": game.get("avg_session_min") or 0.0,
        "proj": projected / max(1, TARGET - visits),
        "young": -(game.get("days_since_release") or 0),
        "nearness": -(TARGET - visits),
        "calm": -(max(daily) / total_window),
        "staying": favshare * 100 + (game.get("avg_session_min") or 0.0) / 10.0,
        "updays": (sum(1 for a, b in zip(daily, daily[1:]) if b > a) / max(1, n - 1)) if n > 1 else 0.0,
    }


LOG_SCALED = ("level3", "lastday")


def rank_games(games):
    drift = platform_drift(games)
    if drift < DRIFT_NONE_BELOW:
        return []
    eligible = [g for g in games if g.get("visits", 0) < ELIGIBLE_BELOW]
    if not eligible:
        return []
    feats = [game_features(g) for g in eligible]
    scored = [0.0] * len(feats)
    for key, weight in WEIGHTS.items():
        if weight == 0.0:
            continue
        vals = [math.log1p(f[key]) if key in LOG_SCALED else f[key] for f in feats]
        ranks = percentile_ranks(vals)
        for i, r in enumerate(ranks):
            scored[i] += weight * r
    order = sorted(range(len(feats)), key=lambda i: (-scored[i], eligible[i]["id"]))
    if drift >= DRIFT_VIRAL_AT:
        picks = PICKS_VIRAL
    elif drift >= DRIFT_NORMAL_AT:
        picks = PICKS_NORMAL
    else:
        picks = PICKS_QUIET
    return [eligible[i]["id"] for i in order[:picks]]


def main(argv):
    in_dir = argv[1] if len(argv) > 1 else "/input"
    out_dir = argv[2] if len(argv) > 2 else "/output"
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), encoding="utf-8-sig") as fh:
            snapshot = json.load(fh)
        ranked = rank_games(snapshot.get("games", []))
        with open(os.path.join(out_dir, name[:-3] + ".out"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}) + "\n")


if __name__ == "__main__":
    main(sys.argv)
