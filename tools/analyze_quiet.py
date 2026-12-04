"""v2 analysis: what distinguishes the true breakouts of the quiet weeks
(p01, p02, p03) from the eligible non-breakouts and from v1's false picks?

For every eligible game in the quiet snapshots, dump a rich feature set and
compare the breakout group against the rest (medians), and list each
breakout's percentile on every feature so we can see which features the
v1 model under-uses for these games.
"""
import json, math, statistics as st

KIT = '/home/hatch/workspace/undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
QUIET = ['p01', 'p02', 'p03']


def feats(g):
    dv = g['daily_visits']
    n = len(dv)
    m3 = sum(dv[-3:]) / min(3, n)
    m7 = sum(dv[-7:]) / min(7, n)
    first7 = sum(dv[:7]) / max(1, min(7, n))

    def slope_of(seg):
        xs = [i for i, v in enumerate(seg) if v > 0]
        if len(xs) < 3:
            return 0.0
        ys = [math.log(seg[i]) for i in xs]
        mx, my = st.mean(xs), st.mean(ys)
        den = sum((x - mx) ** 2 for x in xs)
        return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0

    slope_all = slope_of(dv)
    slope_late = slope_of(dv[-7:])
    slope_early = slope_of(dv[:7])
    last_up = 1.0 if n > 1 and dv[-1] > dv[-2] else 0.0
    peak_pos = dv.index(max(dv)) / max(1, n - 1)          # 0 = peak first day
    recent_share = sum(dv[-3:]) / max(1, sum(dv))          # share in last 3 days
    fav = g['favorites'] / max(1, g['visits'])
    return {
        'age': g['days_since_release'], 'visits': g['visits'],
        'm3': m3, 'm7': m7, 'last': dv[-1], 'fav': fav,
        'sess': g['avg_session_min'], 'slope': slope_all,
        'slope_late': slope_late, 'slope_early': slope_early,
        'accel': slope_late - slope_early, 'last_up': last_up,
        'peak_pos': peak_pos, 'recent_share': recent_share,
        'ratio_h': (sum(dv[n // 2:]) + 20) / (sum(dv[:n // 2]) + 20),
        'up': sum(1 for a, b in zip(dv, dv[1:]) if b > a) / max(1, n - 1),
    }


def pct(vals, v):
    return sum(1 for x in vals if x <= v) / max(1, len(vals))


for pid in QUIET:
    inp = json.load(open(f'{KIT}/examples/input/{pid}.in'))
    ref = json.load(open(f'{KIT}/examples/reference/{pid}.out'))
    br = set(ref['breakouts'])
    elig = [g for g in inp['games'] if g['visits'] < 25000]
    F = {g['id']: feats(g) for g in elig}
    keys = list(next(iter(F.values())).keys())
    print(f'== {pid}: {len(elig)} eligible, {len(br)} breakouts ==')
    med_br = {}
    med_no = {}
    for k in keys:
        med_br[k] = st.median([F[i][k] for i in br])
        med_no[k] = st.median([F[i][k] for i in F if i not in br])
    print('feature        median_breakout  median_rest')
    for k in keys:
        print(f'{k:14s} {med_br[k]:12.3f} {med_no[k]:12.3f}')
    print('breakout percentiles (within eligible):')
    for bid in ref['breakouts']:
        row = {k: round(pct([F[i][k] for i in F], F[bid][k]), 2) for k in keys}
        print(' ', bid, 'age', F[bid]['age'], 'visits', F[bid]['visits'], row)
    print()
