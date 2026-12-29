# yamaneko-eo-lab

YouTube チャンネル「ヤマネコ地球観測ラボ」（@yamaneko-satellite）の解析コードです。
衛星データで、歴史と時事を紐解く ― 動画で使った解析を、だれでも再現できるように置いています。

運営：GLODAL, Inc.

## 各回

| 回 | 動画 | コード |
|---|---|---|
| ep01 | 9割が消えた湖アラル海｜ランドサットで47年の変化を測ってみた | `ep01_aral/` |
| ep02 | アラル海のその後 | `ep02_aral_after/` |
| ep03 | 海に生まれた52平方キロメートル｜ドバイの人工島を毎年測る | `ep03_dubai_islands/` |
| ep04 | 火山が作った島は3.5平方キロメートル｜西之島を衛星で測る | `ep04_nishinoshima/` |
| ep05 | 10年で3.3メートル沈んだ街｜メキシコシティを衛星レーダーで測る | `ep05_mexicocity/` |

### ep01_aral
- `composite.py`：Landsat の夏（6〜9月）の画像を、雲量 10% 未満のシーンで重ね、画素ごとの中央値を取る（500 m、EPSG:32640）。年ごとに `data/aral_<年>.tif` を作る。
- `analyze.py`：NDWI =（緑 − 近赤外）/（緑 + 近赤外）> 0 を水とし、全体・北・南の面積を出す（`data/areas.csv`）。
- `area_sensitivity.py`：しきい値（−0.1・0・0.1）による面積の違いと、北の主な湖（一番大きくつながった水域）の面積。

### ep02_aral_after
- `try_ndwi.py`：動画の「やってみよう」で見せた 20 行のコード。2025 年の夏の画像から、北の湖（小アラル海）の面積を出す（結果 約 3,060 km²、実行は数分）。

### ep03_dubai_islands
- `try_palm.py`：動画の「やってみよう」で見せた 19 行のコード。2025 年のパーム・ジュメイラの「新しい陸」の面積を出す（結果 約 9.16 km²、実行は数分）。
- `composite.py`：各年の雲量 20% 未満のシーンを重ね、画素ごとの中央値を取る（30 m、EPSG:32640。2022 年以降は Landsat 7 を除く）。`data/dubai_<年>.tif` を作る。
- `areas.py`：NDWI > 0 を水とし、2000 年に海だったマスのうち、その年に陸のマスを島ごとに数える（パーム 2 つは円、ほかは四角）。`data/areas.csv` を作る。
- `single_obs_v3.py`：画面に出した「雲のない 1 日の観測」を年ごとに選ぶ。Landsat 7 の縞（観測の欠け）は補間しない。
- `crw_fetch.py`：NOAA Coral Reef Watch（CoralTemp v3.1）の海面水温と熱ストレス（DHW）を、パーム・ジェベル・アリの沖の 1 格子で取得する。

### ep04_nishinoshima
- `try_nishi.py`：動画の「やってみよう」で見せた 20 行のコード。2025 年 3 月 12 日の Landsat 8 の画像（LC08_L2SR_105041_20250312_02_T2）で、西之島の面積を出す（結果 区画 3,925 個、約 3.53 km²）。緑 − 近赤外 ≤ 0 を陸とし、島の中心とつながった陸だけを数え、火口の湖などの穴は埋める。
- `scene_area.py`：年ごとの合成はせず、雲のない日の画像を 1 枚ずつ測る（Landsat 8/9 は 30 m、Sentinel-2 は 10 m、EPSG:32654）。雲・雲の影は品質バンドで除く。シーンごとの面積・年の中央値・画面に出した日の一覧を `data/` に書く。
- `figures.py`：動画の画面（画像の並び、面積のグラフ、近赤外線の比べ方など）を作るスクリプト。参考として置いています。動画用の素材（立ち絵など）を前提とする部分があり、リポジトリ単体では一部が動きません。

### ep05_mexicocity
- `try_mmx1.py`：動画の「やってみよう」で見せたコード。空港の GNSS 局 MMX1 の記録に直線を当てはめ、上下の速さを出す（結果 −28.7 cm/年、登録不要、数秒）。
- `run_all.sh`：動画の数字を最初から作り直す。NASA Earthdata の無料の登録（環境変数 `EARTHDATA_USERNAME`・`EARTHDATA_PASSWORD`）が必要。通信量は約 3〜4 GB。中身は次の順。
  - `cmr_list.py` → `fetch.py`（`readwin.py`・`asf.py`）：OPERA DISP-S1 V1 の下降 F38246・上昇 F20688 から、範囲の窓だけを読む（60 m に平均、EPSG:32614）。
  - `analyze.py`：西の丘を 0 にそろえ、期間をつないで、軌道ごとの視線方向の速度と時系列を作る。
  - `static_los.py` → `decompose.py`：2 つの軌道から、上下と東西に分ける（南北は 0 と仮定）。
  - `gnss.py`：ネバダ大学の GNSS 4 局（MMX1・MXTM・UNVA・TNGF）と比べる。
- `s2_single.py`：冒頭に出した Sentinel-2 の画像（2017 年・2025 年、雲の少ない 1 日）を選ぶ。先に `data/` フォルダを作る。
- 動画の値は 2016 年 7 月〜2026 年 11 月。新しい観測が公開されると、取得する回が増えて値が少し変わる。

## 動かし方

```bash
pip install pystac-client planetary-computer odc-stac rioxarray scipy numpy pandas pyproj pillow
pip install h5py rasterio shapely requests   # ep05
python ep02_aral_after/try_ndwi.py
```

ep01〜ep04 のデータは Microsoft Planetary Computer の Landsat Collection 2 などで、登録なしで使えます。ep05 の衛星データ（OPERA DISP-S1）は、NASA Earthdata の無料の登録が必要です。

## データの出典
Landsat data courtesy of the U.S. Geological Survey（Microsoft Planetary Computer 経由）。
Contains modified Copernicus Sentinel data。OPERA DISP-S1（NASA JPL、ASF DAAC）。GNSS：Nevada Geodetic Laboratory。

## ライセンス
このリポジトリのコードと文書は、[クリエイティブ・コモンズ 表示 4.0 国際（CC BY 4.0）](https://creativecommons.org/licenses/by/4.0/deed.ja)で公開しています（全文は `LICENSE`）。
商用を含めて、自由に使い・直し・再配布できます。その際は、次のようにクレジットを表示してください。

> 出典：ヤマネコ地球観測ラボ（GLODAL, Inc.）、yamaneko-eo-lab（CC BY 4.0）https://github.com/GLODAL/yamaneko-eo-lab

衛星や GNSS のデータ自体は、それぞれの提供元（USGS、Copernicus、NASA、ネバダ大学など）のもので、このライセンスの対象ではありません（上の「データの出典」を参照）。
