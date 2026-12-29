"""1 つの軌道について、各粒を西の丘（基準域）の中央値で 0 に合わせ、基準日の組（ミニスタック）をつないで、視線方向（LOS）の速度の地図と地点の時系列を作る。
入力：<DATA>/win/*.npz。出力：<DATA>/products.npz・ts.json。DATA は環境変数（軌道ごとのフォルダ）。
ここで出す vel_vert は水平の動きを無視した概算（LOS÷cos 入射角）。動画の値は、decompose.py で 2 軌道から分けたもの。"""
import os, sys, glob, json, collections
import numpy as np
from pyproj import Transformer
HERE=os.path.dirname(os.path.abspath(__file__)); D=os.path.abspath(os.environ.get("DATA",HERE+"/data"))
# ---- parameters --------------------------------------------------------------
REF_NAME="Western hills (Sierra de las Cruces foothills): lon -99.29..-99.23, lat 19.44..19.50"
REF_BOX=json.loads(os.environ.get("REF_BOX","[-99.290,-99.230,19.440,19.500]"))  # lon0,lon1,lat0,lat1
POINTS=json.load(open(HERE+"/points.json"))
HW=2  # half window (px) for point medians => 5x5 px of 60 m
PX=60.0
# ---- load --------------------------------------------------------------------
files=sorted(glob.glob(D+"/win/*.npz"))
G=[]
for f in files:
    z=np.load(f)
    G.append(dict(ref=str(z["ref"]),sec=str(z["sec"]),dm=z["dm"],x0=float(z["x0"]),y0=float(z["y0"]),
      rp=(float(z["rp_lon"]),float(z["rp_lat"])),poly=str(z["poly"]),inc=(float(z["inc_near"]),float(z["inc_far"]))))
G.sort(key=lambda g:(g["ref"],g["sec"]))
assert len({(g["x0"],g["y0"]) for g in G})==1, "grids differ"
ny,nx=G[0]["dm"].shape; x0,y0=G[0]["x0"],G[0]["y0"]
X=x0+PX/2+PX*np.arange(nx); Y=y0-PX/2-PX*np.arange(ny)
tr=Transformer.from_crs(32614,4326,always_xy=True); tf=Transformer.from_crs(4326,32614,always_xy=True)
XX,YY=np.meshgrid(X,Y); LON,LAT=tr.transform(XX,YY)
def pix(lon,lat):
    x,y=tf.transform(lon,lat); return int(round((y0-y)/PX-0.5)),int(round((x-x0)/PX-0.5))
# ---- incidence angle (linear across ground range, descending right-looking => look azimuth ~283 deg) ----
import re
from shapely import wkt
poly=G[0]["poly"]
try: P=wkt.loads(poly)
except Exception:
    import shapely.geometry as sg; P=sg.shape(json.loads(poly))
P=P.convex_hull if P.geom_type!='Polygon' else P
px,py=tf.transform(*P.exterior.xy)
az=np.deg2rad(283.0); sx,sy=np.sin(az),np.cos(az)
s_poly=np.array(px)*sx+np.array(py)*sy; smin,smax=s_poly.min(),s_poly.max()
inc_n,inc_f=G[0]["inc"]
s=XX*sx+YY*sy
INC=inc_n+(s-smin)/(smax-smin)*(inc_f-inc_n)
COS=np.cos(np.deg2rad(INC))
# ---- re-reference -------------------------------------------------------------
r0,c0=pix(REF_BOX[0],REF_BOX[2]); r1,c1=pix(REF_BOX[1],REF_BOX[3])
ra,rb=sorted([r0,r1]); ca,cb=sorted([c0,c1])
for g in G:
    blk=g["dm"][ra:rb+1,ca:cb+1]
    g["nref"]=int(np.isfinite(blk).sum())
    off=np.nanmedian(blk) if g["nref"]>=20 else np.nan
    g["off"]=float(off); g["d"]=g["dm"]-off
ok=[g for g in G if np.isfinite(g["off"])]
print("granules",len(G),"usable (reference zone valid)",len(ok))
def days(a,b):
    import datetime as dt
    return (dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days
# ---- velocity by joint LS through origin per ministack -----------------------------
def ls_vel(sel):
    num=np.zeros((ny,nx)); den=np.zeros((ny,nx)); n=np.zeros((ny,nx),int)
    for g in sel:
        t=days(g["ref"],g["sec"])/365.25; v=np.isfinite(g["d"])
        num+=np.where(v,g["d"]*t,0); den+=np.where(v,t*t,0); n+=v
    with np.errstate(all="ignore"): vel=np.where(den>0,num/den,np.nan)
    return vel,n,den
def valid_mask(den,n):
    return (den>0)&(n>=8)
vel,n,den=ls_vel(ok)
m_ok=valid_mask(den,n)
vel=np.where(m_ok,vel,np.nan)
vel_v=vel/COS
# sub-periods
def sel_period(a,b): return [g for g in ok if a<=g["sec"]<b]
per={}
for name,(a,b) in {"2016-2020":("2016","2021"),"2021-2026":("2021","2027")}.items():
    v,nn,dd=ls_vel(sel_period(a,b)); per[name]=np.where(valid_mask(dd,nn),v,np.nan)/COS
# ---- point time series (chained, window medians) --------------------------------------
def wmed(arr,r,c):
    blk=arr[max(r-HW,0):r+HW+1,max(c-HW,0):c+HW+1]
    return np.nanmedian(blk) if np.isfinite(blk).sum()>=5 else np.nan
groups=collections.OrderedDict()
for g in ok: groups.setdefault(g["ref"],[]).append(g)
ts={}
for name,(lon,lat) in POINTS.items():
    r,c=pix(lon,lat); anchor={"first":0.0}; rows=[(min(groups),0.0)]
    cur=0.0; first=sorted(groups)[0]; Cref={first:0.0}
    for ref in sorted(groups):
        if ref not in Cref: continue
        base=Cref[ref]
        for g in sorted(groups[ref],key=lambda g:g["sec"]):
            v=wmed(g["d"],r,c)
            if np.isfinite(v): rows.append((g["sec"],base+v)); Cref[g["sec"]]=base+v
    ts[name]=dict(rc=(r,c),dates=[a for a,b in rows],cum_los=[b for a,b in rows],
                  cos=float(COS[r,c]),inc=float(INC[r,c]),vel_ls_los=float(wmed(vel,r,c)),vel_ls_vert=float(wmed(vel_v,r,c)))
np.savez_compressed(D+"/products.npz",vel_los=vel,vel_vert=vel_v,n=n,inc=INC,lon=LON,lat=LAT,
                    v1=per["2016-2020"],v2=per["2021-2026"])
json.dump(dict(ts=ts,ref_box=REF_BOX,n_granules=len(G),n_usable=len(ok),
   chain_anchor_dates=sorted(groups),
   inc_center=float(INC[ny//2,nx//2]),
   sec_dates=[g["sec"] for g in ok],
   ref_points={g["sec"]:g["rp"] for g in G}),open(D+"/ts.json","w"),indent=0,default=float)
print("inc center",INC[ny//2,nx//2],"range",INC.min(),INC.max())
print("vel_vert cm/yr: p1,p50,p99",np.nanpercentile(vel_v,[1,50,99])*100,"valid %",100*np.isfinite(vel_v).mean())
for k,v in ts.items():
    cl=np.array(v["cum_los"]); print(k,v["rc"],"n",len(cl),"last date",v["dates"][-1],"cum los cm %.1f"%(cl[-1]*100),"vert cm %.1f"%(cl[-1]*100/v["cos"]),"LS vel vert cm/yr %.1f"%(v["vel_ls_vert"]*100),"los %.1f"%(v["vel_ls_los"]*100))
