#!/usr/bin/env python3
"""Builds and renders the splintered Havana box with the evaluation module in it. Run with a Python that has bpy:
     python scene.py OUTDIR [scale_percent samples] [variants]
Two variants are rendered (DIP switches all LO, all HI); the plug-in shows each switch from the right one.
Coordinates are interface pixels (1180 x 760), 100 px = 1 unit. Also writes layout.json."""
import bpy, json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board as evm
from mathutils import Vector, Matrix
H = os.path.dirname(os.path.abspath(__file__))
W, HH = 1180, 760
CAM = 30.0
random.seed(4222)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
layout = {}

def V(x, y, z=0.0): return Vector(((x - W / 2) / 100, (HH / 2 - y) / 100, z))
def proj(v):
    k = CAM / (CAM - v.z); return (v.x * k * 100 + W / 2, HH / 2 - v.y * k * 100, k)

# ------------------------------------------------------------------ materials
def mat(name, col, rough=.5, metal=0., bump=None, emit=None, coat=0., trans=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree; b = n.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat; b.inputs['Transmission Weight'].default_value = trans
    if emit: b.inputs['Emission Color'].default_value = (*emit[0], 1); b.inputs['Emission Strength'].default_value = emit[1]
    if bump:
        t = n.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = bump[0]; t.inputs['Detail'].default_value = 6
        c = n.nodes.new('ShaderNodeTexCoord'); n.links.new(c.outputs['Object'], t.inputs['Vector'])
        u = n.nodes.new('ShaderNodeBump'); u.inputs['Strength'].default_value = bump[1]; u.inputs['Distance'].default_value = .02
        n.links.new(t.outputs['Fac'], u.inputs['Height']); n.links.new(u.outputs['Normal'], b.inputs['Normal'])
        r = n.nodes.new('ShaderNodeMapRange'); r.inputs['To Min'].default_value = max(0, rough - .14); r.inputs['To Max'].default_value = min(1, rough + .2)
        n.links.new(t.outputs['Fac'], r.inputs['Value']); n.links.new(r.outputs['Result'], b.inputs['Roughness'])
    return m

def wood(name, dark, light, stretch=(1.1, 16, 16), rough=.5, coat=.15, wear=0.):
    m = mat(name, light, rough, coat=coat); n = m.node_tree; b = n.nodes['Principled BSDF']; N = n.nodes.new; L = n.links.new
    c = N('ShaderNodeTexCoord'); mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; L(c.outputs['Object'], mp.inputs['Vector'])
    a = N('ShaderNodeTexNoise'); a.inputs['Scale'].default_value = 1.2; a.inputs['Detail'].default_value = 9; a.inputs['Distortion'].default_value = 1.1; L(mp.outputs['Vector'], a.inputs['Vector'])
    f = N('ShaderNodeTexNoise'); f.inputs['Scale'].default_value = 9; f.inputs['Detail'].default_value = 4; L(mp.outputs['Vector'], f.inputs['Vector'])
    mx = N('ShaderNodeMix'); mx.inputs[0].default_value = .35; L(a.outputs['Fac'], mx.inputs[2]); L(f.outputs['Fac'], mx.inputs[3])
    r = N('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .34; r.color_ramp.elements[1].position = .66
    r.color_ramp.elements[0].color = (*dark, 1); r.color_ramp.elements[1].color = (*light, 1); L(mx.outputs[0], r.inputs['Fac'])
    out = r.outputs['Color']
    if wear:
        g = N('ShaderNodeTexNoise'); g.inputs['Scale'].default_value = 1.3; g.inputs['Detail'].default_value = 8; L(c.outputs['Object'], g.inputs['Vector'])
        q = N('ShaderNodeValToRGB'); q.color_ramp.elements[0].position = .42; q.color_ramp.elements[1].position = .7; q.color_ramp.elements[0].color = (1, 1, 1, 1); q.color_ramp.elements[1].color = (1 - wear,) * 3 + (1,)
        L(g.outputs['Fac'], q.inputs['Fac']); k = N('ShaderNodeMix'); k.data_type = 'RGBA'; k.blend_type = 'MULTIPLY'; k.inputs[0].default_value = 1; L(out, k.inputs[6]); L(q.outputs['Color'], k.inputs[7]); out = k.outputs[2]
    L(out, b.inputs['Base Color']); u = N('ShaderNodeBump'); u.inputs['Strength'].default_value = .35; u.inputs['Distance'].default_value = .012; L(mx.outputs[0], u.inputs['Height']); L(u.outputs['Normal'], b.inputs['Normal'])
    return m

def image_mat(name, path, rough=.6, alpha=False, tint=None, coat=0.):
    m = mat(name, (1, 1, 1), rough, coat=coat); n = m.node_tree; b = n.nodes['Principled BSDF']; t = n.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path)
    if tint: b.inputs['Base Color'].default_value = (*tint, 1); t.image.colorspace_settings.name = 'Non-Color'; n.links.new(t.outputs['Color'], b.inputs['Alpha'])
    else:
        n.links.new(t.outputs['Color'], b.inputs['Base Color'])
        if alpha: n.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    return m

M = dict(
    table=wood('table', (.010, .006, .004), (.040, .022, .013), (.5, 7, 7), .5, .15, .5),
    cedar=wood('cedar', (.20, .072, .026), (.47, .205, .082), rough=.62, coat=.05, wear=.6), cedarv=wood('cedarv', (.20, .072, .026), (.47, .205, .082), (16, 1.1, 16), .62, .05, .6),
    raw=wood('raw', (.42, .22, .105), (.70, .44, .245), (1.6, 22, 22), .85, 0, .25), rawv=wood('rawv', (.42, .22, .105), (.70, .44, .245), (22, 1.6, 22), .85, 0, .25),
    floor=wood('floor', (.13, .052, .022), (.33, .15, .066), (1.1, 13, 13), .8, 0, .6), lid=wood('lid', (.27, .108, .040), (.56, .27, .115), (.8, 14, 14), .6, .05, .45),
    steel=mat('steel', (.62, .62, .64), .22, 1, (6, .1)), brass=mat('brass', (.66, .42, .13), .28, 1, (6, .2)), gold=mat('gold', (.80, .55, .20), .25, 1), solder=mat('solder', (.72, .73, .76), .25, 1),
    black=mat('black', (.012, .012, .014), .42, bump=(10, .1)), ic=mat('ic', (.017, .017, .018), .6), bake=mat('bake', (.016, .013, .012), .22, coat=.5, bump=(5, .05)), white=mat('white', (.8, .8, .77), .4),
    term=mat('term', (.02, .20, .08), .4), can=mat('can', (.70, .70, .72), .25, 1), canmark=mat('canmark', (.02, .02, .03), .4), ceram=mat('ceram', (.36, .23, .12), .5), res=mat('res', (.014, .014, .016), .35), film=mat('film', (.50, .42, .26), .4),
    tant=mat('tant', (.62, .36, .05), .4), poly=mat('poly', (.03, .03, .035), .4), red=mat('red', (.40, .010, .008), .4), rust=mat('rust', (.16, .06, .03), .8, .4, (12, .6)), rubber=mat('rubber', (.012, .012, .013), .5, bump=(20, .15)),
    dark=mat('dark', (.018, .008, .004), .95), ledoff=mat('ledoff', (.26, .015, .012), .15, coat=.6))

# ------------------------------------------------------------------ geometry
board = bpy.data.objects.new('board', None); sc.collection.objects.link(board)
BX, BY, BZ, BROT = 78 + evm.W / 2, 134 + evm.HT / 2, .20, 0.0
board.matrix_world = Matrix.Translation(V(BX, BY, BZ)) @ Matrix.Rotation(BROT, 4, 'Z')

def on_board(x, y, z=0.0):
    """board pixel (origin top left of the PCB) -> parent space"""
    return Vector(((x - evm.W / 2) / 100, (evm.HT / 2 - y) / 100, z))
def bw(x, y, z=0.0): return board.matrix_world @ on_board(x, y, z)

def finish(o, m, bevel=0, parent=None, smooth=False, seg=2):
    if m is not None: o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if parent: o.parent = parent
    return o
def box(x, y, w, h, z0, z1, m, bevel=.01, rot=0, onb=False):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.scale = (w / 100, h / 100, z1 - z0); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    p = on_board(x, y) if onb else V(x, y); o.location = (p.x, p.y, (z0 + z1) / 2); o.rotation_euler.z = math.radians(rot); return finish(o, m, bevel, board if onb else None)
def cyl(x, y, r, z0, z1, m, bevel=.01, onb=False, n=48, r2=None):
    if r2 is None: bpy.ops.mesh.primitive_cylinder_add(radius=r / 100, depth=z1 - z0, vertices=n)
    else: bpy.ops.mesh.primitive_cone_add(radius1=r / 100, radius2=r2 / 100, depth=z1 - z0, vertices=n)
    o = bpy.context.object; p = on_board(x, y) if onb else V(x, y); o.location = (p.x, p.y, (z0 + z1) / 2)
    for q in o.data.polygons: q.use_smooth = len(q.vertices) == 4
    return finish(o, m, bevel, board if onb else None)
def ball(x, y, r, z, m, onb=False, sq=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r / 100, segments=24, ring_count=14); o = bpy.context.object; p = on_board(x, y) if onb else V(x, y); o.location = (p.x, p.y, z); o.scale.z = sq
    return finish(o, m, 0, board if onb else None, True)
def plane(x, y, w, h, z, m, rot=0, onb=False):
    bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object; o.scale = (w / 100, h / 100, 1); p = on_board(x, y) if onb else V(x, y); o.location = (p.x, p.y, z); o.rotation_euler.z = math.radians(rot)
    return finish(o, m, 0, board if onb else None)
def wire(pts, r, m):
    c = bpy.data.curves.new('w', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r / 100; c.bevel_resolution = 4; c.resolution_u = 14; s = c.splines.new('NURBS'); s.points.add(len(pts) - 1)
    for q, p in zip(s.points, pts): q.co = (*p, 1)
    s.use_endpoint_u = True; s.order_u = 4; o = bpy.data.objects.new('w', c); sc.collection.objects.link(o); c.materials.append(m); return o
def label(name, x, y, w, h, z, rot): 
    m = bpy.data.materials.get('l_' + name) or image_mat('l_' + name, f'{H}/lab/{name}.png', .75, True); return plane(x, y, w, h, z, m, rot)
def decal(name, x, y, w, h, z, rot, tint): return plane(x, y, w, h, z, image_mat('d_' + name, f'{H}/lab/{name}.png', .9, tint=tint), rot)
def screw(x, y, z, r=5, m='steel', onb=False):
    cyl(x, y, r, z, z + .035, M[m], .012, onb); box(x, y, r * 1.7, 1.2, z + .03, z + .037, M['black'], 0, random.uniform(0, 180), onb)

# ------------------------------------------------------------------ splintered cedar
def mesh(name, vs, fs, m, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.update(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    for q in (m if isinstance(m, (list, tuple)) else [m]): me.materials.append(q)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return o
HEX = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]
class Batch:
    """many small solids in one mesh; material slot 1 is freshly broken wood"""
    def __init__(s): s.v, s.f, s.m = [], [], []
    def add(s, vs, fs, ms): n = len(s.v); s.v += vs; s.f += [tuple(n + i for i in q) for q in fs]; s.m += ms
    def done(s, name, mats): o = mesh(name, s.v, s.f, mats); [setattr(p, 'material_index', i) for p, i in zip(o.data.polygons, s.m)]; return o
def sliver(b, p, d, up, ln, w, h, slot=1):
    """a tapering splinter: fat torn root, needle tip, slightly bent"""
    d = d.normalized(); s = d.cross(up).normalized(); u = s.cross(d); vs = []; bend = random.uniform(-.10, .16) * ln; off = random.uniform(-.06, .06) * ln
    for t, k in ((0, 1), (.35, random.uniform(.7, 1.05)), (.72, random.uniform(.3, .6)), (1, .04)):
        c = p + d * ln * t + u * bend * t * t + s * off * t * t
        for a, q in ((-1, 0), (1, 0), (1, 1), (-1, 1)): vs.append(tuple(c + s * a * w * k / 2 + u * q * h * k))
    fs = [(0, 3, 2, 1), (12, 13, 14, 15)] + [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(3) for j in range(4)]; b.add(vs, fs, [slot] * len(fs))
def wall(x0, y0, x1, y1, t, ztop, breaks, mats, strips=7, seed=0):
    """A box side built from grain strips. breaks = (centre, half width, depth) in px along the wall: there the wood is torn down."""
    random.seed(seed); a, e = V(x0, y0), V(x1, y1); L = (e - a).length * 100; d = (e - a).normalized(); n = Vector((-d.y, d.x, 0)); up = Vector((0, 0, 1)); b = Batch()
    def top(s, k):
        z = ztop
        for c, w, dep in breaks:
            q = abs(s - c) / w
            if q < 1.25: z = min(z, ztop - dep * max(0, 1 - max(0, q - .55) / .7) * (1 + .25 * math.sin(s * .31 + k * 1.7)))
        return max(-.10, z)
    for k in range(strips):
        o = (k - (strips - 1) / 2) * t / strips; w = t / strips * .97; s = 0
        while s < L:
            broken = any(abs(s - c) < 1.3 * hw for c, hw, _ in breaks); ln = random.uniform(9, 30) if broken else random.uniform(30, 130); s1 = min(L, s + ln); z = top((s + s1) / 2, k); torn = z < ztop - .03
            z += random.uniform(-.10, .10) if torn else random.uniform(-.012, .006); j = 11 if torn else 1.2; P = []
            for q, sign in ((s, -1), (s1, 1)):
                for a2, zz in ((-1, -.15), (1, -.15), (1, z), (-1, z)): r = random.uniform(-j, j) if zz > 0 or torn else 0; P.append(tuple(a + d * (max(0, min(L, q + r)) / 100) + n * ((o + a2 * w / 2) / 100) + up * (zz + (random.uniform(-.07, .07) if torn and zz == z else 0))))
            fs = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]; b.add(P, fs, [1 if torn else 0] * 2 + [0, 0, 1 if torn else 0, 0])
            if torn and random.random() < .5: sliver(b, a + d * (s / 100) + n * (o / 100) + up * (z - .05), d * random.choice((-1, 1)) + up * random.uniform(.05, .75) + n * random.uniform(-.35, .35), up, random.uniform(.14, .62), random.uniform(.045, .13), random.uniform(.02, .055), random.choice((0, 0, 1)))
            s = s1
    for _ in range(int(L / 9)):                               # lifted grain along the sound edge
        s = random.uniform(10, L - 10); side = random.choice((-1, 1)); z = top(s, 0)
        sliver(b, a + d * (s / 100) + n * (side * t * random.uniform(.30, .52) / 100) + up * (z - random.uniform(.0, .10)), d * random.choice((-1, 1)) + n * side * random.uniform(.02, .30) + up * random.uniform(0, .22), up, random.uniform(.12, .55), random.uniform(.010, .035), random.uniform(.008, .022), random.choice((0, 1)))
    return b.done('wall', mats)
def crack(x, y, ln, w, z, ang=0, seed=0):
    """a dark split running with the grain, with a pale lip"""
    random.seed(seed); n = 16; vs = []; c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang)); wob = 0
    for i in range(n + 1):
        t = i / n; wob += random.uniform(-1.3, 1.3); hw = w / 2 * math.sin(math.pi * min(1, t * 1.02)) ** .6 * random.uniform(.6, 1.2) if t < 1 else 0
        for q in (-hw, hw): u, v = (t - .5) * ln, wob + q; vs.append(tuple(V(x + u * c - v * s, y + u * s + v * c, z)))
    mesh('crack', vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], M['dark'])
    o = mesh('lip', [(a[0] + .012, a[1] + .012, a[2] - .0006) for a in vs], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], M['raw'])

plane(590, 380, 1700, 1200, -.16, M['table'])
X0, X1, Y0, Y1, T, ZT = 30, 1150, 78, 748, 24, 1.05
b = Batch(); y = Y0 + 8                                       # floor boards, gaps showing
while y < Y1 - 8:
    h = random.uniform(70, 120); h = min(h, Y1 - 8 - y); box(590, y + h / 2, X1 - X0 - 12, h - 1.6, -.15, random.uniform(-.012, 0), M['floor'], .008); y += h
wall(X0 + T / 2, Y1, X0 + T / 2, Y0, T, ZT, [(120, 40, .55), (640, 60, .75)], [M['cedarv'], M['rawv']], seed=11)
wall(X1 - T / 2, Y1, X1 - T / 2, Y0, T, ZT, [(0, 70, .8), (420, 46, .45), (668, 44, .7)], [M['cedarv'], M['rawv']], seed=12)
wall(X0, Y0 + T / 2, X1, Y0 + T / 2, T, ZT, [(40, 55, .7), (236, 62, 1.02), (608, 62, 1.02), (420, 26, .35), (1075, 60, .75)], [M['cedar'], M['raw']], seed=13)
wall(X0, Y1 - T / 2, X1, Y1 - T / 2, T, ZT, [(20, 40, .6), (560, 60, .35), (1080, 90, .85)], [M['cedar'], M['raw']], seed=14)
# paper edging, half of it gone
for i, (x, y, w, h, r) in enumerate(((X0 + 12, 372, 300, 21, 90.4), (X1 - 12, 250, 230, 21, -89.4), (870, Y0 + 12, 250, 21, .4), (285, Y1 - 12, 330, 21, -.3))): label(f'edge{i % 3}', x, y, w, h, ZT + .012, r)

# the snapped-off lid, nailed across the front as a face plate
def slab(x0, x1, y0, y1, z0, z1, seed):
    random.seed(seed); b = Batch(); y = y0; k = 0
    while y < y1:
        h = min(random.uniform(5, 13), y1 - y); a, e = x0 + random.uniform(-6, 26) + (14 if k % 3 else 0), x1 + random.uniform(-46, 10) - (18 if k % 4 == 1 else 0); z = z1 + random.uniform(-.006, .004); P = []
        for q, sg in ((a, -1), (e, 1)):
            for yy, zz in ((y + h, z0), (y, z0), (y, z), (y + h, z)): P.append(tuple(V(q + random.uniform(-9, 9), yy, zz)))
        b.add(P, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], [1, 1, 0, 0, 0, 0])
        for q, sg in ((a, -1), (e, 1)):
            for _ in range(2): sliver(b, V(q - sg * 8, y + random.uniform(0, h), random.uniform(z0 + .02, z1 - .03)), Vector((sg, random.uniform(-.22, .22), random.uniform(-.12, .3))), Vector((0, 0, 1)), random.uniform(.12, .52), random.uniform(.02, .06), random.uniform(.015, .04))
        y += h; k += 1
    for _ in range(46):
        x = random.uniform(x0 + 20, x1 - 60); yy, sg = random.choice(((y0, 1), (y1, -1))); sliver(b, V(x, yy, z1 - random.uniform(.01, .06)), Vector((random.choice((-1, 1)), sg * random.uniform(.03, .28), random.uniform(0, .12))), Vector((0, 0, 1)), random.uniform(.12, .5), random.uniform(.012, .035), random.uniform(.01, .025), random.choice((0, 1)))
    return b.done('lid', [M['lid'], M['raw']])
slab(74, 1104, 636, 722, .04, .24, 21); ZL = .2475
decal('title', 556, 681, 330, 77, ZL, 0, (.012, .005, .003)); decal('stamp', 200, 680, 76, 76, ZL, -7, (.016, .006, .003)); label('label', 908, 680, 190, 76, ZL + .003, 1.4)
for i, (x, y, l, w) in enumerate(((330, 650, 170, 2.6), (400, 712, 210, 3.0), (764, 700, 90, 2.4), (740, 646, 150, 2.4), (130, 655, 60, 2.4))): crack(x, y, l, w, ZL - .001, random.uniform(-1.2, 1.2), 30 + i)
for x, y in ((112, 654), (112, 706), (1050, 656), (1048, 706)): cyl(x, y, 4.6, ZL - .03, ZL + .02, M['rust'], .01)
for i, (x, y, l, a) in enumerate(((1012, 175, 150, 0), (955, 560, 130, 0), (1030, 470, 120, 0))): crack(x, y, l, 3, .002, a, 50 + i)
random.seed(77); b = Batch()                                  # chips and needles shed over the floor and bench
for _ in range(120):
    x, y = random.choice(((random.uniform(60, 1120), random.uniform(606, 632)), (random.uniform(836, 1122), random.uniform(110, 600)), (random.uniform(20, 1160), random.uniform(30, 76)), (random.uniform(4, 28), random.uniform(100, 740)), (random.uniform(1152, 1176), random.uniform(100, 740))))
    z = .01 if 54 < x < 1126 and y > 100 else -.15; a = random.gauss(0, .5); sliver(b, V(x, y, z), Vector((math.cos(a), math.sin(a), random.uniform(0, .06))), Vector((0, 0, 1)), random.uniform(.05, .34), random.uniform(.012, .05), random.uniform(.008, .03), 0)
b.done('chips', [M['raw']])

# ------------------------------------------------------------------ the evaluation module, factory clean
board_w, board_h = evm.W, evm.HT
box(board_w / 2, board_h / 2, board_w, board_h, -.06, 0, mat('fr4', (.10, .14, .08), .5), 0, 0, True); plane(board_w / 2, board_h / 2, board_w, board_h, .002, image_mat('pcb', f'{H}/pcb.png', .3, coat=.4), 0, True)
for x, y in ((12, 12), (board_w - 12, 12), (12, board_h - 12), (board_w - 12, board_h - 12)): cyl(x, y, 6, -.2, -.06, M['steel'], 0, True)
cream = mat('cream', (.72, .60, .42), .5); amber = mat('amber', (.55, .33, .10), .4); clear = mat('clear', (.80, .78, .70), .2, coat=.6); btn = mat('btn', (.62, .57, .47), .4)
def lay(x, y0, y1, r, z, m, bevel=.01, r2=None):
    """a round part lying on the board, axis from edge to edge (y0 above y1)"""
    if r2 is None: bpy.ops.mesh.primitive_cylinder_add(radius=r / 100, depth=abs(y1 - y0) / 100, vertices=56)
    else: bpy.ops.mesh.primitive_cone_add(radius1=r / 100, radius2=r2 / 100, depth=abs(y1 - y0) / 100, vertices=56)
    o = bpy.context.object; p = on_board(x, (y0 + y1) / 2); o.location = (p.x, p.y, z); o.rotation_euler = (-math.pi / 2, 0, 0)
    for q in o.data.polygons: q.use_smooth = len(q.vertices) == 4
    return finish(o, m, bevel, board)
def pads(x, y, w, h, vertical, dz=.035):
    for s in (-1, 1): box(x + (0 if vertical else s * w * .40), y + (s * h * .40 if vertical else 0), w * 1.02 if vertical else w * .24, h * .24 if vertical else h * 1.02, .002, dz, M['solder'], .003, 0, True)
def gull(x, y, w, h, n, z=.10, mt='ic', v=0, reach=3.0):
    """w runs along the pin rows, h across; v turns the part so the pins face left and right"""
    B = (lambda dx, dy, a, b, *r: box(x + dy, y + dx, b, a, *r, 0, True)) if v else (lambda dx, dy, a, b, *r: box(x + dx, y + dy, a, b, *r, 0, True))
    if v: w, h = h, w
    B(0, 0, w, h, .015, z, M[mt], .008); pitch = w * .92 / n
    for k in range(n):
        for s in (-1, 1): B((k - (n - 1) / 2) * pitch, s * (h / 2 + reach / 2), pitch * .46, reach + 1, .004, .035, M['solder'], .003)
    cyl(x - (h if v else w) / 2 + 3, y + ((-w if v else h) / 2 + (3 if v else -3)), 1.0, z - .002, z + .001, M['black'], 0, True)
def part(q):
    k, x, y, w, h = q['kind'], q['x'], q['y'], q['w'], q['h']; vert = h > w
    if k in ('res', 'resw', 'cap', 'film', 'tant', 'poly', 'melf'):
        z, m = dict(res=(.035, 'res'), resw=(.045, 'res'), cap=(.055, 'ceram'), film=(.06, 'film'), tant=(.10, 'poly'), poly=(.14, 'ambr'), melf=(.10, 'ic'))[k]; m = amber if m == 'ambr' else M[m]
        box(x, y, w * (.94 if vert else .72), h * (.72 if vert else .94), .004, z, m, .008, 0, True); pads(x, y, w, h, vert, z * (.96 if k in ('res', 'cap', 'film') else .5))
        if k in ('tant', 'melf'): box(x - (0 if vert else w * .24), y - (h * .24 if vert else 0), w * (.92 if vert else .10), h * (.10 if vert else .92), z - .001, z + .002, M['white'], 0, 0, True)
        if k == 'poly': box(x - w * .28, y, w * .10, h * .92, z - .001, z + .002, M['canmark'], 0, 0, True)
        if k == 'resw': box(x, y, w * .22, h * .45, z, z + .001, M['white'], 0, 0, True)
    elif k in ('soic', 'msop', 'rnet'): gull(x, y, w, h, q['pins'], .10 if k == 'soic' else .07 if k == 'msop' else .045, 'ic' if k != 'rnet' else 'res', q.get('v', 0), 3.0 if k != 'rnet' else 1.6)
    elif k == 'sot5': gull(x, y, w * .9, h * .55, 3, .07, reach=2.4)
    elif k in ('sot', 'sotv'):
        t = k == 'sotv'; B = (lambda dx, dy, a, b, *r: box(x + dy, y - dx, b, a, *r, 0, True)) if t else (lambda dx, dy, a, b, *r: box(x + dx, y + dy, a, b, *r, 0, True)); L, C = (h, w) if t else (w, h)
        B(0, 0, L * .50, C * .92, .01, .12, M['ic'], .01); B(L * .34, 0, L * .3, C * .5, .004, .03, M['solder'], .004)
        for i in (-1, 0, 1): B(-L * .36, i * C * .32, L * .24, C * .13, .004, .03, M['solder'], .004)
    elif k == 'ecap':
        r = w * .46; f = q.get('face', 0); box(x, y, w, h, 0, .05, M['black'], .02, 0, True); cyl(x, y, r, .04, .40, M['can'], .025, True); dx, dy = (-f * r * .56, 0) if f else (0, -r * .56)
        o = cyl(x + dx, y + dy, r * .44, .398, .4015, M['canmark'], 0, True); o.scale.x, o.scale.y = (.66, 1.45) if f else (1.45, .66)
        for s in (-1, 1): box(x + (s * w * .56 if f else 0), y + (0 if f else s * h * .56), 5, 5, .004, .03, M['solder'], .003, 0, True)
    elif k == 'term':
        s = q['pinsat']; box(x, y, w, h, 0, .42, M['black'], .014, 0, True); box(x, y - s * h * .10, w * .99, 1, .418, .423, M['bake'], 0, 0, True)
        for i in range(4): xx = x + (i - 1.5) * w / 4; cyl(xx, y - s * h * -.02 - s * 1, 4.6, .415, .425, M['steel'], .004, True); box(xx, y - s, 7.6, 1.1, .424, .430, M['black'], 0, 12 + 37 * i, True); box(xx, y + s * h * .38, w / 4 * .5, h * .12, .38, .424, M['dark'], .002, 0, True)
    elif k == 'combo':                                        # Neutrik combo lying on the board, mouth over the top edge
        r = w * .455; z = r / 100 + .02
        lay(x, 0, h, r, z, M['black'], .03); lay(x, -27, 2, r * .88, z, M['black'], .02); box(x, y, w, h, 0, z, M['black'], .03, 0, True); box(x + w * .33, h * .16, w * .26, h * .30, z, z + r / 100 * .86, M['black'], .02, 0, True)
        box(x, h * .42, w * .14, h * .24, z + r / 100 - .03, z + r / 100 + .012, M['bake'], .006, 0, True); box(x, -9, 5, 9, z + r / 100 * .88 - .02, z + r / 100 * .88 + .01, M['steel'], .004, 0, True); lay(x, h * .60, h * .612, r * 1.004, z, M['bake'], 0)
    elif k == 'xlrm':                                         # male XLR lying down, solder pins toward the middle of the board
        top = y - h / 2; box(x - w * .02, top + h * .22, w * .44, h * .34, 0, .40, M['black'], .02, 0, True); r = w * .37; z = .02 + r / 100
        lay(x - w * .02, top + h * .40, top + h * .98, r, z, M['black'], .03); box(x - w * .02, top + h * .70, w * .74, h * .56, 0, z, M['black'], .03, 0, True); box(x, top + h * .82, w * .94, h * .30, 0, .30, M['black'], .03, 0, True); lay(x, top + h * .92, top + h * 1.02, w * .46, z, M['black'], .03); box(x + w * .06, top + h * .64, w * .24, h * .46, z + r / 100 - .04, z + r / 100 + .008, M['bake'], .008, 0, True)
        for i in (-1, 0, 1): box(x - w * .02 + i * w * .165, top + h * .09, 3.4, h * .15, .34, .43, M['steel'], .008, 0, True); ball(x - w * .02 + i * w * .165, top + h * .15, 3, .42, M['solder'], True, .6)
    elif k == 'rca':
        box(x, y, w * .96, h, 0, .36, M['black'], .02, 0, True); box(x, y - h * .20, w * .40, h * .42, .35, .364, M['bake'], .004, 0, True); lay(x, y + h * .42, y + h * 1.42, w * .39, .19, M['steel'], .02); lay(x, y + h * 1.38, y + h * 1.46, w * .30, .19, M['bake'], 0); box(x, y - h * .26, 3, 9, .36, .40, M['steel'], .008, 0, True)
    elif k == 'bnc':
        cyl(x, y, w * .50, 0, .12, M['steel'], .03, True, 8); cyl(x, y, w * .42, .1, .60, M['steel'], .02, True); cyl(x, y, w * .33, .55, .604, M['bake'], .004, True); cyl(x, y, w * .27, .56, .612, M['steel'], .01, True); cyl(x, y, w * .20, .57, .616, M['white'], .004, True); cyl(x, y, 2.4, .5, .63, M['gold'], .004, True)
        for s in (-1, 1): box(x + s * w * .45, y, 5, 5, .42, .5, M['steel'], .01, 0, True)
    elif k == 'xfmr':
        box(x, y, w * .66, h * .98, .02, .22, M['black'], .02, 0, True); box(x, y, w * .33, h * 1.0, .20, .265, M['can'], .02, 0, True)
        for i in range(4):
            for s in (-1, 1): box(x + s * w * .41, y + (i - 1.5) * h * .24, 8, 3.6, .004, .04, M['solder'], .003, 0, True)
    elif k == 'tact':
        box(x, y, w * .66, h * .92, 0, .13, M['steel'], .012, 0, True); cyl(x, y, w * .20, .12, .16, M['canmark'], .004, True); cyl(x, y, w * .17, .12, .19, btn, .012, True)
        for sx in (-1, 1):
            for sy in (-1, 1): box(x + sx * w * .41, y + sy * h * .34, 6, 3.6, .004, .05, M['solder'], .004, 0, True)
    elif k == 'xo':
        m = M['ic'] if q.get('dark') else M['can']; box(x, y, w * .9, h, .01, .10, m, .012, 0, True)
        for sx in (-1, 1):
            for sy in (-1, 1): box(x + sx * w * .36, y + sy * h * .48, 4, 4, .004, .03, M['solder'], .003, 0, True)
    elif k == 'led':
        box(x, y, w * .5, h * .84, .004, .07, clear, .012, 0, True); pads(x, y, w * .86, h * .86, False, .03); a, b_, c = proj(bw(x, y, .07)); layout['ovfl' if q['ref'] == 'LED1' else 'ovfr'] = [a, b_, 7 * c, 0]
    elif k == 'tp':
        cyl(x, y, 3.2, 0, .03, M['black'], .004, True); bpy.ops.mesh.primitive_torus_add(major_radius=.032, minor_radius=.009, major_segments=24, minor_segments=8); o = bpy.context.object; o.rotation_euler = (math.pi / 2, 0, .9); o.location = on_board(x, y, .07); finish(o, M['steel'], 0, board, True)
    elif k == 'hdr':
        c, r = q['cols'], q['rows']; pw, ph = w / c, h / r
        for i in range(c):
            for j in range(r): xx, yy = x + (i - (c - 1) / 2) * pw, y + (j - (r - 1) / 2) * ph; box(xx, yy, pw * .94, ph * .98, 0, .10, cream, .012, 0, True); box(xx, yy, 2.6, 2.6, .1, .34, M['gold'], .003, 0, True)
    elif k == 'jmp':
        two = w > 12 and h > 12; box(x, y, w, h, 0, .09, M['black'], .006, 0, True)
        if two:
            for i in (-1, 1): box(x + i * w * .25, y - h * .25, w * .46, h * .46, 0, .10, cream, .008, 0, True); box(x + i * w * .25, y - h * .25, 2.6, 2.6, .1, .34, M['gold'], .003, 0, True)
        box(x, y + (h * .25 if two else 0), w * .94, h * (.44 if two else .94), .12, .32, M['black'], .012, 0, True); box(x, y + (h * .25 if two else 0), w * (.5 if w > h else .4), 1.6 if w > h else h * .5, .318, .324, M['bake'], 0, 0, True)
    elif k == 'dip4': dip(x - 1.5 * 5, y, 4, 5, 0, h, [1, 0, 0, 0])
def dip(x, y, n, dx, dy, across, state=None):
    """DIP switch block, slots along (dx, dy); returns the two lever positions of every slot, HI first"""
    p = dx + dy; L = n * p + 3; X, Y = x + (n - 1) * dx / 2, y + (n - 1) * dy / 2; out = []; f = lambda a, b: (b, a) if dy else (a, b)
    box(X, Y, *f(L, across), .01, .17, M['black'], .012, 0, True)
    for i in range(n):
        u, v = x + i * dx, y + i * dy; box(u, v, *f(p * .56, across * .60), .16, .173, M['dark'], .002, 0, True)
        for s in (-1, 1): a = s * (across / 2 + 2.5); box(u + (a if dy else 0), v + (0 if dy else a), *f(p * .36, 7), .004, .035, M['solder'], .003, 0, True)
        two = [box(u + (s * across * .15 if dy else 0), v + (0 if dy else s * across * .15), *f(p * .50, across * .27), .15, .235, M['white'], .008, 0, True) for s in (-1, 1)]
        if state is not None: bpy.data.objects.remove(two[state[i]])      # state 1 = HI = first position
        out.append(two)
    return out
for q in evm.P: part(q)
swap = []
dip(evm.SW2['x'], evm.SW2['y'], 2, evm.SW2['dx'], 0, 30, [0, 0])
for sw, across in ((evm.SW1, 30), (evm.SW3, 26)):
    for i, (hi, lo) in enumerate(dip(sw['x'], sw['y'], 10, sw['dx'], sw['dy'], across)):
        t = sw['names'][i]
        if t in evm.LIVE: swap.append(([lo], [hi])); a, b_, c = proj(bw(sw['x'] + i * sw['dx'], sw['y'] + i * sw['dy'], .2)); w, h = (across, sw['dy']) if sw['dy'] else (sw['dx'], across); layout[evm.LIVE[t]] = [a, b_, w * c, h * c]
        else: bpy.data.objects.remove(lo if t in ('PCMEN', '/DIT') else hi)
# the Pure 2 button: a steel push button with a light ring, let into the bare floor beside the board
ux, uy = 985, 318
def lit(name, col, power): m = mat(name, col, .3); b = m.node_tree.nodes['Principled BSDF']; b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = power; return m
cyl(ux, uy, 47, -.03, .012, M['dark'], .004); cyl(ux, uy, 44, 0, .16, M['steel'], .05, n=96); cyl(ux, uy, 35, .10, .168, M['black'], .004, n=96)
off = [cyl(ux, uy, 33.5, .12, .185, mat('ring_off', (.16, .17, .18), .35), .01, n=96), cyl(ux, uy, 28.5, .12, .30, M['steel'], .025, n=96)]
on = [cyl(ux, uy, 33.5, .12, .185, lit('ring_on', (.62, .80, 1.0), 6.0), .01, n=96), cyl(ux, uy, 28.5, .12, .215, M['steel'], .025, n=96)]
swap.append((off, on)); a, b_, c = proj(V(ux, uy, .2)); layout['pure2'] = [a, b_, 104, 104]
box(ux, uy + 84, 150, 48, 0, .045, M['brass'], .008); decal('pure2', ux, uy + 84, 138, 42, .0462, 0, (.020, .011, .004))
for s in (-1, 1): screw(ux + s * 67, uy + 84, .04, 3.6)
# U1
C2 = evm.CHIP; CX, CY = evm.CX, evm.CY; e = C2 / 92
box(CX, CY, C2, C2, .02, .13, M['ic'], .010, 0, True); plane(CX, CY, C2 * .965, C2 * .965, .1305, image_mat('chip', f'{H}/lab/chip.png', .58), 0, True); cyl(CX - C2 * .40, CY - C2 * .40, 2.6, .1295, .1312, M['black'], 0, True)
for i in range(12):
    o = (i - 5.5) * C2 / 13.2
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        for off, ln, z0, z1 in ((2, 5, .055, .078), (4.4, 1.9, .01, .076), (6.6, 6, .003, .026)): x, y = (CX + dx * (C2 / 2 + off), CY + o) if dx else (CX + o, CY + dy * (C2 / 2 + off)); box(x, y, ln if dx else 2.3, 2.3 if dx else ln, z0, z1, M['solder'], .003, 0, True)

# the two black input leads: plugged in through the torn back of the box, both led away to the left
def plug(x):
    z = .43; r = 86 * .0; lay(x, -76, -20, 23, z, M['rubber'], .03); lay(x, -78, -72, 24.4, z, M['steel'], .01); lay(x, -34, -29, 24.4, z, M['steel'], .01); lay(x, -112, -76, 20, z, M['rubber'], .02, r2=10)
    return BX - evm.W / 2 + x, BY - evm.HT / 2
lx = [q['x'] for q in evm.P if q['kind'] == 'combo']
x, y = plug(lx[0]); z = BZ + .43; wire([V(x, y - 100, z), V(x, y - 118, z), V(x - 4, y - 140, .4), V(x - 34, y - 168, .05), V(x - 60, y - 230, -.08)], 8.5, M['rubber'])
x, y = plug(lx[1]); wire([V(x, y - 100, z), V(x, y - 116, z), V(x - 6, y - 134, .5), V(x - 50, y - 128, .1), V(x - 130, y - 92, -.07), V(x - 230, y - 96, -.07), V(x - 300, y - 118, -.05), V(x - 352, y - 108, .10), V(x - 440, y - 100, .13), V(x - 500, y - 130, -.07), V(x - 540, y - 200, -.08)], 8.5, M['rubber'])

# two thin supply wires, red +5V and white GND: out of the ANALOG POWER terminal, over the terminal and the back wall
j3 = next(q for q in evm.P if q['ref'] == 'J3'); jx, jy = BX - evm.W / 2 + j3['x'], BY - evm.HT / 2 + j3['y']
for slot, m, dx, seed in ((0, mat('pwr_red', (.50, .010, .008), .38, coat=.3), -26, 1), (2, mat('pwr_white', (.80, .79, .74), .38, coat=.3), -10, 2)):
    random.seed(seed); sx = jx + (slot - 1.5) * j3['w'] / 4; y1 = jy + j3['h'] * .38; j = lambda k: random.uniform(-k, k)
    wire([V(sx, y1 - 3, .58), V(sx, y1 + 2, .66), V(sx + 1, y1 + 14, .74), V(sx + 5 + j(2), y1 + 16, 1.0), V(sx + 8 + j(3), y1 - 8, 1.22), V(sx + 2 + j(4), y1 - 36, 1.24), V(sx + dx * .2 + j(4), 96, 1.22), V(sx + dx * .5, 72, 1.12), V(sx + dx * .9 + j(5), 52, .60), V(sx + dx * .7 + j(5), 28, .36), V(sx + dx * 1.6, 6, .10), V(sx + dx * 2.4, -50, -.10)], 2.3, m)

# ------------------------------------------------------------------ light, camera, render
def area(loc, size, power, col, tgt=(0, 0, 0)):
    l = bpy.data.lights.new('a', 'AREA'); l.size = size; l.energy = power; l.color = col; o = bpy.data.objects.new('a', l); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
area((-7.5, 6.0, 6.5), 1.5, 1050, (1, .86, .68)); area((8, 2, 9), 5, 300, (.70, .82, 1)); area((0, -7, 7), 4, 190, (1, .9, .8))
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.05, .055, .07, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .8
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); co.location = (0, 0, CAM); sc.collection.objects.link(co); sc.camera = co; cam.angle = 2 * math.atan(W / 200 / CAM); cam.clip_end = 100
json.dump({k: [round(q, 2) for q in v] for k, v in layout.items()}, open(f'{H}/layout.json', 'w'), indent=1)

out = sys.argv[1]; pct = int(sys.argv[2]) if len(sys.argv) > 2 else 150; spp = int(sys.argv[3]) if len(sys.argv) > 3 else 96
want = sys.argv[4].split(',') if len(sys.argv) > 4 else ['00', '01']
r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = W * pct // 100, HH * pct // 100; r.resolution_percentage = 100; c = sc.cycles; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .03
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.max_bounces = 5; c.device = 'CPU'; r.use_persistent_data = True; r.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .6
for v in want:                                               # second digit = every live switch LO or HI
    for st in swap:
        for j in (0, 1):
            for o in st[j]: o.hide_render = j != int(v[1])
    r.filepath = f'{out}/box_{v}.png'; bpy.ops.render.render(write_still=True)
