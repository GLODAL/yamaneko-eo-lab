"""1 つのフレーム（環境変数 FRAME）の DISP-S1 を間引いて選び（基準日が同じ組ごとに 3 本おき＋最後の 1 本）、AOI の窓だけを読んで 60 m に平均して保存する。
出力先は環境変数 OUT。先に cmr_list.py を実行する。"""
import sys,json,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, collections, re
from concurrent.futures import ThreadPoolExecutor
import readwin
FRAME=os.environ.get("FRAME","38246")
D=os.path.abspath(os.environ.get("OUT","data"))
os.makedirs(D+"/win",exist_ok=True)
g=json.load(open(D+"/cmr_granules.json"))
f=sorted([y for y in g if f"_F{FRAME}_" in y["id"]],key=lambda y:y["id"])
groups=collections.OrderedDict()
for y in f:
    m=re.search(r"_(\d{8})T\d+Z_(\d{8})T\d+Z_",y["id"]); groups.setdefault(m.group(1),[]).append((m.group(2),y))
sel=[]
for r,v in groups.items():
    v=sorted(v,key=lambda t:t[0]); idx=set(range(2,len(v),3))|{len(v)-1}
    sel+= [v[i][1] for i in sorted(idx)]
json.dump([y["id"] for y in sel],open(D+"/selected_granules.json","w"),indent=0)
print("selected",len(sel),"of",len(f),flush=True)
def work(y):
    out=f"{D}/win/{y['id']}.npz"
    if os.path.exists(out): return 0
    for k in range(3):
        try:
            dm,info=readwin.read_granule(y["urls"][0]); break
        except Exception as e:
            print("retry",y["id"][30:60],type(e).__name__,flush=True)
            if k==2: return -1
    np.savez_compressed(out,dm=dm,**{k:np.array(v) for k,v in info.items()})
    return info["nbytes"]
tot=0
with ThreadPoolExecutor(4) as ex:
    for i,b in enumerate(ex.map(work,sel)):
        tot+=max(b,0)
        if i%10==0: print(i,round(tot/1e9,2),"GB",flush=True)
print("done",round(tot/1e9,2),"GB")
