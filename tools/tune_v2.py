"""v2 tuning: extended feature set vs the v1 feature set, compared under the
SAME leave-one-snapshot-out protocol (per fold, random-search weights and
the list-length policy on the other 11 snapshots, score the held-out one).

New candidate features (from tools/analyze_quiet.py):
  rshare  share of the window's visits falling in the last 3 days
  peakpos position of the peak day in the window (1 = last day)
  m7      last-7-day mean level (log)
  sl_late log-linear slope over the last 7 days only
"""
import json, math, random, statistics as st

KIT = '/home/hatch/workspace/undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
PIDS = [f'p{i:02d}' for i in range(1, 13)]


def score(picks, breaks):
    if not breaks:
        return 1.0 if not picks else 0.0
    dn = max(len(picks), min(len(breaks), 10))
    denom = sum(1 / math.log2(i + 1) for i in range(1, dn + 1))
    return sum(1 / math.log2(i + 1) for i, p in enumerate(picks, 1) if p in breaks) / denom


def pct(vals):
    o = sorted(range(len(vals)), key=lambda i: vals[i])
    out = [0.0] * len(vals)
    for r, i in enumerate(o):
        out[i] = r / max(1, len(vals) - 1)
    return out


def slope_of(seg):
    xs = [i for i, v in enumerate(seg) if v > 0]
    if len(xs) < 3:
        return 0.0
    ys = [math.log(seg[i]) for i in xs]
    mx, my = st.mean(xs), st.mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0


def snap(pid):
    inp = json.load(open(f'{KIT}/examples/input/{pid}.in'))
    ref = json.load(open(f'{KIT}/examples/reference/{pid}.out'))
    ratios = []
    for g in inp['games']:
        dv = g['daily_visits']
        h = len(dv) // 2
        if g['visits'] >= 25000 and sum(dv[:h]) > 0:
            ratios.append(sum(dv[h:]) / (sum(dv[:h]) + 1))
    plat = st.median(ratios) if ratios else 1.0
    F = []
    for g in [x for x in inp['games'] if x['visits'] < 25000]:
        dv = g['daily_visits']
        n = len(dv)
        m3 = sum(dv[-3:]) / min(3, n)
        m7 = sum(dv[-7:]) / min(7, n)
        last = dv[-1]
        h = n // 2
        ratio = (sum(dv[h:]) + 20) / (sum(dv[:h]) + 20)
        slope = slope_of(dv)
        fav = g['favorites'] / max(1, g['visits'])
        sess = g['avg_session_min']
        q = max(0.85, min(1.25, math.exp(slope)))
        proj, cur, qq = 0.0, max(m3, last * 0.7), q
        for _ in range(30):
            proj += cur
            cur *= qq
            qq = 1 + (qq - 1) * 0.92
        need = 100000 - g['visits']
        spike = max(dv) / max(1, sum(dv))
        up = sum(1 for a, b in zip(dv, dv[1:]) if b > a) / max(1, n - 1)
        F.append(dict(
            id=g['id'], m3=m3, m7=m7, last=last, ratio=min(ratio, 6.0),
            slope=max(-.3, min(.35, slope)), sl_late=max(-.3, min(.35, slope_of(dv[-7:]))),
            fav=fav, sess=sess, age=g['days_since_release'],
            proj_ratio=proj / max(1, need), need=need, spike=spike, up=up,
            stay=fav * 100 + sess / 10,
            rshare=sum(dv[-3:]) / max(1, sum(dv)),
            peakpos=dv.index(max(dv)) / max(1, n - 1),
        ))
    keys = ['m3', 'm7', 'last', 'ratio', 'slope', 'sl_late', 'fav', 'sess',
            'proj_ratio', 'stay', 'up', 'rshare', 'peakpos']
    P = {k: pct([math.log1p(f[k]) if k in ('m3', 'm7', 'last') else f[k] for f in F]) for k in keys}
    P['youth'] = pct([-f['age'] for f in F])
    P['close'] = pct([-f['need'] for f in F])
    P['nospike'] = pct([-f['spike'] for f in F])
    for i, f in enumerate(F):
        f['P'] = {k: P[k][i] for k in P}
    return F, set(ref['breakouts']), plat


DATA = {p: snap(p) for p in PIDS}
V1_KEYS = ['m3', 'last', 'ratio', 'slope', 'fav', 'sess', 'proj_ratio',
           'youth', 'close', 'nospike', 'stay', 'up']
V2_KEYS = V1_KEYS + ['rshare', 'peakpos', 'm7', 'sl_late']


def ev(w, pol, subset):
    tot, per = 0.0, {}
    for pid in subset:
        F, br, plat = DATA[pid]
        if plat < pol['none_below']:
            picks = []
        else:
            r = sorted(F, key=lambda f: -sum(w[k] * f['P'][k] for k in w))
            k = pol['k_viral'] if plat >= 1.10 else pol['k_normal'] if plat >= 0.985 else pol['k_quiet']
            picks = [f['id'] for f in r[:k]]
        per[pid] = round(score(picks, br), 3)
        tot += per[pid]
    return tot / len(subset), per


def search(keys, subset, iters, seed):
    rng = random.Random(seed)
    best = None
    for it in range(iters):
        if best and it > iters // 3:
            w = {k: round(max(0.0, best[1][k] + rng.uniform(-.5, .5)), 2) for k in keys}
        else:
            w = {k: round(rng.uniform(0, 2.2), 2) for k in keys}
        pol = dict(none_below=rng.choice([.89, .90, .91]),
                   k_viral=10,
                   k_normal=rng.choice([6, 7, 8]),
                   k_quiet=rng.choice([3, 4, 5]))
        m, _ = ev(w, pol, subset)
        if best is None or m > best[0]:
            best = (m, w, pol)
    return best


def loso(keys, iters=1200, seed=123):
    out = {}
    for hold in PIDS:
        train = [p for p in PIDS if p != hold]
        b = search(keys, train, iters, seed)
        m, _ = ev(b[1], b[2], [hold])
        out[hold] = round(m, 3)
    return out


if __name__ == '__main__':
    import sys
    which = sys.argv[1] if len(sys.argv) > 1 else 'both'
    if which in ('v1', 'both'):
        r = loso(V1_KEYS)
        print('V1-keys LOSO', r, 'mean', round(st.mean(r.values()), 3), flush=True)
    if which in ('v2', 'both'):
        r = loso(V2_KEYS)
        print('V2-keys LOSO', r, 'mean', round(st.mean(r.values()), 3), flush=True)
