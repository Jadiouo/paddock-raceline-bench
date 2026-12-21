"""Corridor fetchers for open elevation services. Each block -> GeoTIFF in EPSG:4326 (server-side reprojection).
Downloads go to a NEW empty directory (.scratch/raw/<source>_<track>/); readers use python -I.
manifest.json in that directory records URL, bytes, sha256 per file (what goes into PROVENANCE.json)."""
import os, sys, json, math, hashlib, time, urllib.request, urllib.parse
import numpy as np
UA = 'paddock-v3-research/0.1 (academic project; contact@example.invalid)'
def sha(path):
    h = hashlib.sha256(); h.update(open(path, 'rb').read()); return h.hexdigest()
def cells(lat, lon, step_m=450.0, margin_m=150.0):
    """cells (lat0,lon0,lat1,lon1) with step ~step_m covering centreline (lat,lon arrays) +- margin_m"""
    lat0 = np.mean(lat); dlat = step_m/111320.0; dlon = step_m/(111320.0*math.cos(math.radians(lat0)))
    mlat = margin_m/111320.0; mlon = margin_m/(111320.0*math.cos(math.radians(lat0)))
    la0, lo0 = lat.min()-mlat, lon.min()-mlon
    keep = set()
    for la, lo in zip(lat[::2], lon[::2]):
        for a in (-mlat, 0, mlat):
            for b in (-mlon, 0, mlon):
                i = int(math.floor((la+a-la0)/dlat)); j = int(math.floor((lo+b-lo0)/dlon)); keep.add((i, j))
    return [(la0+i*dlat, lo0+j*dlon, la0+(i+1)*dlat, lo0+(j+1)*dlon) for i, j in sorted(keep)], (dlat, dlon)
def _get(url, params, out, tries=4, timeout=120):
    q = url + '?' + urllib.parse.urlencode(params) if params else url
    for t in range(tries):
        try:
            req = urllib.request.Request(q, headers={'User-Agent': UA})
            data = urllib.request.urlopen(req, timeout=timeout).read()
            if data[:4] in (b'II*\x00', b'MM\x00*') or data[:2] in (b'II', b'MM'):
                open(out, 'wb').write(data); return q, len(data)
            err = data[:200]
        except Exception as e: err = str(e)
        time.sleep(3*(t+1))
    raise RuntimeError(f'fetch failed {q[:200]}: {err}')
def req_3dep(b, res_m=1.0):
    la0, lo0, la1, lo1 = b; lat = (la0+la1)/2
    nx = int(round((lo1-lo0)*111320*math.cos(math.radians(lat))/res_m)); ny = int(round((la1-la0)*111320/res_m))
    return 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage', dict(
        bbox=f'{lo0},{la0},{lo1},{la1}', bboxSR=4326, imageSR=4326, size=f'{nx},{ny}', format='tiff', pixelType='F32',
        interpolation='RSP_BilinearInterpolation', f='image')
def req_ea(b, **k):
    la0, lo0, la1, lo1 = b
    return ('https://environment.data.gov.uk/spatialdata/lidar-composite-digital-terrain-model-dtm-1m-2022/wcs',
        [('service', 'WCS'), ('version', '2.0.1'), ('request', 'GetCoverage'), ('coverageId', '13787b9a-26a4-4775-8523-806d13af58fc__Lidar_Composite_Elevation_DTM_1m'),
         ('format', 'image/tiff'), ('subset', f'Lat({la0},{la1})'), ('subset', f'Long({lo0},{lo1})'),
         ('subsettingCrs', 'http://www.opengis.net/def/crs/EPSG/0/4326'), ('outputCrs', 'http://www.opengis.net/def/crs/EPSG/0/4326')])
def req_ahn(b, **k):
    la0, lo0, la1, lo1 = b
    return ('https://service.pdok.nl/rws/ahn/wcs/v1_0',
        [('SERVICE', 'WCS'), ('VERSION', '2.0.1'), ('REQUEST', 'GetCoverage'), ('COVERAGEID', 'dtm_05m'), ('FORMAT', 'image/tiff'),
         ('SUBSET', f'Lat({la0},{la1})'), ('SUBSET', f'Long({lo0},{lo1})'),
         ('SUBSETTINGCRS', 'http://www.opengis.net/def/crs/EPSG/0/4326'), ('OUTPUTCRS', 'http://www.opengis.net/def/crs/EPSG/0/4326')])
def req_hrdem(b, res_deg=1.0e-5, **k):
    la0, lo0, la1, lo1 = b
    return ('https://datacube.services.geo.ca/wrapper/ogc/elevation-hrdem-mosaic',
        [('service', 'WCS'), ('version', '1.1.1'), ('request', 'GetCoverage'), ('identifier', 'dtm'), ('format', 'image/geotiff'),
         ('BoundingBox', f'{la0},{lo0},{la1},{lo1},urn:ogc:def:crs:EPSG::4326'), ('GridBaseCRS', 'urn:ogc:def:crs:EPSG::4326'),
         ('GridCS', 'urn:ogc:def:crs:OGC::gridCS'), ('GridType', 'urn:ogc:def:method:WCS:1.1:2dGridIn2dCrs'), ('GridOffsets', f'-{res_deg},{res_deg}')])
REQ = {'3dep': req_3dep, 'ea': req_ea, 'ahn': req_ahn, 'hrdem': req_hrdem}
def fetch(source, track, lat, lon, root, dry=False):
    d = os.path.join(root, f'{source}_{track}')
    bl, _ = cells(lat, lon, step_m=450.0 if source != 'ahn' else 300.0)
    if dry: return len(bl)
    os.makedirs(d, exist_ok=False) if not os.path.exists(d) else None
    man_p = os.path.join(d, 'manifest.json')
    man = json.load(open(man_p)) if os.path.exists(man_p) else {}
    for i, b in enumerate(bl):
        name = f'b{i:03d}.tif'; p = os.path.join(d, name)
        if name in man and os.path.exists(p): continue
        url, params = REQ[source](b)
        q, n = _get(url, params, p)
        man[name] = dict(url=q, bytes=n, sha256=sha(p), bbox_latlon=b)
        json.dump(man, open(man_p, 'w'), indent=0)
    return len(bl)
