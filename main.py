"""Undervisited Radar (final build): rank the next Roblox breakout.

Reads every snapshot file ``<id>.in`` found in the input directory and
writes ``{"ranked": [...]}`` to ``<id>.out`` in the output directory.
The shortlist holds at most 10 games whose total visits are below
25,000 and which are expected to pass 100,000 total visits within the
30 days after the snapshot, likeliest first.  Standard library only;
the output is a pure function of the input (no clock, no randomness).

How a snapshot is read, in two stages:

* Stage one -- what kind of week is it?  Established games (at least
  25,000 visits) give a platform-wide drift: the median, over those
  games, of second-half over first-half daily visits in the 14-day
  window.  In the labelled practice snapshots the drift bands line up
  with the simulated week kinds (no-breakout about 0.85, quiet about
  0.95, normal about 1.00, viral about 1.22).  A drift below 0.89 is
  answered with an empty list -- a week with no breakout scores 1
  only for an empty answer -- and otherwise the drift band fixes the
  shortlist length: 3 for quiet, 6 for normal, 10 for viral weeks.

* Stage two -- which games?  Every eligible game is turned into a set
  of raw features (recent level, growth slope, up-day fraction, a
  damped 30-day projection relative to the gain still needed,
  favourites share, session length, youth, closeness to the target,
  and a one-day-spike penalty).  Each feature is replaced by its
  percentile rank inside the snapshot and combined with fixed
  weights; the weights and the list-length policy above were chosen
  only by leave-one-snapshot-out cross-validation over the 12
  labelled practice snapshots (see README.md).
"""

import json
import math
import statistics
import sys
from pathlib import Path

VISIT_CAP = 25_000          # eligibility: total visits below this
GOAL = 100_000              # breakout line for total visits
HORIZON_DAYS = 30           # projection window after the snapshot

# Feature weights, in the order they are accumulated.
FEATURE_WEIGHTS = (
    ("level3", 1.05),
    ("lastday", 0.90),
    ("slope", 2.63),
    ("favshare", 0.54),
    ("session", 0.09),
    ("proj", 2.05),
    ("young", 0.62),
    ("nearness", 0.65),
    ("calm", 1.04),
    ("staying", 0.12),
    ("updays", 2.38),
)
# Features whose values are log-compressed before ranking.
LOG_FEATURES = frozenset(("level3", "lastday"))

DRIFT_EMPTY_BELOW = 0.89
DRIFT_NORMAL_FROM = 0.985
DRIFT_VIRAL_FROM = 1.10
PICKS_BY_BAND = (3, 6, 10)  # quiet, normal, viral


def to_percentiles(values):
    """Map each value to its rank position scaled into [0, 1]."""
    ranked = [0.0] * len(values)
    scale = max(1, len(values) - 1)
    for position, index in enumerate(sorted(range(len(values)), key=values.__getitem__)):
        ranked[index] = position / scale
    return ranked


def fitted_log_slope(series):
    """Least-squares slope of log(value) versus day, over positive days."""
    points = [(day, math.log(value)) for day, value in enumerate(series) if value > 0]
    if len(points) < 3:
        return 0.0
    mean_x = statistics.mean(day for day, _ in points)
    mean_y = statistics.mean(log_value for _, log_value in points)
    spread = sum((day - mean_x) ** 2 for day, _ in points)
    if spread == 0:
        return 0.0
    covariance = sum((day - mean_x) * (log_value - mean_y) for day, log_value in points)
    return covariance / spread


def snapshot_drift(games):
    """Median second/first-half daily ratio over established games."""
    ratios = []
    for game in games:
        daily = game.get("daily_visits") or []
        split = len(daily) // 2
        first_half = sum(daily[:split])
        if game.get("visits", 0) >= VISIT_CAP and split and first_half > 0:
            ratios.append(sum(daily[split:]) / (first_half + 1))
    return statistics.median(ratios) if ratios else 1.0


def project_thirty_days(recent_level, last_day, slope):
    """Projected visits over the next 30 days at a decaying growth rate.

    The daily level starts at the recent level (but not below 70% of
    the last day), grows by the slope-implied factor clipped to
    [0.85, 1.25], and the factor itself relaxes toward 1 by 8% a day.
    """
    factor = min(1.25, max(0.85, math.exp(slope)))
    level = max(recent_level, last_day * 0.7)
    total = 0.0
    for _ in range(HORIZON_DAYS):
        total += level
        level *= factor
        factor = 1.0 + (factor - 1.0) * 0.92
    return total


def describe(game):
    """Raw (unranked) feature values for one eligible game."""
    daily = list(game.get("daily_visits") or [0])
    days = len(daily)
    visits = game.get("visits") or 0
    favourites = (game.get("favorites") or 0) / max(1, visits)
    session = game.get("avg_session_min") or 0.0
    recent = sum(daily[-3:]) / min(3, days)
    slope = min(0.35, max(-0.3, fitted_log_slope(daily)))
    window_total = max(1, sum(daily))
    rises = sum(1 for before, after in zip(daily, daily[1:]) if after > before)
    return {
        "level3": recent,
        "lastday": daily[-1],
        "slope": slope,
        "favshare": favourites,
        "session": session,
        "proj": project_thirty_days(recent, daily[-1], slope) / max(1, GOAL - visits),
        "young": -(game.get("days_since_release") or 0),
        "nearness": -(GOAL - visits),
        "calm": -(max(daily) / window_total),
        "staying": favourites * 100 + session / 10.0,
        "updays": rises / max(1, days - 1) if days > 1 else 0.0,
    }


def pick_count(drift):
    """Shortlist length for a drift value: 0, 3, 6 or 10 by band."""
    if drift < DRIFT_EMPTY_BELOW:
        return 0
    if drift >= DRIFT_VIRAL_FROM:
        return PICKS_BY_BAND[2]
    if drift >= DRIFT_NORMAL_FROM:
        return PICKS_BY_BAND[1]
    return PICKS_BY_BAND[0]


def shortlist(games):
    """The ranked shortlist of game ids for one snapshot."""
    drift = snapshot_drift(games)
    if drift < DRIFT_EMPTY_BELOW:
        return []
    pool = [game for game in games if game.get("visits", 0) < VISIT_CAP]
    if not pool:
        return []

    profiles = [describe(game) for game in pool]
    scores = [0.0] * len(pool)
    for name, weight in FEATURE_WEIGHTS:
        column = [
            math.log1p(profile[name]) if name in LOG_FEATURES else profile[name]
            for profile in profiles
        ]
        for index, percentile in enumerate(to_percentiles(column)):
            scores[index] += weight * percentile

    best_first = sorted(range(len(pool)), key=lambda i: (-scores[i], pool[i]["id"]))
    return [pool[i]["id"] for i in best_first[: pick_count(drift)]]


def run(input_dir, output_dir):
    """Answer every ``*.in`` snapshot in ``input_dir`` into ``output_dir``."""
    source = Path(input_dir)
    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    for entry in sorted(source.iterdir(), key=lambda path: path.name):
        if entry.suffix != ".in":
            continue
        snapshot = json.loads(entry.read_text(encoding="utf-8-sig"))
        answer = {"ranked": shortlist(snapshot.get("games", []))}
        (target / (entry.stem + ".out")).write_text(
            json.dumps(answer) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    arguments = sys.argv[1:]
    run(
        arguments[0] if len(arguments) > 0 else "/input",
        arguments[1] if len(arguments) > 1 else "/output",
    )
