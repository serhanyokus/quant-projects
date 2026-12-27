"""Kronos-small, 21-day forecast test. The Kronos repo must be in KRONOS_DIR."""
import os,sys,time; sys.path.append(os.getenv('KRONOS_DIR','Kronos'))
import pandas as pd,numpy as np,torch
from model import Kronos,KronosTokenizer,KronosPredictor
torch.manual_seed(0); D=os.getenv('LAB_DATA','data')
P=KronosPredictor(Kronos.from_pretrained("NeoQuasar/Kronos-small"),KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-base"),device='cpu',max_context=512)
rows=[];H=21;L=128;t0=time.time()
S=[('us',t) for t in 'SPY QQQ KO AAPL MSFT NVDA JPM XOM JNJ WMT TLT GLD'.split()]+[('bist',t) for t in 'THYAO.IS GARAN.IS KCHOL.IS TUPRS.IS BIMAS.IS ASELS.IS'.split()]
for w in range(1,9):
    dfs,xs,ys,tr=[],[],[],[]
    for k,t in S:
        d=pd.read_pickle(f'{D}/{k}.pkl').xs(t,axis=1,level=1).dropna(); d.columns=[c.lower() for c in d]; d=d[['open','high','low','close','volume']]; d['amount']=d.close*d.volume
        e=len(d)-w*H; h=d.iloc[e-L:e]; f=d.iloc[e:e+H]; dfs.append(h.reset_index(drop=True)); xs.append(pd.Series(h.index)); ys.append(pd.Series(f.index)); tr.append((t,h.close.iloc[-1],f.close.iloc[-1],f.index[0],h.close.iloc[0]))
    out=P.predict_batch(dfs,xs,ys,pred_len=H,T=1.0,top_p=.9,sample_count=3,verbose=False)
    for o,(t,l,a,dt,_) in zip(out,tr): rows.append((dt,t,a/l-1,o.close.iloc[-1]/l-1))
    print(w,round(time.time()-t0),flush=True)
r=pd.DataFrame(rows,columns=['t','s','act','pred']); r.to_csv(f'{D}/kronos.csv',index=False)
print(r.t.min(),len(r),'direction',(np.sign(r.act)==np.sign(r.pred)).mean(),'always-up',(r.act>0).mean(),'MAE',(r.act-r.pred).abs().mean(),'RW MAE',r.act.abs().mean(),'IC',r.act.corr(r.pred,method='spearman'))
print('within-period IC',r.groupby(r.t.dt.to_period('M')).apply(lambda q:q.act.corr(q.pred,method='spearman')).mean())
