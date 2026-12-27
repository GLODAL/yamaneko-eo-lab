import numpy as np, pystac_client, planetary_computer, odc.stac
from scipy.ndimage import label, binary_fill_holes
from pyproj import Transformer
cat = pystac_client.Client.open(
    'https://planetarycomputer.microsoft.com/api/stac/v1',
    modifier=planetary_computer.sign_inplace)
items = list(cat.search(collections=['landsat-c2-l2'],
    ids=['LC08_L2SR_105041_20250312_02_T2']).items())
assert len(items) == 1, '指定シーンが見つかりません'
ds = odc.stac.load(items, bands=['green', 'nir08'],
    bbox=[140.862, 27.232, 140.898, 27.262],
    crs='EPSG:32654', resolution=30, chunks=None).isel(time=0)
valid = (ds.green.values != 0) & (ds.nir08.values != 0)
green, nir = [ds[b].values.astype(float)*0.0000275-0.2 for b in ['green', 'nir08']]
land = valid & np.isfinite(green) & np.isfinite(nir) & (green - nir <= 0)
regions, _ = label(land)
x, y = Transformer.from_crs(4326, 32654, always_xy=True).transform(140.8805, 27.247)
seed = regions[np.abs(ds.y.values-y).argmin(), np.abs(ds.x.values-x).argmin()]
assert seed != 0, '島の中心が陸ではありません'; cells = int(binary_fill_holes(regions == seed).sum())
print('区画の数:', cells, ' 面積 km2:', round(cells * 0.0009, 2))
