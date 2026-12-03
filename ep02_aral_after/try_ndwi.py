import pystac_client, planetary_computer, odc.stac
from scipy import ndimage

cat = pystac_client.Client.open(
    "https://planetarycomputer.microsoft.com/api/stac/v1",
    modifier=planetary_computer.sign_inplace)       # 登録なしで使える

items = cat.search(collections=["landsat-c2-l2"],  # ① 画像を探す
    bbox=[59.75, 45.95, 61.9, 46.95],                # 北の湖のまわり
    datetime="2025-06-01/2025-09-30",                # 夏
    query={"eo:cloud_cover": {"lt": 10}}).item_collection()

ds = odc.stac.load(items, bands=["green", "nir08"],
    crs="EPSG:32640", resolution=500, groupby="solar_day")
ds = ds.where(ds != 0).median("time") * 0.0000275 - 0.2   # ② 画素ごとの中央値

ndwi = (ds.green - ds.nir08) / (ds.green + ds.nir08)      # ③ NDWI
lab, n = ndimage.label(ndwi.values > 0)                   # つながった水域ごとに番号
cells = ndimage.sum(lab > 0, lab, range(1, n + 1)).max()  # 一番大きい水域のマスの数
print("北の湖の面積 km2:", cells * 0.25)                  # マス 1 つ = 0.25 km2
