"""Builds the Tech Store Simulator town (no store) in Blender, from scratch, deterministically.

Run headless:
    D:\\apps\\blender.exe --background --python Scripts/blender/make_tss_town.py -- [--seed=1337] [--no-render]
or open Blender, load this file in the Text Editor and press Run Script.

Writes to Art/Town/:
    TSS_Town.blend          the scene (collections: Ground, Roads, Markings, Buildings, Props, Vegetation, Collision, Markers)
    TSS_Town.fbx / .glb     the same, for Unreal
    previews/*.png          a few renders, so the result can be checked without opening Blender

Layout matches the game's road and district (ATSSRoad / ATSSTownDistrict), in metres:
    the main street runs along Unreal +Y with its centre line at Unreal X = 15 m (1500 cm), 8 m wide, 3.8 m pavements;
    cross streets at U = +-43 m, back streets at V = +-47 m, town walls at U +-76 / V +-64.
    U = along the main street (Unreal Y), V = towards the shop side (Unreal -X from the road centre).
    The store lot (Unreal X -750..720 cm, Y +-750 cm) is left empty: a plain concrete slab and an empty named STORE_LOT.
Blender -> Unreal: Blender (x, y, z) m = Unreal (x*100, -y*100, z*100) cm (the FBX importer flips Y).
Buildings get UCX_ box collision so Unreal picks it up on import.
"""
import bpy, bmesh, math, os, random, sys
from mathutils import Vector

# ----------------------------------------------------------------------------------------------------------------------
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if not os.path.isfile(os.path.join(ROOT, "TechStoreSimulator.uproject")):
        raise RuntimeError
except Exception:
    ROOT = r"D:\Dev\Nova Games\Tech Store Simulator"
OUT = os.path.join(ROOT, "Art", "Town")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER = "--no-render" not in ARGS
SEED = int(next((a.split("=", 1)[1] for a in ARGS if a.startswith("--seed=")), 1337))
rng = random.Random(SEED)
TEX_DIR = os.path.join(OUT, "Textures")
sys.path.insert(0, os.path.join(ROOT, "Scripts", "blender"))
import numpy as np
import tss_textures as tx

# ---- game layout constants (metres) ----
ROAD_X = 15.0            # main street centre line, Unreal X
RW2, KERB = 4.0, 7.8     # main street half width, back of its pavement
XU, CW2, CS = 43.0, 4.0, 3.0    # cross streets: centre U, half width, pavement
BV, BW2, BS = 47.0, 3.5, 3.0    # back streets: centre V, half width, pavement
HALF_U, HALF_V = 76.0, 64.0     # the game's invisible walls
EDGE_U, EDGE_V = 80.0, 68.0     # ground extent
PAVE_TOP, ROAD_TOP = 0.14, 0.02
# The store lot runs back past the stockroom behind the full-size shop (ATSSStoreShell: back wall at Unreal X -7 m,
# then a 6 m room and its walls, ending at X -13.4 m, i.e. V = 28.4).
LOT_BACK = 28.6


def G(u, v, z=0.0):
    """Game frame (U along the main street, V towards the shop side) -> Blender coordinates."""
    return Vector((ROAD_X - v, -u, z))


def face_angle(du, dv):
    """Z rotation that turns local +Y towards the game-frame direction (du, dv)."""
    d = G(du, dv) - G(0, 0)
    return math.atan2(-d.x, d.y)


# ----------------------------------------------------------------------------------------------------------------------
# Materials (linear colour, roughness, metallic, emission strength)
MATS = {
    "Asphalt": ((0.035, 0.035, 0.04), 0.92, 0.0, 0), "Pavement": ((0.36, 0.36, 0.36), 0.88, 0.0, 0),
    "Concrete": ((0.48, 0.47, 0.45), 0.9, 0.0, 0), "Yard": ((0.27, 0.26, 0.25), 0.95, 0.0, 0),
    "Grass": ((0.07, 0.16, 0.035), 0.95, 0.0, 0), "Ground": ((0.10, 0.12, 0.06), 1.0, 0.0, 0),
    "Paint_White": ((0.8, 0.8, 0.78), 0.6, 0.0, 0), "Paint_Yellow": ((0.8, 0.55, 0.06), 0.6, 0.0, 0),
    "Brick_Red": ((0.30, 0.075, 0.045), 0.9, 0.0, 0), "Brick_Brown": ((0.19, 0.095, 0.055), 0.9, 0.0, 0),
    "Brick_Cream": ((0.55, 0.43, 0.28), 0.9, 0.0, 0), "Brick_Grey": ((0.22, 0.21, 0.2), 0.9, 0.0, 0),
    "Plaster_White": ((0.7, 0.68, 0.62), 0.9, 0.0, 0), "Plaster_Beige": ((0.6, 0.48, 0.32), 0.9, 0.0, 0),
    "Plaster_Blue": ((0.33, 0.43, 0.5), 0.9, 0.0, 0), "Plaster_Sage": ((0.36, 0.44, 0.32), 0.9, 0.0, 0),
    "Plaster_Peach": ((0.68, 0.4, 0.26), 0.9, 0.0, 0), "Siding_Grey": ((0.42, 0.43, 0.44), 0.8, 0.0, 0),
    "Trim_White": ((0.78, 0.77, 0.74), 0.7, 0.0, 0), "Trim_Stone": ((0.5, 0.47, 0.42), 0.85, 0.0, 0),
    "Trim_Dark": ((0.05, 0.05, 0.055), 0.6, 0.2, 0),
    "Glass": ((0.03, 0.05, 0.07), 0.06, 0.6, 0), "Glass_Shop": ((0.05, 0.07, 0.09), 0.04, 0.5, 0),
    "Frame_Dark": ((0.03, 0.03, 0.035), 0.5, 0.6, 0), "Frame_White": ((0.8, 0.8, 0.78), 0.6, 0.0, 0),
    "Door_Wood": ((0.2, 0.1, 0.05), 0.7, 0.0, 0), "Door_Green": ((0.03, 0.15, 0.08), 0.5, 0.0, 0),
    "Door_Red": ((0.35, 0.04, 0.03), 0.5, 0.0, 0), "Door_Blue": ((0.03, 0.07, 0.2), 0.5, 0.0, 0),
    "Roof_Flat": ((0.12, 0.12, 0.12), 0.95, 0.0, 0), "Roof_Tile_Dark": ((0.07, 0.07, 0.08), 0.8, 0.0, 0),
    "Roof_Tile_Red": ((0.3, 0.09, 0.05), 0.8, 0.0, 0), "Roof_Tile_Brown": ((0.15, 0.08, 0.05), 0.8, 0.0, 0),
    "Sign_Red": ((0.5, 0.04, 0.03), 0.4, 0.0, 0), "Sign_Blue": ((0.03, 0.12, 0.45), 0.4, 0.0, 0),
    "Sign_Green": ((0.03, 0.3, 0.1), 0.4, 0.0, 0), "Sign_Black": ((0.02, 0.02, 0.02), 0.4, 0.0, 0),
    "Sign_Yellow": ((0.75, 0.5, 0.03), 0.4, 0.0, 0), "Sign_Cream": ((0.7, 0.62, 0.45), 0.4, 0.0, 0),
    "Awning_Red": ((0.4, 0.04, 0.03), 0.8, 0.0, 0), "Awning_Green": ((0.03, 0.2, 0.08), 0.8, 0.0, 0),
    "Awning_Blue": ((0.04, 0.1, 0.3), 0.8, 0.0, 0), "Awning_Stripe": ((0.55, 0.5, 0.42), 0.8, 0.0, 0),
    "Metal_Dark": ((0.03, 0.035, 0.04), 0.4, 0.9, 0), "Metal_Grey": ((0.3, 0.31, 0.32), 0.4, 0.9, 0),
    "Metal_Green": ((0.02, 0.1, 0.05), 0.5, 0.6, 0), "Metal_Red": ((0.45, 0.03, 0.02), 0.4, 0.3, 0),
    "Wood": ((0.22, 0.12, 0.06), 0.8, 0.0, 0), "Stone": ((0.4, 0.38, 0.35), 0.9, 0.0, 0),
    "Water": ((0.02, 0.06, 0.08), 0.02, 0.0, 0), "Hedge": ((0.03, 0.09, 0.025), 0.95, 0.0, 0),
    "Bark": ((0.08, 0.05, 0.03), 0.95, 0.0, 0), "Leaves_A": ((0.05, 0.14, 0.025), 0.9, 0.0, 0),
    "Leaves_B": ((0.09, 0.17, 0.03), 0.9, 0.0, 0), "Leaves_Pine": ((0.02, 0.07, 0.03), 0.9, 0.0, 0),
    "Lamp_Glow": ((1.0, 0.85, 0.6), 0.5, 0.0, 4.0), "Light_Red": ((1.0, 0.05, 0.02), 0.5, 0.0, 3.0),
    "Light_Amber": ((1.0, 0.5, 0.02), 0.5, 0.0, 0.3), "Light_Green": ((0.05, 1.0, 0.3), 0.5, 0.0, 0.3),
    "Collision": ((1.0, 0.0, 1.0), 1.0, 0.0, 0),
}
_mat_cache = {}


def material(name):
    if name in _mat_cache:
        return _mat_cache[name]
    col, rough, metal, emit = MATS[name]
    m = bpy.data.materials.new("M_" + name)
    m.use_nodes = True
    m.diffuse_color = (*col, 1.0)
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (*col, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if emit:
            for k in ("Emission Color", "Emission"):
                if k in b.inputs:
                    b.inputs[k].default_value = (*col, 1.0)
                    break
            if "Emission Strength" in b.inputs:
                b.inputs["Emission Strength"].default_value = emit
        if name in TEXTURES:
            add_textures(m, b, name, col)
    _mat_cache[name] = m
    return m


# name -> (pattern, metres the texture covers, normal strength, extra args). Untextured: glass, paint, signs, lights.
TEXTURES = {
    "Asphalt": (tx.asphalt, 4.0, 3.0, {}), "Pavement": (tx.pavement, 1.8, 6.0, {}), "Concrete": (tx.concrete, 3.0, 4.0, {}),
    "Yard": (tx.gravel, 3.0, 3.0, {}), "Grass": (tx.foliage, 3.0, 3.0, {}), "Ground": (tx.ground, 4.0, 3.0, {}),
    "Brick_Red": (tx.brick, 1.8, 8.0, {}), "Brick_Brown": (tx.brick, 1.8, 8.0, {}),
    "Brick_Cream": (tx.brick, 1.8, 8.0, {}), "Brick_Grey": (tx.brick, 1.8, 8.0, {}),
    "Plaster_White": (tx.plaster, 2.0, 2.0, {}), "Plaster_Beige": (tx.plaster, 2.0, 2.0, {}),
    "Plaster_Blue": (tx.plaster, 2.0, 2.0, {}), "Plaster_Sage": (tx.plaster, 2.0, 2.0, {}),
    "Plaster_Peach": (tx.plaster, 2.0, 2.0, {}), "Siding_Grey": (tx.siding, 1.8, 6.0, {}),
    "Trim_White": (tx.plaster, 2.0, 1.5, {}), "Trim_Stone": (tx.concrete, 2.0, 2.0, {}),
    "Roof_Flat": (tx.gravel, 3.0, 3.0, {}), "Roof_Tile_Dark": (tx.roof_tiles, 1.8, 6.0, {}),
    "Roof_Tile_Red": (tx.roof_tiles, 1.8, 6.0, {}), "Roof_Tile_Brown": (tx.roof_tiles, 1.8, 6.0, {}),
    "Door_Wood": (tx.wood, 1.0, 2.0, {}), "Wood": (tx.wood, 1.0, 2.0, {}), "Stone": (tx.stone_blocks, 1.8, 6.0, {}),
    "Hedge": (tx.foliage, 1.5, 5.0, {"tip": (0.07, 0.15, 0.03), "clumps": 0.12}),
    "Leaves_A": (tx.foliage, 2.0, 4.0, {"tip": (0.1, 0.22, 0.04), "clumps": 0.15}),
    "Leaves_B": (tx.foliage, 2.0, 4.0, {"tip": (0.16, 0.26, 0.05), "clumps": 0.15}),
    "Leaves_Pine": (tx.foliage, 2.0, 4.0, {"tip": (0.04, 0.11, 0.05), "clumps": 0.1}),
    "Bark": (tx.bark, 1.0, 5.0, {}),
    "Awning_Red": (tx.fabric, 1.0, 1.0, {}), "Awning_Green": (tx.fabric, 1.0, 1.0, {}),
    "Awning_Blue": (tx.fabric, 1.0, 1.0, {}), "Awning_Stripe": (tx.fabric, 1.0, 1.0, {"stripe": (0.4, 0.04, 0.03)}),
    "Metal_Dark": (tx.metal, 1.0, 0.5, {}), "Metal_Grey": (tx.metal, 1.0, 0.5, {}), "Metal_Green": (tx.metal, 1.0, 0.5, {}),
}


def save_image(path, rgb, non_color):
    n = rgb.shape[0]
    img = bpy.data.images.new(os.path.basename(path), n, n, alpha=False)
    rgba = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,), np.float32)], -1)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    img = bpy.data.images.load(path)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def add_textures(m, bsdf, name, col):
    fn, real, strength, kw = TEXTURES[name]
    os.makedirs(TEX_DIR, exist_ok=True)
    seed = sum(ord(c) * (i + 1) for i, c in enumerate(name)) % 10007
    albedo, height = fn(col, seed, real, **kw)
    d = save_image(os.path.join(TEX_DIR, "T_%s_D.png" % name), tx.to_srgb(albedo).astype(np.float32), False)
    nm = save_image(os.path.join(TEX_DIR, "T_%s_N.png" % name), tx.to_normal(height.astype(np.float32), strength).astype(np.float32), True)
    nt = m.node_tree
    td = nt.nodes.new("ShaderNodeTexImage"); td.image = d; td.location = (-500, 300)
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = nm; tn.location = (-500, -100)
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (-200, -100)
    nt.links.new(td.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tn.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    print("texture", name)


# ----------------------------------------------------------------------------------------------------------------------
class MB:
    """Collects simple solids and turns them into one mesh with per-face materials and metre-tiling UVs."""

    BOX_FACES = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))

    def __init__(self):
        self.v, self.f, self.m, self.mats = [], [], [], []

    def mi(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, verts, faces, mat):
        b, i = len(self.v), self.mi(mat)
        self.v.extend(tuple(p) for p in verts)
        for q in faces:
            self.f.append([b + k for k in q])
            self.m.append(i)

    def hexa(self, c, mat):
        self.add(c, self.BOX_FACES, mat)

    def box(self, x0, y0, z0, x1, y1, z1, mat):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
        if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
            return
        self.hexa([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                   (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], mat)

    def cyl(self, cx, cy, z0, z1, r0, r1, mat, n=10):
        vs = []
        for z, r in ((z0, r0), (z1, r1)):
            for k in range(n):
                a = 2 * math.pi * k / n
                vs.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
        fs = [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)]
        fs.append(list(range(n - 1, -1, -1)))
        if r1 > 1e-4:
            fs.append(list(range(n, 2 * n)))
        else:
            vs = vs[:n] + [(cx, cy, z1)]
            fs = [[k, (k + 1) % n, n] for k in range(n)] + [list(range(n - 1, -1, -1))]
        self.add(vs, fs, mat)

    def blob(self, cx, cy, cz, rx, ry, rz, mat, sub=1, jitter=0.12, r=rng):
        bm = bmesh.new()
        try:
            bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        except TypeError:
            bmesh.ops.create_icosphere(bm, subdivisions=sub, diameter=1.0)
        vs = []
        for v in bm.verts:
            j = 1.0 + r.uniform(-jitter, jitter)
            vs.append((cx + v.co.x * rx * j, cy + v.co.y * ry * j, cz + v.co.z * rz * j))
        fs = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        self.add(vs, fs, mat)

    def prism_x(self, x0, x1, tri, mat):
        """A triangle in the YZ plane, extruded from x0 to x1 (gables)."""
        vs = [(x0, y, z) for y, z in tri] + [(x1, y, z) for y, z in tri]
        self.add(vs, [[0, 2, 1], [3, 4, 5], [0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]], mat)

    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
        for n in self.mats:
            me.materials.append(material(n))
        me.polygons.foreach_set("material_index", self.m)
        uv = me.uv_layers.new(name="UVMap")
        verts, loops = me.vertices, me.loops
        size = [TEXTURES[n][1] if n in TEXTURES else 1.0 for n in self.mats]
        for p in me.polygons:
            ax, ay, az = (abs(c) for c in p.normal)
            k = 1.0 / size[p.material_index]
            for li in p.loop_indices:
                co = verts[loops[li].vertex_index].co
                if az >= ax and az >= ay:
                    uv.data[li].uv = (co.x * k, co.y * k)
                elif ax >= ay:
                    uv.data[li].uv = (co.y * k, co.z * k)
                else:
                    uv.data[li].uv = (co.x * k, co.z * k)
        me.update()
        return me


COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


def place(me, name, collection, loc, rot=0.0):
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = (0.0, 0.0, rot)
    coll(collection).objects.link(o)
    return o


def ucx(target, x0, y0, z0, x1, y1, z1):
    """Unreal custom collision for `target`: same pivot, a box in its local space."""
    mb = MB()
    mb.box(x0, y0, z0, x1, y1, z1, "Collision")
    o = place(mb.mesh("UCX_" + target.name), "UCX_%s_00" % target.name, "Collision", target.location.copy(), target.rotation_euler.z)
    o.display_type = "WIRE"
    o.hide_render = True
    return o


# ----------------------------------------------------------------------------------------------------------------------
# Flat ground pieces in the game frame
class Flat:
    def __init__(self):
        self.mb = MB()

    def rect(self, u0, u1, v0, v1, z0, z1, mat):
        a, b = G(u0, v0), G(u1, v1)
        self.mb.box(a.x, a.y, z0, b.x, b.y, z1, mat)


# ----------------------------------------------------------------------------------------------------------------------
# Buildings. Local frame: x along the street, front face at y = 0 looking at +y, the body runs back to y = -d.

WALLS_TOWN = ["Brick_Red", "Brick_Brown", "Brick_Cream", "Brick_Grey", "Plaster_White", "Plaster_Beige", "Plaster_Blue", "Plaster_Peach"]
WALLS_HOUSE = ["Plaster_White", "Plaster_Beige", "Plaster_Blue", "Plaster_Sage", "Plaster_Peach", "Siding_Grey", "Brick_Red", "Brick_Cream"]
SIGNS = ["Sign_Red", "Sign_Blue", "Sign_Green", "Sign_Black", "Sign_Yellow", "Sign_Cream"]
AWNINGS = ["Awning_Red", "Awning_Green", "Awning_Blue", "Awning_Stripe"]
DOORS = ["Door_Wood", "Door_Green", "Door_Red", "Door_Blue"]
ROOFS = ["Roof_Tile_Dark", "Roof_Tile_Red", "Roof_Tile_Brown"]


def window_grid(mb, w, R, z0, sill_h, win_h, wall, frame, ncol=None, skip=None):
    """One floor of recessed windows on the front (y = 0, recess depth R): spandrel, lintel band, piers, glass."""
    bay_n = ncol or max(1, round((w - 0.6) / 2.7))
    bay = w / bay_n
    ww = min(1.5, bay * 0.56)
    sill, top = z0 + sill_h, z0 + sill_h + win_h
    xs = [-w / 2]
    for i in range(bay_n):
        cx = -w / 2 + bay * (i + 0.5)
        if skip is not None and i == skip:
            continue
        xs += [cx - ww / 2, cx + ww / 2]
        mb.box(cx - ww / 2, -R - 0.01, sill, cx + ww / 2, -R + 0.03, top, "Glass")
        mb.box(cx - 0.03, -R, sill, cx + 0.03, -R + 0.07, top, frame)
        mb.box(cx - ww / 2, -R, sill + win_h * 0.62, cx + ww / 2, -R + 0.07, sill + win_h * 0.62 + 0.05, frame)
        mb.box(cx - ww / 2 - 0.08, -R, sill - 0.07, cx + ww / 2 + 0.08, 0.07, sill, "Trim_Stone")
    xs.append(w / 2)
    for a, b in zip(xs[0::2], xs[1::2]):
        mb.box(a, -R, sill, b, 0.0, top, wall)
    return bay, ww


def back_windows(mb, w, d, z0, fh, floors, frame):
    n = max(1, int(w / 3.2))
    for f in range(floors):
        z = z0 + f * fh + 0.95
        for i in range(n):
            cx = -w / 2 + w / n * (i + 0.5)
            mb.box(cx - 0.62, -d - 0.05, z - 0.06, cx + 0.62, -d, z + 1.46, frame)
            mb.box(cx - 0.55, -d - 0.06, z, cx + 0.55, -d - 0.05, z + 1.4, "Glass")


def town_height(kind, floors):
    return (4.3 if kind == "shop" else 3.3) + (floors - 1) * 3.2 + 0.83


def town_building(w, d, floors, kind, r, cover=0.0):
    """kind: 'shop' (shopfront ground floor) or 'flats' (windows all the way down, a front door).
    cover: height of the tallest touching neighbour; side windows only go above it.
    Returns (mesh builder, height, parts): parts are the local boxes it occupies, for the overlap checks."""
    mb = MB()
    parts = []
    R = 0.22
    wall, trim = r.choice(WALLS_TOWN), r.choice(["Trim_White", "Trim_Stone", "Trim_Stone", "Trim_Dark"])
    frame = r.choice(["Frame_Dark", "Frame_White"])
    fh = 3.2
    gh = 4.3 if kind == "shop" else 3.3
    H = gh + (floors - 1) * fh
    mb.box(-w / 2, -d, 0, w / 2, -R, H, wall)
    if kind == "shop":
        mb.box(-w / 2, -R, 0, w / 2, 0.04, 0.45, trim)                         # plinth
        mb.box(-w / 2, -R, 0.45, -w / 2 + 0.45, 0.02, 3.3, trim)               # end piers
        mb.box(w / 2 - 0.45, -R, 0.45, w / 2, 0.02, 3.3, trim)
        mb.box(-w / 2, -R, 3.3, w / 2, 0.0, gh, wall)                          # fascia wall
        mb.box(-w / 2 + 0.7, 0.0, 3.42, w / 2 - 0.7, 0.12, 4.1, r.choice(SIGNS))  # sign board
        g0, g1 = -w / 2 + 0.45, w / 2 - 0.45
        mb.box(g0, -R - 0.01, 0.45, g1, -R + 0.03, 3.3, "Glass_Shop")
        n = max(2, round((g1 - g0) / 1.6))
        for i in range(n + 1):
            x = g0 + (g1 - g0) * i / n
            mb.box(x - 0.04, -R, 0.45, x + 0.04, -R + 0.1, 3.3, "Frame_Dark")
        mb.box(g0, -R, 2.7, g1, -R + 0.1, 2.78, "Frame_Dark")                   # transom
        mb.box(g0, -R, 3.22, g1, -R + 0.1, 3.3, "Frame_Dark")
        dx = r.choice([g0 + 0.9, g1 - 0.9, 0.0])                                 # the door: a frame inside the glass
        for a in (-0.6, 0.6):
            mb.box(dx + a - 0.05, -R, 0.0, dx + a + 0.05, -R + 0.14, 2.7, "Frame_Dark")
        mb.box(dx - 0.6, -R, 2.62, dx + 0.6, -R + 0.14, 2.7, "Frame_Dark")
        mb.box(dx - 0.55, -R - 0.01, 0.0, dx + 0.55, -R + 0.02, 0.45, "Glass_Shop")  # glass where the plinth was
        mb.box(dx - 0.6, -R, 0.0, dx + 0.6, 0.15, 0.03, "Concrete")              # threshold
        mb.box(dx - 0.35, -R + 0.1, 1.0, dx - 0.3, -R + 0.17, 1.1, "Metal_Grey")  # push bar
        if r.random() < 0.6:                                                     # awning
            a0, a1 = g0 + 0.1, g1 - 0.1
            out, drop = r.uniform(1.2, 1.7), 0.55
            am = r.choice(AWNINGS)
            mb.hexa([(a0, 0.0, 3.3), (a1, 0.0, 3.3), (a1, out, 3.3 - drop), (a0, out, 3.3 - drop),
                     (a0, 0.0, 3.36), (a1, 0.0, 3.36), (a1, out, 3.36 - drop), (a0, out, 3.36 - drop)], am)
            mb.box(a0, out - 0.02, 3.3 - drop - 0.3, a1, out + 0.02, 3.36 - drop, am)   # valance
            parts.append((a0, 0.0, 3.3 - drop - 0.3, a1, out + 0.02, 3.36))
        upper0 = gh
        ufl = floors - 1
    else:
        mb.box(-w / 2, -R, 0, w / 2, 0.04, 0.5, trim)
        n = max(2, round((w - 0.6) / 2.7))
        door_bay = n // 2
        bay, _ = window_grid(mb, w, R, 0.0, 1.0, 1.6, wall, frame, ncol=n, skip=door_bay)
        # front door in the middle bay, with a canopy
        cx = -w / 2 + bay * (door_bay + 0.5)
        mb.box(-w / 2, -R, 2.6, w / 2, 0.0, gh, wall)
        mb.box(cx - bay / 2, -R, 0.5, cx - 0.65, 0.0, 2.6, wall)
        mb.box(cx + 0.65, -R, 0.5, cx + bay / 2, 0.0, 2.6, wall)
        mb.box(cx - 0.65, -R, 0.0, cx + 0.65, 0.0, 0.0001, wall)
        mb.box(cx - 0.55, -R - 0.01, 0.15, cx + 0.55, -R + 0.03, 2.45, r.choice(DOORS))
        mb.box(cx - 0.65, -R, 2.45, cx + 0.65, -R + 0.1, 2.6, frame)
        mb.box(cx - 0.75, -R, 0.0, cx + 0.75, 0.55, 0.15, "Concrete")            # step
        mb.box(cx - 0.95, -R, 2.75, cx + 0.95, 1.0, 2.85, trim)                  # canopy
        parts.append((cx - 0.95, 0.0, 0.0, cx + 0.95, 1.0, 2.85))
        upper0 = gh
        ufl = floors - 1
    for f in range(ufl):
        z0 = upper0 + f * fh
        mb.box(-w / 2, -R, z0, w / 2, 0.0, z0 + 0.9, wall)
        window_grid(mb, w, R, z0, 0.9, 1.6, wall, frame)
        mb.box(-w / 2, -R, z0 + 2.5, w / 2, 0.0, z0 + fh, wall)
        if trim != "Trim_Dark":
            mb.box(-w / 2, 0.0, z0 - 0.12, w / 2, 0.05, z0, trim)               # string course
        for sx in (-1, 1) if z0 + 0.8 >= cover else ():                          # side windows, above neighbours
            for k in range(max(1, int((d - 2.0) / 3.5))):
                cy = -1.8 - k * 3.5
                mb.box(sx * w / 2, cy - 0.6, z0 + 0.9, sx * (w / 2 + 0.04), cy + 0.6, z0 + 2.5, "Glass")
                mb.box(sx * w / 2, cy - 0.68, z0 + 0.83, sx * (w / 2 + 0.08), cy + 0.68, z0 + 0.9, "Trim_Stone")
    # cornice, parapet, roof
    mb.box(-w / 2, -R, H - 0.35, w / 2, 0.2, H, trim)
    mb.box(-w / 2, -0.3, H, w / 2, 0.0, H + 0.75, wall)
    mb.box(-w / 2, -0.35, H + 0.75, w / 2, 0.06, H + 0.83, trim)
    mb.box(-w / 2, -d, H, w / 2, -d + 0.25, H + 0.75, wall)
    mb.box(-w / 2, -d + 0.25, H, -w / 2 + 0.25, -0.3, H + 0.75, wall)
    mb.box(w / 2 - 0.25, -d + 0.25, H, w / 2, -0.3, H + 0.75, wall)
    mb.box(-w / 2 + 0.25, -d + 0.25, H, w / 2 - 0.25, -0.3, H + 0.04, "Roof_Flat")
    for _ in range(r.randint(0, 3)):
        ux, uy = r.uniform(-w / 2 + 1.5, w / 2 - 1.5), r.uniform(-d + 1.5, -2.5)
        sx, sy, sz = r.uniform(0.8, 1.6), r.uniform(0.6, 1.2), r.uniform(0.6, 1.1)
        mb.box(ux - sx / 2, uy - sy / 2, H, ux + sx / 2, uy + sy / 2, H + sz, "Metal_Grey")
    back_windows(mb, w, d, gh if kind == "shop" else 0.0, fh, floors - (1 if kind == "shop" else 0), frame)
    mb.box(-0.6, -d - 0.04, 0.0, 0.6, -d, 2.2, "Metal_Dark")                    # back door
    parts.append((-w / 2, -d - 0.1, 0.0, w / 2, 0.25, H + 2.0))                 # body, sills, cornice, roof units
    return mb, H + 0.83, parts


def house(w, d, floors, r):
    mb = MB()
    wall, trim = r.choice(WALLS_HOUSE), r.choice(["Trim_White", "Trim_White", "Trim_Stone"])
    frame, roof = r.choice(["Frame_White", "Frame_White", "Frame_Dark"]), r.choice(ROOFS)
    fh, base = 2.9, 0.35
    H = base + floors * fh
    mb.box(-w / 2, -d, 0, w / 2, 0, H, wall)
    mb.box(-w / 2 - 0.03, -d - 0.03, 0, w / 2 + 0.03, 0.03, base, trim)
    ncol = max(2, int(w / 2.6))
    bay = w / ncol
    door_bay = r.randrange(ncol)

    def win(cx, z, ww, wh, front=True):
        s = 1 if front else -1
        y0 = 0.0 if front else -d
        mb.box(cx - ww / 2 - 0.08, y0, z - 0.08, cx + ww / 2 + 0.08, y0 + s * 0.05, z + wh + 0.08, frame)
        mb.box(cx - ww / 2, y0 + s * 0.05, z, cx + ww / 2, y0 + s * 0.065, z + wh, "Glass")
        mb.box(cx - 0.025, y0 + s * 0.05, z, cx + 0.025, y0 + s * 0.08, z + wh, frame)
        mb.box(cx - ww / 2 - 0.12, y0, z - 0.14, cx + ww / 2 + 0.12, y0 + s * 0.13, z - 0.06, trim)

    for f in range(floors):
        z = base + f * fh + 0.85
        for i in range(ncol):
            cx = -w / 2 + bay * (i + 0.5)
            if f == 0 and i == door_bay:
                mb.box(cx - 0.6, 0.0, base - 0.02, cx + 0.6, 0.05, base + 2.2, frame)
                mb.box(cx - 0.5, 0.05, base, cx + 0.5, 0.07, base + 2.1, r.choice(DOORS))
                mb.box(cx - 0.8, 0.0, 0.0, cx + 0.8, 0.9, base - 0.02, "Concrete")
                mb.box(cx - 0.9, 0.0, base + 2.4, cx + 0.9, 0.85, base + 2.5, trim)
                for sx in (-0.8, 0.8):
                    mb.box(cx + sx - 0.05, 0.75, base - 0.02, cx + sx + 0.05, 0.85, base + 2.4, trim)
            else:
                win(cx, z, min(1.3, bay * 0.55), 1.35)
        for i in range(max(1, int(w / 3.5))):
            win(-w / 2 + w / max(1, int(w / 3.5)) * (i + 0.5), z, 1.0, 1.25, front=False)
        for sx in (-1, 1):                                                       # side windows
            mb.box(sx * w / 2, -d * 0.5 - 0.5, z, sx * (w / 2 + 0.04), -d * 0.5 + 0.5, z + 1.2, "Glass")
    # gable roof, ridge along x
    o, rh, t = 0.4, d * 0.36, 0.14
    mb.prism_x(-w / 2, w / 2, [(0.0, H), (-d, H), (-d / 2, H + rh)], wall)
    k = rh / (d / 2)
    for y_eave, y_ridge in ((o, -d / 2), (-d - o, -d / 2)):
        ze = H - o * k
        x0, x1 = -w / 2 - o, w / 2 + o
        mb.hexa([(x0, y_eave, ze), (x1, y_eave, ze), (x1, y_ridge, H + rh), (x0, y_ridge, H + rh),
                 (x0, y_eave, ze + t), (x1, y_eave, ze + t), (x1, y_ridge, H + rh + t), (x0, y_ridge, H + rh + t)], roof)
    mb.box(-w / 2 - o, -d / 2 - 0.12, H + rh, w / 2 + o, -d / 2 + 0.12, H + rh + t + 0.06, roof)
    cx = r.uniform(-w / 2 + 1.0, w / 2 - 1.0)
    mb.box(cx - 0.35, -d * 0.7 - 0.35, H, cx + 0.35, -d * 0.7 + 0.35, H + rh + 0.9, "Brick_Red")
    return mb, H + rh + 0.2, [(-w / 2 - 0.45, -d - 0.45, 0.0, w / 2 + 0.45, 0.95, H + rh + 1.0)]


# ----------------------------------------------------------------------------------------------------------------------
# Props (shared meshes, placed as linked duplicates). Local +Y is the front.
def prop_meshes():
    P = {}
    mb = MB()                                                                    # street lamp, arm towards +Y
    mb.cyl(0, 0, 0, 0.45, 0.16, 0.13, "Metal_Dark")
    mb.cyl(0, 0, 0.45, 6.0, 0.075, 0.055, "Metal_Dark")
    mb.box(-0.04, 0.0, 5.82, 0.04, 1.25, 5.9, "Metal_Dark")
    mb.box(-0.2, 1.0, 5.72, 0.2, 1.55, 5.92, "Metal_Dark")
    mb.box(-0.16, 1.04, 5.69, 0.16, 1.51, 5.72, "Lamp_Glow")
    P["lamp"] = mb.mesh("SM_StreetLamp")

    mb = MB()                                                                    # bench, sitter faces +Y
    for i in range(4):
        y = -0.2 + i * 0.12
        mb.box(-0.9, y, 0.43, 0.9, y + 0.09, 0.47, "Wood")
    for i in range(3):
        z = 0.58 + i * 0.13
        mb.box(-0.9, -0.3, z, 0.9, -0.26, z + 0.1, "Wood")
    for x in (-0.75, 0.75):
        mb.box(x - 0.03, -0.25, 0, x + 0.03, 0.2, 0.43, "Metal_Dark")
        mb.box(x - 0.03, -0.32, 0.43, x + 0.03, -0.26, 0.95, "Metal_Dark")
    P["bench"] = mb.mesh("SM_Bench")

    mb = MB()
    mb.cyl(0, 0, 0, 0.9, 0.24, 0.27, "Metal_Green", 12)
    mb.cyl(0, 0, 0.9, 0.96, 0.29, 0.29, "Metal_Dark", 12)
    P["bin"] = mb.mesh("SM_StreetBin")

    mb = MB()
    mb.cyl(0, 0, 0, 0.08, 0.14, 0.14, "Metal_Red", 10)
    mb.cyl(0, 0, 0.08, 0.6, 0.1, 0.1, "Metal_Red", 10)
    mb.cyl(0, 0, 0.6, 0.72, 0.11, 0.04, "Metal_Red", 10)
    mb.box(-0.16, -0.04, 0.38, 0.16, 0.04, 0.46, "Metal_Red")
    P["hydrant"] = mb.mesh("SM_Hydrant")

    mb = MB()                                                                    # traffic light, lamps face +Y
    mb.cyl(0, 0, 0, 3.4, 0.07, 0.06, "Metal_Dark")
    mb.box(-0.17, -0.12, 2.5, 0.17, 0.12, 3.5, "Metal_Dark")
    for z, m in ((3.25, "Light_Red"), (3.0, "Light_Amber"), (2.75, "Light_Green")):
        mb.box(-0.09, 0.12, z - 0.09, 0.09, 0.14, z + 0.09, m)
        mb.box(-0.12, 0.12, z + 0.09, 0.12, 0.25, z + 0.11, "Metal_Dark")
    P["traffic"] = mb.mesh("SM_TrafficLight")

    mb = MB()                                                                    # bus shelter, open to +Y
    for x in (-1.9, 1.9):
        for y in (-0.7, 0.6):
            mb.box(x - 0.05, y - 0.05, 0, x + 0.05, y + 0.05, 2.5, "Metal_Grey")
    mb.box(-2.05, -0.85, 2.5, 2.05, 0.9, 2.6, "Metal_Grey")
    mb.box(-1.85, -0.72, 0.2, 1.85, -0.68, 2.4, "Glass")
    for x in (-1.9, 1.9):
        mb.box(x - 0.02, -0.65, 0.2, x + 0.02, 0.05, 2.4, "Glass")
    mb.box(-1.4, -0.65, 0.45, 1.4, -0.3, 0.5, "Wood")
    mb.box(1.0, -0.66, 0.9, 1.85, -0.62, 2.2, "Sign_Cream")
    P["shelter"] = mb.mesh("SM_BusShelter")

    mb = MB()
    mb.box(-0.9, -0.5, 0.15, 0.9, 0.5, 1.2, "Metal_Green")
    mb.box(-0.92, -0.55, 1.2, 0.92, 0.55, 1.28, "Metal_Dark")
    for x in (-0.75, 0.75):
        for y in (-0.4, 0.4):
            mb.cyl(x, y, 0, 0.15, 0.07, 0.07, "Metal_Dark", 6)
    P["dumpster"] = mb.mesh("SM_Dumpster")

    mb = MB()
    mb.box(-1.5, -0.4, 0, 1.5, 0.4, 0.9, "Hedge")
    P["hedge"] = mb.mesh("SM_Hedge_3m")

    tr = random.Random(SEED + 99)
    def tree(h, r, mat):
        mb = MB()
        mb.cyl(0, 0, 0, h, 0.2, 0.13, "Bark", 8)
        mb.blob(0, 0, h + 1.2 * r, 1.9 * r, 1.9 * r, 1.5 * r, mat, 2, 0.1, tr)
        for _ in range(4):
            a = tr.uniform(0, 2 * math.pi)
            mb.blob(math.cos(a) * 1.1 * r, math.sin(a) * 1.1 * r, h + tr.uniform(0.6, 1.6) * r, 1.2 * r, 1.2 * r, 1.0 * r, mat, 1, 0.15, tr)
        return mb

    for i in range(3):                                                           # broadleaf trees
        mat = "Leaves_A" if i != 1 else "Leaves_B"
        P["tree%d" % i] = tree(2.4 + i * 0.4, 1.0, mat).mesh("SM_Tree_%d" % i)
        # street trees: canopy lifted clear of the shop awnings and kept off the facades
        P["stree%d" % i] = tree(4.0 + i * 0.25, 0.78, mat).mesh("SM_StreetTree_%d" % i)
    mb = MB()                                                                    # conifer
    mb.cyl(0, 0, 0, 1.2, 0.18, 0.14, "Bark", 8)
    for z0, r0, hh in ((1.0, 1.9, 2.6), (2.6, 1.5, 2.3), (4.0, 1.0, 2.0)):
        mb.cyl(0, 0, z0, z0 + hh, r0, 0.0, "Leaves_Pine", 10)
    P["pine"] = mb.mesh("SM_Tree_Pine")
    return P


_parts_cache = {}


def mesh_parts(me):
    """Local boxes a prop mesh occupies: one for the whole thing, or trunk + canopy for trees (so a bench may stand
    under a canopy but not in a trunk)."""
    if me.name in _parts_cache:
        return _parts_cache[me.name]
    groups = {}
    for p in me.polygons:
        leafy = me.materials[p.material_index].name.startswith("M_Leaves")
        groups.setdefault(leafy, set()).update(p.vertices)
    parts = []
    for vs in groups.values():
        co = [me.vertices[i].co for i in vs]
        parts.append((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co),
                      max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
    _parts_cache[me.name] = parts
    return parts


def check_overlaps():
    """Exact test: every pair of buildings / props / trees whose meshes intersect or sit one inside the other."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()              # world matrices of freshly made objects
    objs = [o for c in ("Buildings", "Props", "Vegetation") for o in coll(c).objects if o.type == "MESH"]
    info = []
    for o in objs:
        mw = o.matrix_world
        vs = [mw @ v.co for v in o.data.vertices]
        lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
        hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
        info.append((o, vs, lo, hi))
    trees = {}
    bad = []

    def inside(bvh, p):
        """A point is inside a closed mesh if rays out of it in several directions all leave through a face."""
        for d in (Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, -1, 0))):
            loc, nrm, idx, dist = bvh.ray_cast(p, d)
            if loc is None or nrm.dot(d) <= 0:
                return False
        return True
    for i in range(len(info)):
        a, va, la, ha = info[i]
        for j in range(i + 1, len(info)):
            b, vb, lb, hb = info[j]
            if any(la[k] > hb[k] - 0.001 or lb[k] > ha[k] - 0.001 for k in range(3)):
                continue
            for o, vs in ((a, va), (b, vb)):
                if o.name not in trees:
                    trees[o.name] = BVHTree.FromPolygons(vs, [tuple(p.vertices) for p in o.data.polygons])
            if trees[a.name].overlap(trees[b.name]):
                bad.append((a.name, b.name, "intersect"))
            elif inside(trees[b.name], (la + ha) / 2) or inside(trees[a.name], (lb + hb) / 2):
                bad.append((a.name, b.name, "inside"))
    for a, b, why in bad:
        print("  OVERLAP %s / %s (%s)" % (a, b, why))
    print("OVERLAP CHECK: %d problem(s) among %d objects" % (len(bad), len(objs)))
    return bad


# ----------------------------------------------------------------------------------------------------------------------
def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backups
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    for n in ("Ground", "Roads", "Markings", "Buildings", "Props", "Vegetation", "Collision", "Markers"):
        coll(n)
    P = prop_meshes()
    counts = {"buildings": 0, "props": 0, "trees": 0}

    counts["dropped"] = 0
    RES = []                                     # occupied world boxes: (x0, y0, z0, x1, y1, z1, owner)

    def world_boxes(parts, loc, ang, scale=(1, 1, 1)):
        c, s = math.cos(ang), math.sin(ang)
        out = []
        for x0, y0, z0, x1, y1, z1 in parts:
            xs, ys = [], []
            for x in (x0 * scale[0], x1 * scale[0]):
                for y in (y0 * scale[1], y1 * scale[1]):
                    xs.append(loc.x + c * x - s * y)
                    ys.append(loc.y + s * x + c * y)
            out.append((min(xs), min(ys), loc.z + z0 * scale[2], max(xs), max(ys), loc.z + z1 * scale[2]))
        return out

    def hits(boxes, eps=0.01):
        for b in boxes:
            for r in RES:
                if (b[0] < r[3] - eps and r[0] < b[3] - eps and b[1] < r[4] - eps and r[1] < b[4] - eps
                        and b[2] < r[5] - eps and r[2] < b[5] - eps):
                    return r[6]
        return None

    def reserve(boxes, owner):
        RES.extend(b + (owner,) for b in boxes)

    def reserve_rect(u0, u1, v0, v1, z0, z1, owner):
        a, b = G(u0, v0, z0), G(u1, v1, z1)
        RES.append((min(a.x, b.x), min(a.y, b.y), z0, max(a.x, b.x), max(a.y, b.y), z1, owner))

    def prop(key, u, v, face=(0, 1), z=PAVE_TOP, collection="Props", scale=(1, 1, 1), nudge=3.0):
        """Places a prop where it fits: if its spot is taken it slides along the street (up to `nudge` m), else it is left out."""
        parts = mesh_parts(P[key])
        ang = face_angle(*face)
        along_u = face[1] != 0
        for k in range(int(nudge / 0.5) * 2 + 1):
            off = ((k + 1) // 2) * 0.5 * (1 if k % 2 else -1)
            uu, vv = (u + off, v) if along_u else (u, v + off)
            boxes = world_boxes(parts, G(uu, vv, z), ang, scale)
            if not hits(boxes):
                break
        else:
            counts["dropped"] += 1
            print("  left out %s at U %.1f V %.1f (blocked by %s)" % (key, u, v, hits(world_boxes(parts, G(u, v, z), ang, scale))))
            return None
        name = "%s_%03d" % (P[key].name, counts["props"] + counts["trees"])
        o = place(P[key], name, collection, G(uu, vv, z), ang)
        o.scale = scale
        reserve(boxes, name)
        counts["trees" if collection == "Vegetation" else "props"] += 1
        return o

    # ---- ground, roads, pavements ----
    ground, roads, pave, marks = Flat(), Flat(), Flat(), Flat()
    ground.rect(-EDGE_U, EDGE_U, -EDGE_V, EDGE_V, -0.3, -0.04, "Ground")       # under the shop floor (z 0) and the map ground (-2 cm)
    A = lambda u0, u1, v0, v1: roads.rect(u0, u1, v0, v1, -0.05, ROAD_TOP, "Asphalt")
    S = lambda u0, u1, v0, v1, mat="Pavement", top=PAVE_TOP: pave.rect(u0, u1, v0, v1, 0.0, top, mat)
    inner_u = XU - CW2 - CS            # 36: inner blocks end here
    cross_in, cross_out = XU - CW2, XU + CW2   # 39, 47
    outer_u = cross_out + CS           # 50
    back_in, back_out = BV - BW2, BV + BW2     # 43.5, 50.5

    A(-HALF_U, HALF_U, -RW2, RW2)                       # main street; the game's backdrop carries it on past the walls
    for su in (-1, 1):
        for sv in (-1, 1):
            A(su * cross_in, su * cross_out, sv * RW2, sv * back_out)             # cross streets
        for sv in (-1, 1):
            S(su * cross_out, su * HALF_U, sv * RW2, sv * KERB)                   # main street pavements, outer
            S(su * inner_u, su * cross_in, sv * KERB, sv * (back_in - BS))        # cross street, inner side
            S(su * cross_out, su * outer_u, sv * KERB, sv * back_out)            # cross street, outer side
    for sv in (-1, 1):
        S(-cross_in, cross_in, sv * RW2, sv * KERB)                              # main street pavement, middle
        A(-cross_in, cross_in, sv * back_in, sv * back_out)                      # back streets
        S(-cross_in, cross_in, sv * (back_in - BS), sv * back_in)                # back street, inner side
        S(-outer_u, outer_u, sv * back_out, sv * (back_out + BS))                # back street, outer side
        # block interiors and outskirts
        if sv > 0:                                                               # the block round the store lot
            S(-inner_u, -7.5, KERB, back_in - BS, "Yard", 0.13)
            S(7.5, inner_u, KERB, back_in - BS, "Yard", 0.13)
            S(-7.5, 7.5, LOT_BACK, back_in - BS, "Yard", 0.13)
        else:
            S(-inner_u, inner_u, sv * KERB, sv * (back_in - BS), "Yard", 0.13)
        S(-EDGE_U, EDGE_U, sv * (back_out + BS), sv * EDGE_V, "Grass", 0.13)
        for su in (-1, 1):
            S(su * outer_u, su * EDGE_U, sv * KERB, sv * (back_out + BS), "Grass", 0.13)

    # store lot: a plain slab, nothing on it
    pave.rect(-7.5, 7.5, KERB, LOT_BACK, -0.1, -0.015, "Concrete")            # just under the shop floor (z 0)
    m = bpy.data.objects.new("STORE_LOT", None)
    m.empty_display_type = "CUBE"
    m.location = G(0, (KERB + LOT_BACK) / 2, 2.0)
    m.scale = ((LOT_BACK - KERB) / 2, 7.5, 2.0)
    coll("Markers").objects.link(m)

    # markings
    W = lambda u0, u1, v0, v1, mat: marks.rect(u0, u1, v0, v1, ROAD_TOP, ROAD_TOP + 0.006, mat)
    CROSS_U = -5.0          # the game's crosswalk (ATSSRoad::GetCrosswalkDistance: road length / 2 - 5 m)
    u = -HALF_U + 2.0
    while u < HALF_U - 3.0:                                                      # centre dashes, 7 m rhythm
        if abs(abs(u + 1.5) - XU) > CW2 + 3.5 and abs(u + 1.5 - CROSS_U) > 3.2:
            W(u, u + 3.0, -0.08, 0.08, "Paint_Yellow")
        u += 7.0
    vv = -RW2 + 0.35                                                             # the game's crosswalk by the store
    while vv < RW2 - 0.3:
        W(CROSS_U - 1.6, CROSS_U + 1.6, vv, vv + 0.45, "Paint_White")
        vv += 0.85
    for su in (-1, 1):
        zu = su * (cross_in - 2.4)                                               # zebra crossings before each junction
        vv = -RW2 + 0.35
        while vv < RW2 - 0.3:
            W(zu - 1.6, zu + 1.6, vv, vv + 0.45, "Paint_White")
            vv += 0.85
        for sv in (-1, 1):                                                       # cross street dashes and stop lines
            v = sv * (RW2 + 4.0)
            while abs(v) < back_out - 3.0:
                W(su * XU - 0.08, su * XU + 0.08, v, v + sv * 3.0, "Paint_Yellow")
                v += sv * 7.0
            lane = (su * cross_in, su * XU) if sv > 0 else (su * XU, su * cross_out)
            W(lane[0], lane[1], sv * (RW2 + 1.2), sv * (RW2 + 1.5), "Paint_White")
    for sv in (-1, 1):
        u = -cross_in + 4.0
        while u < cross_in - 4.0:
            W(u, u + 3.0, sv * BV - 0.08, sv * BV + 0.08, "Paint_Yellow")
            u += 7.0

    # parking lot behind the far row (across the street from the store)
    pv0, pv1 = -(back_in - BS), -30.0
    pave.rect(-12.0, 13.0, pv0, pv1, 0.0, 0.15, "Asphalt")
    u = -12.0 + 0.3
    while u < 13.0 - 0.2:
        marks.rect(u - 0.06, u + 0.06, pv1 - 0.2, pv1 - 5.2, 0.15, 0.156, "Paint_White")
        u += 2.6
    marks.rect(-12.0 + 0.3, 13.0 - 0.3, pv1 - 5.2, pv1 - 5.32, 0.15, 0.156, "Paint_White")

    # park behind the store
    p0, p1, q0, q1 = -13.0, 13.0, LOT_BACK + 0.6, back_in - BS
    PV = (q0 + q1) / 2                 # the park's middle: fountain and cross path
    pave.rect(p0, p1, q0, q1, 0.0, 0.16, "Grass")
    pave.rect(-1.1, 1.1, q0, q1, 0.0, 0.17, "Concrete")
    pave.rect(p0, p1, PV - 0.9, PV + 0.9, 0.0, 0.17, "Concrete")

    place(ground.mb.mesh("SM_Ground"), "SM_Ground", "Ground", (0, 0, 0))
    place(roads.mb.mesh("SM_Roads"), "SM_Roads", "Roads", (0, 0, 0))
    place(pave.mb.mesh("SM_Pavements"), "SM_Pavements", "Roads", (0, 0, 0))
    place(marks.mb.mesh("SM_RoadMarkings"), "SM_RoadMarkings", "Markings", (0, 0, 0))

    # fountain
    mb = MB()
    mb.cyl(0, 0, 0, 0.55, 2.4, 2.4, "Stone", 24)
    mb.cyl(0, 0, 0.55, 0.62, 2.15, 2.15, "Water", 24)
    mb.cyl(0, 0, 0.55, 1.4, 0.25, 0.2, "Stone", 12)
    mb.cyl(0, 0, 1.4, 1.6, 0.9, 1.0, "Stone", 16)
    mb.cyl(0, 0, 1.6, 2.1, 0.12, 0.08, "Stone", 10)
    place(mb.mesh("SM_Fountain"), "SM_Fountain", "Props", G(0, PV, 0.17))
    reserve_rect(-2.45, 2.45, PV - 2.45, PV + 2.45, 0.0, 2.3, "SM_Fountain")
    reserve_rect(-7.5, 7.5, KERB, LOT_BACK, 0.0, 15.0, "STORE_LOT")             # the store and its stockroom go here
    reserve_rect(-2.0, 2.0, RW2 + 0.3, KERB, 0.0, 4.0, "store door")           # keep the entrance clear
    for sv in (-1, 1):
        reserve_rect(-6.8, -3.2, sv * RW2, sv * (KERB - 0.3), 0.0, 2.2, "crosswalk")     # where people step on and off it
        for bu in (-13.5, 3.0, 20.0):                                            # the game's litter bins (ATSSRoad::GetBinTransforms)
            reserve_rect(bu - 0.5, bu + 0.5, sv * (RW2 + 0.0), sv * (RW2 + 0.85), 0.0, 1.3, "game bin")

    # ---- buildings ----
    def put_building(kind, u, v, face, w, d, floors, cover=0.0):
        w -= 0.01                                # 1 cm between terraced buildings: no touching or coplanar walls
        if kind == "house":
            mb, h, parts = house(w, d, floors, rng)
        else:
            mb, h, parts = town_building(w, d, floors, kind, rng, cover)
        name = "SM_Bld_%s_%02d" % (kind.capitalize(), counts["buildings"])
        loc, ang = G(u, v, PAVE_TOP if kind != "house" else 0.13), face_angle(*face)
        boxes = world_boxes(parts, loc, ang)
        clash = hits(boxes)
        if clash:
            print("  WARNING building %s overlaps %s" % (name, clash))
        reserve(boxes, name)
        o = place(mb.mesh(name), name, "Buildings", loc, ang)
        ucx(o, -w / 2, -d, 0, w / 2, 0.0 if kind != "house" else 0.0, h)
        counts["buildings"] += 1
        return o

    ZONES = {  # width range, gap range, floors, kind weights, depth
        "main": ((7.0, 11.0), (0.0, 0.0), (2, 4), (("shop", 1.0),)),
        "mixed": ((8.0, 12.0), (0.0, 1.5), (2, 3), (("flats", 0.6), ("shop", 0.4))),
        "edge": ((7.5, 11.0), (0.0, 2.0), (2, 3), (("shop", 0.5), ("flats", 0.5))),
        "house": ((7.0, 9.5), (2.0, 3.5), (1, 2), (("house", 1.0),)),
    }

    def fill(axis, line, a, b, face, zone, depth, setback=0.0):
        (w0, w1), (g0, g1), (f0, f1), kinds = ZONES[zone]
        pos = a
        row = []                                                     # (centre, width, kind, floors, gap after)
        while b - pos >= w0:
            w = rng.uniform(w0, w1)
            if b - pos - w < w0 + g1:
                w = b - pos if b - pos <= w1 + 2.0 else w
            kind = rng.choices([k for k, _ in kinds], [p for _, p in kinds])[0]
            gap = rng.uniform(g0, g1)
            row.append([pos + w / 2, w, kind, rng.randint(f0, f1), gap])
            pos += w + gap
        hgt = [town_height(k, f) if k != "house" else 0.0 for _, _, k, f, _ in row]
        fu, fv = face
        for i, (c, w, kind, floors, gap) in enumerate(row):
            # a neighbour closer than 25 cm counts as touching (side-window frames stick out 8 cm)
            cover = max(hgt[i - 1] if i > 0 and row[i - 1][4] < 0.25 else 0.0,
                        hgt[i + 1] if i + 1 < len(row) and gap < 0.25 else 0.0)
            if axis == "U":
                put_building(kind, c, line - fv * setback, face, w, depth, floors, cover)
                if kind == "house":
                    front_yard(c, line, face, w, setback, "U")
            else:
                put_building(kind, line - fu * setback, c, face, w, depth, floors, cover)
                if kind == "house":
                    front_yard(c, line, face, w, setback, "V")

    def front_yard(c, line, face, w, setback, axis):
        """Hedges either side of a path from the pavement to the house."""
        fu, fv = face
        for side in (-1, 1):
            off = c + side * (w / 4 + 0.6)
            sc = ((w / 2 - 1.2) / 3.0, 1.0, 1.0)
            if axis == "U":
                prop("hedge", off, line - fv * 0.45, face, 0.13, scale=sc, nudge=0.0)
            else:
                prop("hedge", line - fu * 0.45, off, face, 0.13, scale=sc, nudge=0.0)
        if axis == "U":
            p = Flat(); p.rect(c - 0.6, c + 0.6, line, line - fv * setback, 0.13, 0.15, "Concrete")
        else:
            p = Flat(); p.rect(line, line - fu * setback, c - 0.6, c + 0.6, 0.13, 0.15, "Concrete")
        place(p.mb.mesh("SM_Path"), "SM_Path_%03d" % counts["props"], "Roads", (0, 0, 0))

    F = KERB + 0.2                     # building line on the main street (8.0)
    # main street, shop side (store lot between -7.5 and 7.5), facing the road (-V)
    fill("U", F, -35.8, -7.6, (0, -1), "main", 12.0)
    fill("U", F, 7.6, 35.8, (0, -1), "main", 12.0)
    # main street, far side, facing +V
    fill("U", -F, -35.8, 35.8, (0, 1), "main", 12.0)
    # back rows, facing the back streets (park on the shop side, car park on the far side)
    bf = back_in - BS - 0.2
    fill("U", bf, -35.8, -13.8, (0, 1), "mixed", 10.0)
    fill("U", bf, 13.8, 35.8, (0, 1), "mixed", 10.0)
    fill("U", -bf, -35.8, -12.8, (0, -1), "mixed", 10.0)
    fill("U", -bf, 13.8, 35.8, (0, -1), "mixed", 10.0)
    # infill facing the cross streets, between the rows
    for su in (-1, 1):
        for sv in (-1, 1):
            put_building("flats", su * (inner_u - 0.2), sv * 25.15, (su, 0), 8.0, 9.0, rng.randint(2, 3))
    # beyond the cross streets
    for su in (-1, 1):
        a, b = sorted((su * (outer_u + 0.5), su * (HALF_U - 0.5)))
        for sv in (-1, 1):
            fill("U", sv * F, a, b, (0, -sv), "edge", 11.0)
            va, vb = sorted((sv * 21.0, sv * (back_out - 0.5)))
            fill("V", su * outer_u, va, vb, (-su, 0), "house", 8.5, 2.5)
    # beyond the back streets: houses
    for sv in (-1, 1):
        fill("U", sv * (back_out + BS), -outer_u + 0.5, outer_u - 0.5, (0, -sv), "house", 7.5, 2.5)

    # ---- street furniture and trees ----
    def junction(u):
        return abs(abs(u) - XU) < CW2 + CS + 2.5
    prop("shelter", -18.0, -(RW2 + 1.0), (0, 1), nudge=0.0)                    # at the kerb, clear of the awnings
    u = -HALF_U
    i = 0
    while u < HALF_U - 1.0:
        for sv in (-1, 1):
            if junction(u):
                continue
            if not (sv > 0 and abs(u) < 4.0):
                prop("stree%d" % (i % 3), u, sv * (RW2 + 0.75), (0, 1), PAVE_TOP, "Vegetation", nudge=1.5)
            lu = u + 6.5
            if not junction(lu) and abs(lu) < HALF_U - 1:
                prop("lamp", lu, sv * (RW2 + 0.45), (0, -sv))
                if i % 2 == 0:
                    prop("bench", lu + 2.0, sv * (KERB - 0.6), (0, -sv))
                    prop("bin", lu - 1.2, sv * (RW2 + 0.6), (0, -sv))
        u += 13.0
        i += 1
    for su in (-1, 1):                                                           # traffic lights at the junctions
        for sv in (-1, 1):
            prop("traffic", su * (cross_in - 0.4), sv * (RW2 + 0.4), (-su, 0))
            prop("traffic", su * (cross_out + 0.4), sv * (RW2 + 0.4), (0, -sv) if sv > 0 else (0, 1))
        prop("hydrant", su * 20.0, RW2 + 0.5, (0, -1))
        prop("hydrant", su * 27.0, -(RW2 + 0.5), (0, 1))
        for sv in (-1, 1):                                                       # trees along the cross streets
            for v in (14.0, 30.0):
                prop("tree%d" % ((v > 20) + (su > 0)), su * (cross_out + 0.8), sv * v, (1, 0), PAVE_TOP, "Vegetation")
                prop("lamp", su * (cross_in - 0.45), sv * (v + 6.0), (su, 0))
    # back streets: lamps
    for sv in (-1, 1):
        for u in (-28.0, -14.0, 14.0, 28.0):
            prop("lamp", u, sv * (back_in - 0.45), (0, sv))
    # park
    for su in (-1, 1):
        for v in (q0 + 2.3, q1 - 2.5):
            prop("tree%d" % (int(v) % 3), su * 7.0, v, (0, 1), 0.16, "Vegetation")
        for v in (PV - 1.6, PV + 1.6):
            prop("bench", su * 5.5, v, (0, -1 if v > PV else 1), 0.17)
        prop("lamp", su * 1.6, PV - 2.9, (-su, 0), 0.17, nudge=0.0)             # beside the path, clear of the fountain
        prop("bin", su * 4.0, PV + 1.75, (0, -1), 0.17, nudge=0.0)              # beside the benches
        for v in (q0 + 1.8, PV, q1 - 1.8):                                       # side hedges
            prop("hedge", su * 12.6, v, (1, 0), 0.16)
    for u in (-10.5, -7.5, -4.5, 4.5, 7.5, 10.5):                                # back hedge, gap for the path
        prop("hedge", u, q1 - 0.5, (0, 1), 0.16)
    # yards: dumpsters behind the rows
    for sv in (-1, 1):
        for u in (-23.0, -16.0, 16.0, 23.0):                                     # yard between the rows
            prop("dumpster", u, sv * 24.0, (0, -sv), 0.13)
    # outskirts: scattered trees
    tr = random.Random(SEED + 7)
    for _ in range(40):
        su, sv = tr.choice((-1, 1)), tr.choice((-1, 1))
        if tr.random() < 0.5:
            u, v = su * tr.uniform(outer_u + 3, EDGE_U - 1), sv * tr.uniform(back_out + BS + 1, EDGE_V - 1)
        else:
            u, v = su * tr.uniform(outer_u + 13, EDGE_U - 2), sv * tr.uniform(41, back_out + BS - 1)
        prop(tr.choice(["tree0", "tree1", "tree2", "pine", "pine"]), u, v, (0, 1), 0.13, "Vegetation")
    for sv in (-1, 1):                                                           # behind the houses
        u = -outer_u + 2.0
        while u < outer_u:
            prop(tr.choice(["pine", "tree1", "tree0"]), u + tr.uniform(-1, 1), sv * tr.uniform(66.0, 67.4), (0, 1), 0.13, "Vegetation")
            u += tr.uniform(5.0, 8.0)

    coll("Collision").hide_render = True
    print("TSS town: %d buildings, %d props, %d trees, %d left out for lack of room (seed %d)"
          % (counts["buildings"], counts["props"], counts["trees"], counts["dropped"], SEED))
    return counts


# ----------------------------------------------------------------------------------------------------------------------
def look(cam, at):
    d = Vector(at) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def setup_preview():
    sc = bpy.context.scene
    world = bpy.data.worlds.new("TSS_Sky")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.45, 0.6, 0.85, 1.0)
    bg.inputs[1].default_value = 0.8
    sc.world = world
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 4.0
    sun.angle = math.radians(2.0)
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_euler = (math.radians(50), math.radians(10), math.radians(140))
    coll("Markers").objects.link(so)
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.image_settings.file_format = "PNG"
    cd = bpy.data.cameras.new("PreviewCam")
    cd.lens = 28
    cd.clip_end = 600
    cam = bpy.data.objects.new("PreviewCam", cd)
    coll("Markers").objects.link(cam)
    sc.camera = cam
    return cam


SHOTS = [  # name, eye (U, V, Z), target (U, V, Z), lens
    ("01_overview", (-95, -80, 85), (0, 0, 0), 30),
    ("02_from_store_door", (0, 6.5, 1.7), (-6, -14, 4), 24),
    ("03_main_street", (-34, 2.0, 2.2), (20, 1.0, 3.5), 28),
    ("04_store_lot", (-18, -6, 3.0), (2, 14, 2.0), 26),
    ("05_park", (-2.5, 25.6, 1.8), (6, 36, 1.5), 24),
    ("06_houses", (-24, 49, 1.8), (-6, 57, 3.0), 26),
    ("07_top_down", (0, 0, 220), (0, 0.01, 0), 40),
]


def render(cam):
    d = os.path.join(OUT, "previews")
    os.makedirs(d, exist_ok=True)
    sc = bpy.context.scene
    for name, eye, at, lens in SHOTS:
        cam.location = G(*eye)
        look(cam, G(*at))
        cam.data.lens = lens
        sc.render.filepath = os.path.join(d, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("rendered", sc.render.filepath)


def export():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "TSS_Town.blend"), relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "TSS_Town.fbx"), use_selection=False,
                             object_types={"MESH", "EMPTY"}, mesh_smooth_type="FACE", apply_unit_scale=True,
                             path_mode="RELATIVE")
    try:
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "TSS_Town.glb"), export_format="GLB",
                                  export_image_format="JPEG")
    except Exception as e:
        print("glTF export skipped:", e)


def export_unreal():
    """One FBX per unique mesh (pivot at its object's origin, with its UCX_ collision) + a manifest of where each copy goes.
    Scripts/import_town.py reads these. Blender (x, y, z) m -> Unreal (x, -y, z) * 100 cm; Blender yaw -> Unreal -yaw."""
    import json
    d = os.path.join(OUT, "Unreal")
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.endswith(".fbx"):
            os.remove(os.path.join(d, f))
    clean = lambda n: n.replace(".", "_")
    objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("UCX_")]
    by_mesh = {}
    for o in objs:
        by_mesh.setdefault(o.data, []).append(o)
    actors = []
    for me, users in by_mesh.items():
        name = clean(me.name)
        first = users[0]
        col = bpy.data.objects.get("UCX_%s_00" % first.name)
        tmp = None
        if col is None and name.startswith("SM_Tree"):               # trees: only the trunk blocks
            mb = MB()
            mb.box(-0.22, -0.22, 0, 0.22, 0.22, 3.0, "Collision")
            tmp = col = bpy.data.objects.new("UCX_%s_00" % name, mb.mesh("UCX_" + name))
            coll("Collision").objects.link(tmp)
        saved = [(o, o.name, o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in (first, col) if o]
        first.name = name
        if col:
            col.name = "UCX_%s_00" % name
        for o, *_ in saved:
            o.location, o.rotation_euler, o.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
        bpy.ops.object.select_all(action="DESELECT")
        for o, *_ in saved:
            o.hide_set(False)
            o.select_set(True)
        bpy.context.view_layer.objects.active = first
        bpy.ops.export_scene.fbx(filepath=os.path.join(d, name + ".fbx"), use_selection=True, object_types={"MESH"},
                                 mesh_smooth_type="FACE", apply_unit_scale=True, bake_space_transform=False,
                                 path_mode="STRIP", embed_textures=False)
        for o, n, l, r, sc in saved:
            o.location, o.rotation_euler, o.scale = l, r, sc
            o.name = n
        if tmp:
            bpy.data.objects.remove(tmp)
        for o in users:
            folder = o.users_collection[0].name if o.users_collection else "Town"
            actors.append({"mesh": name, "label": clean(o.name), "folder": folder,
                           "loc": [o.location.x * 100, -o.location.y * 100, o.location.z * 100],
                           "yaw": -math.degrees(o.rotation_euler.z), "scale": list(o.scale)})
    mats = {}
    for n, (c, r, mt, e) in MATS.items():
        if n == "Collision":
            continue
        mats["M_" + n] = {"color": list(c), "rough": r, "metal": mt, "emit": e,
                          "tex": n if n in TEXTURES else None}
    lot = bpy.data.objects["STORE_LOT"]
    with open(os.path.join(d, "town_manifest.json"), "w") as f:
        json.dump({"materials": mats, "meshes": sorted({a["mesh"] for a in actors}), "actors": actors,
                   "store_lot": [lot.location.x * 100, -lot.location.y * 100, 0]}, f, indent=1)
    print("unreal export: %d meshes, %d actors" % (len(by_mesh), len(actors)))


if __name__ == "__main__":
    build()
    check_overlaps()
    cam = setup_preview()
    export()
    export_unreal()
    if RENDER:
        render(cam)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "TSS_Town.blend"))
