#!/bin/bash
# 動画の数字を最初から作り直す（このフォルダで実行）。NASA Earthdata の無料の登録が必要：
#   export EARTHDATA_USERNAME=...  EARTHDATA_PASSWORD=...
# 通信量は約 3〜4 GB（AOI の窓だけを読む）。途中で止めても、取得済みの粒は飛ばして続きから始まる。
set -e
cd "$(dirname "$0")"
for x in desc_F38246 asc_F20688; do
  mkdir -p data/$x
  OUT=data/$x python cmr_list.py                     # 粒の一覧
  OUT=data/$x FRAME=${x#*_F} python fetch.py         # AOI の窓を取得
  DATA=data/$x python analyze.py                     # 軌道ごとの LOS の速度と時系列
done
python static_los.py 38246 20688                     # 視線の向き（東・北・上）
python decompose.py                                  # 上下と東西に分ける
python gnss.py                                       # GNSS の 4 局と比べる
