import numpy as np, pystac_client, planetary_computer, odc.stac

cat = pystac_client.Client.open(
    "https://planetarycomputer.microsoft.com/api/stac/v1",
    modifier=planetary_computer.sign_inplace)            # 登録なしで使える

def ndwi(year):                                          # ① その年の中央値
    items = cat.search(collections=["landsat-c2-l2"], bbox=[55.0975, 25.09, 55.1675, 25.15],
        datetime=f"{year}-01-01/{year}-12-31", query={"eo:cloud_cover": {"lt": 20}}).item_collection()
    ds = odc.stac.load(items, bands=["green", "nir08"], bbox=[55.0975, 25.09, 55.1675, 25.15],
        crs="EPSG:32640", resolution=30, groupby="solar_day")
    ds = ds.where(ds != 0).median("time") * 0.0000275 - 0.2
    return ((ds.green - ds.nir08) / (ds.green + ds.nir08)).values

new = (ndwi(2000) > 0) & (ndwi(2025) <= 0)               # ② 海 → 陸に変わったマス
y, x = np.mgrid[0:new.shape[0], 0:new.shape[1]] * 30.0
cy, cx = new.shape[0] * 15.0, new.shape[1] * 15.0       # ③ 島のまわりの円（半径 2.62 km）
cells = (new & ((y - cy) ** 2 + (x - cx) ** 2 <= 2620 ** 2)).sum()
print("マスの数:", cells, " 面積 km2:", round(cells * 0.0009, 2))   # 30 m 四方 = 0.0009 km2
