"""Undervisited Radar: rank the next Roblox breakout.

Reads a snapshot JSON from the input directory (one <id>.in per case) and
writes {"ranked": [...]} to the output directory as <id>.out.

Model (stdlib only, deterministic): per eligible game (visits < 25000) we
compute percentile-ranked features inside the snapshot -- recent level
(last-3 mean, last day), log-linear daily growth slope, an up-day fraction,
a spike penalty (largest day's share of the window), favourites ratio,
session length, youth, closeness to the 100k line, and a damped 30-day
projection ratio (projected cumulative visits over the gain still needed).
A snapshot-level platform drift (median second-half/first-half daily ratio
of established games) classifies the week: below 0.89 the week is treated
as a no-breakout week and the answer is empty; viral weeks (drift >= 1.10)
get 10 picks, normal weeks (>= 0.985) 6, quiet weeks 3. Weights were tuned
only by leave-one-snapshot-out cross-validation over the 12 practice
snapshots (LOSO mean 0.592 vs in-sample 0.678).
"""
import json
import math
import os
import statistics
import sys

WEIGHTS = {
    "m3": 1.05, "last": 0.90, "ratio": 0.0, "slope": 2.63, "fav": 0.54,
    "sess": 0.09, "proj_ratio": 2.05, "youth": 0.62, "close": 0.65,
    "nospike": 1.04, "stay": 0.12, "up": 2.38,
}
NONE_BELOW = 0.89
VIRAL_AT = 1.10
NORMAL_AT = 0.985
K_VIRAL = 10
K_NORMAL = 6
K_QUIET = 3


def pct_rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    out = [0.0] * len(vals)
    for r, i in enumerate(order):
        out[i] = r / max(1, len(vals) - 1)
    return out


def platform_drift(games):
    ratios = []
    for g in games:
        dv = g.get("daily_visits") or []
        h = len(dv) // 2
        if g.get("visits", 0) >= 25000 and h and sum(dv[:h]) > 0:
            ratios.append(sum(dv[h:]) / (sum(dv[:h]) + 1))
    return statistics.median(ratios) if ratios else 1.0


def rank_games(games):
    plat = platform_drift(games)
    if plat < NONE_BELOW:
        return []
    elig = [g for g in games if g.get("visits", 0) < 25000]
    if not elig:
        return []
    feats = []
    for g in elig:
        dv = list(g.get("daily_visits") or [0])
        n = len(dv)
        m3 = sum(dv[-3:]) / min(3, n)
        last = dv[-1]
        h = n // 2
        ratio = (sum(dv[h:]) + 20) / (sum(dv[:h]) + 20) if h else 1.0
        xs = [i for i, v in enumerate(dv) if v > 0]
        ys = [math.log(dv[i]) for i in xs]
        slope = 0.0
        if len(xs) >= 3:
            mx = statistics.mean(xs)
            my = statistics.mean(ys)
            den = sum((x - mx) ** 2 for x in xs)
            if den:
                slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
        fav = (g.get("favorites") or 0) / max(1, g.get("visits") or 0)
        sess = g.get("avg_session_min") or 0.0
        q = max(0.85, min(1.25, math.exp(slope)))
        proj = 0.0
        cur = max(m3, last * 0.7)
        qq = q
        for _ in range(30):
            proj += cur
            cur *= qq
            qq = 1 + (qq - 1) * 0.92
        need = 100000 - (g.get("visits") or 0)
        spike = max(dv) / max(1, sum(dv)) if dv else 0.0
        up = (sum(1 for a, b in zip(dv, dv[1:]) if b > a) / max(1, n - 1)) if n > 1 else 0.0
        feats.append({
            "id": g["id"], "m3": m3, "last": last, "ratio": min(ratio, 6.0),
            "slope": max(-0.3, min(0.35, slope)), "fav": fav, "sess": sess,
            "age": g.get("days_since_release") or 0,
            "proj_ratio": proj / max(1, need), "need": need, "spike": spike,
            "up": up, "stay": fav * 100 + sess / 10.0,
        })
    keys = ["m3", "last", "ratio", "slope", "fav", "sess", "proj_ratio", "stay", "up"]
    pcts = {}
    for k in keys:
        vals = [math.log1p(f[k]) if k in ("m3", "last") else f[k] for f in feats]
        pcts[k] = pct_rank(vals)
    pcts["youth"] = pct_rank([-f["age"] for f in feats])
    pcts["close"] = pct_rank([-f["need"] for f in feats])
    pcts["nospike"] = pct_rank([-f["spike"] for f in feats])
    for i, f in enumerate(feats):
        f["score"] = sum(WEIGHTS[k] * pcts[k][i] for k in WEIGHTS)
    feats.sort(key=lambda f: (-f["score"], f["id"]))
    if plat >= VIRAL_AT:
        k = K_VIRAL
    elif plat >= NORMAL_AT:
        k = K_NORMAL
    else:
        k = K_QUIET
    return [f["id"] for f in feats[:k]]


def main():
    in_dir = sys.argv[1] if len(sys.argv) > 1 else "/input"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/output"
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), encoding="utf-8-sig") as fh:
            snap = json.load(fh)
        ranked = rank_games(snap.get("games", []))
        out_name = name[:-3] + ".out"
        with open(os.path.join(out_dir, out_name), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}) + "\n")


if __name__ == "__main__":
    main()
