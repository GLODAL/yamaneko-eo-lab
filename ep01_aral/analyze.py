"""Water area (NDWI>0) per year, total / north (Small Aral) / south; writes data/areas.csv and a split check image."""
import glob, numpy as np, rioxarray, pandas as pd, pyproj
from PIL import Image
rows=[]
for f in sorted(glob.glob("data/aral_*.tif")):
    y=int(f[-8:-4]); da=rioxarray.open_rasterio(f); a=da.values
    X,Y=np.meshgrid(da.x.values,da.y.values)
    lon,lat=pyproj.Transformer.from_crs(32640,4326,always_xy=True).transform(X,Y)
    north=(lat>45.95)&(lon>59.75)
    g,n=a[1],a[3]; w=((g-n)/(g+n))>0
    px=abs(da.rio.resolution()[0]*da.rio.resolution()[1])/1e6
    rows.append(dict(year=y,total=w.sum()*px,north=(w&north).sum()*px,south=(w&~north).sum()*px))
    if y==1977:
        im=np.zeros(w.shape+(3,),"uint8"); im[w&north]=(255,80,80); im[w&~north]=(80,80,255)
        Image.fromarray(im).save("work/check_split.png")
df=pd.DataFrame(rows).sort_values("year"); df.to_csv("data/areas.csv",index=False); print(df.round(0))
