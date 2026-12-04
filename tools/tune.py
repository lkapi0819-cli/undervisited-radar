import json, math, random, statistics as st
KIT='/home/hatch/workspace/undervisited-radar/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit'
PIDS=[f'p{i:02d}' for i in range(1,13)]
def score(picks, breaks):
    T=set(breaks); denom_n=max(len(picks), min(len(breaks),10))
    denom=sum(1/math.log2(i+1) for i in range(1,denom_n+1)) if denom_n else 1
    if not breaks: return 1.0 if not picks else 0.0
    num=sum(1/math.log2(i+1) for i,p in enumerate(picks,1) if p in T)
    return num/denom if denom else 0.0
def pct_rank(vals):
    # return percentile 0..1 per item (rank / (n-1))
    order=sorted(range(len(vals)), key=lambda i: vals[i])
    out=[0]*len(vals)
    for r,i in enumerate(order): out[i]=r/max(1,len(vals)-1)
    return out
def snapshot(pid):
    inp=json.load(open(f'{KIT}/examples/input/{pid}.in')); ref=json.load(open(f'{KIT}/examples/reference/{pid}.out'))
    games=[g for g in inp['games'] if g['visits']<25000]
    # platform ratio
    ratios=[]
    for g in inp['games']:
        dv=g['daily_visits']
        if g['visits']>=25000 and sum(dv[:len(dv)//2])>0:
            h=len(dv)//2; ratios.append(sum(dv[h:])/(sum(dv[:h])+1))
    plat=st.median(ratios) if ratios else 1.0
    F=[]
    for g in games:
        dv=g['daily_visits']; n=len(dv)
        m3=sum(dv[-3:])/min(3,n); m7=sum(dv[-7:])/min(7,n); last=dv[-1]
        h=n//2
        ratio=(sum(dv[h:])+20)/(sum(dv[:h])+20)
        # log slope on positive days last 14
        xs=[]; ys=[]
        for i,v in enumerate(dv):
            if v>0: xs.append(i); ys.append(math.log(v))
        slope=0.0
        if len(xs)>=3:
            mx=st.mean(xs); my=st.mean(ys); den=sum((x-mx)**2 for x in xs)
            slope=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/den if den else 0
        fav=g['favorites']/max(1,g['visits'])
        # projection: daily growth q from slope clipped, damped
        q=max(0.85,min(1.25, math.exp(slope)))
        base=max(m3, last*0.7)
        proj=0.0; cur=base
        qq=q
        for t in range(30):
            proj+=cur; cur*=qq; qq=1+(qq-1)*0.92
        need=100000-g['visits']
        F.append(dict(id=g['id'], m3=m3,last=last,ratio=min(ratio,6),slope=max(-0.3,min(0.35,slope)),fav=fav,sess=g['avg_session_min'],age=g['days_since_release'],vis=g['visits'],proj_ratio=proj/max(1,need)))
    keys=['m3','last','ratio','slope','fav','sess','proj_ratio']
    P={k:pct_rank([math.log1p(f[k]) if k in ('m3','last') else f[k] for f in F]) for k in keys}
    agep=pct_rank([-f['age'] for f in F])
    for i,f in enumerate(F):
        f['P']={k:P[k][i] for k in keys}; f['P']['youth']=agep[i]
    return F, set(ref['breakouts']), plat

DATA={pid:snapshot(pid) for pid in PIDS}
def evaluate(weights, policy, subset):
    total=0; per={}
    for pid in subset:
        F,breaks,plat=DATA[pid]
        if plat < policy['none_below']: picks=[]
        else:
            ranked=sorted(F, key=lambda f: -sum(weights[k]*f['P'][k] for k in weights))
            if plat>=policy['viral_at']: k=policy['k_viral']
            elif plat>=policy['normal_at']: k=policy['k_normal']
            else: k=policy['k_quiet']
            picks=[f['id'] for f in ranked[:k]]
        s=score(picks,breaks); per[pid]=round(s,3); total+=s
    return total/len(subset), per

base_w=dict(m3=1.0,last=0.5,ratio=0.5,slope=0.5,fav=1.0,sess=0.7,proj_ratio=1.0,youth=0.3)
base_p=dict(none_below=0.89, viral_at=1.10, normal_at=0.985, k_viral=10,k_normal=8,k_quiet=5)
m,per=evaluate(base_w,base_p,PIDS); print('base in-sample',round(m,3),per)
# LOSO for base (weights are hand, not fitted per fold - report base as LOSO-ish since no fitting)
# Random search: evaluate LOSO properly - search weights on 11, test on held out, aggregate
random.seed(42)
def rand_w():
    return {k: round(random.uniform(0,2.0),2) for k in base_w}
best=None
# First in-sample random search to see ceiling
for it in range(3000):
    w=rand_w(); p=dict(base_p, k_quiet=random.choice([3,4,5,6,7]), k_normal=random.choice([6,7,8,9,10]), none_below=random.choice([0.88,0.89,0.90,0.91]))
    m,_=evaluate(w,p,PIDS)
    if best is None or m>best[0]: best=(m,w,p)
print('best in-sample',round(best[0],3),best[1],best[2])
# LOSO with inner random search (smaller)
loso={}
for hold in PIDS:
    train=[p for p in PIDS if p!=hold]; b=None
    for it in range(800):
        w=rand_w(); p=dict(base_p, k_quiet=random.choice([3,4,5,6,7]), k_normal=random.choice([6,7,8,9,10]), none_below=random.choice([0.88,0.89,0.90,0.91]))
        m,_=evaluate(w,p,train)
        if b is None or m>b[0]: b=(m,w,p)
    m,per=evaluate(b[1],b[2],[hold]); loso[hold]=round(m,3)
print('LOSO (inner random search per fold)', loso, 'mean', round(st.mean(loso.values()),3))
# LOSO for fixed base weights
m,per=evaluate(base_w,base_p,PIDS); print('fixed base all',round(m,3),per)
import json as js; print(js.dumps({'best_insample_w':best[1],'best_insample_p':best[2]}))
