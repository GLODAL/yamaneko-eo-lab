"""NASA CMR（登録不要）から、AOI に掛かる OPERA DISP-S1 V1 の粒の一覧を作る。出力：<OUT>/cmr_granules.json"""
import os, requests, json, re, collections
bbox="-99.3,19.2,-98.95,19.55"
url="https://cmr.earthdata.nasa.gov/search/granules.json"
out=[]; page=1
while True:
    r=requests.get(url,params={"short_name":"OPERA_L3_DISP-S1_V1","bounding_box":bbox,"page_size":2000,"page_num":page},timeout=60)
    r.raise_for_status(); e=r.json()["feed"]["entry"]
    if not e: break
    for g in e:
        urls=[l["href"] for l in g["links"] if l["href"].endswith(".nc") and l.get("rel","").endswith("data#")]
        out.append({"id":g["title"],"urls":urls,"time_start":g["time_start"],"time_end":g["time_end"]})
    page+=1
print(len(out))
json.dump(out,open(os.environ.get("OUT","data")+"/cmr_granules.json","w"))
c=collections.defaultdict(list)
for g in out:
    m=re.search(r"_F(\d+)_VV_(\d{8})T\d+Z_(\d{8})T",g["id"])
    c[m.group(1)].append((m.group(2),m.group(3)))
for f,v in c.items():
    print(f,len(v),min(x[0] for x in v),max(x[1] for x in v),len(set(x[0] for x in v)))
