"""ep03：島ごとの「新しい陸」の面積（2000 年に海だったマスのうち、その年に陸のマス）。水 = NDWI(green, nir08) > 0（ep01・02 と同じ）。
島の範囲は経緯度の箱（2025 年の画像で決めた。港・沿岸の造成は箱の外）。2011 年なども欠損は nodata_pct に出す。
data/areas.csv（km²）を書く。"""
import glob, numpy as np, pandas as pd, rioxarray, pyproj
# 2026-12-07 改：パームは円（中心の経緯度・半径 km）、ほかは箱。初版の箱は、隣の小島・海岸沿いの造成を含み、ジェベル・アリとザ・ワールドの西側が切れていた
BOX = {"palm_jumeirah": ("circle", 55.1325, 25.1200, 2.62), "palm_jebel_ali": ("circle", 54.9860, 25.0140, 4.10),
       "the_world": ("box", 55.110, 25.190, 55.226, 25.262), "dubai_islands": ("box", 55.270, 25.280, 55.350, 25.350)}
da = rioxarray.open_rasterio("data/dubai_2000.tif"); X, Y = np.meshgrid(da.x.values, da.y.values)
lon, lat = pyproj.Transformer.from_crs(32640, 4326, always_xy=True).transform(X, Y)
def region(b):
    if b[0] == "box": return (lon >= b[1]) & (lon <= b[3]) & (lat >= b[2]) & (lat <= b[4])
    dx = (lon - b[1]) * 111.32 * np.cos(np.radians(b[2])); dy = (lat - b[2]) * 110.57
    return dx ** 2 + dy ** 2 <= b[3] ** 2
masks = {k: region(b) for k, b in BOX.items()}
ndwi = lambda a: (a[1] - a[3]) / (a[1] + a[3])
sea0 = ndwi(da.values) > 0
px = 0.0009   # 30 m × 30 m = 0.0009 km²
rows = []
for f in sorted(glob.glob("data/dubai_*.tif")):
    y = int(f[-8:-4]); n = ndwi(rioxarray.open_rasterio(f).values); land = (n <= 0) & sea0
    r = {"year": y}
    for k, m in masks.items():
        r[k] = round(land[m].sum() * px, 2); r[k + "_nodata_pct"] = round(100 * np.isnan(n[m]).mean(), 1)
    rows.append(r)
df = pd.DataFrame(rows).sort_values("year"); df.to_csv("data/areas.csv", index=False)
print(df[["year"] + list(BOX)].to_string(index=False)); print("max nodata %", df[[k + "_nodata_pct" for k in BOX]].max().to_dict())
