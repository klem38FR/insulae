# Insulae - génération des sprites isométriques (Blender 5.x, Cycles)
# Usage dans Blender :  exec(open(r"...\insulae_blender.py", encoding="utf-8").read()); render_all()
# Chaque sprite : 256 x 320 px, fond transparent, 80 px par unité, origine (0,0,0) = centre du dessus de la case,
# projetée au pixel (128, 217.6). Une case hexagonale a un rayon de 1 unité.
import bpy, bmesh, math, os, random, json, time
from mathutils import Vector, Euler

OUT = os.path.join(os.path.expanduser("~"), "Documents", "Insulae_blender", "renders")
SQ3 = math.sqrt(3)
TH = math.asin(0.6)          # élévation de la caméra : le sol est écrasé à 60 % comme dans le jeu
RES = (256, 320)
PPU = 80                      # pixels par unité
TARGET_Z = 0.9
ANCHOR = (RES[0] / 2, RES[1] / 2 + TARGET_Z * math.cos(TH) * PPU)
SC = None
MATS = {}

def hexcol(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1,)

def mat(col, rough=0.85, emit=0.0, metal=0.0):
    key = (col, rough, emit, metal)
    if key in MATS and MATS[key].name in bpy.data.materials:
        return MATS[key]
    m = bpy.data.materials.new("ins_" + col.strip('#'))
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF") or next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None:
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = hexcol(col)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = hexcol(col)
        b.inputs["Emission Strength"].default_value = emit
    MATS[key] = m
    return m

# ---------------------------------------------------------------- scène
def setup():
    global SC
    SC = bpy.data.scenes.get("Insulae") or bpy.data.scenes.new("Insulae")
    try:
        bpy.context.window.scene = SC
    except Exception:
        pass
    for o in list(SC.collection.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    r = SC.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = RES
    r.resolution_percentage = 100
    r.film_transparent = True
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGBA'
    SC.cycles.samples = 48
    SC.cycles.use_denoising = True
    SC.cycles.max_bounces = 4
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try:
                prefs.compute_device_type = t
                prefs.get_devices()
                if any(d.type == t for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = True
                    SC.cycles.device = 'GPU'
                    break
            except Exception:
                pass
    except Exception:
        pass
    SC.view_settings.view_transform = 'Standard'
    SC.view_settings.look = 'None'
    if not SC.world:
        SC.world = bpy.data.worlds.new("InsWorld")
    w = SC.world
    try: w.use_nodes = True
    except Exception: pass
    nt = w.node_tree
    bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None)
    if bg is None:
        bg = nt.nodes.new("ShaderNodeBackground")
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_WORLD'), None) or nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[0].default_value = hexcol('#bcd6e0')
    bg.inputs[1].default_value = 0.9
    # caméra orthographique
    cd = bpy.data.cameras.new("InsCam")
    cd.type = 'ORTHO'
    cd.ortho_scale = RES[0] / PPU
    cd.sensor_fit = 'HORIZONTAL'
    cam = bpy.data.objects.new("InsCam", cd)
    SC.collection.objects.link(cam)
    d = Vector((0, -math.cos(TH), math.sin(TH)))
    cam.location = Vector((0, 0, TARGET_Z)) + d * 30
    cam.rotation_euler = Euler((math.pi / 2 - TH, 0, 0))
    cd.clip_end = 100
    SC.camera = cam
    # soleil
    ld = bpy.data.lights.new("InsSun", 'SUN')
    ld.energy = 3.2
    ld.angle = math.radians(6)
    ld.color = (1.0, 0.96, 0.88)
    sun = bpy.data.objects.new("InsSun", ld)
    SC.collection.objects.link(sun)
    sun.rotation_euler = Vector((0.55, 0.45, -1)).to_track_quat('-Z', 'Y').to_euler()
    # attrape-ombres
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6)
    me = bpy.data.meshes.new("InsCatcher")
    bm.to_mesh(me); bm.free()
    ca = bpy.data.objects.new("InsCatcher", me)
    SC.collection.objects.link(ca)
    ca.is_shadow_catcher = True
    return SC

def clear():
    for o in list(SC.collection.objects):
        if not o.name.startswith("Ins"):
            bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)

def link(bm, m, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), name="p"):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    SC.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    return ob

# ---------------------------------------------------------------- primitives
def box(sx, sy, sz, x, y, z, m, rz=0, rx=0, ry=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co.z += 0.5
    return link(bm, m, (x, y, z), (rx, ry, rz), (sx, sy, sz))

def cyl(r, h, x, y, z, m, seg=12, r2=None, rx=0, ry=0, rz=0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    for v in bm.verts: v.co.z += h / 2
    return link(bm, m, (x, y, z), (rx, ry, rz))

def cone(r, h, x, y, z, m, seg=8, rz=0):
    return cyl(r, h, x, y, z, m, seg, 0.0, rz=rz)

def ball(r, x, y, z, m, sx=1, sy=1, sz=1, sub=1, jitter=0.0, seed=0):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    if jitter:
        rg = random.Random(seed)
        for v in bm.verts:
            v.co *= 1 + rg.uniform(-jitter, jitter)
    return link(bm, m, (x, y, z), (0, 0, 0), (sx, sy, sz))

def poly(verts, faces, m, loc=(0, 0, 0), rz=0):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return link(bm, m, loc, (0, 0, rz))

def roof(L, W, H, x, y, z, m, rz=0, o=0.06):
    a, b = L / 2 + o, W / 2 + o
    v = [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0), (-a, 0, H), (a, 0, H)]
    f = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    return poly(v, f, m, (x, y, z), rz)

def pyramid(L, W, H, x, y, z, m, rz=0):
    a, b = L / 2, W / 2
    v = [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0), (0, 0, H)]
    return poly(v, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 3, 2, 1)], m, (x, y, z), rz)

def rot2(x, y, a):
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c

def house(x, y, L, W, H, wall, rf, rh=None, rz=0, chimney=None):
    box(L, W, H, x, y, 0, mat(wall), rz)
    roof(L, W, rh or W * 0.7, x, y, H, mat(rf), rz)
    # porte et fenêtres sur la face avant (-y local)
    fx, fy = rot2(0, -W / 2 - 0.005, rz)
    box(L * 0.18, 0.02, H * 0.55, x + fx, y + fy, 0, mat('#4a2e1a'), rz)
    for s in (-1, 1):
        wx, wy = rot2(s * L * 0.3, -W / 2 - 0.005, rz)
        box(L * 0.12, 0.02, H * 0.22, x + wx, y + wy, H * 0.45, mat('#f2c76b', 0.4, 0.6), rz)
    if chimney:
        cx, cy = rot2(L * 0.28, W * 0.15, rz)
        box(0.09, 0.09, H * 0.9, x + cx, y + cy, H * 0.8, mat(chimney), rz)

def hexprism(top_z, depth, mtop, mside, r=0.98, layer=0.07):
    vs = [(r * math.cos(math.radians(90 + 60 * k)), r * math.sin(math.radians(90 + 60 * k))) for k in range(6)]
    def ring(z, rr=1.0): return [(x * rr, y * rr, z) for x, y in vs]
    v = ring(top_z) + ring(top_z - layer) + ring(top_z - layer) + ring(top_z - depth)
    f_top = [(0, 1, 2, 3, 4, 5)]
    f_s1 = [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)]
    poly(v[:12], f_top + f_s1 + [(11, 10, 9, 8, 7, 6)], mtop)
    v2 = ring(top_z - layer) + ring(top_z - depth)
    f2 = [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)] + [(11, 10, 9, 8, 7, 6), (0, 1, 2, 3, 4, 5)]
    poly(v2, f2, mside)

def person(x, y, body, scale=1.0, hat=None, tool=None, skin='#e0b48c', rz=0, shield=None):
    s = scale
    cyl(0.07 * s, 0.2 * s, x, y, 0, mat('#4a3a2a'), 8, 0.06 * s)              # jambes
    cyl(0.085 * s, 0.22 * s, x, y, 0.2 * s, mat(body), 8, 0.065 * s)          # torse
    ball(0.065 * s, x, y, 0.49 * s, mat(skin), sub=1)
    if hat == 'helm':
        cyl(0.07 * s, 0.06 * s, x, y, 0.5 * s, mat('#9aa0a6', 0.35, 0, 0.8), 8, 0.03 * s)
    elif hat == 'straw':
        cyl(0.12 * s, 0.02 * s, x, y, 0.52 * s, mat('#d8b860'), 10); cone(0.06 * s, 0.06 * s, x, y, 0.53 * s, mat('#d8b860'))
    elif hat == 'hood':
        cone(0.08 * s, 0.14 * s, x, y, 0.47 * s, mat(body))
    if tool == 'spear':
        cyl(0.012 * s, 0.75 * s, x + 0.1 * s, y, 0.05 * s, mat('#7a5534'), 6); cone(0.025 * s, 0.08 * s, x + 0.1 * s, y, 0.8 * s, mat('#c8ccd0', 0.3, 0, 0.9), 6)
    elif tool == 'fork':
        cyl(0.012 * s, 0.6 * s, x + 0.1 * s, y, 0.05 * s, mat('#7a5534'), 6); box(0.08 * s, 0.01 * s, 0.08 * s, x + 0.1 * s, y, 0.64 * s, mat('#8a8f94', 0.4, 0, 0.7))
    elif tool == 'axe':
        cyl(0.012 * s, 0.4 * s, x + 0.1 * s, y, 0.15 * s, mat('#7a5534'), 6); box(0.08 * s, 0.015 * s, 0.07 * s, x + 0.13 * s, y, 0.48 * s, mat('#8a8f94', 0.4, 0, 0.7))
    if shield:
        cyl(0.09 * s, 0.02 * s, x - 0.07 * s, y - 0.06 * s, 0.32 * s, mat(shield), 10, rx=math.pi / 2)

def hull(L, W, H, col, x=0, y=0, z=0, rz=0, deck='#9b6a3c'):
    n = 10
    secs = []
    for i in range(n + 1):
        t = -1 + 2 * i / n
        w = W / 2 * max(0.0, 1 - t * t) ** 0.55
        d = H * (0.55 + 0.45 * (1 - t * t))
        zs = H * 0.35 * t * t
        secs.append([(-w, zs), (-w * 0.85, zs - d * 0.55), (0, zs - d), (w * 0.85, zs - d * 0.55), (w, zs)])
    verts, faces = [], []
    for i, sec in enumerate(secs):
        t = -1 + 2 * i / n
        for (yy, zz) in sec:
            verts.append((t * L / 2, yy, zz + H))
    m = 5
    for i in range(n):
        for j in range(m - 1):
            a = i * m + j
            faces.append((a, a + 1, a + m + 1, a + m))
    ob = poly(verts, faces, mat(col), (x, y, z), rz)
    # pont
    dv = [(t * L / 2 * 0.92, s * W / 2 * max(0.0, 1 - t * t) ** 0.55 * 0.9, H + H * 0.35 * t * t - 0.02) for t in [-1 + 2 * i / n for i in range(n + 1)] for s in (-1, 1)]
    df = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)]
    poly(dv, df, mat(deck), (x, y, z), rz)
    return ob

def sail(x, y, z, w, h, col, rz=0, stripe=None, belly=0.06):
    bm = bmesh.new()
    nx, ny = 4, 4
    vs = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx - 0.5, j / ny
            b = belly * (1 - (2 * u) ** 2) * math.sin(math.pi * v)
            vs.append(bm.verts.new((b, u * w, v * h)))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            bm.faces.new((vs[a], vs[a + 1], vs[a + nx + 2], vs[a + nx + 1]))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.01)
    link(bm, mat(col, 0.9), (x, y, z), (0, 0, rz))
    if stripe:
        box(0.025, 0.06, h * 0.98, x + belly * 0.9, y, z, mat(stripe), rz)

def ship(kind, x=0, y=0, rz=0, scale=1.0):
    s = scale
    if kind == 'barque':
        hull(0.7 * s, 0.28 * s, 0.12 * s, '#8a5a32', x, y, 0, rz)
        for k in (-1, 1):
            ox, oy = rot2(0.05 * s, k * 0.2 * s, rz)
            cyl(0.01 * s, 0.4 * s, x + ox, y + oy, 0.12 * s, mat('#7a5534'), 5, rx=math.pi / 2.6 * k)
        return
    L, W, H = {'nef': (1.2, 0.42, 0.22), 'colons': (1.35, 0.48, 0.24), 'caraque': (1.6, 0.56, 0.3)}[kind]
    L, W, H = L * s, W * s, H * s
    hull(L, W, H, '#6b4426' if kind != 'caraque' else '#5a3a22', x, y, 0, rz)
    def P(px, py): ox, oy = rot2(px, py, rz); return x + ox, y + oy
    # château arrière
    cx, cy = P(-L * 0.38, 0)
    box(L * 0.2, W * 0.7, H * 0.55, cx, cy, H * 1.25, mat('#7a4a26'), rz)
    if kind == 'caraque':
        fx, fy = P(L * 0.38, 0); box(L * 0.16, W * 0.6, H * 0.45, fx, fy, H * 1.3, mat('#7a4a26'), rz)
    masts = {'nef': [(0.02, 1.1, '#efe6cf', '#b23a2a')], 'colons': [(0.15, 1.15, '#e8eef2', '#2f5f9a'), (-0.22, 0.8, '#e8eef2', None)],
             'caraque': [(0.2, 1.35, '#c8432b', None), (-0.1, 1.55, '#c8432b', None), (-0.36, 0.9, '#efe6cf', None)]}[kind]
    for px, mh, col, stripe in masts:
        mx, my = P(px * L, 0)
        cyl(0.025 * s, mh * s, mx, my, H, mat('#5a3a22'), 6)
        sw = W * 1.5
        sail(mx + 0.03 * s * math.cos(rz), my + 0.03 * s * math.sin(rz), H + mh * s * 0.28, sw, mh * s * 0.62, col, rz + math.pi / 2 * 0, stripe)
        if kind == 'caraque':
            px2, py2 = mx + 0.05 * s * math.cos(rz), my + 0.05 * s * math.sin(rz)
            box(0.02, 0.18 * s, 0.18 * s, px2, py2, H + mh * s * 0.45, mat('#f0e6cf'), rz)
    # pavillon
    mx, my = P(masts[0][0] * L, 0)
    box(0.01, 0.16 * s, 0.09 * s, mx, my + 0.08 * s, H + masts[0][1] * s - 0.02, mat('#f0b429', 0.6), rz)

# ---------------------------------------------------------------- tuiles et décors
TILECOL = {'plaine': '#86b25c', 'foret': '#4f8a47', 'gisement': '#a7a194', 'fertile': '#c6bb5f', 'mont': '#8c8177', 'collines': '#ab9b6c'}

def m_tile(kind):
    if kind == 'eau':
        hexprism(-0.12, 0.3, mat('#1f6e8c', 0.12), mat('#175a73', 0.3), layer=0.04)
        add_waves(-0.115, '#7fc4d8', 3)
    elif kind == 'riviere':
        hexprism(-0.06, 0.41, mat('#5cc0d6', 0.1), mat('#6b4f33'), layer=0.04)
        add_waves(-0.055, '#c9eef5', 2)
    else:
        hexprism(0.0, 0.35, mat(TILECOL[kind]), mat('#6b4f33'))
        rg = random.Random(hash(kind) & 0xffff)
        for i in range(10):  # mottes et cailloux discrets
            a, r = rg.uniform(0, 6.28), rg.uniform(0.2, 0.8)
            ball(0.035, r * math.cos(a), r * math.sin(a), 0.0, mat(TILECOL[kind]), sz=0.5, sub=1)

def add_waves(z, col, n):
    for i in range(n):
        y = -0.4 + i * 0.4
        for xx in (-0.35, 0.2):
            box(0.28, 0.025, 0.006, xx + (i % 2) * 0.15, y, z, mat(col, 0.3))

def tree_pine(x, y, s=1.0, col='#2f6b34'):
    cyl(0.04 * s, 0.2 * s, x, y, 0, mat('#5a3b22'), 6)
    cone(0.24 * s, 0.38 * s, x, y, 0.14 * s, mat(col), 7)
    cone(0.18 * s, 0.32 * s, x, y, 0.34 * s, mat('#3f8442'), 7)
    cone(0.11 * s, 0.24 * s, x, y, 0.54 * s, mat('#4f9a4a'), 7)

def tree_oak(x, y, s=1.0, seed=1):
    cyl(0.045 * s, 0.25 * s, x, y, 0, mat('#5a3b22'), 6)
    ball(0.22 * s, x, y, 0.38 * s, mat('#4a8c3f'), jitter=0.18, seed=seed)
    ball(0.15 * s, x + 0.1 * s, y - 0.05 * s, 0.5 * s, mat('#5aa04a'), jitter=0.2, seed=seed + 3)

def m_decor(kind):
    rg = random.Random(7)
    if kind == 'arbres':
        for (x, y, s, t) in [(-0.4, 0.25, 1.0, 'p'), (0.05, 0.42, 1.15, 'p'), (0.42, 0.15, 0.95, 'o'), (-0.15, -0.15, 0.9, 'o'), (0.3, -0.38, 0.85, 'p'), (-0.5, -0.32, 0.8, 'p')]:
            (tree_pine if t == 'p' else tree_oak)(x, y, s)
    elif kind == 'arbre':
        tree_pine(0, 0, 0.9)
    elif kind == 'rochers':
        for i, (x, y, r) in enumerate([(-0.3, 0.2, 0.22), (0.25, 0.28, 0.17), (0.05, -0.2, 0.26), (0.45, -0.15, 0.13), (-0.45, -0.25, 0.12)]):
            ball(r, x, y, r * 0.3, mat(['#bdb7aa', '#a8a295', '#cfc9bc'][i % 3]), sz=0.75, jitter=0.25, seed=i)
    elif kind == 'ble':
        for j in range(7):
            y = -0.55 + j * 0.18
            w = 1.5 * math.sqrt(max(0.05, 1 - (y / 0.85) ** 2)) * 0.9
            box(w, 0.1, 0.09, 0, y, 0, mat('#e2c55a' if j % 2 else '#d8b84a'))
        for i in range(12):
            x, y = rg.uniform(-0.6, 0.6), rg.uniform(-0.5, 0.5)
            if x * x + y * y < 0.5:
                cyl(0.008, 0.16, x, y, 0.05, mat('#c9a03a'), 4)
    elif kind == 'montagne':
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=0.85, radius2=0.0, depth=1.5)
        rr = random.Random(3)
        for v in bm.verts:
            v.co.z += 0.75
            if v.co.z < 1.45:
                v.co.x *= 1 + rr.uniform(-0.15, 0.15); v.co.y *= 1 + rr.uniform(-0.15, 0.15); v.co.z += rr.uniform(-0.05, 0.08)
        link(bm, mat('#7b7067'), (0.05, 0.05, -0.02))
        cone(0.3, 0.45, 0.05, 0.05, 1.07, mat('#f3f3ef', 0.5), 9)
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=0.45, radius2=0.0, depth=0.8)
        for v in bm.verts: v.co.z += 0.4
        link(bm, mat('#8a7f74'), (-0.45, -0.25, -0.02))
    elif kind == 'collines':
        ball(0.5, -0.25, 0.15, 0.0, mat('#958560'), sz=0.55, sub=2, jitter=0.06, seed=2)
        ball(0.42, 0.32, -0.1, 0.0, mat('#a89870'), sz=0.5, sub=2, jitter=0.06, seed=5)
        ball(0.12, 0.5, 0.35, 0.03, mat('#bdb7aa'), sz=0.7, jitter=0.2, seed=8)
    elif kind == 'herbe':
        for i in range(9):
            a, r = rg.uniform(0, 6.28), rg.uniform(0.15, 0.7)
            x, y = r * math.cos(a), r * math.sin(a)
            cone(0.05, 0.1, x, y, 0, mat('#6f9e45'), 5)
        for i in range(5):
            a, r = rg.uniform(0, 6.28), rg.uniform(0.2, 0.7)
            ball(0.025, r * math.cos(a), r * math.sin(a), 0.03, mat(['#f2e6a0', '#e8a0b0', '#ffffff'][i % 3], 0.6))

# ---------------------------------------------------------------- bâtiments
def m_scierie():
    house(-0.15, 0.15, 0.8, 0.5, 0.42, '#8a5a32', '#5b3a22', chimney=None)
    for i, (x, z) in enumerate([(0.0, 0), (0.17, 0), (0.34, 0), (0.08, 0.15), (0.25, 0.15), (0.17, 0.3)]):
        cyl(0.08, 0.5, 0.25 + x, -0.35, 0.08 + z, mat('#c08a52'), 10, rx=0, ry=0, rz=0).rotation_euler = (math.pi / 2, 0, 0.2)
    cyl(0.17, 0.02, -0.55, -0.25, 0.2, mat('#b8bcc0', 0.3, 0, 0.9), 16, rx=math.pi / 2)
    box(0.5, 0.2, 0.18, -0.4, -0.25, 0, mat('#7a5534'))

def m_carriere():
    for i, (sx, sy, h, x, y) in enumerate([(0.9, 0.7, 0.5, 0.1, 0.25), (0.7, 0.45, 0.3, 0.0, -0.1), (0.4, 0.3, 0.15, -0.35, -0.35)]):
        box(sx, sy, h, x, y, 0, mat(['#a59f92', '#b2ac9f', '#bcb6a9'][i]))
    for i, (x, y) in enumerate([(0.42, -0.35), (0.55, -0.15), (0.48, -0.25)]):
        box(0.14, 0.12, 0.1, x, y, i * 0.05, mat('#d3cec3'))
    box(0.05, 0.05, 0.9, -0.35, 0.3, 0.5, mat('#7a5534'))
    box(0.55, 0.04, 0.04, -0.15, 0.3, 1.35, mat('#7a5534'))
    cyl(0.006, 0.35, 0.08, 0.3, 1.0, mat('#3a2a1a'), 4)
    box(0.1, 0.1, 0.08, 0.08, 0.3, 0.95, mat('#c7c2b7'))

def m_ferme():
    house(0.25, 0.2, 0.6, 0.48, 0.45, '#a8432f', '#4e1e15')
    box(0.18, 0.02, 0.3, 0.25, -0.045, 0, mat('#f0e6cf'))
    for j in range(5):
        box(0.55, 0.07, 0.07, -0.35, -0.5 + j * 0.13, 0, mat('#e2c55a' if j % 2 else '#c9a83c'))
    for i in range(6):
        cyl(0.015, 0.16, -0.68 + i * 0.13, -0.6, 0, mat('#7a5534'), 5)
    box(0.7, 0.015, 0.02, -0.35, -0.6, 0.12, mat('#7a5534'))
    cyl(0.12, 0.3, 0.55, -0.3, 0, mat('#d9b25a'), 10, 0.02)

def m_chaumiere():
    house(-0.28, 0.12, 0.55, 0.42, 0.34, '#eadcb8', '#c99c3f', rh=0.38, chimney='#8a8178')
    house(0.32, -0.12, 0.5, 0.38, 0.3, '#e3d3ac', '#d0a64c', rh=0.34, rz=0.3)
    box(0.35, 0.25, 0.12, -0.05, -0.45, 0, mat('#5e8a3a'))

def m_taverne():
    box(0.85, 0.55, 0.38, 0, 0.1, 0, mat('#ecdfc3'))
    box(0.9, 0.62, 0.32, 0, 0.1, 0.38, mat('#f5ecd8'))
    for x in (-0.44, -0.15, 0.15, 0.44):
        box(0.04, 0.02, 0.7, x, -0.215, 0, mat('#5a3a22'))
    box(0.92, 0.02, 0.04, 0, -0.215, 0.38, mat('#5a3a22'))
    roof(0.9, 0.62, 0.42, 0, 0.1, 0.7, mat('#8f3b26'))
    box(0.1, 0.1, 0.35, 0.28, 0.25, 0.85, mat('#8a8178'))
    box(0.18, 0.02, 0.24, -0.2, -0.205, 0, mat('#4a2e1a'))
    for x in (-0.35, 0.05, 0.3):
        box(0.12, 0.02, 0.12, x, -0.235, 0.48, mat('#f2c76b', 0.4, 0.8))
    box(0.02, 0.22, 0.02, 0.5, -0.32, 0.55, mat('#5a3a22'))
    box(0.02, 0.14, 0.12, 0.5, -0.38, 0.42, mat('#f0b429', 0.5))
    for i, (x, y) in enumerate([(-0.5, -0.42), (-0.34, -0.45), (-0.42, -0.3)]):
        cyl(0.07, 0.16, x, y, 0, mat('#8a5a32'), 10)

def m_grenier():
    for x in (-0.25, 0.25):
        for y in (-0.15, 0.25):
            cyl(0.04, 0.18, x, y, 0, mat('#5a3a22'), 6)
    box(0.65, 0.55, 0.65, 0, 0.05, 0.18, mat('#9a6a3a'))
    for x in (-0.2, 0, 0.2):
        box(0.02, 0.01, 0.62, x, -0.225, 0.2, mat('#76502b'))
    roof(0.65, 0.55, 0.55, 0, 0.05, 0.83, mat('#5b3a22'))
    box(0.2, 0.02, 0.3, 0, -0.23, 0.3, mat('#3a2414'))
    for i in range(3):
        box(0.18, 0.12, 0.08, -0.45 + i * 0.05, -0.45, i * 0.08, mat('#d9b25a'))

def m_atelier():
    house(-0.1, 0.15, 0.8, 0.5, 0.45, '#c9b79a', '#57595e', chimney='#6a6a6a')
    box(0.22, 0.14, 0.12, 0.4, -0.35, 0, mat('#3d3d40', 0.4, 0, 0.6))
    box(0.12, 0.08, 0.1, 0.4, -0.35, 0.12, mat('#3d3d40', 0.4, 0, 0.6))
    for i in range(4):
        cyl(0.05, 0.4, -0.45, -0.3 + i * 0.0, 0.05 + i * 0.09, mat('#c08a52'), 8).rotation_euler = (0, math.pi / 2, 0)
    ball(0.06, 0.12, -0.4, 0.0, mat('#ff8a2a', 0.5, 4.0))

def m_scriptorium():
    box(0.75, 0.5, 0.5, -0.12, 0.15, 0, mat('#d4cdbd'))
    roof(0.75, 0.5, 0.35, -0.12, 0.15, 0.5, mat('#4d5f7a'))
    box(0.3, 0.3, 1.1, 0.42, 0.0, 0, mat('#c9c2b1'))
    pyramid(0.36, 0.36, 0.55, 0.42, 0.0, 1.1, mat('#36445a'))
    cyl(0.07, 0.02, 0.42, -0.155, 0.78, mat('#f0b429', 0.3, 0.3, 0.7), 12, rx=math.pi / 2)
    cyl(0.1, 0.02, -0.12, -0.105, 0.3, mat('#5ab0d8', 0.2, 0.8), 12, rx=math.pi / 2)
    box(0.15, 0.02, 0.28, 0.42, -0.155, 0, mat('#4a2e1a'))
    cone(0.04, 0.12, 0.42, 0.0, 1.65, mat('#f0b429', 0.3, 0, 0.8))

def m_chantier():
    box(1.3, 0.55, 0.05, 0, -0.05, 0, mat('#8a5a32'))
    hull(1.0, 0.4, 0.22, '#9b6a3c', 0.0, -0.05, 0.05)
    for i in range(5):
        x = -0.4 + i * 0.2
        for sgn in (-1, 1):
            box(0.03, 0.03, 0.3, x, -0.05 + sgn * 0.17, 0.2, mat('#c08a52'), rx=-sgn * 0.35)
    for x in (-0.6, 0.6):
        for y in (-0.38, 0.28):
            box(0.04, 0.04, 0.75, x, y, 0, mat('#7a5534'))
    box(1.25, 0.04, 0.04, 0, 0.28, 0.72, mat('#7a5534'))
    box(1.25, 0.04, 0.04, 0, -0.38, 0.72, mat('#7a5534'))

def m_moulin():
    box(0.6, 0.5, 0.45, -0.2, 0.2, -0.06, mat('#d8c9a6'))
    roof(0.6, 0.5, 0.35, -0.2, 0.2, 0.39, mat('#7a5534'))
    box(0.15, 0.02, 0.25, -0.2, -0.055, -0.06, mat('#4a2e1a'))
    wx, wy, wz = 0.25, 0.05, 0.25
    cyl(0.32, 0.05, wx - 0.025, wy, wz, mat('#6d4526'), 16, ry=math.pi / 2)
    cyl(0.24, 0.06, wx - 0.03, wy, wz, mat('#4a2e1a'), 16, ry=math.pi / 2)
    for k in range(8):
        a = k * math.pi / 4
        box(0.1, 0.03, 0.3, wx, wy + math.cos(a) * 0.17, wz + math.sin(a) * 0.17 - 0.15, mat('#7a5534'), rx=a)
    cyl(0.05, 0.2, wx - 0.12, wy, wz, mat('#5a3a22'), 8, ry=math.pi / 2)

def m_port():
    for x in (-0.6, -0.25, 0.1):
        for y in (-0.05, 0.25):
            cyl(0.035, 0.42, x, y, -0.35, mat('#5a3a22'), 6)
    box(0.95, 0.4, 0.04, -0.25, 0.1, 0.05, mat('#9b6a3c'))
    for i in range(8):
        box(0.02, 0.4, 0.045, -0.7 + i * 0.12, 0.1, 0.051, mat('#7a5534'))
    box(0.14, 0.14, 0.14, -0.55, 0.2, 0.09, mat('#b08050')); box(0.12, 0.12, 0.12, -0.42, 0.22, 0.09, mat('#a87848'))
    cyl(0.06, 0.15, -0.5, 0.0, 0.09, mat('#8a5a32'), 10)
    ship('nef', 0.32, -0.38, rz=0.95, scale=0.62)

def palissade(k):
    ox, oy = SQ3 * (DIRS[k][0] + DIRS[k][1] / 2), 1.5 * DIRS[k][1]
    L = math.hypot(ox, oy)
    ux, uy = ox / L, -oy / L          # vers l'extérieur, en coordonnées monde
    px, py = -uy, ux
    cx, cy = ux * 0.42, uy * 0.42
    for i in range(-5, 6):
        st = 0.06 if i % 2 else -0.06
        x, y = cx + px * i * 0.11 + ux * st, cy + py * i * 0.11 + uy * st
        if abs(ux) > 0.9:
            x, y = cx + ux * (i * 0.045), cy + py * i * 0.11
        h = 0.5 + (0.06 if i % 2 else 0)
        cyl(0.05, h, x, y, 0, mat('#8f6038' if i % 2 else '#7a5030'), 7)
        cone(0.05, 0.12, x, y, h, mat('#b08050'), 7)
    for z in (0.15, 0.38):
        box(1.25, 0.03, 0.04, cx - ux * 0.05, cy - uy * 0.05, z, mat('#5a3a22'), rz=math.atan2(py, px))

def m_tour():
    cyl(0.33, 1.25, 0, 0.05, 0, mat('#bdb6a6'), 14)
    cyl(0.37, 0.12, 0, 0.05, 1.25, mat('#a8a191'), 14)
    for k in range(10):
        a = k * math.pi / 5
        box(0.09, 0.09, 0.12, 0.33 * math.cos(a), 0.05 + 0.33 * math.sin(a), 1.37, mat('#a8a191'), rz=a)
    cone(0.34, 0.55, 0, 0.05, 1.4, mat('#a8432f'), 14)
    cyl(0.012, 0.35, 0, 0.05, 1.9, mat('#5a3a22'), 5)
    box(0.01, 0.22, 0.12, 0, 0.16, 2.1, mat('#f0b429', 0.6))
    box(0.12, 0.02, 0.22, 0, -0.27, 0, mat('#4a2e1a'))
    for z in (0.5, 0.9):
        box(0.05, 0.02, 0.12, 0, -0.275, z, mat('#2a1a10'))

def m_trebuchet():
    for s in (-1, 1):
        box(0.06, 0.06, 0.85, 0.0, s * 0.18, 0, mat('#6d4526'), ry=0.35)
        box(0.06, 0.06, 0.85, 0.0, s * 0.18, 0, mat('#6d4526'), ry=-0.35)
    box(0.9, 0.5, 0.06, 0, 0, 0, mat('#7a5534'))
    cyl(0.03, 0.42, 0, -0.21, 0.78, mat('#5a3a22'), 6, rx=-math.pi / 2)
    box(1.2, 0.06, 0.06, 0.12, 0, 0.78, mat('#8a5a32'), ry=-0.6)
    box(0.22, 0.22, 0.22, -0.32, 0, 0.32, mat('#6b6b6b'))
    for i, (x, y) in enumerate([(0.45, -0.3), (0.55, -0.15), (0.5, -0.22)]):
        ball(0.07, x, y, 0.07 + (i == 2) * 0.1, mat('#a8a295'), jitter=0.15, seed=i)

def m_rempart():
    for (x, y, L, rz) in [(0, 0.45, 1.0, 0), (0, -0.45, 1.0, 0), (0.5, 0, 0.9, math.pi / 2), (-0.5, 0, 0.9, math.pi / 2)]:
        box(L, 0.14, 0.42, x, y, 0, mat('#b9b2a2'), rz)
        for i in range(6):
            ox, oy = rot2(-L / 2 + 0.08 + i * (L - 0.16) / 5, 0, rz)
            box(0.08, 0.15, 0.08, x + ox, y + oy, 0.42, mat('#a8a191'), rz)
    for (x, y) in [(0.5, 0.45), (-0.5, 0.45), (0.5, -0.45), (-0.5, -0.45)]:
        cyl(0.13, 0.6, x, y, 0, mat('#c9c2b1'), 10)
        cone(0.15, 0.25, x, y, 0.6, mat('#4d5f7a'), 10)
    box(0.24, 0.16, 0.3, 0, -0.46, 0, mat('#4a2e1a'))

def m_bibliotheque():
    box(1.1, 0.7, 0.6, 0, 0.1, 0, mat('#e2dccd'))
    for i in range(6):
        cyl(0.04, 0.55, -0.45 + i * 0.18, -0.3, 0, mat('#f2eee4'), 10)
    box(1.15, 0.2, 0.06, 0, -0.3, 0.55, mat('#d8d1c0'))
    roof(1.15, 0.2, 0.15, 0, -0.3, 0.61, mat('#d8d1c0'), o=0.02)
    cyl(0.32, 0.25, 0, 0.15, 0.6, mat('#e2dccd'), 16)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.32)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.01], context='VERTS')
    link(bm, mat('#d9a72a', 0.3, 0, 0.7), (0, 0.15, 0.85))
    cone(0.05, 0.2, 0, 0.15, 1.15, mat('#f0b429', 0.3, 0, 0.8))
    for x in (-0.65, 0.65):
        box(0.3, 0.5, 0.45, x, 0.15, 0, mat('#d8d1c0'))
        roof(0.3, 0.5, 0.2, x, 0.15, 0.45, mat('#4d5f7a'), rz=math.pi / 2, o=0.03)

def m_echafaudage():
    for x in (-0.4, 0.4):
        for y in (-0.3, 0.3):
            box(0.04, 0.04, 0.9, x, y, 0, mat('#c49a5a'))
    for z in (0.3, 0.6, 0.88):
        box(0.85, 0.04, 0.04, 0, -0.3, z, mat('#c49a5a')); box(0.85, 0.04, 0.04, 0, 0.3, z, mat('#c49a5a'))
        box(0.04, 0.65, 0.04, -0.4, 0, z, mat('#c49a5a')); box(0.04, 0.65, 0.04, 0.4, 0, z, mat('#c49a5a'))
    box(0.85, 0.04, 0.04, 0, -0.3, 0.45, mat('#c49a5a'), ry=0.6)
    for i in range(3):
        box(0.2, 0.14, 0.1, -0.15 + i * 0.05, -0.5, i * 0.1, mat('#bcb6a9'))
    cyl(0.05, 0.4, 0.3, -0.55, 0.05, mat('#c08a52'), 8, ry=math.pi / 2)

# ---------------------------------------------------------------- carte de l’île
def m_village():
    house(-0.35, 0.2, 0.42, 0.32, 0.28, '#eadcb8', '#a8432f', rh=0.28)
    house(0.2, 0.3, 0.4, 0.3, 0.26, '#e3d3ac', '#c99c3f', rh=0.26, rz=0.4)
    house(0.35, -0.2, 0.38, 0.3, 0.25, '#efe3c5', '#a8432f', rh=0.25, rz=-0.3)
    house(-0.25, -0.3, 0.36, 0.28, 0.24, '#e6d6b0', '#d0a64c', rh=0.24, rz=0.2)
    box(0.22, 0.22, 0.7, -0.02, 0.02, 0, mat('#d4cdbd'))
    pyramid(0.26, 0.26, 0.4, -0.02, 0.02, 0.7, mat('#36445a'))
    cyl(0.012, 0.5, 0.12, -0.05, 0.6, mat('#4a3020'), 5)
    box(0.01, 0.25, 0.14, 0.12, 0.08, 0.95, mat('#f0b429', 0.6))

def m_repaire():
    for i, (x, y, r) in enumerate([(-0.35, 0.15, 0.26), (0.25, 0.3, 0.22), (0.15, -0.25, 0.24)]):
        cone(r, 0.48, x, y, 0, mat(['#8f3b26', '#6b2a1d', '#7a4a26'][i]), 6)
    for i in range(9):
        a = math.pi * 0.85 + i * 0.22
        cyl(0.035, 0.32, 0.7 * math.cos(a), 0.7 * math.sin(a), 0, mat('#7a5030'), 6)
        cone(0.035, 0.08, 0.7 * math.cos(a), 0.7 * math.sin(a), 0.32, mat('#a8784a'), 6)
    for k in range(5):
        a = k * 1.256
        cyl(0.015, 0.18, -0.05 + 0.05 * math.cos(a), -0.02 + 0.05 * math.sin(a), 0, mat('#5a3a22'), 4, rx=0.5 * math.cos(a), ry=0.5 * math.sin(a))
    ball(0.07, -0.05, -0.02, 0.05, mat('#ff7a1a', 0.5, 6.0), sz=1.4)
    cyl(0.012, 0.75, 0.42, 0.05, 0, mat('#3a2a1a'), 5)
    box(0.01, 0.22, 0.14, 0.42, 0.16, 0.58, mat('#1a1a1a', 0.7))

def m_comptoir():
    box(0.8, 0.45, 0.32, 0, 0.15, 0, mat('#c9a26a'))
    for i in range(6):
        box(0.15, 0.52, 0.03, -0.375 + i * 0.15, 0.08, 0.6, mat('#c8432b' if i % 2 else '#f0e6cf'), rx=0.35)
    for x in (-0.38, 0.38):
        cyl(0.025, 0.62, x, -0.1, 0, mat('#5a3a22'), 6)
    box(0.7, 0.2, 0.2, 0, -0.15, 0, mat('#9b6a3c'))
    for i, c in enumerate(['#e2c55a', '#c8432b', '#6f9e45']):
        ball(0.06, -0.2 + i * 0.2, -0.15, 0.22, mat(c), sz=0.6)
    for (x, y) in [(0.55, -0.35), (0.42, -0.45)]:
        cyl(0.08, 0.2, x, y, 0, mat('#8a5a32'), 10)
    box(0.16, 0.16, 0.16, -0.55, -0.35, 0, mat('#b08050'))

# ---------------------------------------------------------------- unités
def m_eclaireur():
    ship('barque', 0, 0, rz=0.9, scale=1.6)
    person(0.0, 0.0, '#2f5f9a', 1.1, hat='hood')
def m_milice():
    for (x, y) in [(-0.3, 0.1), (0.05, 0.25), (0.35, 0.05), (-0.1, -0.2), (0.25, -0.3)]:
        person(x, y, '#8f3b26', 1.25, hat='helm', tool='spear', shield='#f0b429')
def m_nef(): ship('nef', 0, 0, rz=0.9, scale=1.25)
def m_colons(): ship('colons', 0, 0, rz=0.9, scale=1.15)
def m_caraque(): ship('caraque', 0, 0, rz=0.9, scale=1.05)
def m_chevalier():
    s = 1.3
    ball(0.26 * s, 0, 0, 0.55 * s, mat('#e9e4d8'), sx=1.7, sy=0.8, sz=0.85)
    ball(0.25 * s, 0, 0, 0.5 * s, mat('#2f5f9a'), sx=1.75, sy=0.9, sz=0.7)
    for x in (-0.25, 0.25):
        for y in (-0.1, 0.1):
            cyl(0.04 * s, 0.45 * s, x * s, y * s, 0, mat('#7a6a58'), 6)
    box(0.12 * s, 0.12 * s, 0.35 * s, 0.4 * s, 0, 0.62 * s, mat('#e9e4d8'), ry=-0.5)
    box(0.24 * s, 0.11 * s, 0.11 * s, 0.55 * s, 0, 0.88 * s, mat('#e9e4d8'), ry=0.3)
    cyl(0.13 * s, 0.3 * s, -0.02 * s, 0, 0.72 * s, mat('#9aa0a6', 0.35, 0, 0.8), 8, 0.1 * s)
    ball(0.08 * s, -0.02 * s, 0, 1.08 * s, mat('#b8bcc0', 0.3, 0, 0.9))
    cone(0.03 * s, 0.12 * s, -0.02 * s, 0, 1.14 * s, mat('#c8432b'))
    cyl(0.015 * s, 1.1 * s, 0.05 * s, -0.12 * s, 0.85 * s, mat('#7a5534'), 6, ry=math.radians(80))
    cyl(0.1 * s, 0.02 * s, -0.02 * s, -0.16 * s, 0.75 * s, mat('#f0b429'), 10, rx=math.pi / 2)
def m_glaneur():
    box(0.6, 0.4, 0.22, 0.1, 0, 0.18, mat('#9b6a3c'))
    for y in (-0.22, 0.22):
        cyl(0.17, 0.04, 0.1, y, 0.17, mat('#6d4526'), 12, rx=math.pi / 2).location.z = 0.17
    for i, (x, y) in enumerate([(0.0, 0.05), (0.2, -0.05), (0.12, 0.1)]):
        ball(0.12, x, y, 0.42 + (i == 2) * 0.08, mat('#d9c69a'), sz=0.9)
    box(0.5, 0.03, 0.03, -0.38, 0.12, 0.25, mat('#7a5534')); box(0.5, 0.03, 0.03, -0.38, -0.12, 0.25, mat('#7a5534'))
    person(-0.55, -0.2, '#8a6a3a', 1.2, hat='straw')
def m_serf():
    person(-0.15, 0.05, '#8a6a3a', 1.5, hat='straw', tool='fork')
    person(0.25, -0.05, '#6f7d4a', 1.3, hat=None, tool=None)
    ball(0.1, 0.4, -0.2, 0.05, mat('#d9c69a'), sz=0.8)
def m_brigands():
    ship('barque', 0, 0, rz=-0.9, scale=1.7)
    person(-0.15, 0.03, '#3a3a2e', 1.05, hat='hood', tool='axe')
    person(0.18, -0.03, '#5a2a22', 1.05, hat='hood')

# ---------------------------------------------------------------- liste des sprites
DIRS = [[1, 0], [1, -1], [0, -1], [-1, 0], [-1, 1], [0, 1]]
SPRITES = {}
for k in ['plaine', 'foret', 'gisement', 'fertile', 'mont', 'collines', 'eau', 'riviere']:
    SPRITES['t_' + k] = (lambda k=k: m_tile(k), None)
for k in ['arbres', 'arbre', 'rochers', 'ble', 'montagne', 'collines', 'herbe']:
    SPRITES['d_' + k] = (lambda k=k: m_decor(k), 0.0)
for k in ['scierie', 'carriere', 'ferme', 'chaumiere', 'taverne', 'grenier', 'atelier', 'scriptorium', 'chantier', 'tour', 'trebuchet', 'rempart', 'bibliotheque', 'echafaudage']:
    SPRITES['b_' + k] = (globals()['m_' + k], 0.0)
SPRITES['b_moulin'] = (m_moulin, -0.06)
SPRITES['b_port'] = (m_port, -0.12)
for k in range(6):
    SPRITES['b_palissade%d' % k] = (lambda k=k: palissade(k), 0.0)
for k in ['village', 'repaire', 'comptoir']:
    SPRITES['m_' + k] = (globals()['m_' + k], 0.0)
for k in ['eclaireur', 'milice', 'nef', 'colons', 'caraque', 'chevalier', 'glaneur', 'serf', 'brigands']:
    SPRITES['u_' + k] = (globals()['m_' + k], 0.0)

ROT = {'b_moulin': -1.0, 'b_port': -0.3, 'u_milice': -0.5, 'u_chevalier': -0.6, 'u_glaneur': -0.6, 'u_serf': -0.5}
for _k in range(6): ROT['b_palissade%d' % _k] = 0.0

def render_one(name):
    fn, catcher = SPRITES[name]
    clear()
    ca = SC.objects.get("InsCatcher")
    if catcher is None:
        ca.hide_render = True
    else:
        ca.hide_render = False
        ca.location.z = catcher + 0.001
    random.seed(1)
    before = set(o.name for o in SC.collection.objects)
    fn()
    a = ROT.get(name, -0.45 if name.startswith('b_') else -0.35 if name.startswith('m_') else 0.0)
    if a:
        for o in SC.collection.objects:
            if o.name not in before and o.parent is None:
                x, y = rot2(o.location.x, o.location.y, a)
                o.location.x, o.location.y = x, y
                o.rotation_euler.rotate(Euler((0, 0, a)))
    SC.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True, scene=SC.name)

def render_batch(names):
    os.makedirs(OUT, exist_ok=True)
    if SC is None or SC.name not in bpy.data.scenes:
        setup()
    t = time.time(); done = []
    for n in names:
        render_one(n); done.append(n)
    return {"done": done, "seconds": round(time.time() - t, 1)}

def render_all():
    setup()
    r = render_batch(list(SPRITES))
    with open(os.path.join(OUT, "meta.json"), "w") as f:
        json.dump({"res": RES, "ppu": PPU, "anchor": ANCHOR, "names": list(SPRITES)}, f)
    return r

# ================================================================ v3 : nouveaux modèles
def wall_axes(k):
    ox, oy = SQ3 * (DIRS[k][0] + DIRS[k][1] / 2), 1.5 * DIRS[k][1]
    L = math.hypot(ox, oy)
    ux, uy = ox / L, -oy / L
    px, py = -uy, ux
    if abs(ux) > 0.9:
        px, py = 0.45 * ux, py
        n = math.hypot(px, py); px, py = px / n, py / n
    return ux, uy, px, py, ux * 0.42, uy * 0.42

def muraille(k):
    ux, uy, px, py, cx, cy = wall_axes(k)
    a = math.atan2(py, px)
    box(1.22, 0.2, 0.5, cx, cy, 0, mat('#b9b2a2'), rz=a)
    box(1.26, 0.24, 0.06, cx, cy, 0.5, mat('#a8a191'), rz=a)
    for i in range(-3, 4):
        box(0.1, 0.22, 0.1, cx + px * i * 0.18, cy + py * i * 0.18, 0.56, mat('#c9c2b1'), rz=a)
    for i in (-2, 0, 2):
        box(0.16, 0.02, 0.08, cx + px * i * 0.25 - ux * 0.11, cy + py * i * 0.25 - uy * 0.11, 0.2, mat('#958e7e'), rz=a)

def porte(k):
    ux, uy, px, py, cx, cy = wall_axes(k)
    a = math.atan2(py, px)
    for s in (-1, 1):
        box(0.34, 0.2, 0.5, cx + px * s * 0.44, cy + py * s * 0.44, 0, mat('#b9b2a2'), rz=a)
        cyl(0.13, 0.75, cx + px * s * 0.24, cy + py * s * 0.24, 0, mat('#c9c2b1'), 10)
        cone(0.15, 0.25, cx + px * s * 0.24, cy + py * s * 0.24, 0.75, mat('#a8432f'), 10)
    box(0.36, 0.22, 0.14, cx, cy, 0.48, mat('#a8a191'), rz=a)
    box(0.28, 0.06, 0.46, cx - ux * 0.06, cy - uy * 0.06, 0, mat('#6d4526'), rz=a)
    for z in (0.12, 0.3):
        box(0.3, 0.07, 0.03, cx - ux * 0.065, cy - uy * 0.065, z, mat('#3d3d40', 0.4, 0, 0.7), rz=a)
    cyl(0.01, 0.35, cx, cy, 0.62, mat('#4a3020'), 5)
    box(0.01, 0.16, 0.1, cx, cy + 0.08, 0.86, mat('#f0b429', 0.6))

def m_caserne():
    box(0.95, 0.42, 0.22, -0.05, 0.22, 0, mat('#a8a191'))
    box(0.95, 0.42, 0.26, -0.05, 0.22, 0.22, mat('#9a6a3a'))
    roof(0.95, 0.42, 0.3, -0.05, 0.22, 0.48, mat('#5b3a22'))
    box(0.16, 0.02, 0.26, -0.05, -0.005, 0, mat('#4a2e1a'))
    for x in (-0.4, 0.3):
        box(0.1, 0.02, 0.08, x, -0.005, 0.32, mat('#f2c76b', 0.4, 0.6))
    for i in range(7):
        cyl(0.015, 0.14, -0.55 + i * 0.13, -0.55, 0, mat('#7a5534'), 5)
    box(0.82, 0.015, 0.02, -0.16, -0.55, 0.1, mat('#7a5534'))
    box(0.04, 0.3, 0.04, 0.45, -0.2, 0.38, mat('#7a5534'))
    for i in range(4):
        cyl(0.008, 0.45, 0.45, -0.33 + i * 0.08, 0.0, mat('#7a5534'), 5)
        cone(0.018, 0.06, 0.45, -0.33 + i * 0.08, 0.45, mat('#c8ccd0', 0.3, 0, 0.9), 5)
    cyl(0.13, 0.03, -0.45, -0.25, 0.2, mat('#f0e6cf'), 14, rx=math.pi / 2)
    cyl(0.08, 0.035, -0.45, -0.255, 0.2, mat('#c8432b'), 14, rx=math.pi / 2)
    cyl(0.03, 0.04, -0.45, -0.26, 0.2, mat('#f0e6cf'), 10, rx=math.pi / 2)
    box(0.03, 0.03, 0.2, -0.45, -0.22, 0, mat('#7a5534'))
    cyl(0.012, 0.6, 0.4, 0.4, 0.5, mat('#4a3020'), 5)
    box(0.01, 0.22, 0.14, 0.4, 0.51, 0.95, mat('#c8432b', 0.6))

def m_abbaye():
    box(0.8, 0.45, 0.5, -0.1, 0.15, 0, mat('#ddd6c6'))
    roof(0.8, 0.45, 0.32, -0.1, 0.15, 0.5, mat('#4d5f7a'))
    box(0.3, 0.3, 1.3, 0.45, 0.05, 0, mat('#d4cdbd'))
    pyramid(0.36, 0.36, 0.6, 0.45, 0.05, 1.3, mat('#36445a'))
    box(0.03, 0.03, 0.25, 0.45, 0.05, 1.88, mat('#f0b429', 0.3, 0, 0.8))
    box(0.14, 0.03, 0.03, 0.45, 0.05, 2.03, mat('#f0b429', 0.3, 0, 0.8))
    for z in (0.75, 1.05):
        box(0.08, 0.02, 0.14, 0.45, -0.105, z, mat('#2a1a10'))
    cyl(0.11, 0.02, -0.1, -0.08, 0.32, mat('#c94a8a', 0.2, 0.9), 14, rx=math.pi / 2)
    box(0.16, 0.02, 0.28, -0.1, -0.08, 0, mat('#4a2e1a'))
    for (x, y, L, rz) in [(-0.2, -0.45, 0.8, 0), (-0.6, -0.2, 0.5, math.pi / 2)]:
        box(L, 0.08, 0.2, x, y, 0, mat('#c9c2b1'), rz)
    for i in range(4):
        cyl(0.025, 0.18, -0.5 + i * 0.18, -0.38, 0, mat('#f2eee4'), 8)
    ball(0.1, -0.3, -0.22, 0.0, mat('#4a8c3f'), sz=0.6, jitter=0.2, seed=4)

def m_neutre():
    house(-0.32, 0.18, 0.4, 0.3, 0.26, '#e6dcc8', '#8a7a5a', rh=0.26)
    house(0.28, 0.25, 0.38, 0.3, 0.25, '#ddd2bc', '#9a8a66', rh=0.25, rz=0.4)
    house(0.2, -0.28, 0.36, 0.28, 0.24, '#e9e0cc', '#7a6a4a', rh=0.24, rz=-0.3)
    cyl(0.1, 0.12, -0.2, -0.2, 0, mat('#a8a191'), 10)
    box(0.02, 0.2, 0.02, -0.2, -0.2, 0.26, mat('#5a3a22'))
    cyl(0.012, 0.65, 0.0, 0.0, 0, mat('#4a3020'), 5)
    box(0.01, 0.22, 0.14, 0.0, 0.11, 0.5, mat('#e8eef2', 0.6))
    box(0.012, 0.08, 0.14, 0.0, 0.11, 0.5, mat('#2f5f9a', 0.6))

def bow(x, y, z, s):
    for i in range(5):
        a = -0.9 + i * 0.45
        cyl(0.008 * s, 0.09 * s, x + math.sin(a) * 0.02 * s, y, z + math.cos(a) * 0.12 * s - 0.05 * s, mat('#7a5534'), 4, rx=0, ry=a)
    cyl(0.003 * s, 0.24 * s, x - 0.02 * s, y, z - 0.12 * s, mat('#e8e0c8'), 3)

def m_archer():
    for (x, y) in [(-0.3, 0.12), (0.05, 0.26), (0.35, 0.06), (-0.05, -0.2)]:
        person(x, y, '#4f7a3a', 1.25, hat='hood')
        bow(x + 0.12, y - 0.02, 0.42, 1.25)
        cyl(0.04, 0.2, x - 0.07, y + 0.05, 0.3, mat('#8a5a32'), 6, rx=0.3)

def m_lancier():
    for (x, y) in [(-0.35, 0.1), (-0.05, 0.25), (0.25, 0.1), (-0.2, -0.18), (0.1, -0.25)]:
        person(x, y, '#2f5f9a', 1.25, hat='helm')
        cyl(0.012, 1.3, x + 0.1, y, 0.05, mat('#7a5534'), 6, ry=0.55)
        box(0.03, 0.14, 0.26, x - 0.05, y - 0.08, 0.2, mat('#e8eef2'))

def horse(x, y, s, coat, cloth=None):
    ball(0.26 * s, x, y, 0.55 * s, mat(coat), sx=1.7, sy=0.8, sz=0.85)
    if cloth:
        ball(0.25 * s, x, y, 0.5 * s, mat(cloth), sx=1.75, sy=0.9, sz=0.7)
    for dx in (-0.25, 0.25):
        for dy in (-0.1, 0.1):
            cyl(0.04 * s, 0.45 * s, x + dx * s, y + dy * s, 0, mat('#4a3a2a'), 6)
    box(0.12 * s, 0.12 * s, 0.35 * s, x + 0.4 * s, y, 0.62 * s, mat(coat), ry=-0.5)
    box(0.24 * s, 0.11 * s, 0.11 * s, x + 0.55 * s, y, 0.88 * s, mat(coat), ry=0.3)
    box(0.05 * s, 0.06 * s, 0.3 * s, x - 0.45 * s, y, 0.35 * s, mat('#3a2a1a'), ry=0.4)

def m_cavalier():
    for (x, y, c) in [(-0.28, 0.12, '#8a5a32'), (0.3, -0.12, '#5a3a22')]:
        horse(x, y, 0.95, c)
        cyl(0.09, 0.26, x - 0.02, y, 0.66, mat('#7a5534'), 8, 0.07)
        ball(0.065, x - 0.02, y, 0.98, mat('#e0b48c'))
        cone(0.075, 0.12, x - 0.02, y, 0.98, mat('#4f7a3a'))
        cyl(0.012, 0.6, x + 0.05, y - 0.1, 0.75, mat('#7a5534'), 5, ry=math.radians(70))

def m_galere():
    hull(1.6, 0.36, 0.16, '#6b4426', 0, 0, 0, 0.9)
    for i in range(7):
        t = -0.6 + i * 0.2
        for sgn in (-1, 1):
            ox, oy = rot2(t * 0.8, sgn * 0.3, 0.9)
            cyl(0.008, 0.5, ox, oy, 0.12, mat('#7a5534'), 4, rx=sgn * 1.1, rz=0.9)
    mx, my = rot2(0.05, 0, 0.9)
    cyl(0.025, 1.0, mx, my, 0.16, mat('#5a3a22'), 6)
    sail(mx + 0.02, my + 0.02, 0.45, 0.7, 0.6, '#c8432b', 0.9, '#f0e6cf')
    rx, ry = rot2(0.85, 0, 0.9)
    cone(0.05, 0.2, rx, ry, 0.1, mat('#b08a3a', 0.3, 0, 0.8), 6, rz=0.9).rotation_euler = (0, math.pi / 2, 0.9)

def m_moine():
    for (x, y, tool) in [(-0.18, 0.05, 'staff'), (0.2, -0.05, 'book')]:
        cone(0.14, 0.5, x, y, 0, mat('#7a5534'), 10)
        ball(0.07, x, y, 0.5, mat('#e0b48c'))
        cone(0.09, 0.14, x, y, 0.47, mat('#6a4a2a'))
        box(0.12, 0.02, 0.02, x, y - 0.1, 0.3, mat('#e8e0c8'))
        if tool == 'staff':
            cyl(0.012, 0.75, x + 0.14, y, 0, mat('#7a5534'), 5)
            box(0.012, 0.012, 0.14, x + 0.14, y, 0.72, mat('#f0b429', 0.3, 0, 0.8))
            box(0.09, 0.012, 0.012, x + 0.14, y, 0.82, mat('#f0b429', 0.3, 0, 0.8))
        else:
            box(0.12, 0.08, 0.03, x + 0.03, y - 0.12, 0.32, mat('#8f3b26'), rx=0.4)

def m_dragon():
    ball(0.5, 0.0, 0.1, 0.0, mat('#8a8177'), sz=0.6, jitter=0.2, seed=11)
    s = 1.0
    ball(0.32, 0.0, 0.1, 0.55, mat('#a8322a'), sx=1.5, sy=0.85, sz=0.8)
    ball(0.25, 0.05, 0.05, 0.45, mat('#e0a040'), sx=1.3, sy=0.7, sz=0.6)
    for i in range(4):
        ball(0.11 - i * 0.008, 0.38 + i * 0.1, 0.1, 0.7 + i * 0.14, mat('#a8322a'))
    ball(0.13, 0.78, 0.1, 1.28, mat('#a8322a'), sx=1.5, sy=0.9, sz=0.8)
    for sgn in (-1, 1):
        cone(0.03, 0.18, 0.72, 0.1 + sgn * 0.06, 1.36, mat('#f0e6cf'))
        poly([(0, 0, 0), (-0.5, sgn * 0.75, 0.55), (0.25, sgn * 0.9, 0.35), (0.45, sgn * 0.3, 0.1)], [(0, 1, 2, 3)], mat('#7a1f1a', 0.7), (-0.05, 0.1, 0.8))
    for i in range(5):
        ball(0.12 - i * 0.02, -0.4 - i * 0.14, 0.1 - i * 0.05, 0.45 - i * 0.07, mat('#a8322a'))
    for dx in (-0.2, 0.2):
        for dy in (-0.15, 0.25):
            cyl(0.06, 0.4, dx, 0.1 + dy, 0.1, mat('#8a2620'), 6)
    ball(0.05, 0.92, 0.1, 1.25, mat('#ff9a2a', 0.5, 6.0), sx=1.8, sz=0.8)
    for i in range(6):
        ball(0.07, -0.25 + i * 0.1, -0.35 + (i % 2) * 0.05, 0.02, mat('#f0b429', 0.25, 0.2, 0.9))

def m_nain():
    s = 1.5
    cyl(0.11 * s, 0.18 * s, 0, 0, 0, mat('#4a3a2a'), 8, 0.1 * s)
    cyl(0.14 * s, 0.2 * s, 0, 0, 0.18 * s, mat('#6a4a7a'), 8, 0.11 * s)
    ball(0.085 * s, 0, 0, 0.45 * s, mat('#e0b48c'))
    cone(0.11 * s, 0.25 * s, 0, -0.03 * s, 0.17 * s, mat('#c8742a'), 8).rotation_euler = (math.pi, 0, 0)
    cyl(0.09 * s, 0.06 * s, 0, 0, 0.48 * s, mat('#9aa0a6', 0.35, 0, 0.8), 8, 0.05 * s)
    for sgn in (-1, 1):
        cone(0.02 * s, 0.1 * s, sgn * 0.08 * s, 0, 0.52 * s, mat('#f0e6cf'), 5)
    cyl(0.015 * s, 0.4 * s, 0.17 * s, 0, 0.1 * s, mat('#7a5534'), 6)
    box(0.04 * s, 0.14 * s, 0.1 * s, 0.17 * s, 0, 0.46 * s, mat('#8a8f94', 0.3, 0, 0.9))
    box(0.3, 0.18, 0.12, -0.45, -0.2, 0, mat('#3d3d40', 0.4, 0, 0.6))
    box(0.14, 0.1, 0.1, -0.45, -0.2, 0.12, mat('#3d3d40', 0.4, 0, 0.6))
    for i in range(4):
        ball(0.06, 0.4 + (i % 2) * 0.08, -0.25 + i * 0.05, 0.03 + (i // 2) * 0.06, mat('#5ab0d8', 0.2, 1.0))

def m_gobelin():
    cone(0.3, 0.45, -0.35, 0.3, 0, mat('#6b5a3a'), 6)
    for (x, y) in [(-0.1, -0.05), (0.25, 0.12), (0.35, -0.25)]:
        s = 1.0
        cyl(0.06, 0.14, x, y, 0, mat('#4a3a2a'), 6, 0.05)
        cyl(0.075, 0.16, x, y, 0.14, mat('#7a5a3a'), 6, 0.06)
        ball(0.08, x, y, 0.37, mat('#6a9a3a'))
        for sgn in (-1, 1):
            cone(0.025, 0.14, x, y + sgn * 0.1, 0.37, mat('#6a9a3a'), 5).rotation_euler = (sgn * 1.4, 0, 0)
        for sgn in (-1, 1):
            ball(0.015, x + 0.06, y + sgn * 0.03, 0.39, mat('#ffd02a', 0.3, 3.0))
        cyl(0.01, 0.45, x + 0.09, y, 0.05, mat('#7a5534'), 4)
        cone(0.02, 0.06, x + 0.09, y, 0.5, mat('#8a8f94', 0.4, 0, 0.7), 4)
    ball(0.06, 0.0, 0.35, 0.03, mat('#ff7a1a', 0.5, 5.0), sz=1.4)

def m_grotte():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=0.85, radius2=0.15, depth=1.0)
    rr = random.Random(5)
    for v in bm.verts:
        v.co.z += 0.5
        v.co.x *= 1 + rr.uniform(-0.12, 0.12); v.co.y *= 1 + rr.uniform(-0.12, 0.12)
    link(bm, mat('#7b7067'), (0, 0.15, -0.02))
    ball(0.3, 0.0, -0.32, 0.0, mat('#120c0a', 0.9), sx=1.0, sy=0.5, sz=1.1)
    cyl(0.015, 0.3, -0.38, -0.5, 0, mat('#5a3a22'), 5)
    ball(0.05, -0.38, -0.5, 0.32, mat('#ff9a2a', 0.5, 8.0), sz=1.5)
    for i in range(7):
        ball(0.05, -0.05 + (i % 3) * 0.06, -0.55 + (i // 3) * 0.04, 0.02 + (i // 3) * 0.04, mat('#f0b429', 0.25, 0.3, 0.9))

for k in range(6):
    SPRITES['b_muraille%d' % k] = (lambda k=k: muraille(k), 0.0)
    SPRITES['b_porte%d' % k] = (lambda k=k: porte(k), 0.0)
    ROT['b_muraille%d' % k] = 0.0
    ROT['b_porte%d' % k] = 0.0
SPRITES['b_caserne'] = (m_caserne, 0.0)
SPRITES['b_abbaye'] = (m_abbaye, 0.0)
SPRITES['m_neutre'] = (m_neutre, 0.0)
for k in ['archer', 'lancier', 'cavalier', 'galere', 'moine']:
    SPRITES['u_' + k] = (globals()['m_' + k], 0.0)
for k in ['dragon', 'nain', 'gobelin', 'grotte']:
    SPRITES['e_' + k] = (globals()['m_' + k], 0.0)
ROT.update({'u_archer': -0.5, 'u_lancier': -0.5, 'u_cavalier': -0.6, 'u_moine': -0.4, 'e_dragon': -0.5, 'e_nain': -0.4, 'e_gobelin': -0.4, 'e_grotte': 0.0})
NEW_V3 = [n for n in SPRITES if n.startswith(('b_muraille', 'b_porte')) or n in ('b_caserne', 'b_abbaye', 'm_neutre', 'u_archer', 'u_lancier', 'u_cavalier', 'u_galere', 'u_moine', 'e_dragon', 'e_nain', 'e_gobelin', 'e_grotte')]

# ================================================================ v3.1 : brigands à pied (combats animés)
def m_bandits():
    for (x, y, body, tool) in [(-0.3, 0.12, '#3a3a2e', 'axe'), (0.05, 0.28, '#5a2a22', 'spear'), (0.32, 0.02, '#4a3a2a', 'axe'), (-0.05, -0.22, '#2e3a3a', None)]:
        person(x, y, body, 1.3, hat='hood', tool=tool, shield='#6b4426' if tool == 'axe' else None)
    cyl(0.012, 0.32, -0.12, -0.3, 0.2, mat('#5a3a22'), 5)
    ball(0.045, -0.12, -0.3, 0.54, mat('#ff8a2a', 0.5, 7.0), sz=1.5)
SPRITES['u_bandits'] = (m_bandits, 0.0)
ROT['u_bandits'] = -0.5

# ================================================================ v3.2 : personnages articulés et poses d’animation
def empty(loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    e = bpy.data.objects.new("e", None)
    SC.collection.objects.link(e)
    e.location = loc; e.rotation_euler = rot; e.parent = parent
    return e

def kid(ob, parent):
    ob.parent = parent
    return ob

# angles (rotation autour de l’axe Y, positif = vers l’arrière pour un membre pendant)
# jambe G, jambe D, bras D, bras G, buste, inclinaison de l’arme (0 = verticale, + = vers l’avant)
POSES = {
    'walk0': (0.45, -0.45, -0.45, 0.45, 0.06, 0.25),
    'walk1': (-0.45, 0.45, 0.45, -0.45, 0.06, 0.25),
    'atk0': (0.2, -0.25, 2.3, 0.3, -0.18, -0.7),
    'atk1': (-0.35, 0.4, -1.2, 0.5, 0.32, 1.55),
    'dead': (0.1, -0.1, 0.3, -0.3, 0.0, 0.2),
}

def tool_geo(tool, s, pv):
    wood, steel = mat('#7a5534'), mat('#c8ccd0', 0.3, 0, 0.9)
    if tool == 'spear':
        kid(cyl(0.012 * s, 0.8 * s, 0, 0, -0.25 * s, wood, 6), pv); kid(cone(0.025 * s, 0.09 * s, 0, 0, 0.55 * s, steel, 6), pv)
    elif tool == 'pike':
        kid(cyl(0.012 * s, 1.35 * s, 0, 0, -0.3 * s, wood, 6), pv); kid(cone(0.025 * s, 0.09 * s, 0, 0, 1.05 * s, steel, 6), pv)
    elif tool == 'axe':
        kid(cyl(0.013 * s, 0.42 * s, 0, 0, -0.1 * s, wood, 6), pv); kid(box(0.09 * s, 0.015 * s, 0.08 * s, 0.035 * s, 0, 0.24 * s, mat('#8a8f94', 0.4, 0, 0.7)), pv)
    elif tool == 'sword':
        kid(box(0.025 * s, 0.012 * s, 0.38 * s, 0, 0, 0.02 * s, steel), pv); kid(box(0.08 * s, 0.02 * s, 0.015 * s, 0, 0, 0.02 * s, mat('#b08a3a', 0.4, 0, 0.8)), pv)
    elif tool == 'lance':
        kid(cyl(0.016 * s, 1.15 * s, 0, 0, -0.25 * s, wood, 6), pv); kid(cone(0.03 * s, 0.1 * s, 0, 0, 0.9 * s, steel, 6), pv)
        kid(box(0.01 * s, 0.12 * s, 0.07 * s, 0, 0.06 * s, 0.72 * s, mat('#c8432b', 0.6)), pv)
    elif tool == 'bow':
        for i in range(7):
            a = -1.2 + i * 0.4
            kid(cyl(0.009 * s, 0.07 * s, math.sin(a) * 0.03 * s + 0.03 * s, 0, math.cos(a) * 0.15 * s - 0.03 * s, wood, 4, ry=-a * 0.6), pv)
        kid(cyl(0.003 * s, 0.3 * s, -0.005 * s, 0, -0.15 * s, mat('#e8e0c8'), 3), pv)

def figure(x, y, body, s, hat, tool, shield, pose, flip=False, skin='#e0b48c'):
    lL, lR, aR, aL, lean, tw = POSES[pose]
    if flip and pose.startswith('walk'):
        lL, lR, aR, aL = lR, lL, -aR, -aL
    dead = pose == 'dead'
    root = empty((x, y, 0.07 * s if dead else 0), (0, -1.45 if dead else 0, 0))
    for side, ang in ((1, lL), (-1, lR)):
        pv = empty((0, side * 0.04 * s, 0.2 * s), (0, ang, 0), root)
        kid(cyl(0.032 * s, 0.2 * s, 0, 0, -0.2 * s, mat('#4a3a2a'), 6, 0.028 * s), pv)
    tor = empty((0, 0, 0.2 * s), (0, lean, 0), root)
    kid(cyl(0.085 * s, 0.23 * s, 0, 0, 0, mat(body), 8, 0.065 * s), tor)
    kid(ball(0.065 * s, 0, 0, 0.3 * s, mat(skin), sub=1), tor)
    if hat == 'helm':
        kid(cyl(0.07 * s, 0.06 * s, 0, 0, 0.31 * s, mat('#9aa0a6', 0.35, 0, 0.8), 8, 0.03 * s), tor)
    elif hat == 'hood':
        kid(cone(0.08 * s, 0.14 * s, 0, 0, 0.28 * s, mat(body)), tor)
    if shield == 'tall':
        kid(box(0.03 * s, 0.15 * s, 0.28 * s, 0.07 * s, 0.08 * s, -0.02 * s, mat('#e8eef2')), tor)
    elif shield:
        kid(cyl(0.09 * s, 0.02 * s, 0.07 * s, 0.07 * s, 0.13 * s, mat(shield), 10, ry=math.pi / 2), tor)
    # bras droit + arme (ou bras qui tire la corde)
    if tool == 'bow':
        drawn = {'atk0': -1.35, 'atk1': -0.5}.get(pose, aR)
        bowa = {'atk0': -1.55, 'atk1': -1.55}.get(pose, 0.2)
        pr = empty((0, -0.09 * s, 0.21 * s), (0, drawn, 0), tor)
        kid(cyl(0.022 * s, 0.19 * s, 0, 0, -0.19 * s, mat(body), 6), pr)
        pl = empty((0, 0.09 * s, 0.21 * s), (0, bowa, 0), tor)
        kid(cyl(0.022 * s, 0.19 * s, 0, 0, -0.19 * s, mat(body), 6), pl)
        bp = empty((0, 0, -0.2 * s), (0, -bowa - lean, 0), pl)
        tool_geo('bow', s, bp)
        if pose == 'atk0':
            kid(cyl(0.004 * s, 0.32 * s, 0, 0, -0.02 * s, mat('#d8c9a6'), 3, ry=math.pi / 2), bp)
        if pose == 'atk1':
            kid(cyl(0.005 * s, 0.25 * s, 0.35 * s, 0, 0.05 * s, mat('#5a3a22'), 3, ry=math.pi / 2), bp)
    else:
        pr = empty((0, -0.095 * s, 0.21 * s), (0, aR, 0), tor)
        kid(cyl(0.022 * s, 0.19 * s, 0, 0, -0.19 * s, mat(body), 6), pr)
        kid(ball(0.025 * s, 0, 0, -0.2 * s, mat(skin)), pr)
        if tool:
            tp = empty((0, 0, -0.2 * s), (0, tw - aR - lean, 0), pr)
            tool_geo(tool, s, tp)
        pl = empty((0, 0.095 * s, 0.21 * s), (0, aL, 0), tor)
        kid(cyl(0.022 * s, 0.19 * s, 0, 0, -0.19 * s, mat(body), 6), pl)
    return root

def horse_rig(x, y, s, coat, cloth, pose, rider_col, helm, weapon):
    dead = pose == 'dead'
    root = empty((x, y, 0.12 * s if dead else 0), (1.45 if dead else 0, 0, 0))
    ang = {'walk0': (0.55, -0.5), 'walk1': (-0.5, 0.55), 'atk0': (-0.6, 0.3), 'atk1': (0.4, -0.3)}.get(pose, (0.1, -0.1))
    for dx, a in ((0.25, ang[0]), (-0.25, ang[1])):
        for dy in (-0.1, 0.1):
            pv = empty((dx * s, dy * s, 0.47 * s), (0, a * (1 if dy > 0 else 0.7), 0), root)
            kid(cyl(0.04 * s, 0.45 * s, 0, 0, -0.45 * s, mat('#4a3a2a'), 6, 0.032 * s), pv)
    rear = 0.15 if pose == 'atk0' else 0
    kid(ball(0.26 * s, 0, 0, 0.55 * s, mat(coat), sx=1.7, sy=0.8, sz=0.85), root)
    if cloth:
        kid(ball(0.25 * s, 0, 0, 0.5 * s, mat(cloth), sx=1.75, sy=0.9, sz=0.7), root)
    kid(box(0.12 * s, 0.12 * s, 0.35 * s, 0.4 * s, 0, 0.62 * s, mat(coat), ry=-0.5 - rear), root)
    kid(box(0.24 * s, 0.11 * s, 0.11 * s, 0.55 * s, 0, (0.88 + rear) * s, mat(coat), ry=0.3), root)
    kid(box(0.05 * s, 0.06 * s, 0.3 * s, -0.45 * s, 0, 0.35 * s, mat('#3a2a1a'), ry=0.4 + (0.3 if pose.startswith('walk') else 0)), root)
    lean = {'atk0': -0.15, 'atk1': 0.25}.get(pose, 0.05)
    tor = empty((-0.02 * s, 0, 0.66 * s), (0, lean, 0), root)
    kid(cyl(0.1 * s, 0.28 * s, 0, 0, 0, mat(rider_col), 8, 0.08 * s), tor)
    kid(ball(0.075 * s, 0, 0, 0.36 * s, mat('#b8bcc0', 0.3, 0, 0.9) if helm else mat('#e0b48c')), tor)
    if helm:
        kid(cone(0.03 * s, 0.12 * s, 0, 0, 0.42 * s, mat('#c8432b')), tor)
        kid(cyl(0.1 * s, 0.02 * s, 0.02 * s, 0.12 * s, 0.12 * s, mat('#f0b429'), 10, rx=math.pi / 2), tor)
    else:
        kid(cone(0.085 * s, 0.13 * s, 0, 0, 0.36 * s, mat('#4f7a3a')), tor)
    aR = {'atk0': 1.9, 'atk1': -1.3}.get(pose, -0.3)
    tw = ({'atk0': 0.9, 'atk1': 1.55}.get(pose, 0.45) if weapon == 'lance' else {'atk0': -0.8, 'atk1': 1.7}.get(pose, 0.3))
    pr = empty((0, -0.12 * s, 0.26 * s), (0, aR, 0), tor)
    kid(cyl(0.025 * s, 0.2 * s, 0, 0, -0.2 * s, mat(rider_col), 6), pr)
    tp = empty((0, 0, -0.2 * s), (0, tw - aR - lean, 0), pr)
    tool_geo(weapon, s, tp)
    return root

TROOPS = {
    'bandits': dict(hat='hood', pos=[(-0.3, 0.12, '#3a3a2e', 'axe', '#6b4426'), (0.05, 0.28, '#5a2a22', 'spear', None), (0.32, 0.02, '#4a3a2a', 'axe', '#6b4426'), (-0.05, -0.22, '#2e3a3a', 'axe', None)]),
    'milice': dict(hat='helm', pos=[(x, y, '#8f3b26', 'spear', '#f0b429') for (x, y) in [(-0.3, 0.1), (0.05, 0.25), (0.35, 0.05), (-0.1, -0.2), (0.25, -0.3)]]),
    'lancier': dict(hat='helm', pos=[(x, y, '#2f5f9a', 'pike', 'tall') for (x, y) in [(-0.35, 0.1), (-0.05, 0.25), (0.25, 0.1), (-0.2, -0.18), (0.1, -0.25)]]),
    'archer': dict(hat='hood', pos=[(x, y, '#4f7a3a', 'bow', None) for (x, y) in [(-0.3, 0.12), (0.05, 0.26), (0.35, 0.06), (-0.05, -0.2)]]),
}

def m_pose(unit, pose):
    if unit in TROOPS:
        d = TROOPS[unit]
        for j, (x, y, body, tool, sh) in enumerate(d['pos']):
            figure(x, y, body, 1.25, d['hat'], tool, sh, pose, flip=bool(j % 2))
    elif unit == 'cavalier':
        for j, (x, y, c) in enumerate([(-0.28, 0.12, '#8a5a32'), (0.3, -0.12, '#5a3a22')]):
            p = pose if not pose.startswith('walk') or j % 2 == 0 else ('walk1' if pose == 'walk0' else 'walk0')
            horse_rig(x, y, 0.95, c, None, p, '#7a5534', False, 'sword')
    elif unit == 'chevalier':
        horse_rig(0, 0, 1.3, '#e9e4d8', '#2f5f9a', pose, '#9aa0a6', True, 'lance')

POSE_UNITS = ['bandits', 'milice', 'lancier', 'archer', 'cavalier', 'chevalier']
POSE_NAMES = ['walk0', 'walk1', 'atk0', 'atk1', 'dead']
for u in POSE_UNITS:
    for p in POSE_NAMES:
        SPRITES['p_%s_%s' % (u, p)] = ((lambda u=u, p=p: m_pose(u, p)), 0.0)
        ROT['p_%s_%s' % (u, p)] = -0.6 if u in ('cavalier', 'chevalier') else -0.5
NEW_POSES = ['p_%s_%s' % (u, p) for u in POSE_UNITS for p in POSE_NAMES]

# ================================================================ v3.3 : cheval redessiné
HORSE_GAIT = {  # (épaule/hanche avant, genou avant, hanche arrière, jarret arrière) pour les paires gauche/droite
    'idle': ((0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0)),
    'walk0': ((-0.55, 0.9, 0.45, -0.5), (0.35, 0.1, -0.35, -0.1)),
    'walk1': ((0.35, 0.1, -0.35, -0.1), (-0.55, 0.9, 0.45, -0.5)),
    'atk0': ((-0.8, 1.3, 0.15, -0.2), (-0.7, 1.1, 0.1, -0.15)),
    'atk1': ((0.3, 0.2, -0.4, -0.2), (0.25, 0.15, -0.35, -0.15)),
    'dead': ((0.3, 0.4, -0.3, -0.3), (0.1, 0.2, -0.2, -0.2)),
}

def horse_rig(x, y, s, coat, cloth, pose, rider_col, helm, weapon, mane=None):
    dead = pose == 'dead'
    root = empty((x, y, 0.16 * s if dead else 0), (1.5 if dead else 0, 0, 0))
    mc = mat(coat); dk = mat(mane or ('#d8d0c0' if coat in ('#e9e4d8', '#f0ece4') else '#2e2016'))
    hoof = mat('#2a2420', 0.5)
    rear = 0.22 if pose == 'atk0' else 0.0
    body = empty((0, 0, 0), (0, -rear, 0), root)        # le corps se cabre en armant
    # tronc : poitrail, ventre, croupe
    kid(ball(0.2 * s, 0.0, 0, 0.66 * s, mc, sx=1.55, sy=0.95, sz=1.0, sub=2), body)
    kid(ball(0.185 * s, 0.27 * s, 0, 0.7 * s, mc, sx=1.0, sy=0.92, sz=1.05, sub=2), body)
    kid(ball(0.2 * s, -0.27 * s, 0, 0.72 * s, mc, sx=1.05, sy=1.0, sz=1.0, sub=2), body)
    # jambes à deux segments, genou et sabot
    gait = HORSE_GAIT.get(pose, HORSE_GAIT['idle'])
    for side, g in ((1, gait[0]), (-1, gait[1])):
        for front, (hip, knee) in ((True, (g[0], g[1])), (False, (g[2], g[3]))):
            px = (0.3 if front else -0.3) * s
            pv = empty((px, side * 0.1 * s, 0.6 * s), (0, hip, 0), body)
            kid(cyl(0.055 * s, 0.3 * s, 0, 0, -0.3 * s, mc, 8, 0.042 * s), pv)
            kn = empty((0, 0, -0.3 * s), (0, knee, 0), pv)
            kid(ball(0.042 * s, 0, 0, 0, mc), kn)
            kid(cyl(0.032 * s, 0.26 * s, 0, 0, -0.26 * s, mc, 8, 0.028 * s), kn)
            kid(cyl(0.04 * s, 0.05 * s, 0, 0, -0.3 * s, hoof, 8, 0.045 * s), kn)
    # encolure, tête, oreilles, crinière
    nk = empty((0.36 * s, 0, 0.78 * s), (0, 0.55, 0), body)
    kid(cyl(0.1 * s, 0.4 * s, 0, 0, 0, mc, 8, 0.065 * s), nk)
    for i in range(6):
        kid(box(0.03 * s, 0.025 * s, 0.07 * s, -0.08 * s + i * 0.004 * s, 0, 0.04 * s + i * 0.065 * s, dk, ry=-0.2), nk)
    hd_ = empty((0, 0, 0.4 * s), (0, 1.35, 0), nk)
    kid(cyl(0.075 * s, 0.32 * s, 0, 0, -0.03 * s, mc, 8, 0.045 * s), hd_)
    kid(ball(0.05 * s, 0.0, 0, 0.29 * s, mat('#3a2a20') if coat not in ('#e9e4d8',) else mat('#bfb5a5'), sx=1.0, sy=1.0, sz=0.8), hd_)
    for sd in (-1, 1):
        kid(cone(0.025 * s, 0.08 * s, -0.06 * s, sd * 0.04 * s, -0.02 * s, mc, 5), hd_).rotation_euler = (0, -1.4, 0)
        kid(ball(0.012 * s, 0.035 * s, sd * 0.06 * s, 0.05 * s, mat('#111111', 0.3)), hd_)
    kid(box(0.012 * s, 0.16 * s, 0.012 * s, 0.03 * s, 0, 0.18 * s, mat('#4a2e1a')), hd_)       # bride
    # queue
    tl = empty((-0.48 * s, 0, 0.78 * s), (0, -2.5 + (0.45 if pose.startswith('walk') or pose == 'atk1' else 0), 0), body)
    kid(cyl(0.05 * s, 0.42 * s, 0, 0, 0, dk, 7, 0.015 * s), tl)
    # caparaçon, selle, rênes
    if cloth:
        kid(ball(0.215 * s, 0.0, 0, 0.6 * s, mat(cloth), sx=1.75, sy=1.02, sz=0.72, sub=2), body)
        kid(box(0.22 * s, 0.3 * s, 0.03 * s, 0.33 * s, 0, 0.6 * s, mat('#f0b429', 0.5)), body)
    kid(box(0.24 * s, 0.24 * s, 0.05 * s, -0.02 * s, 0, 0.84 * s, mat('#5a3420')), body)
    kid(box(0.05 * s, 0.26 * s, 0.07 * s, 0.1 * s, 0, 0.87 * s, mat('#4a2a18')), body)
    kid(cyl(0.006 * s, 0.36 * s, 0.18 * s, 0, 0.95 * s, mat('#3a2414'), 4, ry=1.0), body)
    # cavalier assis, jambes de part et d'autre
    lean = {'atk0': -0.15, 'atk1': 0.25}.get(pose, 0.05)
    tor = empty((-0.02 * s, 0, 0.88 * s), (0, lean, 0), body)
    for sd in (-1, 1):
        lg = empty((0.02 * s, sd * 0.12 * s, 0.02 * s), (0, -0.5, 0), tor)
        kid(cyl(0.03 * s, 0.24 * s, 0, 0, -0.22 * s, mat('#4a3a2a'), 6), lg)
    kid(cyl(0.1 * s, 0.28 * s, 0, 0, 0, mat(rider_col), 8, 0.08 * s), tor)
    kid(ball(0.075 * s, 0, 0, 0.36 * s, mat('#b8bcc0', 0.3, 0, 0.9) if helm else mat('#e0b48c')), tor)
    if helm:
        kid(cone(0.03 * s, 0.12 * s, 0, 0, 0.42 * s, mat('#c8432b')), tor)
        kid(cyl(0.1 * s, 0.02 * s, 0.03 * s, 0.13 * s, 0.13 * s, mat('#f0b429'), 10, rx=math.pi / 2), tor)
    else:
        kid(cone(0.085 * s, 0.13 * s, 0, 0, 0.36 * s, mat('#4f7a3a')), tor)
    aR = {'atk0': 1.9, 'atk1': -1.3}.get(pose, -0.3)
    tw = ({'atk0': 0.9, 'atk1': 1.55}.get(pose, 0.45) if weapon == 'lance' else {'atk0': -0.8, 'atk1': 1.7}.get(pose, 0.3))
    pr = empty((0, -0.12 * s, 0.26 * s), (0, aR, 0), tor)
    kid(cyl(0.025 * s, 0.2 * s, 0, 0, -0.2 * s, mat(rider_col), 6), pr)
    tp = empty((0, 0, -0.2 * s), (0, tw - aR - lean, 0), pr)
    tool_geo(weapon, s, tp)
    return root

def m_cavalier():
    for j, (x, y, c) in enumerate([(-0.3, 0.14, '#8a5a32'), (0.32, -0.14, '#5a3a22')]):
        horse_rig(x, y, 0.9, c, None, 'idle', '#7a5534', False, 'sword')

def m_chevalier():
    horse_rig(0, 0, 1.25, '#e9e4d8', '#2f5f9a', 'idle', '#9aa0a6', True, 'lance')

def m_pose_cav(unit, pose):
    if unit == 'cavalier':
        for j, (x, y, c) in enumerate([(-0.3, 0.14, '#8a5a32'), (0.32, -0.14, '#5a3a22')]):
            p = pose if not pose.startswith('walk') or j % 2 == 0 else ('walk1' if pose == 'walk0' else 'walk0')
            horse_rig(x, y, 0.9, c, None, p, '#7a5534', False, 'sword')
    else:
        horse_rig(0, 0, 1.25, '#e9e4d8', '#2f5f9a', pose, '#9aa0a6', True, 'lance')

SPRITES['u_cavalier'] = (m_cavalier, 0.0)
SPRITES['u_chevalier'] = (m_chevalier, 0.0)
for u in ('cavalier', 'chevalier'):
    for p in POSE_NAMES:
        SPRITES['p_%s_%s' % (u, p)] = ((lambda u=u, p=p: m_pose_cav(u, p)), 0.0)
HORSE_SPRITES = ['u_cavalier', 'u_chevalier'] + ['p_%s_%s' % (u, p) for u in ('cavalier', 'chevalier') for p in POSE_NAMES]
