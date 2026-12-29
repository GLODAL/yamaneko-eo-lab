"""NGL の GNSS 時系列（IGS20 の 24 時間解、tenv3）と、衛星（DISP-S1 上昇＋下降の分解）の鉛直・東西を、
同じ地点・同じ期間で比べる。GNSS は絶対（IGS20）、衛星は西部丘陵に対する相対値。
入力：data/gnss/<局>.tenv3（なければ NGL から取得。登録不要）。
出力：data/gnss_compare.json、標準出力に表。"""
import json, os, urllib.request, numpy as np, datetime as dt
from pyproj import Transformer
D = "data"
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
def read(s):
    path = f"{D}/gnss/{s}.tenv3"
    if not os.path.exists(path):
        os.makedirs(f"{D}/gnss", exist_ok=True)
        urllib.request.urlretrieve(f"https://geodesy.unr.edu/gps_timeseries/IGS20/tenv3/IGS20/{s}.tenv3", path)
    rows = []
    for l in open(path).read().splitlines()[1:]:
        p = l.split(); d = p[1]
        date = dt.date(2000 + int(d[:2]), MON[d[2:5]], int(d[5:]))
        rows.append((date, float(p[2]), float(p[7]) + float(p[8]), float(p[11]) + float(p[12]), float(p[20]), float(p[21])))
    return rows
z = np.load(f"{D}/decomp.npz"); lon, lat = z["lon"], z["lat"]
tf = Transformer.from_crs(4326, 32614, always_xy=True); X, Y = tf.transform(lon, lat)
def pix(lo, la):
    x, y = tf.transform(lo, la); return int(round((Y[0, 0] - y) / 60.0)), int(round((x - X[0, 0]) / 60.0))
T0, T1 = dt.date(2016, 7, 12), dt.date(2026, 11, 24)
# TNGF：2017-03-30→31 に上 +66 cm・東 約 +2 m の段差（局の移設か機器の変更と見られる。局ページの Steps 表には載っていない）→ 段差の後だけ使う
START = {"TNGF": dt.date(2017, 3, 31)}
out = {}
for s in ["MMX1", "TNGF", "UNVA", "MXTM"]:
    rows = [r for r in read(s) if max(T0, START.get(s, T0)) <= r[0] <= T1]
    if len(rows) < 200: print(s, "too few days in window", len(rows)); continue
    t = np.array([r[1] for r in rows]); e = np.array([r[2] for r in rows]); u = np.array([r[3] for r in rows])
    ve, vu = np.polyfit(t, e, 1)[0] * 100, np.polyfit(t, u, 1)[0] * 100
    la, lo = rows[0][4], rows[0][5]; lo = lo - 360 if lo > 180 else lo
    r, c = pix(lo, la)
    def med(a): blk = a[r-2:r+3, c-2:c+3]; return float(np.nanmedian(blk)) * 100
    # InSAR over the same months as the GNSS window (monthly asc+desc decomposition at the station)
    P = json.load(open(f"{D}/decomp_ts.json"))["points"][f"GNSS_{s}"]
    mo = [dt.date.fromisoformat(m) for m in P["months"]]; k = [i for i, m in enumerate(mo) if rows[0][0] <= m <= rows[-1][0]]
    tm = np.array([mo[i].toordinal() / 365.25 for i in k])
    iu = np.polyfit(tm, np.array(P["cum_vert_cm"])[k], 1)[0]; ie = np.polyfit(tm, np.array(P["cum_east_cm"])[k], 1)[0]
    out[s] = dict(insar_up_same_window=float(iu), insar_east_same_window=float(ie),lat=la, lon=lo, first=str(rows[0][0]), last=str(rows[-1][0]), days=len(rows),
                  gnss_up=vu, gnss_east=ve, insar_up=med(z["vert"]), insar_east=med(z["east"]), insar_up_desc_only=med(z["approxD"]))
    o = out[s]
    print(f"{s} ({la:.3f},{lo:.3f}) {o['first']}..{o['last']} {o['days']} days | up GNSS {vu:6.1f} InSAR {o['insar_up']:6.1f} (desc-only {o['insar_up_desc_only']:6.1f}) | east GNSS {ve:5.1f} InSAR {o['insar_east']:5.1f} | same window: up {iu:6.1f} east {ie:5.1f} cm/yr")
json.dump(out, open(f"{D}/gnss_compare.json", "w"), indent=1)
