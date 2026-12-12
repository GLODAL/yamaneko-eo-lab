"""ep03 ドバイの人工島（2022 年からは Landsat 7 を除く：軌道の低下と、壊れたファイルで止まったため）
：Landsat C2 L2 の年ごとの中央値合成（その年の全シーン、雲量 20% 未満）、30 m、EPSG:32640。
data/dubai_<年>.tif（帯：blue, green, red, nir08, swir16。反射率）と data/meta.csv を書く。
usage: python ep03_dubai_islands/composite.py [年 ...]（省略時 2000〜2025）"""
import sys, os, csv, numpy as np, xarray as xr, pystac_client, planetary_computer as pc, odc.stac, rioxarray
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
BBOX = [54.92, 24.93, 55.40, 25.36]
BANDS = ["blue", "green", "red", "nir08", "swir16"]
years = [int(y) for y in sys.argv[1:]] or list(range(2000, 2026))
os.makedirs("data", exist_ok=True)
for y in years:
    for k in range(4):   # 2026-12-07：STAC の「upstream request timeout」で止まったので再試行
        try:
            items = list(cat.search(collections=["landsat-c2-l2"], bbox=BBOX, datetime=f"{y}-01-01/{y}-12-31",
                                    query={"eo:cloud_cover": {"lt": 20}, "platform": {"in": ["landsat-8", "landsat-9"] if y >= 2022 else ["landsat-5", "landsat-7", "landsat-8", "landsat-9"]}}).items())
            break
        except Exception as e:
            print(y, "search retry", k, e, flush=True); import time; time.sleep(30)
    ds = odc.stac.load(items, bands=BANDS, crs="EPSG:32640", resolution=30, bbox=BBOX, groupby="solar_day", chunks={"x": 2048, "y": 2048})
    ds = ds.where(ds != 0)
    med = (ds.median("time") * 0.0000275 - 0.2).compute()
    arr = xr.concat([med[b] for b in BANDS], dim="band").assign_coords(band=list(range(1, 6))).astype("float32")
    arr.rio.write_crs("EPSG:32640", inplace=True); arr.rio.to_raster(f"data/dubai_{y}.tif", compress="deflate")
    plats = sorted({i.properties["platform"] for i in items}); dates = sorted({str(i.datetime.date()) for i in items})
    with open("data/meta.csv", "a") as f:
        csv.writer(f).writerow([y, "+".join(plats), len(items), dates[0], dates[-1], ds.sizes["time"]])
    print(y, len(items), "scenes", "+".join(plats), flush=True)
