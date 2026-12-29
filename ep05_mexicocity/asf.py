"""ASF/Earthdata helper: resolve the signed final URL (credentials from env only) and a Range-reading file object."""
import os, requests, io, time
from urllib.parse import urlparse
def resolve(url, max_hops=10):
    s=requests.Session()
    u=os.environ["EARTHDATA_USERNAME"]; p=os.environ["EARTHDATA_PASSWORD"]
    cur=url
    for _ in range(max_hops):
        host=urlparse(cur).hostname
        auth=(u,p) if host=="urs.earthdata.nasa.gov" else None
        r=s.get(cur,auth=auth,allow_redirects=False,stream=True,timeout=60,headers={"Range":"bytes=0-0"})
        r.close()
        if r.status_code in (301,302,303,307,308):
            cur=requests.compat.urljoin(cur,r.headers["Location"]); continue
        if r.status_code in (200,206):
            return cur
        raise RuntimeError(f"status {r.status_code} at {host}")
    raise RuntimeError("too many redirects")
class RangeFile(io.RawIOBase):
    def __init__(self,url,block=4*1024*1024,maxcache=64):
        self.url=url; self.s=requests.Session(); self.pos=0; self.block=block; self.cache={}; self.maxcache=maxcache
        r=self.s.get(url,headers={"Range":"bytes=0-0"},timeout=60); self.size=int(r.headers["Content-Range"].split("/")[1])
        self.nbytes=0; self.nreq=0
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self,off,whence=0):
        self.pos={0:off,1:self.pos+off,2:self.size+off}[whence]; return self.pos
    def _blk(self,i):
        if i in self.cache: return self.cache[i]
        a=i*self.block; b=min(a+self.block,self.size)-1
        for k in range(4):
            try:
                r=self.s.get(self.url,headers={"Range":f"bytes={a}-{b}"},timeout=120); r.raise_for_status(); break
            except Exception:
                if k==3: raise
                time.sleep(2)
        if len(self.cache)>=self.maxcache: self.cache.pop(next(iter(self.cache)))
        self.cache[i]=r.content; self.nbytes+=len(r.content); self.nreq+=1
        return r.content
    def readinto(self,b):
        n=len(b); 
        if self.pos>=self.size: return 0
        n=min(n,self.size-self.pos); out=bytearray()
        p=self.pos
        while len(out)<n:
            i=p//self.block; blk=self._blk(i); o=p-i*self.block
            take=min(n-len(out),len(blk)-o); out+=blk[o:o+take]; p+=take
        b[:n]=out; self.pos+=n; return n
