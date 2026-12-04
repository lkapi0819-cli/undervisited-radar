import importlib.util, random, statistics as st
# import functions from tune2 by exec of its top part without the search: simpler duplicate via exec up to DATA line
src=open('/home/hatch/workspace/undervisited-radar/repo/tools/tune2.py').read()
head=src.split("random.seed(7)")[0]
ns={}; exec(head, ns)
ev=ns['ev']; KEYS=ns['KEYS']; PIDS=ns['PIDS']
random.seed(123)
def rw():
    return {k: round(random.uniform(0,2.2),2) for k in KEYS}
loso={}
for hold in PIDS:
    train=[p for p in PIDS if p!=hold]; b=None
    for it in range(1200):
        w=rw(); pol=dict(none_below=random.choice([.89,.90,.91]),k_viral=10,k_normal=random.choice([6,7,8]),k_quiet=random.choice([3,4,5]))
        m,_=ev(w,pol,train)
        if b is None or m>b[0]: b=(m,w,pol)
    m,per=ev(b[1],b[2],[hold]); loso[hold]=round(m,3)
print('LOSO2',loso,'mean',round(st.mean(loso.values()),3))
