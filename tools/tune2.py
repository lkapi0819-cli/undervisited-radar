import json, math, random, statistics as st, sys
sys.path.insert(0,'/home/hatch/workspace/undervisited-radar/repo/tools')
# reuse DATA building by importing tune? instead copy minimal with extra features
KIT='/home/hatch/workspace/undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
PIDS=[f'p{i:02d}' for i in range(1,13)]
def score(picks, breaks):
    if not breaks: return 1.0 if not picks else 0.0
    dn=max(len(picks), min(len(breaks),10)); denom=sum(1/math.log2(i+1) for i in range(1,dn+1))
    return sum(1/math.log2(i+1) for i,p in enumerate(picks,1) if p in breaks)/denom
def pct(vals):
    o=sorted(range(len(vals)), key=lambda i: vals[i]); out=[0]*len(vals)
    for r,i in enumerate(o): out[i]=r/max(1,len(vals)-1)
    return out
def snap(pid):
    inp=json.load(open(f'{KIT}/examples/input/{pid}.in')); ref=json.load(open(f'{KIT}/examples/reference/{pid}.out'))
    ratios=[]
    for g in inp['games']:
        dv=g['daily_visits']; h=len(dv)//2
        if g['visits']>=25000 and sum(dv[:h])>0: ratios.append(sum(dv[h:])/(sum(dv[:h])+1))
    plat=st.median(ratios) if ratios else 1.0
    F=[]
    for g in [x for x in inp['games'] if x['visits']<25000]:
        dv=g['daily_visits']; n=len(dv); m3=sum(dv[-3:])/min(3,n); last=dv[-1]
        h=n//2; ratio=(sum(dv[h:])+20)/(sum(dv[:h])+20)
        xs=[i for i,v in enumerate(dv) if v>0]; ys=[math.log(dv[i]) for i in xs]
        slope=0.0
        if len(xs)>=3:
            mx=st.mean(xs); my=st.mean(ys); den=sum((x-mx)**2 for x in xs); slope=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/den if den else 0
        fav=g['favorites']/max(1,g['visits']); sess=g['avg_session_min']
        q=max(0.85,min(1.25,math.exp(slope))); proj=0; cur=max(m3,last*0.7); qq=q
        for t in range(30): proj+=cur; cur*=qq; qq=1+(qq-1)*0.92
        need=100000-g['visits']
        spike=max(dv)/max(1,sum(dv)); up=sum(1 for a,b in zip(dv,dv[1:]) if b>a)/max(1,n-1)
        F.append(dict(id=g['id'],m3=m3,last=last,ratio=min(ratio,6),slope=max(-.3,min(.35,slope)),fav=fav,sess=sess,age=g['days_since_release'],proj_ratio=proj/max(1,need),need=need,spike=spike,up=up,stay=fav*100+sess/10))
    keys=['m3','last','ratio','slope','fav','sess','proj_ratio','stay','up']
    P={k:pct([math.log1p(f[k]) if k in('m3','last') else f[k] for f in F]) for k in keys}
    P['youth']=pct([-f['age'] for f in F]); P['close']=pct([-f['need'] for f in F]); P['nospike']=pct([-f['spike'] for f in F])
    for i,f in enumerate(F): f['P']={k:P[k][i] for k in P}
    return F,set(ref['breakouts']),plat
DATA={p:snap(p) for p in PIDS}
KEYS=['m3','last','ratio','slope','fav','sess','proj_ratio','youth','close','nospike','stay','up']
def ev(w,pol,subset):
    tot=0; per={}
    for pid in subset:
        F,br,plat=DATA[pid]
        if plat<pol['none_below']: picks=[]
        else:
            r=sorted(F,key=lambda f:-sum(w[k]*f['P'][k] for k in w))
            k=pol['k_viral'] if plat>=1.10 else pol['k_normal'] if plat>=0.985 else pol['k_quiet']
            picks=[f['id'] for f in r[:k]]
        per[pid]=round(score(picks,br),3); tot+=per[pid]
    return tot/len(subset),per
random.seed(7)
def rw(center=None):
    if center: return {k: round(max(0,center[k]+random.uniform(-.5,.5)),2) for k in KEYS}
    return {k: round(random.uniform(0,1.8),2) for k in KEYS}
best=None
for it in range(6000):
    w=rw(best[1]) if best and it>2000 else rw()
    pol=dict(none_below=random.choice([.89,.90,.91,.92]),k_viral=10,k_normal=random.choice([6,7,8,9,10]),k_quiet=random.choice([3,4,5,6]))
    m,_=ev(w,pol,PIDS)
    if best is None or m>best[0]: best=(m,w,pol)
print('best2 in-sample',round(best[0],3),best[1],best[2]); print(ev(best[1],best[2],PIDS)[1])
