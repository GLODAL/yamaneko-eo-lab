"""ep03 v2：NOAA Coral Reef Watch（CoralTemp v3.1、5 km、毎日）の水温（CRW_SST）と熱ストレス（DHW、℃・週）を、
パーム・ジェベル・アリの沖の 1 格子（25.025N, 54.975E）で 1985〜2025 年。ERDDAP（coastwatch.pfeg.noaa.gov、NOAA_DHW）。data/crw/dhw_pja.csv を書く。"""
import io, os, time, requests, pandas as pd
os.makedirs("data/crw", exist_ok=True)
U = "https://coastwatch.pfeg.noaa.gov/erddap/griddap/NOAA_DHW.csv?"
out = []
for y in range(1985, 2026):
    q = f"[({y}-01-01):1:({y}-12-31)][(25.025):1:(25.025)][(54.975):1:(54.975)]"
    for k in range(4):
        try:
            r = requests.get(U + f"CRW_SST{q},CRW_DHW{q}", timeout=180); r.raise_for_status(); break
        except Exception as e: print(y, "retry", e, flush=True); time.sleep(20)
    d = pd.read_csv(io.StringIO(r.text), skiprows=[1]); out.append(d); print(y, len(d), flush=True)
pd.concat(out).to_csv("data/crw/dhw_pja.csv", index=False)
