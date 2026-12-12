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

## 動かし方

```bash
pip install pystac-client planetary-computer odc-stac rioxarray scipy numpy pandas pyproj pillow
python ep02_aral_after/try_ndwi.py
```

データは Microsoft Planetary Computer の Landsat Collection 2 で、登録なしで使えます。

## データの出典
Landsat data courtesy of the U.S. Geological Survey（Microsoft Planetary Computer 経由）。

## ライセンス
このリポジトリのコードと文書は、[クリエイティブ・コモンズ 表示 4.0 国際（CC BY 4.0）](https://creativecommons.org/licenses/by/4.0/deed.ja)で公開しています（全文は `LICENSE`）。
商用を含めて、自由に使い・直し・再配布できます。その際は、次のようにクレジットを表示してください。

> 出典：ヤマネコ地球観測ラボ（GLODAL, Inc.）、yamaneko-eo-lab（CC BY 4.0）https://github.com/GLODAL/yamaneko-eo-lab

Landsat のデータ自体は USGS のもので、このライセンスの対象ではありません（上の「データの出典」を参照）。
