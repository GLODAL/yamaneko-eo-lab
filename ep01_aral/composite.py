"""Summer (Jun-Sep) median composites of the Aral Sea from Landsat (Planetary Computer), 500 m, EPSG:32640.
Writes data/aral_<year>.tif (bands: blue|nan, green, red, nir, swir1|nan) and data/meta.csv"""
import sys, numpy as np, pystac_client, planetary_computer as pc, odc.stac, rioxarray, csv, os
cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
BBOX=[58.0,43.3,61.9,46.9]
PLAN={1977:("landsat-c2-l1",["landsat-2"]),1987:("landsat-c2-l2",["landsat-5"]),2000:("landsat-c2-l2",["landsat-5"]),
      2009:("landsat-c2-l2",["landsat-5"]),2014:("landsat-c2-l2",["landsat-8"]),2018:("landsat-c2-l2",["landsat-8"]),
      2024:("landsat-c2-l2",["landsat-8","landsat-9"])}
years=[int(y) for y in sys.argv[1:]] or list(PLAN)
os.makedirs("data",exist_ok=True)
for y in years:
    coll,plats=PLAN[y]
    items=[i for i in cat.search(collections=[coll],bbox=BBOX,datetime=f"{y}-06-01/{y}-09-30",
           query={"eo:cloud_cover":{"lt":10}}).items() if i.properties["platform"] in plats]
    if coll=="landsat-c2-l1":
        bands=["green","red","nir08"]; items=[i for i in items if "nir08" in i.assets]
    else:
        bands=["blue","green","red","nir08","swir16"]
    ds=odc.stac.load(items,bands=bands,crs="EPSG:32640",resolution=500,bbox=BBOX,groupby="solar_day",chunks={})
    ds=ds.where(ds!=0)
    med=ds.median("time").compute()
    if coll=="landsat-c2-l2":  # scale to reflectance
        med=med*0.0000275-0.2
    out=[med[b] if b in med else med["green"]*np.nan for b in ["blue","green","red","nir08","swir16"]]
    import xarray as xr
    arr=xr.concat(out,dim="band").assign_coords(band=[1,2,3,4,5]).astype("float32")
    arr.rio.write_crs("EPSG:32640",inplace=True); arr.rio.to_raster(f"data/aral_{y}.tif")
    dates=sorted({str(i.datetime.date()) for i in items})
    with open("data/meta.csv","a") as f:
        csv.writer(f).writerow([y,coll,"+".join(plats),len(items),dates[0],dates[-1],ds.sizes["time"]])
    print(y,len(items),"scenes",dates[0],dates[-1],flush=True)
