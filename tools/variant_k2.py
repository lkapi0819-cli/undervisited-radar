import random, statistics as st, sys
sys.path.insert(0, '/home/hatch/workspace/undervisited-radar/repo')
import tools.tune_v2 as T

def search2(keys, subset, iters, seed):
    rng = random.Random(seed)
    best = None
    for it in range(iters):
        if best and it > iters // 3:
            w = {k: round(max(0.0, best[1][k] + rng.uniform(-.5, .5)), 2) for k in keys}
        else:
            w = {k: round(rng.uniform(0, 2.2), 2) for k in keys}
        pol = dict(none_below=rng.choice([.89, .90, .91]), k_viral=10,
                   k_normal=rng.choice([6, 7, 8]), k_quiet=rng.choice([2, 3, 4]))
        m, _ = T.ev(w, pol, subset)
        if best is None or m > best[0]:
            best = (m, w, pol)
    return best

out = {}
for hold in T.PIDS:
    train = [p for p in T.PIDS if p != hold]
    b = search2(T.V1_KEYS, train, 1200, 123)
    m, _ = T.ev(b[1], b[2], [hold])
    out[hold] = round(m, 3)
    print('fold', hold, out[hold], 'k_quiet', b[2]['k_quiet'], flush=True)
print('V1-keys + k_quiet in {2,3,4} LOSO', out, 'mean', round(st.mean(out.values()), 3))
