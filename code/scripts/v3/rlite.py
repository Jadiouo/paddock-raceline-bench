"""Tiny GeoTIFF (EPSG:4326, north-up) reader on Pillow + bilinear sampler. No rasterio needed.
Run readers of downloaded files with python -I."""
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
class Raster:
    def __init__(self, path, nodata=None):
        im = Image.open(path); t = im.tag_v2
        a = np.array(im, dtype=np.float64)
        keys = t.get(34735, ())
        point = False
        for i in range(4, len(keys), 4):
            if keys[i] == 1025 and keys[i+3] == 2: point = True
            if keys[i] == 2048 and keys[i+3] != 4326: raise ValueError(f'not EPSG:4326: {keys[i+3]}')
        off = 0.0 if point else 0.5
        if 34264 in t:
            m = t[34264]
            if m[1] != 0 or m[4] != 0: raise ValueError('rotated raster')
            self.dx, self.dy = m[0], -m[5]
            self.lon0 = m[3] + off*self.dx; self.lat0 = m[7] - off*self.dy
        else:
            sc = t[33550]; tp = t[33922]
            self.dx, self.dy = sc[0], sc[1]
            # lon/lat of pixel-centre (0,0)
            self.lon0 = tp[3] + (off - tp[0])*self.dx
            self.lat0 = tp[4] - (off - tp[1])*self.dy
        if nodata is not None: a[a == nodata] = np.nan
        a[(a < -1000) | (a > 1e5)] = np.nan
        self.a = a; self.ny, self.nx = a.shape
        self.path = path
    def contains(self, lat, lon):
        c = (np.asarray(lon)-self.lon0)/self.dx; r = (self.lat0-np.asarray(lat))/self.dy
        return (c >= 0) & (c <= self.nx-1) & (r >= 0) & (r <= self.ny-1)
    def sample(self, lat, lon):
        """bilinear; NaN outside or if any corner NaN"""
        lat = np.asarray(lat, float); lon = np.asarray(lon, float)
        c = (lon-self.lon0)/self.dx; r = (self.lat0-lat)/self.dy
        out = np.full(c.shape, np.nan)
        ok = (c >= 0) & (c <= self.nx-1) & (r >= 0) & (r <= self.ny-1)
        c0 = np.clip(np.floor(c[ok]).astype(int), 0, self.nx-2); r0 = np.clip(np.floor(r[ok]).astype(int), 0, self.ny-2)
        fc = c[ok]-c0; fr = r[ok]-r0
        a = self.a
        out[ok] = (a[r0, c0]*(1-fc)*(1-fr) + a[r0, c0+1]*fc*(1-fr) + a[r0+1, c0]*(1-fc)*fr + a[r0+1, c0+1]*fc*fr)
        return out
class Mosaic:
    def __init__(self, rasters): self.r = rasters
    def sample(self, lat, lon):
        out = np.full(np.shape(lat), np.nan)
        for R in self.r:
            m = np.isnan(out)
            if not m.any(): break
            v = R.sample(np.asarray(lat)[m], np.asarray(lon)[m]); out[m] = v
        return out

class UtmTiles:
    """Projected (UTM, EPSG:258xx/326xx) north-up GeoTIFF tiles (e.g. Bavaria DGM1); sample(lat,lon) converts with geo.fwd.
    ETRS89 ~ WGS84 (<~1 m) is ignored (stated limitation)."""
    def __init__(self, paths, lon0_deg):
        import geo
        self.geo = geo; self.lon0 = lon0_deg; self.t = []
        for p in paths:
            im = Image.open(p); t = im.tag_v2; a = np.array(im, dtype=np.float64)
            a[(a < -1000) | (a > 1e5)] = np.nan
            sc = t[33550]; tp = t[33922]
            self.t.append(dict(a=a, x0=tp[3], y0=tp[4], dx=sc[0], dy=sc[1]))   # PixelIsArea: corner of pixel (0,0)
    def sample(self, lat, lon):
        x, y = self.geo.fwd(np.asarray(lat, float), np.asarray(lon, float), self.lon0)
        out = np.full(np.shape(x), np.nan)
        for T in self.t:
            m = np.isnan(out)
            c = (x-T['x0'])/T['dx']-0.5; r = (T['y0']-y)/T['dy']-0.5
            ny, nx = T['a'].shape
            ok = m & (c >= 0) & (c <= nx-1) & (r >= 0) & (r <= ny-1)
            if not ok.any(): continue
            c0 = np.clip(np.floor(c[ok]).astype(int), 0, nx-2); r0 = np.clip(np.floor(r[ok]).astype(int), 0, ny-2)
            fc = c[ok]-c0; fr = r[ok]-r0; a = T['a']
            out[ok] = a[r0, c0]*(1-fc)*(1-fr)+a[r0, c0+1]*fc*(1-fr)+a[r0+1, c0]*(1-fc)*fr+a[r0+1, c0+1]*fc*fr
        return out
class GsiDem5a:
    """GSI DEM5A text tiles (z=15, web-mercator pixel grid, 256x256, 'e' = no data)."""
    Z = 15
    def __init__(self, paths_by_xy):
        self.tiles = {}
        for (x, y), p in paths_by_xy.items():
            rows = [r.split(',') for r in open(p).read().strip().split('\n')]
            a = np.array([[np.nan if v == 'e' else float(v) for v in r] for r in rows])
            self.tiles[(x, y)] = a
    @staticmethod
    def pix(lat, lon, z=15):
        n = 2**z*256.0
        px = (np.asarray(lon)+180.0)/360.0*n
        py = (1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)/2.0*n
        return px-0.5, py-0.5            # pixel-centre coordinates
    def sample(self, lat, lon):
        px, py = self.pix(lat, lon, self.Z)
        out = np.full(np.shape(px), np.nan)
        c0 = np.floor(px).astype(int); r0 = np.floor(py).astype(int); fc = px-c0; fr = py-r0
        def val(c, r):
            tx, ty = c//256, r//256; v = np.full(c.shape, np.nan)
            for (x, y), a in self.tiles.items():
                m = (tx == x) & (ty == y)
                if m.any(): v[m] = a[r[m] % 256, c[m] % 256]
            return v
        out = val(c0, r0)*(1-fc)*(1-fr)+val(c0+1, r0)*fc*(1-fr)+val(c0, r0+1)*(1-fc)*fr+val(c0+1, r0+1)*fc*fr
        return out
