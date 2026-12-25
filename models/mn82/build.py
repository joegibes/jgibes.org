"""Builds the low-poly MN82 in Blender 5.

Run with:  blender -b --python build.py -- [render]
Units are centimetres. Front is -Y, the truck's left is +X, the ground is Z = 0,
the front axle is at Y = 0 and the rear axle at Y = 21.3.
"""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector as V, Matrix as M
from bpy_extras.object_utils import world_to_camera_view

WB, R, AZ, TX = 21.3, 3.1, 3.1, 6.35      # wheelbase, tire radius, axle height, half track

# ---------------------------------------------------------------- scene, materials
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for c in list(bpy.data.collections): bpy.data.collections.remove(c)
for block in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.worlds):
    for b in list(block): block.remove(b)
S = bpy.context.scene
S.unit_settings.system = 'METRIC'; S.unit_settings.scale_length = 0.01; S.unit_settings.length_unit = 'CENTIMETERS'

def coll(name, parent=None):
    c = bpy.data.collections.new(name); (parent or S.collection).children.link(c); return c
CH, BODY = coll('Chassis'), coll('Body')
C = {n: coll(n, CH) for n in ('Frame', 'Wheels', 'Servo', 'Front axle', 'Battery', 'Gearbox', 'Driveshafts', 'Rear axle', 'Board')}
C['Body'] = BODY

def mat(name, rgb, rough=.5, metal=0, alpha=1, glow=0, coat=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*rgb, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal; p.inputs['Alpha'].default_value = alpha
    p.inputs['Coat Weight'].default_value = coat; p.inputs['Coat Roughness'].default_value = .1
    if glow: p.inputs['Emission Color'].default_value = (*rgb, 1); p.inputs['Emission Strength'].default_value = glow
    m.diffuse_color = (*rgb, alpha); return m
def nodes(m): return m.node_tree.nodes, m.node_tree.links, next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
def grain(m, scale, strength, rough=0, dist=.02):
    """Fine moulded texture: a little bump, and roughness that is not perfectly even."""
    N, L, p = nodes(m); co = N.new('ShaderNodeTexCoord'); t = N.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = scale; t.inputs['Detail'].default_value = 3
    L.new(co.outputs['Object'], t.inputs['Vector']); b = N.new('ShaderNodeBump'); b.inputs['Strength'].default_value = strength; b.inputs['Distance'].default_value = dist
    L.new(t.outputs['Fac'], b.inputs['Height']); L.new(b.outputs['Normal'], p.inputs['Normal'])
    if rough:
        t2 = N.new('ShaderNodeTexNoise'); t2.inputs['Scale'].default_value = 1.3; t2.inputs['Detail'].default_value = 4; L.new(co.outputs['Object'], t2.inputs['Vector'])
        r = N.new('ShaderNodeMapRange'); r0 = p.inputs['Roughness'].default_value
        r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = .3, .7; r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = r0 - rough, r0 + rough
        L.new(t2.outputs['Fac'], r.inputs['Value']); L.new(r.outputs['Result'], p.inputs['Roughness'])
    return m
PLASTIC = grain(mat('Black plastic', (.026, .027, .029), .4), 9, .12, .07)
FRAME = grain(mat('Frame plastic', (.034, .035, .038), .38), 9, .12, .08)
TRIM = grain(mat('Body trim', (.016, .0165, .018), .5), 14, .3, .06)
RUBBER = grain(mat('Tire', (.016, .016, .0165), .72), 10, .25, .06)
RIM = grain(mat('Wheel', (.022, .0225, .024), .36), 12, .1, .05)
STEEL = mat('Steel', (.56, .57, .59), .26, 1)
CHROME = mat('Chrome', (.78, .79, .81), .07, 1)
SPRING = mat('Red spring', (.5, .012, .016), .3, coat=.6)
LEAF = mat('Leaf spring', (.13, .135, .145), .34, .8)
PCB = mat('Circuit board', (.36, .40, .42), .4)
WHITE = mat('White', (.55, .55, .53), .45)
CELL = mat('Battery wrap', (.02, .021, .023), .24)
RED, BLACK, YELLOW = mat('Red wire', (.5, .012, .012), .4), mat('Black wire', (.012, .012, .012), .45), mat('Yellow wire', (.65, .36, .02), .4)
PAINT = mat('Dark red paint', (.17, .0045, .010), .42, 0, 1, 0, 1)
nodes(PAINT)[2].inputs['Coat Roughness'].default_value = .045
SEAM = mat('Panel gap', (.012, .002, .002), .9)
CAB = mat('Interior', (.04, .042, .046), .65)
SEAT = mat('Seat', (.045, .06, .11), .8)
LENS = mat('Headlight', (.62, .64, .63), .08, .55, coat=1)
HOUSING = mat('Headlight housing', (.30, .31, .32), .16, .8, coat=1)
AMBER = mat('Amber lens', (.75, .20, .004), .12, 0, 1, .12, 1)
TAIL = mat('Tail light', (.35, .006, .006), .12, coat=1)
# Fluted glass on the round lights
N, L, p = nodes(LENS); co = N.new('ShaderNodeTexCoord'); w = N.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.bands_direction = 'X'; w.inputs['Scale'].default_value = 3.2
b = N.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .35; b.inputs['Distance'].default_value = .03
L.new(co.outputs['Object'], w.inputs['Vector']); L.new(w.outputs['Fac'], b.inputs['Height']); L.new(b.outputs['Normal'], p.inputs['Normal'])
# Thin tinted window: see-through straight on, reflective at a glance
GLASS = bpy.data.materials.new('Glass'); GLASS.use_nodes = True; GLASS.diffuse_color = (.2, .23, .25, .4); N, L = GLASS.node_tree.nodes, GLASS.node_tree.links; N.clear()
o_, mx, tr, gl, fr = (N.new('ShaderNode' + k) for k in ('OutputMaterial', 'MixShader', 'BsdfTransparent', 'BsdfGlossy', 'Fresnel'))
tr.inputs['Color'].default_value = (.68, .73, .75, 1); gl.inputs['Roughness'].default_value = .015; fr.inputs['IOR'].default_value = 1.6
L.new(fr.outputs['Fac'], mx.inputs['Fac']); L.new(tr.outputs['BSDF'], mx.inputs[1]); L.new(gl.outputs['BSDF'], mx.inputs[2]); L.new(mx.outputs['Shader'], o_.inputs['Surface'])

# ---------------------------------------------------------------- mesh helpers
def obj(name, c, m, verts, faces, bevel=0, seg=1, loc=None, smooth=35):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); C[c].objects.link(o); me.materials.append(m)
    if loc: o.location = loc
    if bevel: bev(o, bevel, seg)
    finish(o, smooth); return o

def bake(o):
    """Replace the mesh with its modifier result."""
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old, name = o.data, o.data.name; o.modifiers.clear(); o.data = me; bpy.data.meshes.remove(old); me.name = name

def bev(o, w, seg=1):
    b = o.modifiers.new('Bevel', 'BEVEL'); b.width = w; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(32)
    b.use_clamp_overlap = True; bake(o)

def finish(o, ang=35):
    o.data.shade_smooth(); o.data.set_sharp_from_angle(angle=math.radians(ang))

def cut(o, *tools):
    for t in tools:                                        # cut faces take the cutter's material
        if t.data.materials[0].name not in o.data.materials: o.data.materials.append(t.data.materials[0])
        b = o.modifiers.new('Cut', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.solver = 'EXACT'; b.object = t; b.material_mode = 'TRANSFER'
    bake(o)
    for t in tools: bpy.data.objects.remove(t)
    finish(o); return o

def join(name, c, *os_):
    """Merge objects into one, keeping materials."""
    bm = bmesh.new(); mats = []
    for o in os_:
        t = bmesh.new(); t.from_mesh(o.data); t.transform(o.matrix_basis)
        idx = []
        for m in o.data.materials:
            if m not in mats: mats.append(m)
            idx.append(mats.index(m))
        for f in t.faces: f.material_index = idx[f.material_index]
        tmp = bpy.data.meshes.new('tmp'); t.to_mesh(tmp); t.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    for o in os_:
        d = o.data; bpy.data.objects.remove(o)
        if not d.users: bpy.data.meshes.remove(d)
    n = bpy.data.objects.new(name, me); C[c].objects.link(n); return n

def box(name, c, m, lo, hi, bevel=.06, seg=1):
    (a, b, d), (e, f, g) = lo, hi
    v = [(x, y, z) for x in (a, e) for y in (b, f) for z in (d, g)]
    return obj(name, c, m, v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], bevel, seg)

def loft(name, c, m, rings, bevel=0, seg=1, cap=True, closed=False, smooth=35):
    n = len(rings[0]); v = [p for r in rings for p in r]; k = len(rings); f = []
    for i in range(k if closed else k - 1):
        a, b = i * n, ((i + 1) % k) * n
        f += [(a + j, a + (j + 1) % n, b + (j + 1) % n, b + j) for j in range(n)]
    if cap and not closed: f += [tuple(range(n)), tuple(range((k - 1) * n, k * n))]
    return obj(name, c, m, v, f, bevel, seg, smooth=smooth)

def basis(d):
    d = V(d).normalized(); a = d.orthogonal().normalized() if abs(d.z) > .95 else d.cross(V((0, 0, 1))).normalized()
    return a, d.cross(a).normalized()

def cyl(name, c, m, p0, p1, r0, r1=None, n=14, bevel=0, profile=None):
    """Turned part along p0-p1. profile = [(t, r), ...] with t from 0 to 1."""
    p0, p1 = V(p0), V(p1); a, b = basis(p1 - p0); r1 = r0 if r1 is None else r1
    prof = profile or [(0, r0), (1, r1)]
    rings = [[p0.lerp(p1, t) + (a * math.cos(q) + b * math.sin(q)) * r for q in (math.tau * (i + .5) / n for i in range(n))] for t, r in prof]
    return loft(name, c, m, rings, bevel)

def tube(name, c, m, pts, r, n=6, closed=False):
    pts = [V(p) for p in pts]; rings = []; k = len(pts); a = None
    for i, p in enumerate(pts):
        d = (pts[(i + 1) % k] if closed or i < k - 1 else p) - (pts[i - 1] if closed or i else p)
        d.normalize(); a = basis(d)[0] if a is None else (a - d * a.dot(d)).normalized(); b = d.cross(a)
        rings.append([p + (a * math.cos(math.tau * j / n) + b * math.sin(math.tau * j / n)) * r for j in range(n)])
    return loft(name, c, m, rings, closed=closed, smooth=80)

def curve(ctrl, n=10):
    """Smooth points through the control points (Catmull-Rom)."""
    p = [V(q) for q in ctrl]; p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]; out = []
    for i in range(1, len(p) - 2):
        for s in range(n):
            t = s / n; a, b, d, e = p[i - 1:i + 3]
            out.append(.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3))
    return out + [p[-2]]

def prism(name, c, m, pts, vec, bevel=0, seg=1):
    vec = V(vec); return loft(name, c, m, [[V(p) for p in pts], [V(p) + vec for p in pts]], bevel, seg)

def yz(pts, x): return [(x, y, z) for y, z in pts]
def sides(): return ((1, 'L'), (-1, 'R'))

# ---------------------------------------------------------------- frame
def channel(x, y, w, top, bot, lip=.13, g=.28):
    a, b = x - w / 2, x + w / 2
    return [(a, y, bot), (a, y, top), (a + lip, y, top), (a + lip, y, top - g), (b - lip, y, top - g), (b - lip, y, top), (b, y, top), (b, y, bot)]
#        y     x    width top  bottom
RAIL = [(-4.4, 3.15, .95, 6.9, 5.7), (4.0, 3.15, .95, 6.9, 5.6), (5.0, 3.35, .95, 6.85, 5.2), (7.2, 4.0, .95, 6.6, 4.3),
        (9.4, 4.25, .9, 6.1, 4.1), (14.2, 4.25, .9, 6.1, 4.2), (15.8, 4.15, .9, 6.35, 4.6), (18.3, 3.95, .9, 7.5, 5.9),
        (19.6, 3.95, .9, 7.8, 6.35), (24.0, 3.95, .9, 7.8, 6.45), (26.2, 4.05, .9, 7.45, 6.2), (28.0, 4.05, .9, 7.45, 6.3)]
for s, n in sides():
    loft(f'Frame rail {n}', 'Frame', FRAME, [channel(s * x, y, w, t, b) for y, x, w, t, b in RAIL], .035, smooth=30)
    box(f'Body lug {n}', 'Frame', FRAME, (min(s * 4.3, s * 4.95), 27.1, 7.0), (max(s * 4.3, s * 4.95), 28.0, 7.35))
    box(f'Link mount {n}', 'Frame', FRAME, (min(s * 4.0, s * 4.75), 6.9, 3.8), (max(s * 4.0, s * 4.75), 8.2, 5.9), .12)
    for z in (4.4, 5.2): cyl(f'Link bolt {n}', 'Frame', STEEL, (s * 4.7, 7.55, z), (s * 4.86, 7.55, z), .2, n=8)
    # Front shock tower, standing above the rail
    prism(f'Shock tower {n}', 'Frame', FRAME, [(s * 3.55, .4, 6.0), (s * 3.55, 2.3, 6.0), (s * 3.55, 1.8, 8.2), (s * 3.55, .9, 8.2)], (s * .4, 0, 0), .08)
    # Hangers for the leaf springs
    prism(f'Leaf hanger front {n}', 'Frame', FRAME, yz([(15.0, 5.0), (16.5, 5.4), (16.2, 4.0), (15.5, 3.8)], s * 3.75), (s * .8, 0, 0), .08)
    prism(f'Leaf hanger rear {n}', 'Frame', FRAME, yz([(26.4, 6.6), (27.6, 6.6), (27.4, 4.75), (26.8, 4.75)], s * 3.8), (s * .6, 0, 0), .08)
box('Front plate', 'Frame', FRAME, (-3.7, -4.5, 6.3), (3.7, -2.7, 6.85), .08)
for x in (-2.4, 2.4): cyl('Plate hole', 'Frame', BLACK, (x, -3.6, 6.84), (x, -3.6, 6.87), .26, n=12)
box('Front bar', 'Frame', FRAME, (-4.0, -4.6, 5.5), (4.0, -4.1, 6.6), .08)
box('Tray', 'Frame', FRAME, (-3.9, 4.7, 5.0), (3.9, 9.4, 5.35))
box('Tray front lip', 'Frame', FRAME, (-3.0, 4.5, 5.0), (3.0, 4.75, 6.2))
box('Skid plate', 'Frame', FRAME, (-3.9, 9.2, 3.95), (3.9, 15.2, 4.25), .1)
box('Cross member', 'Frame', FRAME, (-4.0, 14.9, 4.6), (4.0, 15.4, 5.6))
box('Bed plate', 'Frame', FRAME, (-3.6, 19.2, 6.95), (3.6, 21.4, 7.3), .08)
box('Rear bar', 'Frame', FRAME, (-3.8, 27.5, 6.6), (3.8, 28.0, 7.4), .08)

# ---------------------------------------------------------------- wheels
def wheel():
    n = 36; parts = []
    def lathe(name, m, prof, k=n):
        return loft(name, 'Wheels', m, [[(x, r * math.cos(math.tau * i / k), r * math.sin(math.tau * i / k)) for i in range(k)] for x, r in prof], cap=False, smooth=40)
    parts.append(lathe('t', RUBBER, [(-.95, 1.9), (-1.12, 2.02), (-1.18, 2.55), (-1.04, 2.88), (-.7, 2.95), (.7, 2.95), (1.04, 2.88), (1.18, 2.55), (1.12, 2.02), (.95, 1.9)]))
    parts.append(lathe('r', RIM, [(-.9, 1.3), (-.95, 1.85), (-1.0, 1.96), (1.04, 1.98), (1.1, 1.92), (1.06, 1.84), (.86, 1.78), (.8, 1.66), (.58, 1.6), (.52, 1.42), (.6, 1.32), (.66, 1.0), (.6, .84), (.72, .74), (.84, .7), (.86, .44), (.8, .4), (.8, 0.001)], 32))
    k = 28
    for i in range(k):                                     # staggered lugs in four rows
        for x0, x1, r0, r1, off, skew in ((-1.2, -.66, 2.72, 3.07, 0, .02), (-.6, -.03, 2.92, 3.1, .45, -.05), (.03, .6, 2.92, 3.1, .95, .05), (.66, 1.2, 2.72, 3.07, .5, -.02)):
            a = math.tau * (i + off) / k; h = math.tau / k * .37; v = []
            for x, sk in ((x0, -skew), (x1, skew)):
                for q, r in ((-h, 0), (-h * .86, 1), (h * .86, 1), (h, 0)):
                    rr = r1 if r else (r0 if abs(x) > 1 else 2.9)
                    v.append((x * (.985 if r and abs(x) > 1 else 1), rr * math.cos(a + q + sk), rr * math.sin(a + q + sk)))
            parts.append(obj('lug', 'Wheels', RUBBER, v, [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3)]))
    for i in range(10):                                    # vent slots in the steel-style wheel
        a = math.tau * i / 10; c_, s_ = math.cos(a), math.sin(a)
        pts = [(.655, 1.06, -.13), (.628, 1.27, -.15), (.628, 1.27, .15), (.655, 1.06, .13)]
        parts.append(obj('slot', 'Wheels', BLACK, [(x, r * c_ - t * s_, r * s_ + t * c_) for x, r, t in pts], [(0, 1, 2, 3)]))
    parts.append(cyl('nut', 'Wheels', STEEL, (.78, 0, 0), (1.0, 0, 0), .2, n=6))
    return join('Wheel', 'Wheels', *parts)
w0 = wheel(); wm = w0.data; bpy.data.objects.remove(w0)
for y, e in ((0, 'Front'), (WB, 'Rear')):
    for s, n in sides():
        o = bpy.data.objects.new(f'{e} wheel {n}', wm); C['Wheels'].objects.link(o)
        o.location = (s * TX, y, AZ); o.rotation_euler = (.13 * (y > 0) + .05 * s, 0, 0 if s > 0 else math.pi)

# ---------------------------------------------------------------- shared suspension parts
def shock(name, c, top, bot, r=.43, turns=7):
    top, bot = V(top), V(bot); d = bot - top; a, b = basis(d)
    parts = [cyl('s', c, PLASTIC, top, top + d * .42, .27, n=12), cyl('s', c, STEEL, top + d * .4, top + d * .9, .11, n=8),
             cyl('s', c, PLASTIC, top + d * .1, top + d * .17, r + .07, n=14), cyl('s', c, PLASTIC, top + d * .83, top + d * .9, r + .05, n=14),
             cyl('s', c, PLASTIC, top - V((.32, 0, 0)), top + V((.32, 0, 0)), .3, n=12), cyl('s', c, PLASTIC, bot - V((.3, 0, 0)), bot + V((.3, 0, 0)), .26, n=12)]
    k = turns * 9
    parts.append(tube('s', c, SPRING, [top + d * (.17 + .66 * i / k) + (a * math.cos(math.tau * i / 9) + b * math.sin(math.tau * i / 9)) * r for i in range(k + 1)], .075, 5))
    return join(name, c, *parts)

def axle(c, y, dx, nose):
    e = c; W = TX - 1.0
    cyl(f'{e} housing', c, PLASTIC, (-W, y, AZ), (W, y, AZ), 0, n=12, profile=[(0, .5), (.06, .5), (.07, .42), (.93, .42), (.94, .5), (1, .5)])
    cyl(f'{e} differential', c, PLASTIC, (dx - 1.05, y, AZ), (dx + 1.05, y, AZ), 0, n=16, profile=[(0, .55), (.14, .95), (.3, 1.15), (.7, 1.15), (.86, .95), (1, .55)])
    cyl(f'{e} diff cover', c, PLASTIC, (dx, y, AZ), (dx, y - nose * 1.3, AZ), .95, .8, n=8, bevel=.1)
    for i in range(6):
        a = math.tau * i / 6; p = V((dx + .62 * math.cos(a), y - nose * 1.28, AZ + .62 * math.sin(a)))
        cyl(f'{e} cover screw', c, STEEL, p, p + V((0, -nose * .08, 0)), .09, n=6)
    cyl(f'{e} pinion', c, PLASTIC, (dx, y + nose * .8, AZ + .1), (dx, y + nose * 1.9, AZ + .3), .55, .4, n=12)

# ---------------------------------------------------------------- front axle
FD = -1.0
axle('Front axle', 0, FD, 1)
for s, n in sides():
    c = 'Front axle'
    box(f'Knuckle {n}', c, PLASTIC, (min(s * 4.75, s * 5.45), -.5, 2.45), (max(s * 4.75, s * 5.45), .5, 3.8), .12)
    prism(f'Steering arm {n}', c, PLASTIC, [(s * 4.7, -.3, 2.75), (s * 5.3, -.3, 2.75), (s * 5.05, -1.75, 2.75), (s * 4.7, -1.75, 2.75)], (0, 0, .32), .06)
    cyl(f'Tie rod end {n}', c, PLASTIC, (s * 4.87, -1.55, 2.6), (s * 4.87, -1.55, 3.45), .24, n=10)
    box(f'Link bracket {n}', c, PLASTIC, (min(s * 2.7, s * 3.7), -.55, 2.7), (max(s * 2.7, s * 3.7), .65, 3.85), .1)
    # Four links: two low and wide, two high and narrow
    cyl(f'Lower link {n}', c, PLASTIC, (s * 3.35, .5, 2.75), (s * 4.3, 7.5, 4.4), .23, n=8)
    cyl(f'Upper link {n}', c, PLASTIC, (s * 2.5, .4, 3.95), (s * 3.9, 7.5, 5.15), .2, n=8)
    shock(f'Front shock {n}', c, (s * 4.32, 1.3, 7.85), (s * 4.1, .15, 3.85))
cyl('Tie rod', 'Front axle', PLASTIC, (-4.9, -1.55, 2.9), (4.9, -1.55, 2.9), .19, n=8)

# ---------------------------------------------------------------- steering servo and drag link
box('Servo case', 'Servo', PLASTIC, (-1.45, -2.35, 5.35), (1.45, .55, 6.75), .07)
box('Servo tabs', 'Servo', PLASTIC, (-2.15, -1.6, 5.4), (2.15, -1.35, 6.7), .05)
box('Servo label', 'Servo', WHITE, (-.95, -1.0, 6.74), (.95, .2, 6.765), 0)
cyl('Servo shaft', 'Servo', WHITE, (-.7, -2.3, 6.05), (-.7, -2.75, 6.05), .25, n=10)
prism('Servo horn', 'Servo', WHITE, [(-1.0, -2.6, 6.2), (-.4, -2.6, 6.2), (-.5, -2.6, 4.35), (-.9, -2.6, 4.35)], (0, -.18, 0), .04)
cyl('Drag link', 'Servo', PLASTIC, (-.7, -2.95, 4.5), (4.85, -1.75, 3.5), .17, n=8)
cyl('Drag link ball', 'Servo', STEEL, (-.7, -3.15, 4.5), (-.7, -2.7, 4.5), .22, n=10)
for i, m in enumerate((YELLOW, RED, BLACK)):
    tube('Servo wire', 'Servo', m, curve([(1.4, .1 + i * .13, 6.3), (2.1, .6 + i * .13, 6.55), (2.45 - i * .08, 2.6, 6.5), (2.5 - i * .1, 4.6, 6.6), (2.2 - i * .1, 6.3, 6.1)], 5), .06, 5)

# ---------------------------------------------------------------- battery, 54 x 28.5 x 14.6 mm
box('Battery pack', 'Battery', CELL, (-2.7, 1.65, 6.95), (2.7, 4.5, 8.41), .16, 2)
box('Battery label', 'Battery', WHITE, (-1.5, 2.0, 8.405), (1.6, 4.15, 8.425), 0)
box('Battery plug', 'Battery', WHITE, (-3.2, 6.0, 6.5), (-2.4, 6.9, 7.0), .05)
for i, m in enumerate((RED, BLACK)):
    tube('Battery wire', 'Battery', m, curve([(-2.6, 3.6 + .25 * i, 7.8), (-3.4 - .1 * i, 4.2 + .2 * i, 7.9), (-3.3, 5.4, 7.3), (-2.9 + .25 * i, 6.1, 6.8)], 5), .085, 5)

# ---------------------------------------------------------------- receiver board
box('Receiver board', 'Board', PCB, (-2.6, 5.0, 5.75), (2.7, 9.0, 5.9), .03)
for x in (-2.2, 2.3):
    for y in (5.4, 8.6): cyl('Board post', 'Board', PLASTIC, (x, y, 5.3), (x, y, 5.98), .2, n=8)
for x, y in ((-.4, 7.6), (1.0, 7.9)):
    cyl('Capacitor', 'Board', BLACK, (x, y, 5.9), (x, y, 6.95), .36, n=12); cyl('Capacitor top', 'Board', STEEL, (x, y, 6.95), (x, y, 6.98), .3, n=12)
box('Chip', 'Board', BLACK, (-.9, 5.6, 5.9), (.3, 6.6, 6.05), .03)
box('Chip', 'Board', BLACK, (.8, 5.5, 5.9), (1.5, 6.2, 6.05), .03)
for i, y in enumerate((5.7, 6.6, 7.6)): box('Connector', 'Board', WHITE, (1.75, y, 5.9), (2.5, y + .7, 6.5), .04)

# ---------------------------------------------------------------- gearbox and 280 motor
GY0, GY1 = 12.2, 14.3
def stadium(y, k=1.0, n=9):
    a, b, r, z0, z1 = -.75, 1.45, 1.62 * k, 5.75, 6.0
    p = [(a + r * math.cos(q), y, z0 + r * math.sin(q)) for q in (math.pi / 2 + math.pi * i / n for i in range(n + 1))]
    return p + [(b + r * math.cos(q), y, z1 + r * math.sin(q)) for q in (-math.pi / 2 + math.pi * i / n for i in range(n + 1))]
loft('Gearbox case', 'Gearbox', PLASTIC, [stadium(GY0, .9), stadium(GY0 + .15), stadium(13.15), stadium(13.17, 1.05), stadium(13.33, 1.05), stadium(13.35), stadium(GY1 - .15), stadium(GY1, .9)], smooth=40)
for x, z in ((-1.9, 6.4), (-.6, 7.05), (1.5, 7.3), (2.6, 6.5)): cyl('Gearbox screw', 'Gearbox', STEEL, (x, 14.25, z), (x, 14.38, z), .13, n=6)
for s, n in sides(): box(f'Gearbox foot {n}', 'Gearbox', PLASTIC, (min(s * 2.0, s * 3.3), 12.7, 4.2), (max(s * 2.0, s * 3.3), 13.8, 4.8), .08)
MX, MZ = 1.55, 6.35
cyl('Motor can', 'Gearbox', STEEL, (MX, 9.35, MZ), (MX, 12.25, MZ), 0, n=24, profile=[(0, .95), (.04, 1.17), (.96, 1.17), (1, 1.05)])
cyl('Motor end cap', 'Gearbox', WHITE, (MX, 9.2, MZ), (MX, 9.4, MZ), .85, n=16)
cyl('Motor bearing', 'Gearbox', STEEL, (MX, 9.05, MZ), (MX, 9.25, MZ), .28, n=10)
for i, (m, z) in enumerate(((RED, .5), (BLACK, -.45))):
    tube('Motor wire', 'Gearbox', m, curve([(MX + z, 9.2, MZ + .3), (MX + z * 1.1, 8.7, 7.3), (.2 + .3 * i, 8.8, 7.5), (-1.3 + .3 * i, 8.4, 6.9), (-1.7 + .3 * i, 7.6, 6.0)], 6), .08, 5)

# ---------------------------------------------------------------- driveshafts
def driveshaft(name, a, b):
    a, b = V(a), V(b); d = b - a; c = 'Driveshafts'; parts = []
    parts.append(cyl('d', c, PLASTIC, a + d * .1, a + d * .62, .4, n=12, profile=[(0, .3), (.04, .4), (.7, .4), (.72, .46), (.86, .46), (.88, .4), (1, .4)]))
    parts.append(cyl('d', c, PLASTIC, a + d * .6, a + d * .9, .29, n=10))
    side, up = basis(d); u = d.normalized()
    for p, sg in ((a, 1), (b, -1)):
        for ax, dr in ((side, 1), (up, -1)):               # two forks a quarter turn apart
            for q in (-1, 1):
                o = p + ax * q * .34; e = o + u * dr * sg * .75
                parts.append(tube('d', c, PLASTIC, [o - u * dr * sg * .16, e], .17, 6))
            parts.append(cyl('d', c, STEEL, p - ax * .45, p + ax * .45, .1, n=6))
        for z in (-.75, .75): parts.append(cyl('d', c, PLASTIC, p + u * (z - .12), p + u * (z + .12), .46, n=12))
    return join(name, c, *parts)
driveshaft('Front driveshaft', (-.55, 11.4, 4.75), (FD, 2.7, 3.45))
driveshaft('Rear driveshaft', (-.55, 15.1, 5.0), (0, WB - 2.7, 3.45))
cyl('Front output', 'Driveshafts', STEEL, (-.55, 12.4, 4.85), (-.55, 11.4, 4.75), .2, n=8)
cyl('Rear output', 'Driveshafts', STEEL, (-.55, 14.1, 5.0), (-.55, 15.1, 5.0), .2, n=8)

# ---------------------------------------------------------------- rear axle
axle('Rear axle', WB, 0, -1)
for s, n in sides():
    c = 'Rear axle'; x = s * 4.1
    def leaf(y0, y1, z, t):
        ys = [y0 + (y1 - y0) * i / 12 for i in range(13)]; mid = WB + .1
        zc = lambda y: 2.35 + (y - mid) ** 2 * (.048 if y < mid else .088)
        return loft('l', c, LEAF, [[(x - .32, y, zc(y) + z), (x + .32, y, zc(y) + z), (x + .32, y, zc(y) + z + t), (x - .32, y, zc(y) + z + t)] for y in ys], .02)
    join(f'Leaf spring {n}', c, leaf(15.7, 27.1, 0, .13), leaf(17.2, 25.7, -.15, .13), leaf(18.7, 24.1, -.30, .13))
    box(f'Leaf clamp {n}', c, PLASTIC, (x - .5, WB - .75, 1.85), (x + .5, WB + .75, 2.1), .06)
    box(f'Spring perch {n}', c, PLASTIC, (x - .5, WB - .7, 2.5), (x + .5, WB + .7, 3.65), .1)
    for dy in (-.5, .5): cyl(f'Clamp bolt {n}', c, STEEL, (x + s * .25, WB + dy, 1.8), (x + s * .25, WB + dy, 3.75), .09, n=6)
    shock(f'Rear shock {n}', c, (s * 2.75, WB + 1.2, 6.95), (s * 2.95, WB + .15, 3.7), .4, 6)

# ================================================================= body
# Sizes measured from a product photo by solving its camera from the wheels.
PX, SW, BELT = 6.2, 8.5, 10.5                               # half width, crease height, bottom of the windows
FA = [(-4.35, 4.0), (-4.2, 5.4), (-3.75, 7.3), (-3.2, 7.95), (-2.4, 8.2), (2.0, 8.2), (2.7, 7.9), (3.15, 7.1), (3.7, 5.3), (3.8, 4.0)]
RA = [(-2.95, 4.0), (-2.85, 5.85), (-1.95, 7.1), (-1.6, 7.45), (-1.1, 7.6), (2.2, 7.6), (2.7, 7.4), (3.05, 6.9), (3.75, 5.85), (3.8, 4.0)]
def archcut(pts, y=0): return prism('cut', 'Body', TRIM, yz([(y + a, b) for a, b in pts], -9), (18, 0, 0))
def side(w, zb, belt):
    """Half profile of a body side: tucked rocker, slight crown, crease, set-in upper panel."""
    return [(w - .22, zb), (w - .06, zb + .75), (w, 7.3), (w - .02, SW), (w - .17, SW + .17), (w - .24, belt)]
def ringof(half, y): return [(x, y, z) for x, z in half] + [(-x, y, z) for x, z in reversed(half)]
def lerpn(tab, y):
    for a, b in zip(tab, tab[1:]):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0]); return [p + (q - p) * t for p, q in zip(a[1:], b[1:])]
    return tab[0][1:] if y < tab[0][0] else tab[-1][1:]
# Front clip.   y   half width  edge z  crown z  bottom z
CLIP = [(-4.72, 5.05, 9.25, 9.36, 7.35), (-4.62, 5.3, 9.46, 9.6, 7.3), (-4.35, 5.62, 9.66, 9.82, 7.25), (-3.85, 5.9, 9.76, 9.93, 7.0),
        (-2.6, 6.08, 9.86, 10.05, 5.4), (0, PX, 10.0, 10.2, 5.4), (5.05, PX, 10.28, 10.5, 5.4)]
def clipring(y):
    w, e, c, b = lerpn(CLIP, y); s = min(SW, e - .55)
    return ringof([(w - .2, b), (w - .05, b + .5), (w, max(7.3, b + .6)), (w - .02, s), (w - .15, s + .15), (w - .2, e - .22), (w - .34, e - .02), (w - 1.15, e + .04), (w - 2.6, c - .03), (1.2, c)], y)
clip = loft('Front fenders', 'Body', PAINT, [clipring(r[0]) for r in CLIP], smooth=28)
cut(clip, archcut(FA)); bev(clip, .05, 2); finish(clip, 32)
def ztop(y, x):
    w, e, c, _ = lerpn(CLIP, y); p = [(1.2, c), (w - 2.6, c - .03), (w - 1.15, e + .04), (w - .34, e - .02)]
    x = abs(x)
    for (a, za), (b, zb) in zip(p, p[1:]):
        if x <= b: return za if x < a else za + (zb - za) * (x - a) / (b - a)
    return p[-1][1]
for s, n in sides():
    tube(f'Hood gap {n}', 'Body', SEAM, [(s * (lerpn(CLIP, y)[0] - .95), y, ztop(y, lerpn(CLIP, y)[0] - .95) - .012) for y in (-4.62, -4.35, -3.85, -2.6, 0, 4.7)], .038, 6)
tube('Hood gap rear', 'Body', SEAM, [(x, 4.7, ztop(4.7, x) - .012) for x in (-5.25, -3.6, -1.2, 1.2, 3.6, 5.25)], .038, 6)
# Scoop: a low raised panel that opens towards the front
SC = [(-.35, .16, 2.55), (.1, .3, 2.6), (2.0, .3, 2.5), (4.3, .16, 2.35)]
scoop = loft('Hood scoop', 'Body', PAINT, [[(-w - .35, y, ztop(y, 3) - .1), (w + .35, y, ztop(y, 3) - .1), (w, y, ztop(y, 0) + h), (-w, y, ztop(y, 0) + h)] for y, h, w in SC], .07, 2)
box('Scoop opening', 'Body', BLACK, (-2.2, -.42, ztop(0, 0) - .02), (2.2, -.1, ztop(0, 0) + .13), .02)

# Cab up to the window line
CY0, CY1 = 5.05, 14.0
half = side(PX, 5.4, BELT); half = half[:-1] + [(PX - .22, BELT - .12), (PX - .34, BELT)]
cab = loft('Cab', 'Body', PAINT, [ringof(half, y) for y in (CY0, CY1)], .05, 2, smooth=28)
# Greenhouse: hollow, with window openings
GB, GT, GX0, GX1 = BELT, 14.05, PX - .36, 4.98
def gring(z, y0, y1, x, k=.5): return [(-x, y0 + k, z), (-x + k, y0, z), (x - k, y0, z), (x, y0 + k, z), (x, y1 - k, z), (x - k, y1, z), (-x + k, y1, z), (-x, y1 - k, z)]
gh = loft('Cab roof', 'Body', PAINT, [gring(GB - .03, 5.1, 13.98, GX0), gring(GT, 7.65, 13.3, GX1), gring(GT + .33, 7.95, 13.12, GX1 - .16), gring(GT + .56, 8.45, 12.8, GX1 - .75, .5), gring(GT + .66, 9.3, 12.2, GX1 - 2.0, .4)])
hol = loft('cut', 'Body', CAB, [gring(GB - .4, 5.0, 13.85, GX0 - .16), gring(GT - .1, 7.8, 13.1, GX1 - .2)])
def ws(t, x, off=0):                                       # point on the windshield plane
    a, b = 7.65 - 5.1, GT - GB; k = math.hypot(a, b); return V((x, 5.1 + a * t - off * b / k, GB + b * t + off * a / k))
def wspane(off, g=0): return [ws(.07 - g, -5.02 - g, off), ws(.07 - g, 5.02 + g, off), ws(.885 + g, 4.42 + g, off), ws(.885 + g, -4.42 - g, off)]
SIDE = [(5.95, BELT + .2), (8.05, 13.5), (11.6, 13.5), (12.0, BELT + .2)]
wcut = loft('cut', 'Body', TRIM, [wspane(-.7), wspane(.7)])
cut(gh, hol, wcut, prism('cut', 'Body', TRIM, yz(SIDE, -8), (16, 0, 0)), box('cut', 'Body', TRIM, (-4.1, 12.6, 11.1), (4.1, 15, 13.3), 0))
bev(gh, .05, 2); finish(gh, 32)
def gx(z): return GX0 + (GX1 - GX0) * (z - GB) / (GT - GB)
obj('Windshield', 'Body', GLASS, wspane(-.07, .015), [(0, 1, 2, 3)])
tube('Windshield seal', 'Body', TRIM, wspane(.01), .085, 6, True)
for s, n in sides():
    obj(f'Side window {n}', 'Body', GLASS, [(s * (gx(z) - .1), y, z) for y, z in SIDE], [(0, 1, 2, 3)])
    tube(f'Side window seal {n}', 'Body', TRIM, [(s * (gx(z) - .02), y, z) for y, z in SIDE], .06, 6, True)
    # Raised door frame and drip rail
    tube(f'Door frame {n}', 'Body', PAINT, [(s * (gx(z) + .01), y, z) for y, z in ((5.72, BELT + .05), (7.95, 13.72), (11.78, 13.72), (12.28, BELT + .05))], .075, 6)
    tube(f'Drip rail {n}', 'Body', PAINT, [(s * (GX1 + .05), y, GT + .02) for y in (7.95, 13.0)], .08, 6)
obj('Rear window', 'Body', GLASS, [(-4.2, 13.72, 11.0), (4.2, 13.72, 11.0), (4.2, 13.36, 13.4), (-4.2, 13.36, 13.4)], [(0, 1, 2, 3)])
box('Cab floor', 'Body', CAB, (-5.6, 5.5, BELT - .02), (5.6, 13.7, BELT + .02), 0)
box('Dashboard', 'Body', CAB, (-5.2, 5.75, BELT), (5.2, 7.2, BELT + .55), .2, 2)
for x in (-2.7, 2.7):
    prism('Seat', 'Body', SEAT, [(x - 1.2, 10.6, BELT), (x + 1.2, 10.6, BELT), (x + .95, 11.3, 13.05), (x - .95, 11.3, 13.05)], (0, .8, 0), .22, 2)
tube('Steering wheel', 'Body', CAB, [(2.7 + .95 * math.cos(q), 7.9 + .4 * math.sin(q), 11.25 + .85 * math.sin(q)) for q in (math.tau * i / 16 for i in range(16))], .1, 5, True)
for x in (-2.6, -.87, .87, 2.6): box('Roof rib', 'Body', PAINT, (x - .2, 9.2, GT + .5), (x + .2, 12.4, GT + .74), .06, 2)
for x in (-3.5, .9): tube('Wiper', 'Body', TRIM, [ws(.0, x, .16), ws(.10, x + 1.0, .13), ws(.25, x + 3.0, .1)], .055, 5)

# Grille
NY = -4.75; GZ0, GZ1 = 7.62, 9.38
box('Grille recess', 'Body', BLACK, (-2.8, NY - .05, GZ0 + .05), (2.8, NY + .3, GZ1 - .05), .03)
def frame(name, c, m, x, z0, z1, y0, y1, t, k=.2, slope=0):
    def rr(d, y, up=0): return [(sx * a, y, b) for sx, a, b in ((-1, x - d, z0 + d + k), (-1, x - d - k, z0 + d), (1, x - d - k, z0 + d), (1, x - d, z0 + d + k), (1, x - d, z1 - d - k + up), (1, x - d - k, z1 - d + up), (-1, x - d - k, z1 - d + up), (-1, x - d, z1 - d - k + up))]
    return loft(name, c, m, [rr(0, y1, slope), rr(0, y0 + .06), rr(.06, y0), rr(t - .05, y0), rr(t, y0 + .06), rr(t, y1)], closed=True, smooth=40)
frame('Grille surround', 'Body', CHROME, 2.95, GZ0, GZ1, NY - .3, NY + .12, .17, .16)
box('Grille band', 'Body', CHROME, (-2.8, NY - .16, 8.12), (2.8, NY, 8.88), .02)
for z0, z1 in ((8.06, 8.3), (8.7, 8.94)): box('Grille bar', 'Body', CHROME, (-2.8, NY - .29, z0), (2.8, NY - .02, z1), .07, 2)
for i in range(5):
    for d in (-.09, .09): box('Grille slat', 'Body', PAINT, (-2.2 + i * 1.1 + d - .025, NY - .16, GZ0 + .12), (-2.2 + i * 1.1 + d + .025, NY - .04, GZ1 - .12), 0)
for z in (7.88, 9.08): box('Grille slat', 'Body', PAINT, (-2.8, NY - .17, z), (2.8, NY - .05, z + .05), 0)
# Lights: clear housing that wraps to a point on the fender, round lamp, amber indicator
LT = [(2.98, NY), (4.75, NY - .02), (5.22, NY + .12), (5.62, NY + .42), (5.92, NY + .98), (6.09, NY + 2.05)]
LB = [(2.98, NY), (4.75, NY - .02), (5.22, NY + .12), (5.5, NY + .3), (5.66, NY + .5), (5.75, NY + .62)]
def lamp(name, m, s, i0, z0, z1, out, trim=0):
    def ring(z, pts, d):
        t = (z - 7.66) / (9.3 - 7.66); p = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(LB, LT)][i0:]
        if trim: p[-1] = tuple(p[-2][k] + (p[-1][k] - p[-2][k]) * trim for k in (0, 1)); p[0] = (p[0][0] + .12, p[0][1] + .03)
        q = [(x + d * (.35 if j == 0 and i0 == 0 else .75), y - d * .7) for j, (x, y) in enumerate(p)]
        return [(s * x, y, z) for x, y in q] + [(s * (x - .3), y + .42, z) for x, y in reversed(q)]
    return loft(name, 'Body', m, [ring(z0, 0, out - .05), ring(z0 + .06, 0, out), ring(z1 - .06, 0, out), ring(z1, 0, out - .05)], smooth=40)
for s, n in sides():
    lamp(f'Headlight housing {n}', HOUSING, s, 0, 7.66, 9.3, .07); lamp(f'Corner light {n}', AMBER, s, 2, 7.98, 9.02, .13, .72)
    c0 = V((s * 4.0, NY - .02, 8.48))
    cyl(f'Headlight {n}', 'Body', LENS, c0, c0 + V((0, -.34, 0)), 0, n=28, profile=[(0, .74), (.45, .72), (.7, .62), (.88, .42), (.97, .2), (1, .01)])
    tube(f'Headlight ring {n}', 'Body', CHROME, [(c0.x + .75 * math.cos(q), NY - .12, 8.48 + .75 * math.sin(q)) for q in (math.tau * i / 28 for i in range(28))], .055, 6, True)

# Front bumper: black, chrome centre frame, fog lights in angled pockets
def bring(z, d, b=0): return [(-6.3 + d, -3.75, z), (-6.32 + d, -4.35, z), (-5.6 + d, -5.25 + d + b, z), (-3.3, -5.72 + d + b, z), (3.3, -5.72 + d + b, z), (5.6 - d, -5.25 + d + b, z), (6.32 - d, -4.35, z), (6.3 - d, -3.75, z)]
bump = loft('Front bumper', 'Body', TRIM, [bring(4.85, .3, .25), bring(5.25, .02), bring(6.95, .0), bring(7.32, .16, .1)])
pocket = [prism('cut', 'Body', TRIM, [(s * 3.75, -6.4, 6.9), (s * 5.55, -6.4, 6.9), (s * 5.55, -6.4, 5.55), (s * 4.5, -6.4, 5.4)], (0, 1.12, 0)) for s in (1, -1)]
cut(bump, box('cut', 'Body', TRIM, (-2.75, -7, 5.72), (2.75, -5.25, 7.0), 0), *pocket); bev(bump, .05, 2); finish(bump, 32)
frame('Bumper chrome', 'Body', CHROME, 3.25, 5.28, 7.32, -5.88, -5.5, .42, .3)
for x in (-1.75, 1.75): box('Bumper bar', 'Body', TRIM, (x - .07, -5.6, 5.72), (x + .07, -5.3, 7.0), .02)
box('Bumper bar', 'Body', TRIM, (-2.75, -5.55, 6.3), (2.75, -5.3, 6.42), .02)
box('Bumper block', 'Body', PLASTIC, (-1.4, -5.7, 5.8), (1.4, -5.3, 6.85), .05)
for s, n in sides():
    p, d = V((s * 4.75, -5.18, 6.2)), V((s * .12, -1, 0)).normalized()
    cyl(f'Fog light {n}', 'Body', LENS, p, p + d * .3, 0, n=20, profile=[(0, .47), (.5, .46), (.85, .3), (1, .01)])
    tube(f'Fog light ring {n}', 'Body', TRIM, [p + d * .1 + V((.5 * math.cos(q), 0, .5 * math.sin(q))) for q in (math.tau * i / 20 for i in range(20))], .07, 6, True)

# Black flares over the front wheels, a painted lip over the rear
def flare(name, m, y0, s, out, band, pts):
    P = [V((y0 + a, b)) for a, b in pts]; k = len(P); cen = V((y0, 5.0)); rings = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, k - 1)] - P[max(i - 1, 0)]).normalized(); nrm = V((-t.y, t.x))
        if nrm.dot(p - cen) < 0: nrm = -nrm
        w = lerpn(CLIP, p.x)[0] if y0 == 0 else PX; o, e = p + nrm * band, p + nrm * band * .62
        rings.append([(s * (w - .4), *p), (s * (w + out - .06), *p), (s * (w + out), *(p + nrm * .06)), (s * (w + out * .9), *e), (s * (w - .03), *o), (s * (w - .4), *o)])
    return loft(name, 'Body', m, rings, smooth=38)
for s, n in sides():
    flare(f'Front flare {n}', TRIM, 0, s, .42, .42, FA[1:-1]); flare(f'Rear arch {n}', PAINT, WB, s, .13, .34, RA[1:-1])

# Bed
BY0, BY1, BT, BF = 14.3, 29.6, 9.88, 8.1
half = side(PX, 5.82, BT)
bed = loft('Bed', 'Body', PAINT, [ringof(half, BY0), ringof(half, BY1 - .25), ringof([(x - .14, z + (.1 if i == 0 else 0)) for i, (x, z) in enumerate(half)], BY1)], smooth=28)
cut(bed, box('cut', 'Body', PAINT, (-5.6, BY0 + .35, BF), (5.6, BY1 - .4, 13), 0), archcut(RA, WB)); bev(bed, .05, 2); finish(bed, 32)
for i in range(13): box('Bed floor rib', 'Body', PAINT, (-5.2 + i * .82, BY0 + .5, BF - .03), (-4.82 + i * .82, BY1 - .5, BF + .1), .035)
for s, n in sides():
    a = lambda x, w: (min(s * x, s * (x + w)), max(s * x, s * (x + w)))
    lo, hi = a(5.52, .56); box(f'Bed rail {n}', 'Body', PAINT, (lo, BY0 + .02, BT - .12), (hi, BY1 - .08, BT + .06), .05, 2)
    for i in range(5):
        y = BY0 + 1.7 + i * 2.9; prism(f'Tie-down {n}', 'Body', TRIM, yz([(y, BT - .14), (y + .24, BT - .14), (y + .3, BT - .48), (y + .16, BT - .5)], s * 5.95), (s * .17, 0, 0), .02)
    # Black step tucked under the bed, just behind the cab
    lo, hi = a(5.7, .32); box(f'Bed step {n}', 'Body', PAINT, (lo, BY0 + .55, 5.35), (hi, BY0 + 3.2, 5.95), .05); box(f'Bed step hole {n}', 'Body', BLACK, (lo - .01, BY0 + .85, 5.55), (hi + .012, BY0 + 2.9, 5.85), 0)
    # Door outline
    gap = [(5.12, BELT - .1), (5.12, SW + .1), (5.3, 7.6), (5.65, 5.45)]; gap2 = [(12.45, BELT - .1), (12.45, SW + .1), (12.7, 8.0), (12.72, 7.0), (12.3, 5.45)]
    def onside(z):
        p = side(PX, 5.4, BELT)
        for (x0, z0), (x1, z1) in zip(p, p[1:]):
            if z <= z1: return x0 + (x1 - x0) * (z - z0) / (z1 - z0)
        return p[-1][0]
    for g in (gap, gap2): tube(f'Door gap {n}', 'Body', SEAM, [(s * (onside(z) - .012), y, z) for y, z in g], .042, 6)
    tube(f'Door gap low {n}', 'Body', SEAM, [(s * (onside(5.5) - .015), y, 5.5) for y in (5.62, 12.3)], .03, 6)
    lo, hi = a(PX - .2, .2); box(f'Door handle {n}', 'Body', CHROME, (lo, 10.75, 9.12), (hi, 11.95, 9.42), .05, 2)
    lo, hi = a(PX - .3, .2); box(f'Cab vent {n}', 'Body', TRIM, (lo, 12.75, 8.78), (hi, 13.95, 9.6), .04)
    for i in range(4): box(f'Cab vent slat {n}', 'Body', PLASTIC, (lo, 12.85, 8.86 + i * .18), (hi + s * .03 * (s > 0), 13.88, 8.94 + i * .18), 0)
    lo, hi = a(6.3, .82); box(f'Mirror {n}', 'Body', TRIM, (lo, 6.1, 10.95), (hi, 6.5, 12.15), .13, 2)
    tube(f'Mirror arm {n}', 'Body', TRIM, [(s * 5.85, 6.45, 10.2), (s * 6.3, 6.4, 10.35), (s * 6.5, 6.35, 10.7), (s * 6.55, 6.35, 11.1)], .13, 7)
    lo, hi = a(5.75, .75); box(f'Side step {n}', 'Body', TRIM, (lo, 4.9, 5.0), (hi, 13.6, 5.26), .07)
    box(f'Tail light {n}', 'Body', TAIL, (min(s * 5.35, s * 5.95), BY1 - .05, 7.3), (max(s * 5.35, s * 5.95), BY1 + .08, 9.2), .05)
    # Gusset where the hoop meets the bed
    prism(f'Hoop gusset {n}', 'Body', PAINT, yz([(BY0 + .1, BT), (BY0 + 1.35, BT), (BY0 + .55, 10.75), (BY0 + .1, 10.85)], s * 5.55), (s * .26, 0, 0), .04)
box('Rear bumper', 'Body', TRIM, (-5.3, BY1 - .1, 5.95), (5.3, BY1 + .45, 6.6), .1)
bar = [(5.68, BY0 + .45, BT - .1), (5.66, BY0 + .4, 10.9), (5.3, 13.95, 13.6), (5.12, 13.82, 14.25), (4.75, 13.74, 14.65), (4.2, 13.7, 14.82)]
tube('Bed hoop', 'Body', PAINT, bar + [(-x, y, z) for x, y, z in reversed(bar)], .21, 10)
# Snorkel, on the truck's right, following the windshield pillar
tube('Snorkel', 'Body', TRIM, [(-5.95, 2.6, 9.3), (-6.12, 3.4, 9.75), (-6.16, 4.5, 10.3), (-5.98, 5.5, 11.2), (-5.5, 7.0, 13.4), (-5.42, 7.3, 14.0), (-5.42, 7.35, 14.6)], .3, 10)
cyl('Snorkel head', 'Body', TRIM, (-5.42, 7.35, 14.5), (-5.42, 7.35, 15.4), 0, n=16, profile=[(0, .34), (.12, .56), (.32, .58), (.4, .47), (.9, .27), (1, .2)])

# ================================================================= camera, light, pins
TARGET = V((0, 11.8, 5.2))
def camera(az=38, el=29, dist=130, lens=97, target=TARGET):
    cd = bpy.data.cameras.new('Camera'); cam = bpy.data.objects.new('Camera', cd); S.collection.objects.link(cam); S.camera = cam
    a, e = math.radians(az), math.radians(el)                # az: 0 is the truck's side, 90 its nose
    d = V((math.cos(a) * math.cos(e), -math.sin(a) * math.cos(e), math.sin(e)))
    cam.location = target + d * dist; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cd.lens = lens; cd.sensor_width = 36; cd.clip_end = 1000; return cam
cam = camera()
LX = coll('Lighting')
def light(name, loc, size, size_y, bare, full, color=(1, 1, 1), aim=(0, 12, 6), gloss=True):
    """Softbox. bare is its power for the black chassis, full for the painted truck."""
    l = bpy.data.lights.new(name, 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y, l.color = size, size_y, color; l['bare'], l['full'] = bare, full; l.energy = full
    o = bpy.data.objects.new(name, l); LX.objects.link(o); o.location = loc; o.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = False; o.visible_glossy = gloss
def card(name, m, loc, sx, sy, aim=None):
    """Glowing card that only shows up in reflections, for clean gradients in the paint."""
    me = bpy.data.meshes.new(name); me.from_pydata([(-sx, -sy, 0), (sx, -sy, 0), (sx, sy, 0), (-sx, sy, 0)], [], [(0, 1, 2, 3)]); me.uv_layers.new()
    for l, uv in zip(me.uv_layers[0].data, ((0, 0), (1, 0), (1, 1), (0, 1))): l.uv = uv
    me.materials.append(m); o = bpy.data.objects.new(name, me); LX.objects.link(o); o.location = loc
    if aim: o.rotation_euler = (V(aim) - V(loc)).to_track_quat('Z', 'Y').to_euler()
    o.visible_camera = o.visible_diffuse = o.visible_shadow = o.visible_transmission = False; return o
def glow(name, stops, bare, full, kind='SPHERICAL'):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    o, e, r, g, mp, c = (N.new('ShaderNode' + k) for k in ('OutputMaterial', 'Emission', 'ValToRGB', 'TexGradient', 'Mapping', 'TexCoord'))
    g.gradient_type = kind; mp.inputs['Location'].default_value = (-1, -1, 0) if kind == 'SPHERICAL' else (0, 0, 0); mp.inputs['Scale'].default_value = (2, 2, 1) if kind == 'SPHERICAL' else (1, 1, 1)
    if kind == 'LINEAR': mp.inputs['Rotation'].default_value = (0, 0, -math.pi / 2)
    el = r.color_ramp.elements; r.color_ramp.interpolation = 'EASE'
    while len(el) < len(stops): el.new(.5)
    for q, (t, v) in zip(el, stops): q.position = t; q.color = (v, v, v, 1)
    L.new(c.outputs['UV'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], g.inputs['Vector']); L.new(g.outputs['Fac'], r.inputs['Fac']); L.new(r.outputs['Color'], e.inputs['Color'])
    e.inputs['Strength'].default_value = full; L.new(e.outputs['Emission'], o.inputs['Surface']); m['bare'], m['full'] = bare, full; return m
# Big soft key from the camera's left, a cool edge from behind, a weak fill on the near side
light('Key', (30, -70, 62), 55, 40, 92000, 62000)
light('Top', (-8, 14, 80), 70, 50, 78000, 24000, gloss=False)
light('Edge', (-60, 40, 34), 70, 18, 190000, 42000, (.86, .93, 1), gloss=False)
light('Tail edge', (25, 85, 34), 45, 16, 95000, 32000, (.9, .95, 1))
light('Side fill', (90, 20, 26), 70, 26, 42000, 30000)
GLOW = [glow('Floor glow', [(0, .0), (.35, .9), (.62, .55), (.8, .05)], 1.6, 1.3), glow('Sky glow', [(0, 0), (.45, .5), (.9, 1)], 2.6, 1.5), glow('Ceiling glow', [(0, 0), (.5, .8), (1, 1)], 1.8, 1.5)]
card('Floor card', GLOW[0], (0, 12, -.5), 110, 110)
card('Back card', GLOW[1], (-95, 86, 52), 75, 42, (0, 12, 6))
card('Ceiling card', GLOW[2], (0, 5, 110), 70, 45)
W = bpy.data.worlds.new('World'); S.world = W; W.use_nodes = True
bg = next(n for n in W.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs['Color'].default_value = (.5, .54, .6, 1); bg.inputs['Strength'].default_value = .16
g = bpy.data.meshes.new('Shadow'); g.from_pydata([(-60, -60, 0), (60, -60, 0), (60, 80, 0), (-60, 80, 0)], [], [(0, 1, 2, 3)])
go = bpy.data.objects.new('Shadow', g); LX.objects.link(go); go.is_shadow_catcher = True; go.visible_glossy = False

S.render.engine = 'CYCLES'; cy = S.cycles
cy.use_adaptive_sampling = True; cy.adaptive_threshold = .02; cy.adaptive_min_samples = 16; S.render.use_persistent_data = True
cy.max_bounces = 10; cy.diffuse_bounces = 4; cy.glossy_bounces = 5; cy.transmission_bounces = 8; cy.transparent_max_bounces = 12
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = .3; cy.sample_clamp_indirect = 8; cy.use_light_tree = cy.use_auto_tile = False    # both only slow down five lights at this size
def use_gpu():
    """RTX rendering with NVIDIA's OptiX denoiser. Falls back to the CPU and Intel's denoiser."""
    cy.use_denoising = True; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    try:
        p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices()
        for d in p.devices: d.use = d.type == 'OPTIX'
        assert any(d.use for d in p.devices); cy.device = 'GPU'; cy.denoiser = 'OPTIX'
    except Exception as e: print('No OptiX GPU:', e); cy.device = 'CPU'; cy.denoiser = 'OPENIMAGEDENOISE'
S.render.film_transparent = True; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 1900, 1040, 100
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; S.render.image_settings.color_depth = '16'

# In the page's order: servo, front axle, battery, gearbox, driveshafts, rear axle
PINS = [('Servo', (0, -.4, 6.77)), ('Front axle', (2.0, -.3, 3.4)), ('Battery', (0, 3.1, 8.43)), ('Gearbox', (1.55, 10.7, 7.52)),
        ('Driveshafts', (-.12, 17.8, 4.17)), ('Rear axle', (2.0, 21.3, 3.5))]
def pins():
    BODY.hide_viewport = True; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); out = []
    for n, p in PINS:
        v = world_to_camera_view(S, cam, V(p)); o = cam.location; hit = S.ray_cast(dg, o, (V(p) - o).normalized())
        out.append((n, round(v.x * 100, 1), round((1 - v.y) * 100, 1), hit[4].name if hit[0] else None, round((hit[1] - V(p)).length, 2) if hit[0] else None))
    BODY.hide_viewport = False; return out
def tris():
    r = {'Chassis': 0, 'Body': 0}
    for k, c in (('Chassis', CH), ('Body', BODY)):
        for o in c.all_objects: r[k] += sum(len(p.vertices) - 2 for p in o.data.polygons)
    return r
def set_light(k):
    for l in bpy.data.lights: l.energy = l[k]
    for m in GLOW: next(n for n in m.node_tree.nodes if n.type == 'EMISSION').inputs['Strength'].default_value = m[k]
def render(path, body, scale=200, samples=64):
    BODY.hide_render = not body                             # the bare chassis is black, so it gets more light
    set_light('full' if body else 'bare')
    S.render.resolution_percentage = scale; S.cycles.samples = samples
    S.render.filepath = path; bpy.ops.render.render(write_still=True); S.render.filepath = '//'; BODY.hide_render = False
    S.render.resolution_percentage = 100
PARTS = {'servo': ('Servo', ()), 'front-axle': ('Front axle', ('Lower link', 'Upper link', 'Front shock')), 'battery': ('Battery', ()), 'gearbox': ('Gearbox', ()),
         'driveshafts': ('Driveshafts', ()), 'rear-axle': ('Rear axle', ('Leaf', 'Clamp bolt', 'Rear shock'))}
def render_parts(folder, names=PARTS):
    """One picture per part, lined up with chassis.png. Each part is lit on its own, since the frame's shadow would
    leave the lower ones black. Axles and driveshafts also get a little more exposure."""
    obs = list(CH.all_objects); go.hide_render = True
    for n in names:
        c, skip = PARTS[n]; keep = {o for o in bpy.data.collections[c].all_objects if not o.name.startswith(skip or ('-',))}
        dark = 'axle' in n or n == 'driveshafts'
        for o in obs: o.hide_render = o not in keep
        S.view_settings.exposure = .5 if dark else 0
        render(os.path.join(folder, f'part-{n}.png'), False)
    for o in obs: o.hide_render = False
    S.view_settings.exposure = 0
    go.hide_render = False
MM = 8.5                          # pixels per millimetre in the two square-on views
def render_views(folder):
    """Square-on side and front of the whole truck, to the same scale, for the size drawings."""
    r = S.render; old = r.resolution_x, r.resolution_y; go.hide_render = True; set_light('full'); S.cycles.samples = 64
    soft = [o for o in LX.objects if o.type == 'LIGHT' and o.visible_glossy]
    for o in soft: o.visible_glossy = False    # flat doors would mirror the edges of the lamps
    S.view_settings.exposure = .5
    for n, at, rot, w in (('side', (200, 11.8, 8), (90, 0, 90), 400), ('front', (0, -200, 8), (90, 0, 0), 200)):
        cd = bpy.data.cameras.new(n); o = bpy.data.objects.new(n, cd); S.collection.objects.link(o); cd.type = 'ORTHO'; cd.clip_end = 1000
        o.location = at; o.rotation_euler = [math.radians(a) for a in rot]; r.resolution_x, r.resolution_y = int(w * MM), int(180 * MM); cd.ortho_scale = max(w, 180) / 10
        S.camera = o; r.filepath = os.path.join(folder, n + '.png'); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(o); bpy.data.cameras.remove(cd)
    S.camera = cam; r.filepath = '//'; r.resolution_x, r.resolution_y = old; go.hide_render = False
    S.view_settings.exposure = 0
    for o in soft: o.visible_glossy = True
def export(folder):
    """Write mn82.glb (in metres) and mn82.blend."""
    S.cycles.device = 'CPU'; S.render.filepath = ' ' * 1000; S.render.filepath = '//'    # blanks first: old paths linger in the file otherwise
    bpy.data.orphans_purge(do_recursive=True)
    bpy.data.libraries.write(os.path.join(folder, 'mn82.blend'), {S}, compress=True)
    simple = mat('Glass (simple)', (.1, .12, .14), .05, 0, .35); obs = list(CH.all_objects) + list(BODY.all_objects)
    top = bpy.data.objects.new('MN82', None); S.collection.objects.link(top); top.scale = (.01,) * 3; top.select_set(True)
    for o in obs:
        o.parent = top; o.select_set(True)
        for sl in o.material_slots:
            if sl.material == GLASS: sl.material = simple
    bpy.ops.export_scene.gltf(filepath=os.path.join(folder, 'mn82.glb'), export_format='GLB', use_selection=True)
print(json.dumps(tris())); print(pins())
if __name__ == '__main__' and 'render' in sys.argv:
    use_gpu(); here = os.path.dirname(os.path.abspath(__file__))
    render(os.path.join(here, 'chassis.png'), False); render(os.path.join(here, 'truck.png'), True); render_parts(here); render_views(here); export(here)
