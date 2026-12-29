"""下降（F38246）と上昇（F20688）の視線方向（LOS）の速度・累積を、STATIC の LOS 単位ベクトルで
鉛直（上）と東西に分ける。南北の動きは 2 軌道ではほぼ見えないので 0 と仮定する（LOS の北成分は両軌道とも約 −0.13）。
入力：data/desc_F38246/products.npz・ts.json、data/asc_F20688/products.npz・ts.json、data/los_F*.npz
出力：data/decomp.npz（vert, east, 前半・後半の vert）、data/decomp_ts.json（地点ごとの月ごとの鉛直・東西の累積）"""
import json, numpy as np, datetime as dt
from pyproj import Transformer
from scipy.ndimage import map_coordinates
D = "data"; PX = 60.0
tf = Transformer.from_crs(4326, 32614, always_xy=True)
def grid(p):
    X, Y = tf.transform(p["lon"], p["lat"]); return X, Y
pd_ = np.load(f"{D}/desc_F38246/products.npz"); pa = np.load(f"{D}/asc_F20688/products.npz")
Xd, Yd = grid(pd_); Xa, Ya = grid(pa)
def to_desc(arr, X, Y):  # bilinear resample of an array on grid (X,Y) onto the descending grid
    x0, y0 = X[0, 0], Y[0, 0]
    c = (Xd - x0) / PX; r = (y0 - Yd) / PX
    return map_coordinates(arr, [r, c], order=1, cval=np.nan, mode="constant")
def los_on(f, X, Y):
    z = np.load(f"{D}/los_F{f}.npz"); a = z["enu"]; t = z["transform"]  # affine a,b,c,d,e,f
    c = (X - t[2]) / t[0] - 0.5; r = (Y - t[5]) / t[4] - 0.5
    return [map_coordinates(b, [r, c], order=1, cval=np.nan) for b in a]
eD, nD, uD = los_on("38246", Xd, Yd); eA, nA, uA = los_on("20688", Xd, Yd)
det = eD * uA - eA * uD
def solve(dD, dA):
    E = (dD * uA - dA * uD) / det; U = (eD * dA - eA * dD) / det; return E, U
out = {}
for k in ["vel_los", "v1", "v2"]:
    a = pd_[k] if k == "vel_los" else pd_[k] * np.cos(np.deg2rad(pd_["inc"]))   # v1/v2 were saved as LOS/cos → back to LOS
    b = to_desc(pa[k] if k == "vel_los" else pa[k] * np.cos(np.deg2rad(pa["inc"])), Xa, Ya)
    E, U = solve(a, b); out[k] = (E, U)
np.savez_compressed(f"{D}/decomp.npz", vert=out["vel_los"][1], east=out["vel_los"][0], vert1=out["v1"][1], vert2=out["v2"][1],
                    lon=pd_["lon"], lat=pd_["lat"], losD=pd_["vel_los"], losA=to_desc(pa["vel_los"], Xa, Ya),
                    approxD=pd_["vel_vert"], eD=eD, uD=uD, eA=eA, uA=uA)
print("LOS unit (center) desc e,n,u", [round(float(np.nanmedian(x)), 3) for x in (eD, nD, uD)], "asc", [round(float(np.nanmedian(x)), 3) for x in (eA, nA, uA)])
V = out["vel_los"][1] * 100; Eh = out["vel_los"][0] * 100
print("vert cm/yr p1,p50,p99", np.nanpercentile(V, [1, 50, 99]).round(1), "valid %", round(100 * np.isfinite(V).mean(), 1))
print("east cm/yr p1,p50,p99", np.nanpercentile(Eh, [1, 50, 99]).round(1))
# ---- points: monthly cumulative --------------------------------------------------------
tsd = json.load(open(f"{D}/desc_F38246/ts.json"))["ts"]; tsa = json.load(open(f"{D}/asc_F20688/ts.json"))["ts"]
def ordinal(s): return dt.date.fromisoformat(s).toordinal()
start = max(min(tsd[next(iter(tsd))]["dates"]), min(tsa[next(iter(tsa))]["dates"]))
end = min(max(tsd[next(iter(tsd))]["dates"]), max(tsa[next(iter(tsa))]["dates"]))
months = []; d = dt.date.fromisoformat(start).replace(day=1)
while d.isoformat() <= end:
    if d.isoformat() >= start: months.append(d.isoformat())
    d = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
pts = json.load(open("points.json")); res = {}
lon, lat = pd_["lon"], pd_["lat"]
for name in pts:
    r, c = tsd[name]["rc"]
    def interp(ts):
        x = np.array([ordinal(s) for s in ts["dates"]]); y = np.array(ts["cum_los"])
        return np.interp([ordinal(m) for m in months], x, y)
    a = interp(tsd[name]); b = interp(tsa[name])
    # anchor both at the first common month
    a -= a[0]; b -= b[0]
    E = (a * uA[r, c] - b * uD[r, c]) / det[r, c]; U = (eD[r, c] * b - eA[r, c] * a) / det[r, c]
    def med(arr): blk = arr[r-2:r+3, c-2:c+3]; return float(np.nanmedian(blk))
    res[name] = dict(months=months, cum_vert_cm=(U * 100).round(1).tolist(), cum_east_cm=(E * 100).round(1).tolist(),
                     vel_vert=med(out["vel_los"][1]) * 100, vel_east=med(out["vel_los"][0]) * 100,
                     vel_vert_1=med(out["v1"][1]) * 100, vel_vert_2=med(out["v2"][1]) * 100,
                     vel_vert_desc_only=med(pd_["vel_vert"]) * 100)
    print(f"{name:18s} vert {res[name]['vel_vert']:6.1f} (desc-only {res[name]['vel_vert_desc_only']:6.1f}) east {res[name]['vel_east']:5.1f} cm/yr | "
          f"cum vert {res[name]['cum_vert_cm'][-1]:7.1f} cm {months[0]}..{months[-1]} | 1st/2nd half {res[name]['vel_vert_1']:.1f}/{res[name]['vel_vert_2']:.1f}")
json.dump(dict(points=res, note="vertical/east from asc+desc DISP-S1, north assumed 0, reference = western hills"), open(f"{D}/decomp_ts.json", "w"), ensure_ascii=False)
