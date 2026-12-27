"""ep04 西之島：video/で python3 work/figures.py。取得済みRGBはdata/tcに保存。
表示写真は単日観測、面積グラフは採用Landsat観測と年中央値。
依存：numpy pandas pillow matplotlib pystac-client planetary-computer odc-stac
      rasterio pyproj scipy cartopy。依存追加・認証処理は行わない。
"""
import os
os.environ.setdefault('MPLBACKEND', 'Agg')
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import dates as mdates
import rasterio
import pystac_client
import planetary_computer
import odc.stac

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data'
OUT = ROOT / 'video/assets/vis'
CACHE = DATA / 'tc'
W, H, SAFE = 1920, 1080, 770
BOX = [140.862, 27.232, 140.898, 27.262]
FB = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
FR = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
FM = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
DARK = (20, 24, 32)
INK = (30, 40, 70)
ORANGE = (200, 90, 20)
CREDIT = 'Landsat data: USGS / Microsoft Planetary Computer'
YEARS = {2014:1.28, 2015:2.61, 2016:2.62, 2017:2.61, 2018:2.78, 2019:2.77, 2021:3.70, 2022:3.58, 2023:3.52, 2024:3.53, 2025:3.53}
ALLOWED = tuple(YEARS.values()) + (0.88, 1.68, 2.89)
EXPECTED = set('chart_card eco_card nir_compare open_nishi title map_nishi chronicle_card method_card seq_2014 seq_2015_2019 area_chart_a jma_card eruption_card seq_2021 area_chart_b gsi_card seq_2025 try_card try_steps try_code summary udemy next_mexico'.split())
plt.rcParams.update({'font.family':'Noto Sans CJK JP', 'font.size':24, 'axes.unicode_minus':False})
MADE = set()
CAT = None

def font(size, bold=False, mono=False):
    return ImageFont.truetype(FM if mono else FB if bold else FR, size)

def wrap(draw, text, ft, width):
    rows = []
    for paragraph in text.split('\n'):
        row = ''
        for char in paragraph:
            if row and draw.textlength(row + char, font=ft) > width:
                rows.append(row)
                row = ''
            row += char
        rows.append(row)
    return rows

def text(draw, xy, value, size=40, color=INK, bold=False, width=1700, spacing=14):
    x, y = xy
    ft = font(size, bold)
    for line in wrap(draw, value, ft, width):
        draw.text((x, y), line, font=ft, fill=color)
        y += size + spacing
    return y

def save(image, name):
    assert name in EXPECTED
    assert image.size == (W, H)
    image.convert('RGB').save(OUT / (name + '.png'))
    MADE.add(name)

def credit(image, value=CREDIT, dark=True):
    d = ImageDraw.Draw(image)
    text(d, (420, 733), value, 20, (175,180,190) if dark else (100,100,110), width=1730, spacing=0)

def card(name, title, lines, source=None, narrow=False, bg=(250,250,246)):
    image = Image.new('RGB', (W,H), bg)
    d = ImageDraw.Draw(image)
    width = 1110 if narrow else 1700
    y = text(d, (90,50), title, 64, bold=True, width=width) + 48
    for value, size, col in lines:
        y = text(d, (110,y), value, size, col, bold=size >= 44, width=width-20) + 25
    if y > 725:
        raise ValueError(f'{name}: 本文が安全領域を超えています ({y})')
    if source:
        text(d, (420,729), source, 19, (100,100,110), width=width, spacing=0)
    save(image,name)

def observations():
    scenes = pd.read_csv(DATA / 'scene_area_v2.csv')
    scenes['date'] = pd.to_datetime(scenes['date']).dt.strftime('%Y-%m-%d')
    scenes = scenes[(scenes.status == 'ok') & (scenes.sensor == 'landsat')]
    display = pd.read_csv(DATA / 'display_scenes_v2.csv')
    display = display[(display.status == 'ok') & (display.sensor == 'landsat')]
    chosen = {int(r.year):str(r.date)[:10] for r in display.itertuples()}
    return scenes, chosen

def rgb(date, scenes):
    global CAT
    path = CACHE / (date + '.npy')
    if path.exists():
        a = np.load(path, allow_pickle=False)
        if a.dtype != np.uint8 or a.ndim != 3 or a.shape[2] != 3:
            raise ValueError(f'RGBキャッシュ形式が不正: {path}')
        return Image.fromarray(a)
    rows = scenes[scenes.date == date]
    if rows.empty:
        raise ValueError(f'採用Landsatシーンなし: {date}')
    item_id = str(rows.iloc[0].item_id)
    if CAT is None:
        CAT = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
    items = list(CAT.search(collections=['landsat-c2-l2'], ids=[item_id]).items())
    if len(items) != 1:
        raise ValueError(f'シーンを一意に取得できません: {item_id}')
    # chunks=Noneで逐次読み込み。シーン間の並列処理は行わない。
    with rasterio.Env(GDAL_NUM_THREADS='2'):
        ds = odc.stac.load(items, bands=['red','green','blue'], bbox=BOX,
                           crs='EPSG:32654', resolution=30, chunks=None).isel(time=0)
        a = np.stack([ds[b].values for b in ['red','green','blue']], axis=-1)
    valid = np.all(a != 0, axis=-1)
    a = np.clip((a.astype('float32') * 0.0000275 - 0.2) / 0.25, 0, 1) ** 0.8
    a[~valid] = 0
    a = (np.nan_to_num(a) * 255).astype('uint8')
    np.save(path,a,allow_pickle=False)
    return Image.fromarray(a)

def nir_card(scenes, date='2025-03-12'):
    """v3（視聴者の提案 2026-12-14）：同じ日の緑と近赤外の画像を並べ、陸が明るく水が暗いことを見せる"""
    global CAT
    path = CACHE / (date + '_gn.npy')
    if path.exists():
        g, n = np.load(path)
    else:
        item_id = str(scenes[scenes.date == date].iloc[0].item_id)
        if CAT is None:
            CAT = pystac_client.Client.open('https://planetarycomputer.microsoft.com/api/stac/v1', modifier=planetary_computer.sign_inplace)
        items = list(CAT.search(collections=['landsat-c2-l2'], ids=[item_id]).items())
        with rasterio.Env(GDAL_NUM_THREADS='2'):
            ds = odc.stac.load(items, bands=['green','nir08'], bbox=BOX, crs='EPSG:32654', resolution=30, chunks=None).isel(time=0)
        g, n = [ds[b].values.astype('float32') * 0.0000275 - 0.2 for b in ('green','nir08')]
        np.save(path, np.stack([g, n]), allow_pickle=False)
    def gray(a): return Image.fromarray((np.clip(a / 0.3, 0, 1) * 255).astype('uint8')).convert('RGB')
    land = (g - n) <= 0
    from scipy import ndimage   # 解析と同じ：島の中心とつながった陸だけ、火口の穴は埋める
    lab, _ = ndimage.label(land); cy, cx = g.shape[0] // 2, g.shape[1] // 2
    land = ndimage.binary_fill_holes(lab == lab[cy, cx]) if lab[cy, cx] else land
    m = np.zeros(g.shape + (3,), 'uint8'); m[land] = (235, 140, 60); m[~land] = (25, 60, 120)
    ims = [gray(g), gray(n), Image.fromarray(m)]
    labels = ['緑の光', '近赤外線', '島とつながった陸の区画（橙）']
    image = Image.new('RGB', (W, H), DARK); d = ImageDraw.Draw(image)
    text(d, (45, 20), '同じ日（2025年3月12日）の、緑の光と近赤外線', 46, 'white', True)
    ww = 520; hh = int(ims[0].height * ww / ims[0].width); x0 = (W - 3 * ww - 2 * 30) // 2
    for i, (im, lab) in enumerate(zip(ims, labels)):
        x = x0 + i * (ww + 30)
        text(d, (x, 160), lab, 32, (255, 225, 120), True, width=ww)
        image.paste(im.resize((ww, hh), Image.Resampling.NEAREST if i == 2 else Image.Resampling.LANCZOS), (x, 215))
    text(d, (x0, 95), '近赤外線では、陸は明るく、水は暗く写る。緑より近赤外線が強い区画を、陸とした', 30, 'white', width=1700)
    credit(image); save(image, 'nir_compare')

def date_label(date):
    y,m,d = map(int,date.split('-'))
    return f'{y}年{m}月{d}日'

def scene_area(date, scenes):
    values = scenes.loc[scenes.date == date, 'area_filled_km2']
    if values.empty:
        raise ValueError(f'面積なし: {date}')
    return float(values.iloc[0])

def area_label(value):
    # 写真の当日値を年中央値に置き換えない。未指定の細かな実測値は丸める。
    # 「約 …」と有効数字 3 桁が混ざる → すべて「約 x.x」（台詞と同じ）
    # その日の測定値（../data/scene_area_v2.csv）は解析の値なので、小数 1 桁で表示してよい
    return f'約 {round(value,1):.1f} km²'

def row(name, dates, title, scenes):
    images = [rgb(date,scenes) for date in dates]
    assert len({im.size for im in images}) == 1, '同じ範囲・解像度のクロップが必要です'
    image = Image.new('RGB',(W,H),DARK)
    d = ImageDraw.Draw(image)
    text(d,(45,20),title,46,'white',True)
    gap = 22
    maxw = (W-100-gap*(len(images)-1)) // len(images)
    scale = min(maxw/images[0].width, (470 if len(images)<=2 else 450)/images[0].height)
    ww,hh = int(images[0].width*scale),int(images[0].height*scale)
    x0 = (W-len(images)*ww-gap*(len(images)-1))//2
    top = 185
    for i,(im,date) in enumerate(zip(images,dates)):
        x = x0+i*(ww+gap)
        text(d,(x,105),date_label(date),28,(255,225,120),True,width=ww,spacing=4)
        image.paste(im.resize((ww,hh),Image.Resampling.LANCZOS),(x,top))
        text(d,(x,top+hh+12),area_label(scene_area(date,scenes)),32,'white',True,width=ww)
    # 30 mの元画素から長さを計算。1 kmのバーは写真外に置く。
    length = 1000/30*scale
    x = x0+len(images)*ww+gap*(len(images)-1)-length   # スケールバーを画像に寄せる
    y = top+hh+35
    d.line((x,y,x+length,y),fill='white',width=7)
    for xx in (x,x+length):
        d.line((xx,y-9,xx,y+9),fill='white',width=3)
    d.text((x-82,y-22),'1 km',font=font(24),fill='white')
    credit(image,'面積：各観測日の値  |  '+CREDIT)
    save(image,name)

def chart(name, scenes, end):
    fig = plt.figure(figsize=(19.2,10.8),dpi=100,facecolor='white')
    ax = fig.add_axes([.09,.36,.86,.42])
    rows = scenes[pd.to_datetime(scenes.date).dt.year <= end]
    ax.scatter(pd.to_datetime(rows.date),rows.area_filled_km2,s=28,c='#839eb5',alpha=.55,label='採用した単日観測')
    yy = [y for y in YEARS if y <= end]
    # 欠測年を線で補間しない。
    for segment in ([y for y in yy if y < 2020], [y for y in yy if y > 2020]):
        if segment:
            ax.plot([pd.Timestamp(y,7,1) for y in segment],[YEARS[y] for y in segment],'-o',lw=4,ms=10,color='#1f6fd1',label='年中央値' if segment[0]==2014 else None)
    periods = [('2013-11-20','2015-11-17'),('2017-04-01','2017-08-31'),('2018-07-01','2018-07-31'),('2019-12-01','2020-08-31')]
    for a,b in periods:
        ax.axvspan(pd.Timestamp(a),pd.Timestamp(b),color='#ed975b',alpha=.20,zorder=0)
    ax.text(pd.Timestamp('2014-07-01'),4.02,'噴火期',fontsize=24,color='#a5521b',ha='center')
    if end > 2020:
        ax.axvspan(pd.Timestamp('2020-01-01'),pd.Timestamp('2021-01-01'),facecolor='none',edgecolor='#888',hatch='///',linewidth=0)
        ax.annotate('2020年：使える画像なし',xy=(pd.Timestamp('2020-07-01'),2.1),xytext=(pd.Timestamp('2021-05-01'),.65),fontsize=24,arrowprops={'arrowstyle':'->','color':'#555'},color='#444')
    ax.scatter([pd.Timestamp('2018-12-01')],[2.89],marker='*',s=340,color='#c46423',zorder=5)
    ax.annotate('気象庁 2.89 km²',xy=(pd.Timestamp('2018-12-01'),2.89),xytext=(-28,58),textcoords='offset points',ha='right',fontsize=24,arrowprops={'arrowstyle':'-','color':'#a5521b'},color='#a5521b')
    for year in ([2014,2015,2019] if end==2019 else [2015,2021,2025]):
        ax.annotate(f'{YEARS[year]:.2f}',(pd.Timestamp(year,7,1),YEARS[year]),xytext=(0,-32 if year==2021 else 14),textcoords='offset points',ha='center',fontsize=24,color='#1f6fd1')
    ax.set_xlim(pd.Timestamp('2013-01-01'),pd.Timestamp('2020-01-01') if end==2019 else pd.Timestamp('2026-01-01'))
    ax.set_ylim(0,4.3)
    ax.xaxis.set_major_locator(mdates.YearLocator(1 if end==2019 else 2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    ax.set_ylabel('面積 (km²)',fontsize=27)
    ax.tick_params(labelsize=24)
    ax.grid(alpha=.25)
    fig.text(.045,.92,'西之島の面積：雲のない日の観測と年中央値',fontsize=34,weight='bold')
    # 凡例と注記を軸の上へ（字幕帯 y≥770 に入れない、重なりをなくす）
    fig.text(.09,.845,'●  雲のない日の観測',fontsize=23,color='#6d8aa3')
    fig.text(.27,.845,'━●━  年の中央値',fontsize=23,color='#1f6fd1')
    fig.text(.43,.845,'橙色の帯：噴火期（海上保安庁・気象庁）',fontsize=23,color='#865128')
    fig.text(.09,.805,('2013年・2020年は使える画像がなく、線でつないでいません。' if end>2020 else '2013年は使える画像がありません。')+'   '+CREDIT,fontsize=19,color='#666')
    fig.canvas.draw()
    image = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:,:,:3].copy())
    plt.close(fig)
    save(image,name)

def map_card():
    import cartopy
    import cartopy.crs as ccrs
    import cartopy.io.shapereader as shp
    relative = Path('shapefiles/natural_earth/cultural/ne_50m_admin_0_countries.shp')
    roots = [cartopy.config.get('pre_existing_data_dir'), cartopy.config.get('data_dir')]
    candidates = [Path(p)/relative for p in roots if p]
    path = next((p for p in candidates if p.exists()),None)
    if path is None:
        raise FileNotFoundError('ローカルのNatural Earth 50m admin_0_countriesが見つかりません。自動ダウンロードは行いません。')
    fig = plt.figure(figsize=(19.2,10.8),dpi=100,facecolor='#f5f8fa')
    ax = fig.add_axes([.08,.33,.63,.54],projection=ccrs.PlateCarree())
    ax.set_extent([125,148,23,45])
    ax.set_facecolor('#c9e3ef')
    ax.add_geometries(shp.Reader(str(path)).geometries(),ccrs.PlateCarree(),facecolor='#e5e4d4',edgecolor='#788284',linewidth=.5)
    ax.plot(140.8805,27.247,'o',color='#cf5b25',markersize=13,transform=ccrs.PlateCarree())
    ax.annotate('西之島',xy=(140.8805,27.247),xytext=(132.5,26),fontsize=30,weight='bold',color='#a4431d',arrowprops={'arrowstyle':'->','color':'#a4431d'})
    ax.text(135,37,'日本',fontsize=30,transform=ccrs.PlateCarree())
    fig.text(.045,.93,'西之島：小笠原諸島の火山の島',fontsize=36,weight='bold',color='#1e2846')
    fig.text(.74,.65,'2013年の噴火で\n新しい陸が誕生',fontsize=28,linespacing=1.8,color='#1e2846')
    fig.text(.22,.30,'地図：Natural Earth 50m',fontsize=19,color='#666')
    fig.canvas.draw()
    image = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:,:,:3].copy())
    plt.close(fig)
    save(image,'map_nishi')

def code_card():
    lines = (ROOT/'video/work/try_nishi.py').read_text(encoding='utf-8').splitlines()
    assert len(lines)<=20
    # importとSTAC接続の定型部分を省き、処理の要をそのまま表示。
    excerpt = lines[12:]
    image = Image.new('RGB',(W,H),(30,32,38))
    d = ImageDraw.Draw(image)
    text(d,(60,26),'やってみよう：コードの要の部分（全文は GitHub に）',42,'white',True)
    y=125
    ft=font(27,mono=True)
    for line in excerpt:
        # 日本語を含む行もCJKフォントで描けるよう文字単位で切り替える。
        x=55
        for char in line:
            ff=ft if ord(char)<128 else font(26)
            d.text((x,y),char,font=ff,fill=(220,225,230))
            x+=d.textlength(char,font=ff)
        if x>1860:
            raise ValueError('コード表示が横幅を超えています')
        y+=57
    d.rounded_rectangle((160,655,1760,755),radius=18,fill=(255,244,222),outline=(214,120,30),width=5)
    d.text((960,705),'全文は GitHub で → github.com/GLODAL/yamaneko-eo-lab',font=font(39,True),fill=(40,30,20),anchor='mm')
    save(image,'try_code')

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    CACHE.mkdir(parents=True,exist_ok=True)
    scenes, display = observations()
    display = {**display, 2015: '2015-09-25', 2019: '2019-07-02'}   # その日の面積が台詞（年の中央値）と同じ値に丸まる日
    row('open_nishi',['2015-09-25','2025-03-12'],'西之島：2015年と2025年',scenes)
    row('seq_2014',['2014-03-30','2014-10-08'],'2014年：噴火で広がる島',scenes)
    row('seq_2015_2019',[display[y] for y in (2015,2017,2018,2019)],'2015〜2019年：止まった時期と、少し広がった時期',scenes)
    row('seq_2021',[display[y] for y in (2019,2021)],'2020年の噴火をはさんで：黒い溶岩の島から、灰色の山へ',scenes)
    row('seq_2025',[display[y] for y in (2022,2023,2024,2025)],'2022〜2025年：面積はほぼ横ばい',scenes)
    # v4（視聴者の指摘 2026-12-14）：E20 で読み上げる小規模な噴火の年月を画面にも
    im=Image.open(OUT/'seq_2025.png'); d=ImageDraw.Draw(im)
    text(d,(60,682),'小規模な噴火：2021年8月、2022年10月、2023年1月・10月（気象庁・海上保安庁）',30,(255,190,140),True)
    im.save(OUT/'seq_2025.png')
    # 引き延ばした背景はやめ、縦横比を保った 3 時期を並べる
    image=Image.new('RGBA',(W,H),DARK+(255,))
    for i,dt in enumerate(['2015-12-14','2019-07-02','2025-03-12']):
        im=rgb(dt,scenes); hh=int(im.height*640/im.width)
        image.paste(im.resize((640,hh),Image.Resampling.LANCZOS).convert('RGBA'),(i*640,(H-hh)//2+120))
    image.alpha_composite(Image.new('RGBA',(W,H),(10,16,30,150)))
    image=image.convert('RGB'); d=ImageDraw.Draw(image)
    text(d,(110,100),'ヤマネコ地球観測ラボ',56,(170,215,255),True)
    text(d,(100,220),'西之島',140,'white',True)
    text(d,(110,425),'火山が作った島を、衛星で測る',62,(255,220,150),True)
    text(d,(110,550),'Landsat 2014–2025',40,(225,230,240))
    credit(image); save(image,'title')
    map_card()
    nir_card(scenes)
    coast='出典：海上保安庁 海域火山データベース 西之島（www1.kaiho.mlit.go.jp/kaiikiDB/kaiyo18-2.htm）'
    jma='出典：気象庁 西之島（www.data.jma.go.jp/vois/data/tokyo/326_Nishinoshima/326_index.html）'
    card('chronicle_card','新しい陸が生まれ、元の島とつながった',[
        ('2013年11月20日',52,ORANGE),('西之島の南東沖に、新しい陸地を確認',42,INK),
        ('2013年12月26日',52,ORANGE),('新しい島と元の島が、ひとつにつながった',42,INK)],coast)
    card('method_card','測り方：雲のない日の画像を、1枚ずつ',[
        ('年ごとの画像の重ね合わせは、しない',44,INK),
        ('緑と近赤外線を比べて、陸の区画を選ぶ',40,INK),
        ('島の中心とつながった陸だけを数える',40,INK),
        ('火口湖は陸に含める（内側の穴を埋める）',36,INK),
        ('30 m 四方の区画 × 0.0009 km²',40,ORANGE)],CREDIT)
    chart('area_chart_a',scenes,2019)
    chart('area_chart_b',scenes,2025)
    card('jma_card','気象庁の発表と比べる',[
        ('気象庁：2.89 km²（2018年12月）',50,ORANGE),
        ('この解析：2.78 km²（2018年の中央値）',48,INK),
        ('この解析は、4％ほど小さめ',42,INK),
        ('30 m の区画の粗さや、測った日の違いが考えられる',34,(90,90,100))],jma,bg=(255,248,235))
    card('eruption_card','2019年12月〜2020年8月の噴火',[
        ('2020年6〜8月：火山灰が大量に出た',48,ORANGE),
        ('2020年は、噴煙や雲で使える画像なし',44,INK),
        ('2020年の面積は、測れていません',44,INK),
        ('噴火の前の2019年と、後の2021年を比べます',36,INK)],jma)
    card('gsi_card','レーダー衛星で見た西之島',[
        ('国土地理院：2024年11月の画像',46,ORANGE),
        ('海岸線と山の形に、変化は見られない',46,INK),
        ('レーダー衛星の画像による確認',36,(90,90,100))],
        '出典：国土地理院（gsi.go.jp/uchusokuchi/20201106nishinoshima.html）',bg=(236,246,250))
    card('try_card','やってみよう',[
        ('西之島の面積を、自分のパソコンで',48,INK),
        ('データ：Microsoft Planetary Computer の Landsat',36,INK),
        ('登録なしで使える',36,ORANGE),
        ('道具：Python・NumPy・SciPy・odc-stac など',34,INK)],bg=(240,248,255))
    card('try_steps','やってみよう：手順は3つ',[
        ('① 雲のない日の画像を1枚選ぶ',46,INK),
        ('② 緑と近赤外線を比べ、陸の区画を選ぶ',46,INK),
        ('③ 島とつながった区画を数え、面積にする',46,INK),
        ('30 m 四方の区画1つ ＝ 0.0009 km²',42,ORANGE)],bg=(240,248,255))
    code_card()
    card('summary','まとめ',[
        ('2015年 約2.6 → 2025年 約3.5 km²',43,INK),
        ('広がったのは、2013〜2015年と、2020年の噴火の時期',36,INK),
        ('止まっていた時期は、面積もほぼ横ばい',36,INK),
        ('2013年・2020年は、使える画像なし',36,ORANGE)],narrow=True)
    card('udemy','もっと学びたい方へ',[
        ('衛星データを使うことに関心がある人へ',38,INK),
        ('Udemy',46,ORANGE),
        ('「AI×衛星データ活用入門」',44,ORANGE),
        ('リンクは概要欄に',38,INK),
        ('ヤマネコ地球観測ラボ',34,INK)],source='音声：VOICEVOX:冥鳴ひまり（ハト）／ Landsat data: USGS',narrow=True,bg=(255,248,235))
    # v4（面積とは別の切り口）。出典は research/dims_20261214.md
    card('chart_card','島が広がると、海も広がる',[
        ('海図の海岸線（低潮線）は、領海・排他的経済水域の基準',34,INK),
        ('2017年6月の改版：約50 km² 拡大',34,INK),
        ('2019年5月の改版：さらに約50 km²（領海 約4、排他的経済水域 約46）',34,INK),
        ('合わせて約100 km²（2013年の噴火の前と比べて）',40,ORANGE)],
        source='出典：国土地理院・海上保安庁 共同発表（2019年5月22日）／ 海上保安レポート2020年版')
    card('eco_card','もうひとつの顔：生態系が、いちから始まる島',[
        ('2019年12月からの噴火で、もとの島はすべて溶岩か火山灰に',34,INK),
        ('生き物が、いちから入ってくる様子を、環境省が毎年調査',34,INK),
        ('小笠原国立公園の中。上陸は調査に必要な最小限',34,INK),
        ('外来種を持ち込まないよう、荷物ごと全身を海に入ってから上陸',36,ORANGE),
        ('＝ ウェットランディング',36,ORANGE)],
        source='出典：環境省（2026年10月2日の発表）／ 環境省関東環境局「西之島の保全のための上陸ルール」（2016年）')
    card('next_mexico','次回：メキシコシティ',[
        ('沈んでいく街の地面を',58,INK),
        ('レーダー衛星で',58,ORANGE),
        ('ヤマネコ地球観測ラボ',38,INK)],bg=(236,246,250))
    assert MADE == EXPECTED, (EXPECTED-MADE,MADE-EXPECTED)
    for name in EXPECTED:
        with Image.open(OUT/(name+'.png')) as im:
            assert im.size==(W,H) and im.mode=='RGB', name
    print('ok',len(MADE),'frames')

if __name__ == '__main__':
    main()
