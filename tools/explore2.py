import json, glob, math, statistics as st
KIT='/home/hatch/workspace/undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
def feats(g):
    dv=g['daily_visits']; n=len(dv)
    last=dv[-1]; m3=sum(dv[-3:])/3; m7=sum(dv[-7:])/max(1,min(7,n)); f7=sum(dv[:7])/max(1,min(7,n)) if n>=7 else sum(dv)/max(1,n)
    # log slope last up to 7 nonzero
    return dict(last=last,m3=m3,ratio=(sum(dv[-7:])+10)/(sum(dv[-14:-7])+10) if n>=14 else (m3+10)/(f7+10),
                fav=g['favorites']/max(1,g['visits']), sess=g['avg_session_min'], age=g['days_since_release'], vis=g['visits'])
rows=[]
for pid in [f'p{i:02d}' for i in range(1,13)]:
    inp=json.load(open(f'{KIT}/examples/input/{pid}.in')); ref=json.load(open(f'{KIT}/examples/reference/{pid}.out'))
    bs=set(ref['breakouts'])
    for g in inp['games']:
        if g['visits']>=25000: continue
        f=feats(g); f['bo']=g['id'] in bs; f['gain']=ref['outcomes'][g['id']]-g['visits']; rows.append(f)
for name in ['fav','sess','ratio','last','m3','age','vis']:
    a=[r[name] for r in rows if r['bo']]; b=[r[name] for r in rows if not r['bo']]
    print(name, 'BO med', round(st.median(a),3), 'mean', round(st.mean(a),3), '| non med', round(st.median(b),3), 'mean', round(st.mean(b),3), 'nBO', len(a))
# correlation fav+sess among flat games (ratio 0.8-1.2, m3<200) who break?
flat=[r for r in rows if 0.8<r['ratio']<1.25 and r['m3']<300]
print('flat pool', len(flat), 'BO', sum(r['bo'] for r in flat))
for name in ['fav','sess']:
    a=[r[name] for r in flat if r['bo']]; b=[r[name] for r in flat if not r['bo']]
    if a: print('flat',name,'BO med',round(st.median(a),3),'non med',round(st.median(b),3))
