"""DISP-S1 STATIC の line_of_sight_enu.tif（東・北・上の単位ベクトル、地上→衛星）を AOI だけ読み、data/los_F<frame>.npz に保存。認証は環境変数のみ（asf.resolve）。"""
import os, sys, numpy as np, rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import asf
BBOX = (-99.3, 19.2, -98.95, 19.55)
U = "https://cumulus.asf.earthdatacloud.nasa.gov/OPERA/OPERA_L3_DISP-S1-STATIC_V1/OPERA_L3_DISP-S1-STATIC_F{f}_20140403_S1A_v1.0/OPERA_L3_DISP-S1-STATIC_F{f}_20140403_S1A_v1.0_line_of_sight_enu.tif"
for f in sys.argv[1:]:
    url = asf.resolve(U.format(f=f))
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        with rasterio.open("/vsicurl/" + url) as ds:
            xs, ys = Transformer.from_crs(4326, ds.crs, always_xy=True).transform([BBOX[0], BBOX[2]], [BBOX[1], BBOX[3]])
            w = from_bounds(min(xs), min(ys), max(xs), max(ys), ds.transform).round_offsets().round_lengths()
            a = ds.read(window=w).astype("float32"); tr = ds.window_transform(w)
            nod = ds.nodata
            print(f, ds.crs, ds.count, ds.descriptions, a.shape, "nodata", nod)
    if nod is not None: a[a == nod] = np.nan
    np.savez_compressed(f"data/los_F{f}.npz", enu=a, transform=np.array(tr)[:6], crs=str(ds.crs))
    print(f, "east/north/up center", [float(np.nanmedian(b)) for b in a])
