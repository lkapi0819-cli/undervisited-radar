import json, glob, math, statistics as st
KIT='/home/hatch/workspace/undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
def load(pid):
    inp=json.load(open(f'{KIT}/examples/input/{pid}.in'))
    ref=json.load(open(f'{KIT}/examples/reference/{pid}.out'))
    return inp, ref
for pid in [f'p{i:02d}' for i in range(1,13)]:
    inp,ref=load(pid)
    games=inp['games']
    # platform drift: median last7/first7 for visits>=25000
    ratios=[]
    for g in games:
        dv=g['daily_visits']
        if g['visits']>=25000 and sum(dv[:7])>0:
            ratios.append(sum(dv[7:])/sum(dv[:7]))
    print(pid, 'n',len(games),'elig',sum(1 for g in games if g['visits']<25000),'break',len(ref['breakouts']),'platform_ratio_med', round(st.median(ratios),3) if ratios else None)
    # breakout stats
    for bid in ref['breakouts'][:2]:
        g=next(x for x in games if x['id']==bid)
        dv=g['daily_visits']
        print('  BO',bid,'vis',g['visits'],'fav_r',round(g['favorites']/max(1,g['visits']),3),'sess',g['avg_session_min'],'age',g['days_since_release'],'dv',dv,'outcome',ref['outcomes'][bid])
