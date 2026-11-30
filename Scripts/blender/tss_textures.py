"""Tileable procedural textures for the TSS town (numpy only, so it runs inside Blender's Python).

Every pattern returns (albedo, height): albedo is linear RGB (H x W x 3, 0..1), height is 0..1 and becomes a normal map.
Each texture covers `real` metres square; the town's UVs are scaled to match, so a brick is a brick-sized brick.
"""
import numpy as np

N = 1024


def _xy(n=N):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    return x, y


def noise(feature_m, real, seed, n=N, stretch=(1.0, 1.0)):
    """Tileable smooth noise with blobs about `feature_m` metres across (zero mean, unit std).
    stretch = (sx, sy) lengthens the features along x or y (bark, wood grain)."""
    rs = np.random.default_rng(seed)
    F = np.fft.rfft2(rs.standard_normal((n, n)))
    fy = np.fft.fftfreq(n)[:, None] * stretch[1]
    fx = np.fft.rfftfreq(n)[None, :] * stretch[0]
    px = feature_m * n / real
    F *= np.exp(-((fx * fx + fy * fy) * px * px))
    o = np.fft.irfft2(F, s=(n, n))
    o -= o.mean()
    return (o / (o.std() + 1e-8)).astype(np.float32)


def fbm(real, seed, scales):
    """Sum of noises: scales = [(feature_m, weight), ...]."""
    return sum(w * noise(f, real, seed + i * 17) for i, (f, w) in enumerate(scales))


def tint(base, v):
    return np.clip(np.asarray(base, np.float32)[None, None, :] * v[..., None], 0.0, 1.0)


def speckle(seed, density, n=N):
    rs = np.random.default_rng(seed)
    return (rs.random((n, n)) < density).astype(np.float32)


def bevel(d, width_m, real=None):
    """0 at a joint (d = distance to it in metres), rising to 1 over `width_m` metres."""
    return np.clip(d / width_m, 0.0, 1.0)


# ---------------------------------------------------------------------------------------------------------------------
def running_bond(real, uw, uh, joint, seed, stagger=0.5):
    """Bricks / blocks / tiles: per-unit random value, distance to the nearest joint (m), row index, fy (0..1 in row)."""
    x, y = _xy()
    m = N / real
    xm, ym = x / m, y / m
    rows, cols = int(round(real / uh)), int(round(real / uw))
    row = np.floor(ym / uh).astype(int)
    xo = xm + (row % 2) * uw * stagger
    col = np.floor(xo / uw).astype(int) % cols
    fx, fy = np.mod(xo, uw), np.mod(ym, uh)
    d = np.minimum.reduce([fx - joint / 2, uw - joint / 2 - fx, fy - joint / 2, uh - joint / 2 - fy])
    rs = np.random.default_rng(seed)
    unit = rs.random((rows, cols))[row % rows, col]
    return unit.astype(np.float32), d, row, fy / uh


def brick(base, seed, real=1.8):
    unit, d, row, _ = running_bond(real, 0.225, 0.075, 0.012, seed)
    grain = 1.0 + 0.07 * noise(0.012, real, seed + 1) + 0.05 * noise(0.06, real, seed + 2)
    v = (0.78 + 0.42 * unit) * grain
    col = tint(base, v)
    col[..., 0] *= 1.0 + 0.12 * (unit - 0.5)        # a little warmer / cooler per brick
    mortar = tint((0.30, 0.29, 0.27), 1.0 + 0.12 * noise(0.01, real, seed + 3))
    joint = d <= 0
    col = np.where(joint[..., None], mortar, col)
    h = np.where(joint, 0.0, 0.6 + 0.4 * bevel(d, 0.006, real)) + 0.03 * grain
    return col, h


def stone_blocks(base, seed, real=1.8):
    unit, d, _, _ = running_bond(real, 0.6, 0.3, 0.01, seed)
    grain = 1.0 + 0.09 * fbm(real, seed + 5, [(0.01, 0.6), (0.05, 0.6), (0.2, 0.4)])
    col = tint(base, (0.88 + 0.2 * unit) * grain)
    joint = d <= 0
    col = np.where(joint[..., None], tint(base, np.full(d.shape, 0.6, np.float32)), col)
    return col, np.where(joint, 0.0, 0.7 + 0.3 * bevel(d, 0.01, real)) + 0.04 * grain


def pavement(base, seed, real=1.8):
    unit, d, _, _ = running_bond(real, 0.6, 0.6, 0.008, seed, stagger=0.0)
    grain = 1.0 + 0.08 * fbm(real, seed + 7, [(0.006, 0.7), (0.04, 0.5), (0.25, 0.5)])
    stain = np.clip(noise(0.3, real, seed + 9), 0, None) * 0.08
    col = tint(base, (0.9 + 0.16 * unit) * grain - stain)
    joint = d <= 0
    col = np.where(joint[..., None], tint(base, np.full(d.shape, 0.55, np.float32)), col)
    return col, np.where(joint, 0.0, 0.8 + 0.2 * bevel(d, 0.008, real)) + 0.03 * grain


def roof_tiles(base, seed, real=1.8):
    unit, d, row, fy = running_bond(real, 0.3, 0.225, 0.008, seed)
    grain = 1.0 + 0.06 * noise(0.01, real, seed + 11)
    # each row overlaps the one below: darker at its lower edge, lighter at the top
    shade = 0.62 + 0.45 * fy
    col = tint(base, (0.85 + 0.3 * unit) * shade * grain)
    h = fy * 0.8 + 0.2 * bevel(d, 0.01, real)
    return col, h


def siding(base, seed, real=1.8):
    x, y = _xy()
    ym = y / (N / real)
    fy = np.mod(ym, 0.15) / 0.15
    rs = np.random.default_rng(seed)
    plank = rs.random(int(round(real / 0.15)))[np.floor(ym / 0.15).astype(int) % 12]
    grain = 1.0 + 0.04 * noise(0.02, real, seed + 13, stretch=(0.08, 1.0))
    col = tint(base, (0.92 + 0.1 * plank) * (0.7 + 0.32 * fy) * grain)
    return col, fy


def plaster(base, seed, real=2.0):
    n = fbm(real, seed + 21, [(0.004, 0.5), (0.03, 0.5), (0.4, 0.8)])
    dirt = np.clip(noise(0.5, real, seed + 23), 0, None)
    col = tint(base, 1.0 + 0.03 * n - 0.035 * dirt)
    return col, 0.5 + 0.08 * noise(0.004, real, seed + 25)


def concrete(base, seed, real=3.0):
    n = fbm(real, seed + 31, [(0.005, 0.5), (0.05, 0.5), (0.5, 0.9)])
    pits = speckle(seed + 33, 0.004)
    col = tint(base, 1.0 + 0.06 * n - 0.25 * pits)
    return col, 0.5 + 0.05 * n - 0.3 * pits


def asphalt(base, seed, real=4.0):
    n = fbm(real, seed + 41, [(0.004, 0.6), (0.04, 0.4), (0.8, 0.7)])
    stones = speckle(seed + 43, 0.03)
    patch = np.clip(noise(1.2, real, seed + 45) - 0.8, 0, None)       # the odd darker repair patch
    col = tint(base, 1.0 + 0.12 * n + 0.9 * stones - 0.35 * np.clip(patch, 0, 1))
    return col, 0.5 + 0.1 * n + 0.3 * stones


def gravel(base, seed, real=3.0):
    n = fbm(real, seed + 51, [(0.003, 1.0), (0.012, 0.8), (0.3, 0.4)])
    col = tint(base, 1.0 + 0.2 * n)
    col[..., 0] *= 1.0 + 0.05 * noise(0.01, real, seed + 53)
    return col, 0.5 + 0.25 * np.tanh(n)


def foliage(base, seed, real=3.0, tip=(0.15, 0.22, 0.04), clumps=0.25):
    n = fbm(real, seed + 61, [(0.004, 0.8), (0.02, 0.8), (clumps, 0.6)])
    t = np.clip(0.5 + 0.25 * n, 0, 1)[..., None]
    col = np.asarray(base, np.float32) * (1 - t) + np.asarray(tip, np.float32) * t
    col *= (1.0 + 0.12 * noise(0.8, real, seed + 63))[..., None]
    return np.clip(col, 0, 1), np.clip(0.5 + 0.2 * n, 0, 1)


def ground(base, seed, real=4.0):
    col, h = foliage(base, seed, real, tip=(0.17, 0.16, 0.06), clumps=0.6)
    dirt = np.clip(noise(0.7, real, seed + 71) - 0.5, 0, 1)[..., None]
    col = col * (1 - dirt * 0.7) + np.asarray((0.14, 0.1, 0.06), np.float32) * dirt * 0.7
    return col, h


def wood(base, seed, real=1.0):
    x, y = _xy()
    warp = noise(0.08, real, seed + 81, stretch=(0.15, 1.0))
    rings = np.sin((y / (N / real)) * 140.0 + warp * 2.5)
    fine = noise(0.003, real, seed + 83, stretch=(0.05, 1.0))
    col = tint(base, 1.0 + 0.12 * rings + 0.08 * fine)
    return col, 0.5 + 0.05 * rings


def bark(base, seed, real=1.0):
    n = fbm(real, seed + 91, [(0.01, 1.0), (0.04, 0.6)])
    ridges = noise(0.015, real, seed + 93, stretch=(1.0, 0.08))          # long vertical ridges
    col = tint(base, 1.0 + 0.18 * ridges + 0.1 * n)
    return col, np.clip(0.5 + 0.3 * ridges, 0, 1)


def fabric(base, seed, real=1.0, stripe=None):
    x, y = _xy()
    weave = 1.0 + 0.04 * np.sin(x * 0.9) * np.sin(y * 0.9)
    col = tint(base, weave * (1.0 + 0.04 * noise(0.2, real, seed + 101)))
    if stripe is not None:                                               # stripes along x, 0.25 m
        s = (np.floor(x / (N / real) / 0.125).astype(int) % 2 == 1)
        col = np.where(s[..., None], tint(stripe, weave), col)
    return col, 0.5 + 0.05 * weave


def metal(base, seed, real=1.0):
    n = noise(0.002, real, seed + 111, stretch=(0.02, 1.0))             # brushed
    blotch = noise(0.2, real, seed + 113)
    return tint(base, 1.0 + 0.05 * n + 0.06 * blotch), 0.5 + 0.02 * n


# ---------------------------------------------------------------------------------------------------------------------
def to_normal(h, strength):
    """Height (0..1) -> tangent-space normal map, OpenGL convention (+Y up), encoded 0..1."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    nrm = np.stack([-dx, -dy, np.ones_like(h)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    return nrm * 0.5 + 0.5


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)
