"""Real cellular throughput traces (iteration 4): loading, file-level splits, a predictability
study, and download scenarios whose cheap sources follow real temporal behaviour.

Datasets (research_data/real_traces/, downloaded 2026-11-28; see ITERATION_4_REPORT.md):
  ghent4g  - van der Hooft et al., IEEE Comm. Letters 2016. 40 LTE logs, Ghent 2015-16, on foot,
             bicycle, bus, tram, train, car. HTTP download of a large file; ~1 s samples of bytes
             received. No licence stated; citation requested.
  nyumets  - Mei et al., PAM 2019 (NYU-METS sample traces). 7 LTE iPerf TCP logs, NYC subway,
             bus, rail; 1 s samples in Mbit/s. ODbL 1.0 / DbCL 1.0.
  irish5g  - Raca et al., MMSys 2020 (uccmisl/5Gdataset), file-download sessions only, static and
             driving, Irish operator; 1 s DL_bitrate in kbit/s from G-NetTrack Pro. GPL-3.0.
All series are converted to MiB/s at 1 s resolution. A series is assigned to train / dev / final
by a hash of its file name (60/20/20), so no file contributes to two splits.
"""
import csv, hashlib, math, random
from pathlib import Path

DATA=Path(__file__).resolve().parent.parent/'research_data'/'real_traces'
MIB=1024*1024

def _split_of(name):
    h=int(hashlib.sha256(name.encode()).hexdigest(),16)%10
    return 'train' if h<6 else ('dev' if h<8 else 'final')

def _ghent():
    out=[]
    for p in sorted((DATA/'ghent4g'/'logs').glob('*.log')):
        xs=[]
        for line in p.read_text().split('\n'):
            c=line.split()
            if len(c)>=6 and float(c[5])>0: xs.append(float(c[4])/float(c[5])*1000/MIB)
        out.append(dict(name='ghent4g/'+p.name,dataset='ghent4g',mode=p.name.split('_')[1],series=xs))
    return out

def _nyu():
    out=[]
    for p in sorted((DATA/'nyumets').glob('*.csv')):
        xs=[]
        for row in csv.reader(p.open()):
            if row and row[0].strip():
                try: v=float(row[0])
                except ValueError: continue
                unit=(row[1] if len(row)>1 else 'Mbits/sec').lower()
                f=1e6 if unit.startswith('m') else (1e3 if unit.startswith('k') else 1.)
                xs.append(v*f/8/MIB)
        out.append(dict(name='nyumets/'+p.name,dataset='nyumets',mode=p.stem,series=xs))
    return out

def _irish():
    out=[]
    for p in sorted((DATA/'irish5g'/'data'/'5G-production-dataset'/'Download').rglob('*.csv')):
        per={}; order=[]
        for row in csv.DictReader(p.open()):
            ts=row['Timestamp']; st=row.get('State','')
            try: v=float(row['DL_bitrate'])
            except ValueError: continue
            if ts not in per: per[ts]=[]; order.append(ts)
            per[ts].append((v,st))
        xs=[]; started=False
        for ts in order:
            vals=[v for v,st in per[ts] if st=='D']
            if not vals:
                if started and xs: xs.append(xs[-1])     # idle sample: carry forward
                continue
            started=True; xs.append(sum(vals)/len(vals)*1e3/8/MIB)
        out.append(dict(name='irish5g/'+p.parent.name+'/'+p.name,dataset='irish5g',mode=p.parent.name.lower(),series=xs))
    return out

_CACHE=None
def load_all():
    global _CACHE
    if _CACHE is None:
        _CACHE=[d for d in _ghent()+_nyu()+_irish() if len(d['series'])>=60]
        for d in _CACHE: d['split']=_split_of(d['name'])
    return _CACHE

def pool(split): return [d for d in load_all() if d['split']==split]

# --- predictability study --------------------------------------------------------------------
def _hm(xs): return len(xs)/sum(1/max(x,1e-3) for x in xs)
HIST=10
def _ar_features(h):
    lg=[math.log(max(x,1e-3)) for x in h[-HIST:]]
    m=sum(lg)/len(lg); sd=math.sqrt(sum((v-m)**2 for v in lg)/len(lg))
    return lg+[m,sd,lg[-1]-lg[-5]]

def forecast_rows(series,H):
    """(history, target) pairs: target = mean throughput over the next H seconds."""
    rows=[]
    for t in range(HIST,len(series)-H):
        rows.append((series[:t],sum(series[t:t+H])/H))
    return rows

def predictability(H=(1,3,5,10),drop=.3,seed=20261128):
    """Forecast error and drop-event discrimination on held-out real files (dev+final pools),
    with predictors fitted on train files only. Also the same on time-shuffled series, which keep
    each file's distribution but destroy temporal structure."""
    from .risk import Scaler, fit_logistic, fit_ridge
    rng=random.Random(seed)
    def make(split_files,shuffle=False):
        out={h:[] for h in H}
        for d in split_files:
            s=list(d['series'])
            if shuffle: rng.shuffle(s)
            for h in H:
                for hist,y in forecast_rows(s,h)[::2]: out[h].append((d['dataset'],hist,y))
        return out
    train=make(pool('train')); test=make(pool('dev')+pool('final')); shuf=make(pool('dev')+pool('final'),shuffle=True)
    res={}
    for h in H:
        Xtr=[_ar_features(hist) for _,hist,_ in train[h]]; ytr=[math.log(max(y,1e-3)) for *_,y in train[h]]
        sc=Scaler(Xtr); w=fit_ridge([sc(x) for x in Xtr],ytr,l2=10.)
        # drop events: next-H mean below drop x EWMA of history
        def ewma(hist):
            e=hist[0]
            for v in hist[1:]: e=.7*e+.3*v
            return e
        lab=lambda hist,y:float(y<drop*ewma(hist))
        wd=fit_logistic([sc(x) for x in Xtr],[lab(hist,y) for _,hist,y in train[h]],l2=10.)
        for tag,data in (('real',test[h]),('shuffled',shuf[h])):
            errs={k:[] for k in ('last','ewma','harmonic5','ridge_ar','global_median')}
            gm=sorted(y for *_,y in train[h])[len(train[h])//2]
            pd=[];yd=[]
            for ds,hist,y in data:
                ly=math.log(max(y,1e-3))
                preds=dict(last=hist[-1],ewma=ewma(hist),harmonic5=_hm(hist[-5:]),global_median=gm,
                           ridge_ar=math.exp(sum(a*b for a,b in zip(w,sc(_ar_features(hist))))))
                for k,v in preds.items(): errs[k].append(abs(math.log(max(v,1e-3))-ly))
                z=sc(_ar_features(hist)); pd.append(1/(1+math.exp(-max(-30,min(30,sum(a*b for a,b in zip(wd,z))))))); yd.append(lab(hist,y))
            from .risk_experiment import auc
            res[(tag,h)]=dict(n=len(data),median_abs_log_error={k:sorted(v)[len(v)//2] for k,v in errs.items()},
                              drop_rate=sum(yd)/len(yd),drop_auc=auc(pd,yd))
    return res

# --- download scenarios driven by real traces -----------------------------------------------------
def make_real_trace(split,index,span=None):
    """A v2 'stable'-family trace whose edge and peer goodput follow windows of real throughput
    series from `split`'s file pool (each rescaled so its window mean equals the source's v2 base
    rate, which keeps prices and capacities in the v2 ranges while keeping the real temporal
    shape, including real outages). The CDN keeps its v2 behaviour. Series shorter than the
    trace horizon are tiled."""
    from .traces_v2 import make_trace_v2
    import dataclasses
    tr=make_trace_v2('v4real-'+split,'stable',index,span=span)
    r=random.Random(f'idal-real-v4|{split}|{index}'+('' if span is None else f'|{span}')); P=pool(split); rate=dict(tr.rate); used=[]
    for s in ('edge','peer_a','peer_b'):
        d=r.choice(P); xs=d['series']; n=tr.n_slots; secs=math.ceil(n*tr.slot)+1
        st=r.randrange(max(1,len(xs)-secs)); win=[xs[(st+k)%len(xs)] for k in range(secs)]
        m=sum(win)/len(win) or 1e-3; base=sum(tr.rate[s])/n
        rate[s]=[base*win[min(len(win)-1,int(k*tr.slot))]/m for k in range(n)]
        used.append(d['name']+f'@{st}')
    f=dict(tr.features,family='real',real_sources=';'.join(used))
    return dataclasses.replace(tr,rate=rate,features=f,family='real',seed=f'{split}|real|{index}')

def synthetic_series(split,n_per_family=20):
    """1 s mean goodput series of the cheap sources (edge, peers) of v2-generator traces."""
    from .traces_v2 import make_trace_v2, TRAIN_FAMILIES, HELDOUT_FAMILIES
    out=[]
    for fam in TRAIN_FAMILIES+HELDOUT_FAMILIES:
        for i in range(n_per_family):
            tr=make_trace_v2('v4pred-'+split,fam,i,span=60.); k=int(round(1/tr.slot))
            for s in ('edge','peer_a','peer_b'):
                xs=tr.rate[s]; out.append(dict(name=f'{fam}/{i}/{s}',dataset='synthetic',mode=fam,
                                               series=[sum(xs[j:j+k])/k for j in range(0,len(xs)-k+1,k)]))
    return out

def drop_auc_by_group(train,test,H=3,drop=.3):
    """Drop-onset AUC per test group (mode), logistic on train: among moments when the source is
    healthy (last 1 s >= 0.7 x its EWMA), does its next-H mean fall below drop x EWMA?"""
    from .risk import Scaler, fit_logistic
    from .risk_experiment import auc
    def ewma(h):
        e=h[0]
        for v in h[1:]: e=.7*e+.3*v
        return e
    def rows(S):
        out=[]
        for d in S:
            for hist,y in forecast_rows(d['series'],H)[::2]:
                e=ewma(hist)
                if hist[-1]<.7*e: continue            # onset only: the source is healthy now
                out.append((d['mode'],_ar_features(hist),float(y<drop*e),abs(math.log(max(hist[-1],1e-3))-math.log(max(y,1e-3)))))
        return out
    tr=rows(train); te=rows(test); sc=Scaler([x for _,x,_,_ in tr]); w=fit_logistic([sc(x) for _,x,_,_ in tr],[y for *_,y,_ in tr],l2=10.)
    res={}
    for g in sorted({m for m,*_ in te}):
        G=[r for r in te if r[0]==g]; p=[1/(1+math.exp(-max(-30,min(30,sum(a*b for a,b in zip(w,sc(x))))))) for _,x,_,_ in G]
        y=[r[2] for r in G]; e=sorted(r[3] for r in G)
        res[g]=dict(n=len(G),drop_rate=sum(y)/len(y),auc=auc(p,y),last_value_median_abs_log_error=e[len(e)//2])
    return res
