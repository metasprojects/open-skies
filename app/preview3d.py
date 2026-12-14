"""A quick 3D look at a map area before building it: real heights for the box in a few seconds.

Uses the same open terrain tiles as the sea floor step (AWS Terrain Tiles, Terrarium PNG, public; cached in
data/cache/terrarium and shared with the build), at a zoom that gives a few hundred samples across the box.
The heights are sampled on the map's own square (the transverse Mercator frame the pipeline uses), so the
preview has the same orientation and size as the finished map. Not the build's 30 m terrain: a preview.
"""
from __future__ import annotations

import base64
import math
from pathlib import Path

import numpy as np
import requests
from PIL import Image

from . import airports, paths

URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
UA = {"User-Agent": "OpenSkies (map preview)"}
SAMPLES = 256            # grid points per side sent to the page
MAX_TILES = 64           # never fetch more than this many tiles for one preview


def _tile_xy(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def _zoom_for(size_m: float, lat: float) -> int:
    """Highest zoom whose tiles give about two tile pixels per preview sample, within MAX_TILES."""
    for z in range(11, 5, -1):
        px_m = 40075016.7 * math.cos(math.radians(lat)) / (256 * 2 ** z)
        tiles_across = size_m / (256 * px_m) + 1
        if size_m / px_m <= SAMPLES * 2.5 and tiles_across ** 2 <= MAX_TILES:
            return z
    return 6


def _tile(z: int, x: int, y: int) -> np.ndarray:
    d = paths.CACHE / "terrarium"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{z}_{x}_{y}.png"
    if not f.exists():
        r = requests.get(URL.format(z=z, x=x, y=y), timeout=30, headers=UA)
        r.raise_for_status()
        tmp = f.with_suffix(".part")
        tmp.write_bytes(r.content)
        tmp.replace(f)
    a = np.asarray(Image.open(f).convert("RGB")).astype(np.float32)
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


def heights(lat: float, lon: float, tiles: int) -> dict:
    """Heights (m) on a SAMPLES x SAMPLES grid over the map square, north up, plus the airports' grid spots."""
    half = tiles * airports.TILE_M / 2
    size = 2 * half
    (s, w, n, e), _ = airports.area_bounds(lat, lon, tiles, 1000)
    z = _zoom_for(size, lat)
    x0, y0 = _tile_xy(w, n, z)
    x1, y1 = _tile_xy(e, s, z)
    tx0, ty0, tx1, ty1 = int(x0), int(y0), int(x1), int(y1)
    mosaic = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256), np.float32)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            mosaic[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = _tile(z, tx, ty)

    # Grid in the map frame: row 0 is the north edge, column 0 the west edge.
    _, to_geo = airports.frame(lat, lon)
    c = -half + (np.arange(SAMPLES) + 0.5) * size / SAMPLES
    gx, gz = np.meshgrid(c, -c)
    glon, glat = to_geo.transform(gx.ravel(), gz.ravel())
    nz = 2 ** z
    px = (np.asarray(glon) + 180) / 360 * nz
    py = (1 - np.arcsinh(np.tan(np.radians(np.asarray(glat)))) / math.pi) / 2 * nz
    fx = (px - tx0) * 256 - 0.5
    fy = (py - ty0) * 256 - 0.5
    ix = np.clip(np.floor(fx).astype(int), 0, mosaic.shape[1] - 2)
    iy = np.clip(np.floor(fy).astype(int), 0, mosaic.shape[0] - 2)
    ax, ay = np.clip(fx - ix, 0, 1), np.clip(fy - iy, 0, 1)
    h = (mosaic[iy, ix] * (1 - ax) * (1 - ay) + mosaic[iy, ix + 1] * ax * (1 - ay) +
         mosaic[iy + 1, ix] * (1 - ax) * ay + mosaic[iy + 1, ix + 1] * ax * ay).reshape(SAMPLES, SAMPLES)
    h = np.clip(h, -11000, 9000)
    q = np.round(h).astype("<i2")
    return {"samples": SAMPLES, "sizeM": size, "min": float(h.min()), "max": float(h.max()), "zoom": z,
            "land": float((h > 0).mean()),
            "heights": base64.b64encode(q.tobytes()).decode("ascii")}
