import urllib.request
import numpy as np
url = 'https://geodesy.unr.edu/gps_timeseries/IGS20/tenv3/IGS20/MMX1.tenv3'
with urllib.request.urlopen(url, timeout=60) as response:
    lines = response.read().decode('utf-8').splitlines()
rows = []
for line in lines[1:]:
    fields = line.split()
    if len(fields) < 13:
        continue
    year = float(fields[2])
    if 2016.53 <= year <= 2026.90:
        rows.append((year, float(fields[11]) + float(fields[12])))
a = np.asarray(rows, dtype=float)
assert len(a) > 2, '期間内の観測が不足しています'
slope = np.polyfit(a[:, 0] - a[0, 0], a[:, 1] - a[0, 1], 1)[0]
print(f'{slope * 100:.1f} cm/年')
