import json, math, subprocess, sys, glob, os
KIT='/home/hatch/workspace/undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
def score(picks, breaks):
    if not breaks: return 1.0 if not picks else 0.0
    dn=max(len(picks), min(len(breaks),10)); denom=sum(1/math.log2(i+1) for i in range(1,dn+1))
    return sum(1/math.log2(i+1) for i,p in enumerate(picks,1) if p in breaks)/denom
total=0; passes=0
for pid in ['ex1']+[f'p{i:02d}' for i in range(1,13)]:
    ans=json.load(open(f'/tmp/ur_out/{pid}.out'))['ranked']
    ref=json.load(open(f'{KIT}/examples/reference/{pid}.out'))
    s=score(ans, ref.get('breakouts', ref.get('ranked',[]))); total+=s
    bar=1.0 if pid=='ex1' else 0.4
    ok=s>=bar; passes+=ok
    print(pid, 'score', round(s,3), 'picks', len(ans), 'pass', ok, ans[:4])
print('mean', round(total/13,3), 'passes', passes, '/13')
print('p01 ranking', json.load(open('/tmp/ur_out/p01.out'))['ranked'])
