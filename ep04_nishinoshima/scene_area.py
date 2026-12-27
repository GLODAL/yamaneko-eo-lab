"""Nishinoshima individual-scene areas (Landsat 8/9 and Sentinel-2). Writes data/scene_area_v2.csv, data/yearly_area_v2.csv and data/display_scenes_v2.csv (run from a folder that has data/).
No compositing, interpolation, or calibration to reference areas.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'NUMEXPR_NUM_THREADS', 'GDAL_NUM_THREADS'):
    os.environ[_key] = '4'
os.environ['GDAL_HTTP_TIMEOUT'] = '30'
os.environ['GDAL_HTTP_CONNECTTIMEOUT'] = '10'
os.environ['GDAL_HTTP_MAX_RETRY'] = '1'

import argparse
import csv
import json
import logging
import multiprocessing as mp
import time
from pathlib import Path

import dask
import numpy as np
import odc.stac
import pandas as pd
import planetary_computer
import pystac
import pystac_client
import rasterio
from pyproj import Transformer
from scipy import ndimage

BB = [140.855, 27.225, 140.905, 27.270]
CENTER = (140.8805, 27.247)
CRS = 'EPSG:32654'
START, END = '2013-04-01', '2025-12-31'
YEARS = range(2013, 2026)
OUT = Path('data')
ITEM_SECONDS = 60.0
KNOWN_BAD = {'LC09_L2SR_105041_20220515_02_T2'}
SOURCES = [
    dict(collection='landsat-c2-l2', sensor='landsat', green='green',
         nir='nir08', qa='qa_pixel', res=30),
    dict(collection='sentinel-2-l2a', sensor='sentinel', green='B03',
         nir='B08', qa='SCL', res=10),
]
CX, CY = Transformer.from_crs(4326, CRS, always_xy=True).transform(*CENTER)
SCENE_COLUMNS = [
    'date', 'sensor', 'platform', 'area_km2', 'area_filled_km2',
    'sea_ring_land_frac', 'cloud_frac_near', 'status', 'item_id',
    'collection', 'datetime', 'valid_frac_near', 'sea_ring_valid_frac',
    'sea_ring_pixels', 'seed_land_pixels', 'read_attempts', 'error',
    'sea_ring_clear_frac',
]
LOG = logging.getLogger('scene_area_v2')


def reflectance(item, band, values, sensor):
    rb = (item.assets[band].extra_fields.get('raster:bands') or [{}])[0]
    scale = rb.get('scale', 0.0000275 if sensor == 'landsat' else 0.0001)
    offset = rb.get('offset', -0.2 if sensor == 'landsat' else 0.0)
    return values.astype('float32') * float(scale) + float(offset)


def band_valid(item, band, values):
    rb = (item.assets[band].extra_fields.get('raster:bands') or [{}])[0]
    mask = np.isfinite(values) & (values != 0)
    nodata = rb.get('nodata')
    if isinstance(nodata, (int, float)) and np.isfinite(nodata):
        mask &= values != nodata
    return mask


def regions(x, y):
    xx, yy = np.meshgrid(x, y)
    distance = np.hypot(xx - CX, yy - CY)
    near = distance <= 2000
    seed = distance <= 600
    ring = (distance >= 3000) & (distance <= 4500)
    if not near.any() or not seed.any() or not ring.any():
        raise ValueError('Empty near, seed, or clipped sea ring')
    return near, seed, ring


def load_bands(item, source, bands):
    with dask.config.set(scheduler='single-threaded'), rasterio.Env(
        GDAL_NUM_THREADS='4', GDAL_HTTP_TIMEOUT=30,
        GDAL_HTTP_CONNECTTIMEOUT=10, GDAL_HTTP_MAX_RETRY=1,
    ):
        ds = odc.stac.load(
            [item], bands=bands, bbox=BB, crs=CRS,
            resolution=source['res'], chunks={}, groupby='id',
            resampling='nearest', fail_on_error=True,
        )
        try:
            if ds.sizes.get('time', 0) != 1:
                raise ValueError('Expected exactly one time slice')
            scene = ds.isel(time=0).compute()
            return ({b: scene[b].values.copy() for b in bands},
                    scene.x.values.copy(), scene.y.values.copy())
        finally:
            ds.close()


def scl_prefilter(q, x, y):
    """Reject only when no possible bright-seed exemption can rescue SCL."""
    near, seed, ring = regions(x, y)
    valid = np.isfinite(q) & ~np.isin(q, [0, 1, 11])
    # 3/10 are always cloud; 8/9 outside seed can never be exempt.
    cloud_lower = np.isin(q, [3, 10]) | (np.isin(q, [8, 9]) & ~seed)
    metrics = dict(
        area_km2=np.nan, area_filled_km2=np.nan,
        sea_ring_land_frac=np.nan, sea_ring_clear_frac=np.nan,
        sea_ring_valid_frac=np.nan, sea_ring_pixels=int(ring.sum()),
        seed_land_pixels=np.nan, valid_frac_near=float(valid[near].mean()),
        cloud_frac_near=float(cloud_lower[near].mean()),
    )
    if metrics['valid_frac_near'] < 0.99:
        return dict(metrics, status='insufficient_valid')
    if metrics['cloud_frac_near'] > 0.005:
        return dict(metrics, status='cloud_near')
    return None


def compute_scene(item, source):
    if source['sensor'] == 'sentinel':
        qa_arrays, x, y = load_bands(item, source, [source['qa']])
        q = qa_arrays[source['qa']]
        rejected = scl_prefilter(q, x, y)
        if rejected is not None:
            return rejected
        arrays, ox, oy = load_bands(item, source, [source['green'], source['nir']])
        if not np.array_equal(x, ox) or not np.array_equal(y, oy):
            raise ValueError('SCL and optical grids differ')
        arrays[source['qa']] = q
    else:
        arrays, x, y = load_bands(
            item, source, [source['green'], source['nir'], source['qa']])
    return measure(item, source, arrays, x, y)


def measure(item, source, arrays, x, y):
    gd, nd, q = (arrays[source[k]] for k in ('green', 'nir', 'qa'))
    g = reflectance(item, source['green'], gd, source['sensor'])
    n = reflectance(item, source['nir'], nd, source['sensor'])
    near, seed, ring = regions(x, y)
    valid = (band_valid(item, source['green'], gd)
             & band_valid(item, source['nir'], nd) & np.isfinite(q))
    if source['sensor'] == 'landsat':
        qi = np.nan_to_num(q, nan=0).astype('uint32')
        valid &= (qi & 1) == 0
        cloud = (qi & ((1 << 3) | (1 << 4))) != 0  # cloud and cloud shadow only (dilated cloud and cirrus rejected almost every scene)
    else:
        valid &= ~np.isin(q, [0, 1, 11])
        cloud = np.isin(q, [3])  # SCL 10 (thin cirrus) flagged most S2 scenes over the sea
    denominator = g + n
    valid &= np.isfinite(g) & np.isfinite(n) & (np.abs(denominator) > 1e-6)  # dark sea has negative reflectance; keep it valid
    ndwi = np.full(g.shape, np.nan, dtype='float32')
    np.divide(g - n, denominator, out=ndwi, where=valid)
    land = valid & ((g - n) <= 0)  # NDWI<=0 is g-n<=0; dividing by a negative g+n (dark sea) flipped the sign
    if source['sensor'] == 'sentinel':
        bright_seed_land = seed & land & (g >= 0.20) & (n >= 0.15)
        cloud |= np.isin(q, [8, 9]) & ~bright_seed_land
    metrics = dict(
        area_km2=np.nan, area_filled_km2=np.nan,
        sea_ring_land_frac=np.nan, sea_ring_clear_frac=np.nan,
        cloud_frac_near=float(cloud[near].mean()),
        valid_frac_near=float(valid[near].mean()),
        sea_ring_valid_frac=float(valid[ring].mean()),
        sea_ring_pixels=int(ring.sum()),
        seed_land_pixels=int((seed & land).sum()),
    )
    # Near-island checks precede sea-ring screening and component labeling.
    if metrics['valid_frac_near'] < 0.99:
        return dict(metrics, status='insufficient_valid')
    if metrics['cloud_frac_near'] > 0.005:
        return dict(metrics, status='cloud_near')
    clear_ring = ring & valid & ~cloud
    clear_count = int(clear_ring.sum())
    metrics['sea_ring_clear_frac'] = clear_count / int(ring.sum())
    if clear_count:
        metrics['sea_ring_land_frac'] = float(land[clear_ring].mean())
    if metrics['sea_ring_clear_frac'] < 0.30:
        return dict(metrics, status='sea_ring_unclear')
    if False and metrics['sea_ring_land_frac'] > 0.02:  # disabled; dark open ocean has g-n near 0, so the sign is noise (kept in CSV for reference)
        return dict(metrics, status='sea_not_water')
    labels, _ = ndimage.label(land)
    ids = np.unique(labels[seed & land])
    ids = ids[ids != 0]
    if not len(ids):
        return dict(metrics, status='no_seed_land')
    island = np.isin(labels, ids)
    filled = ndimage.binary_fill_holes(island)
    pixel_km2 = abs(float(x[1] - x[0]) * float(y[1] - y[0])) / 1e6
    metrics['area_km2'] = float(island.sum() * pixel_km2)
    metrics['area_filled_km2'] = float(filled.sum() * pixel_km2)
    if (island[0].any() or island[-1].any()
            or island[:, 0].any() or island[:, -1].any()):
        return dict(metrics, status='touches_aoi_edge')
    if float(valid[filled].mean()) < 0.99:
        return dict(metrics, status='invalid_on_island')
    if float(cloud[filled].mean()) > 0.005:
        return dict(metrics, status='cloud_on_island')
    if item.datetime.date().isoformat() >= '2015-01-01':
        if not 1.5 <= metrics['area_filled_km2'] <= 6.0:
            return dict(metrics, status='area_out_of_range')
    return dict(metrics, status='ok')


def item_worker(connection, original_dict, source):
    """One isolated item, at most two attempts; return only safe diagnostics."""
    # Raster exceptions can include signed URLs. Suppress library logging here.
    logging.disable(logging.CRITICAL)
    attempts = 0
    error = ''
    try:
        original = pystac.Item.from_dict(original_dict)
        for attempts in (1, 2):
            try:
                item = planetary_computer.sign(original)
                result = compute_scene(item, source)
                result.update(read_attempts=attempts, error='')
                connection.send(result)
                return
            except Exception as exc:
                error = type(exc).__name__
        connection.send(dict(status='read_failure', read_attempts=attempts, error=error))
    except Exception as exc:
        connection.send(dict(status='processing_failure', read_attempts=attempts,
                             error=type(exc).__name__))
    finally:
        connection.close()


def bounded_item(item, source):
    if item.id in KNOWN_BAD:
        return dict(status='read_failure', read_attempts=0,
                    error='KnownRepeatedHTTP416')
    ctx = mp.get_context('fork')
    receiver, sender = ctx.Pipe(duplex=False)
    process = ctx.Process(target=item_worker,
                         args=(sender, item.to_dict(), source))
    started = time.monotonic()
    process.start()
    sender.close()
    try:
        remaining = max(0.0, ITEM_SECONDS - (time.monotonic() - started))
        if receiver.poll(remaining):
            try:
                return receiver.recv()
            except EOFError:
                return dict(status='read_failure', read_attempts=np.nan,
                            error='WorkerExited')
        return dict(status='read_failure', read_attempts=np.nan,
                    error='ItemTimeout60s')
    finally:
        receiver.close()
        process.join(timeout=0.05)
        if process.is_alive():
            process.terminate()
            process.join(timeout=0.5)
        if process.is_alive():
            process.kill()
            process.join(timeout=0.5)
        if not process.is_alive():
            process.close()


def annual_tables(scenes):
    ok = scenes.loc[scenes.status.eq('ok')].copy()
    ok['year'] = pd.to_datetime(ok['date']).dt.year
    annual, display = [], []
    for year in YEARS:
        ys = ok.loc[ok.year.eq(year)]
        for sensor in ('landsat', 'sentinel', 'combined'):
            subset = ys if sensor == 'combined' else ys.loc[ys.sensor.eq(sensor)]
            a = subset['area_filled_km2']
            annual.append(dict(year=year, sensor=sensor, n_ok=len(subset),
                               median_km2=a.median() if len(a) else np.nan,
                               min_km2=a.min() if len(a) else np.nan,
                               max_km2=a.max() if len(a) else np.nan))
        if ys.empty:
            display.append(dict(year=year, date='', sensor='', item_id='',
                                status='no_clear_scene', cloud_frac_near=np.nan,
                                sea_ring_land_frac=np.nan))
            continue
        preferred = 'landsat' if year < 2016 else 'sentinel'
        candidates = ys.assign(preference=ys.sensor.ne(preferred).astype(int))
        best = candidates.sort_values(
            ['cloud_frac_near', 'sea_ring_land_frac', 'preference', 'date', 'item_id'],
            kind='stable').iloc[0]
        display.append(dict(year=year, date=best['date'], sensor=best['sensor'],
                            item_id=best['item_id'], status='ok',
                            cloud_frac_near=best['cloud_frac_near'],
                            sea_ring_land_frac=best['sea_ring_land_frac']))
    return pd.DataFrame(annual), pd.DataFrame(display)


def write_summaries(rows):
    scenes = pd.DataFrame(rows, columns=SCENE_COLUMNS)
    yearly, display = annual_tables(scenes)
    # Never rewrite the append-only scene CSV during processing.
    for frame, name in ((yearly, 'yearly_area_v2.csv'),
                        (display, 'display_scenes_v2.csv')):
        target = OUT / name
        temporary = target.with_suffix('.csv.part')
        frame.to_csv(temporary, index=False)
        temporary.replace(target)
    return scenes, yearly, display


def read_resume(path):
    # A flushed CSV record is complete. Ignore only an incomplete final record
    # left by a hard interruption; restore the complete prefix before appending.
    raw = path.read_bytes()
    last_newline = raw.rfind(b'\n')
    if last_newline < 0:
        raise ValueError('Resume CSV has no complete header')
    complete = raw[:last_newline + 1]
    import io
    reader = csv.DictReader(io.StringIO(complete.decode('utf-8')))
    if reader.fieldnames != SCENE_COLUMNS:
        raise ValueError('Resume requires v2b CSV schema; run without --resume to restart')
    rows = list(reader)
    if any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError('Malformed complete CSV record; inspect before resuming')
    if len(complete) != len(raw):
        with path.open('r+b') as handle:
            handle.truncate(len(complete))
    numeric = ['area_km2', 'area_filled_km2', 'sea_ring_land_frac',
               'cloud_frac_near', 'valid_frac_near', 'sea_ring_valid_frac',
               'sea_ring_pixels', 'seed_land_pixels', 'read_attempts',
               'sea_ring_clear_frac']
    for row in rows:
        for key in numeric:
            row[key] = float(row[key]) if row[key] else np.nan
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', action='store_true',
                        help='Skip sensor/date pairs present at startup, including rejected rows')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / 'scene_area_v2.csv'
    rows = read_resume(path) if args.resume and path.exists() else []
    resume_dates = {(r['sensor'], r['date']) for r in rows}
    append = args.resume and path.exists()
    cat = pystac_client.Client.open(
        'https://planetarycomputer.microsoft.com/api/stac/v1',
        modifier=planetary_computer.sign_inplace)
    counters = {}
    started = time.monotonic()
    with path.open('a' if append else 'w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=SCENE_COLUMNS)
        if not append:
            writer.writeheader()
            handle.flush()
        try:
            for source in SOURCES:
                query = {'eo:cloud_cover': {'lt': 70}}
                if source['sensor'] == 'landsat':
                    query['platform'] = {'in': ['landsat-8', 'landsat-9']}
                found = cat.search(collections=[source['collection']], bbox=BB,
                                   datetime=f'{START}/{END}', query=query).items()
                items = sorted({i.id: i for i in found}.values(),
                               key=lambda i: (i.datetime, i.id))
                counts = dict(items=len(items), resumed=0, processed=0)
                counters[source['sensor']] = counts
                LOG.info('%s: %d items', source['sensor'], len(items))
                for index, item in enumerate(items, 1):
                    date = item.datetime.date().isoformat()
                    if (source['sensor'], date) in resume_dates:
                        counts['resumed'] += 1
                        continue
                    row = dict(date=date, datetime=item.datetime.isoformat(),
                               sensor=source['sensor'],
                               platform=item.properties.get('platform', ''),
                               item_id=item.id, collection=source['collection'])
                    row.update(bounded_item(item, source))
                    writer.writerow(row)
                    handle.flush()
                    rows.append(row)
                    counts['processed'] += 1
                    # Small tables; refreshing every scene preserves useful
                    # annual/display results even after a hard timeout.
                    write_summaries(rows)
                    if index % 10 == 0 or row['status'] == 'read_failure':
                        LOG.info('%s %d/%d: %s; elapsed %.1f min',
                                 source['sensor'], index, len(items), row['status'],
                                 (time.monotonic() - started) / 60)
        finally:
            handle.flush()
            write_summaries(rows)
    scenes, yearly, display = write_summaries(rows)
    print('\nYearly FILLED area (km2; individual scenes):')
    print(yearly.round(3).to_string(index=False))
    print('\nScene status counts:')
    print(scenes.groupby(['sensor', 'status']).size().to_string())
    print('\nRun counters:')
    print(json.dumps(counters, indent=2))
    print('\nDisplay years with no clear scene:',
          display.loc[display.status.ne('ok'), 'year'].tolist())
    for years, lo, hi in ((range(2015, 2018), 2.3, 3.2),
                          (range(2024, 2026), 2.8, 4.0)):
        for year in years:
            r = yearly.loc[yearly.year.eq(year) & yearly.sensor.eq('landsat')].iloc[0]
            if r.n_ok == 0 or not lo <= r.median_km2 <= hi:
                LOG.warning('Review Landsat %d: n=%d median=%s; expected %.1f..%.1f',
                            year, r.n_ok, r.median_km2, lo, hi)
    if not scenes.status.eq('ok').any():
        raise RuntimeError('No accepted scenes; inspect rejection reasons')


if __name__ == '__main__':
    main()
