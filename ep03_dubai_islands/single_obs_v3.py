"""ep03 v3（制作者のレビュー 2026-12-12「L7 SLC-off の補間は不要。真っ黒にする。または Landsat 5 を参照する」）
年ごとに、島の範囲（ROI）で晴れの画素の割合が最大の 1 シーンだけを使う。補間・別の日での穴埋めはしない（欠けは nan → 図で黒）。
L5 が ROI をよく写す年は L5 が自然に選ばれる（2003〜2007・2011〜2012 は L5 のシーンなし、2008〜2010 は ROI の 3〜5 割だけ、2026-12-12 に確認）。
data/single/dubai_<年>.tif を上書きし、meta.csv の該当年を置き換える（v2 は data/single_v2/）。
usage（ep03_dubai_islands/ で）：python ep03_dubai_islands/single_obs_v3.py 年 ..."""
import sys, csv, numpy as np, xarray as xr, pystac_client, planetary_computer as pc, odc.stac, rioxarray
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
BBOX = [54.92, 24.93, 55.40, 25.36]; ROI = [54.98, 24.97, 55.36, 25.33]
BANDS = ["blue", "green", "red", "nir08", "swir16"]
def clear(q):   # 選ぶとき：欠けでなく、はっきりした雲（bit 3）でもない画素
    q = q.astype("uint16"); return (q & 0b1001) == 0
def present(q):   # 描くとき：観測の欠け（L7 の縞・範囲の外）だけを黒にする。QA の雲の判定は海面のもやを雲にしてしまう（2004・2006 年、2026-12-12）
    return (q.astype("uint16") & 1) == 0   # bit 0 = fill（2026-12-12 に q != 0 から直した）
rows = {r[0]: r for r in csv.reader(open("data/single/meta.csv"))}
for a in sys.argv[1:]:   # 「年」か「年:日付」（日付を指定。縞・画像の端で割合の比べ方が当てにならない年。2007・2010、2026-12-12）
    y, force = (int(a.split(":")[0]), a.split(":")[1]) if ":" in a else (int(a), None)
    items = list(cat.search(collections=["landsat-c2-l2"], bbox=BBOX, datetime=f"{y}-01-01/{y}-12-31", query={"eo:cloud_cover": {"lt": 30}}).items())
    items = sorted(items, key=lambda i: i.properties["eo:cloud_cover"])[:40]
    qa = odc.stac.load(items, bands=["qa_pixel"], crs="EPSG:32640", resolution=120, bbox=ROI, groupby="solar_day", chunks={})["qa_pixel"].compute()
    fr = sorted(((float(clear(qa.isel(time=t).values).mean()), str(qa.time.values[t])[:10]) for t in range(qa.sizes["time"])), reverse=True)
    f0, d = next((x for x in fr if x[1] == force), fr[0]) if force else fr[0]
    sel = [i for i in items if str(i.datetime.date()) == d]
    s = odc.stac.load(sel, bands=BANDS + ["qa_pixel"], crs="EPSG:32640", resolution=30, bbox=BBOX, groupby="solar_day", chunks={}).compute().isel(time=0)
    ok = present(s["qa_pixel"].values)
    out = np.stack([np.where(ok, s[b].values * 0.0000275 - 0.2, np.nan) for b in BANDS]).astype("float32")
    arr = xr.DataArray(out, dims=("band", "y", "x"), coords={"band": list(range(1, 6)), "y": s.y, "x": s.x})
    arr.rio.write_crs("EPSG:32640", inplace=True); arr.rio.to_raster(f"data/single/dubai_{y}.tif", compress="deflate")
    plat = sel[0].properties["platform"]
    rows[str(y)] = [y, d, plat, round(f0, 3), "", round(100 * np.isnan(out[0]).mean(), 2)]
    print(y, d, plat, "roi_clear", round(f0, 3), "next", fr[1:3], flush=True)
    with open("data/single/meta.csv", "w") as f: csv.writer(f).writerows(sorted(rows.values(), key=lambda r: int(r[0])))
