import numpy as np, rioxarray, pandas as pd, pyproj
from scipy import ndimage as ndi
rows=[]
for y in (1977,1987,2000,2009,2014,2018,2024):
    da=rioxarray.open_rasterio(f"data/aral_{y}.tif"); a=da.values
    X,Y=np.meshgrid(da.x.values,da.y.values)
    lon,lat=pyproj.Transformer.from_crs(32640,4326,always_xy=True).transform(X,Y)
    north=(lat>45.95)&(lon>59.75)
    nd=(a[1]-a[3])/(a[1]+a[3]); px=0.25
    r={"year":y}
    for t in (-0.1,0,0.1):
        w=nd>t; r[f"total_t{t}"]=w.sum()*px; r[f"north_t{t}"]=(w&north).sum()*px
    w=nd>0; er=ndi.binary_erosion(w); r["edge_px_area"]=(w&~er).sum()*px; r["core_area"]=er.sum()*px
    # largest connected body in north
    lab,n=ndi.label(w&north); 
    if n: s=ndi.sum(w&north,lab,range(1,n+1)); r["north_largest_body"]=s.max()*px
    # south east/west split at lon 60.0? record south east of 59.5.. skip
    rows.append(r)
df=pd.DataFrame(rows).round(0); df.to_csv("data/derived/area_sensitivity.csv",index=False); print(df.T)
