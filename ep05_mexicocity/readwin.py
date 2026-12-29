"""DISP-S1 の 1 粒から、AOI の窓だけを HTTP Range で読む（recommended_mask が 1 の画素だけ）。ml=2 で 30 m → 60 m に平均"""
import sys,json,re,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import asf,h5py,numpy as np
from pyproj import Transformer
BBOX=(-99.3,19.2,-98.95,19.55)
T=Transformer.from_crs(4326,32614,always_xy=True)
def window(x0,y0,dx=30):
    xs,ys=T.transform([BBOX[0],BBOX[2],BBOX[0],BBOX[2]],[BBOX[1],BBOX[1],BBOX[3],BBOX[3]])
    c0=int((min(xs)-x0)//dx); c1=int((max(xs)-x0)//dx)+1
    r0=int((y0-max(ys))//dx); r1=int((y0-min(ys))//dx)+1
    return r0,r1,c0,c1
def read_granule(url,ml=2,block=512*1024):
    rf=asf.RangeFile(asf.resolve(url),block=block)
    f=h5py.File(rf,"r")
    x0=float(f["x"][0])-15; y0=float(f["y"][0])+15
    r0,r1,c0,c1=window(x0,y0)
    # make window divisible by ml
    r1-= (r1-r0)%ml; c1-=(c1-c0)%ml
    bnd=f["identification/bounding_polygon"][()].decode(); info_poly=bnd
    d=f["displacement"][r0:r1,c0:c1]; m=f["recommended_mask"][r0:r1,c0:c1]
    d=np.where(m==1,d,np.nan).astype("float32")
    rp=f["corrections/reference_point"].attrs
    info=dict(poly=info_poly,ref=f["identification/reference_datetime"][()].decode()[:10],sec=f["identification/secondary_datetime"][()].decode()[:10],
      rp_lat=float(rp["latitudes"][0]),rp_lon=float(rp["longitudes"][0]),rp_row=int(rp["rows"][0]),rp_col=int(rp["cols"][0]),
      r0=r0,c0=c0,x0=x0+c0*30,y0=y0-r0*30,nbytes=rf.nbytes,nreq=rf.nreq,
      inc_near=float(f["identification/near_range_incidence_angle"][()]),inc_far=float(f["identification/far_range_incidence_angle"][()]))
    # multilook by ml (nan-mean of valid px)
    def ml_(a):
        h,w=a.shape; a=a.reshape(h//ml,ml,w//ml,ml); 
        with np.errstate(all="ignore"): return np.nanmean(a,axis=(1,3)).astype("float32")
    dm=ml_(d)
    return dm,info
