"""冒頭の画面用に、Sentinel-2 L2A（Planetary Computer、登録不要）の雲のない 1 日の画像を、2017 年と 2025 年の 1〜4 月（乾季）から 1 枚ずつ選ぶ。
AOI 内の SCL で雲・雲の影・巻雲（8,9,10,3）の割合が最も小さい日。出力：data/s2_single_<年>.npz（red, green, blue、lon, lat、date）"""
import numpy as np, pystac_client, planetary_computer, odc.stac, warnings
warnings.filterwarnings("ignore")
BB = [-99.3, 19.2, -98.95, 19.55]
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=planetary_computer.sign_inplace)
for y in (2017, 2025):
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=BB, datetime=f"{y}-01-01/{y}-04-30", query={"eo:cloud_cover": {"lt": 10}}).items())
    best = None
    for it in sorted(items, key=lambda i: i.properties["eo:cloud_cover"])[:12]:
        ds = odc.stac.load([it], bands=["SCL"], bbox=BB, crs="EPSG:4326", resolution=0.0006).isel(time=0)
        scl = ds.SCL.values; valid = scl > 0
        if valid.mean() < 0.98: continue   # AOI がタイルの端で欠けるものは除く
        bad = np.isin(scl, [3, 8, 9, 10])[valid].mean()
        print(y, it.datetime.date(), it.id, "cover", round(valid.mean(), 3), "cloud", round(bad, 4))
        if best is None or bad < best[0]: best = (bad, it)
    it = best[1]
    ds = odc.stac.load([it], bands=["B04", "B03", "B02"], bbox=BB, crs="EPSG:4326", resolution=0.0003).isel(time=0)
    np.savez_compressed(f"data/s2_single_{y}.npz", red=ds.B04.values, green=ds.B03.values, blue=ds.B02.values,
                        lon=ds.longitude.values, lat=ds.latitude.values, date=str(it.datetime.date()), id=it.id,
                        reflectance_offset=-1000.0 if float(it.properties["s2:processing_baseline"]) >= 4 else 0.0)   # 反射率＝(値＋offset)/10000
    print("chosen", y, it.datetime.date(), it.id, "cloud", round(best[0], 4))
