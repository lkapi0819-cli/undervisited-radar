import statistics as st, sys
sys.path.insert(0, '/home/hatch/workspace/undervisited-radar/repo')
from tools.tune_v2 import loso, V1_KEYS
for name, keys in [('v1+rshare', V1_KEYS+['rshare']), ('v1+rshare+m7', V1_KEYS+['rshare','m7']), ('v1+peakpos', V1_KEYS+['peakpos'])]:
    r = loso(keys)
    print(name, r, 'mean', round(st.mean(r.values()),3), flush=True)
print('DONE')
