"""Makes the light model for the live 3D view: blender -b --python web.py -- <output folder>

Writes web.glb (metres, Y up, origin on the ground under the middle of the wheelbase) and web.json (camera, pins, lights).
Colour, metalness and roughness come from a tiny palette texture (first UV set), baked ambient occlusion from the second.
"""
import bpy, bmesh, math, os, sys, json, struct
from mathutils import Vector as V, Matrix as M
from mathutils.bvhtree import BVHTree

here = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(sys.argv[-1])
g = {'__name__': 'mn82', '__file__': os.path.join(here, 'build.py')}
exec(compile(open(g['__file__'], encoding='utf8').read(), 'build.py', 'exec'), g)
S, PAINT, GLASS, WB = bpy.context.scene, g['PAINT'], g['GLASS'], g['WB']
AO_SIZE, AO_REACH = 1024, 5                                 # pixels, centimetres

# ---------------------------------------------------------------- one object per node
groups = {'body': list(g['BODY'].all_objects), 'frame': []}
for name, (c, skip) in g['PARTS'].items():
    groups[name] = []
    for o in bpy.data.collections[c].all_objects: groups['frame' if o.name.startswith(skip or ('-',)) else name].append(o)
groups['frame'] += list(bpy.data.collections['Frame'].all_objects) + list(bpy.data.collections['Board'].all_objects)
wheels = {f'wheel-{a}{b}': bpy.data.objects[f'{e} wheel {n}'] for a, e in (('f', 'Front'), ('r', 'Rear')) for b, n in (('l', 'L'), ('r', 'R'))}

mats = []                                                   # palette order
def slot(m):
    if m not in mats: mats.append(m)
    return mats.index(m)
def gather(objs, place=True):
    bm = bmesh.new()
    for o in objs:
        t = bmesh.new(); t.from_mesh(o.data)
        if place: t.transform(o.matrix_world)
        idx = [slot(m) for m in o.data.materials]
        for f in t.faces: f.material_index = idx[f.material_index]
        me = bpy.data.meshes.new('t'); t.to_mesh(me); t.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    bm.normal_update(); return bm
bpy.context.view_layer.update()
BM = {n: gather(o) for n, o in groups.items()}; BM['wheel'] = gather([wheels['wheel-fl']], False)

# ---------------------------------------------------------------- drop faces nobody can see
DIRS = [V((math.cos(i * 2.399963) * math.sqrt(1 - z * z), math.sin(i * 2.399963) * math.sqrt(1 - z * z), z)) for i in range(120) for z in [1 - (i + .5) / 60]]
glass = slot(GLASS)
def drop_hidden(bm, around=()):
    v, p = [], []
    for b in (bm, *around):
        k = len(v); b.verts.index_update(); v += [x.co.copy() for x in b.verts]; p += [[k + x.index for x in f.verts] for f in b.faces if f.material_index != glass]
    tree = BVHTree.FromPolygons(v, p); dead = []
    for f in bm.faces:
        c, n = f.calc_center_median(), f.normal; ds = [d for d in DIRS if d.dot(n) > .02]
        pts = [c] + [c.lerp(x.co, k) for x in f.verts[:8] for k in (.3, .6, .9)]    # several per edge: long tubes pass through other parts
        if not any(tree.ray_cast(q + n * .004, d)[0] is None for q in pts for d in ds): dead.append(f)
    k = len(dead); bmesh.ops.delete(bm, geom=dead, context='FACES'); return k
count = lambda bm: sum(len(f.verts) - 2 for f in bm.faces)
before = {n: count(b) for n, b in BM.items()}
parts = [n for n in BM if n not in ('body', 'frame', 'wheel')]
drop_hidden(BM['frame'], [BM[n] for n in parts])            # the parts light up on their own, so each is judged alone
for n in ('body', 'wheel', *parts): drop_hidden(BM[n])
print('TRIS', {n: (before[n], count(b)) for n, b in BM.items()})

# ---------------------------------------------------------------- three materials
N = 32; assert len(mats) <= N
srgb = lambda c: 12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055
def picture(name, px, color):
    im = bpy.data.images.new(name, N, 1); im.colorspace_settings.name = 'sRGB' if color else 'Non-Color'; im.pixels = px; im.pack(); return im
base, mr = [], []
for i in range(N):
    m = mats[i] if i < len(mats) and mats[i] != GLASS else mats[0]
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs
    base += [*(srgb(c) for c in p['Base Color'].default_value[:3]), 1]; mr += [1, p['Roughness'].default_value, p['Metallic'].default_value, 1]
BASE, MR = picture('palette', base, True), picture('palette-mr', mr, False)
AO = bpy.data.images.new('ao', AO_SIZE * 2, AO_SIZE * 2); AO.colorspace_settings.name = 'Non-Color'
grp = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree'); grp.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
def material(name, palette=False, src=None, alpha=1):
    m = bpy.data.materials.new(name); m.use_nodes = True; T, L = m.node_tree.nodes, m.node_tree.links; p = next(n for n in T if n.type == 'BSDF_PRINCIPLED')
    def tex(im, uv):
        t = T.new('ShaderNodeTexImage'); t.image = im; u = T.new('ShaderNodeUVMap'); u.uv_map = uv; L.new(u.outputs['UV'], t.inputs['Vector']); return t
    def split(t): s = T.new('ShaderNodeSeparateColor'); L.new(t.outputs['Color'], s.inputs['Color']); return s
    if palette:
        t = tex(BASE, 'palette'); t.interpolation = 'Closest'; L.new(t.outputs['Color'], p.inputs['Base Color'])
        t = tex(MR, 'palette'); t.interpolation = 'Closest'; s = split(t); L.new(s.outputs['Green'], p.inputs['Roughness']); L.new(s.outputs['Blue'], p.inputs['Metallic'])
    if src:
        q = next(n for n in src.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs
        for k in ('Base Color', 'Roughness', 'Metallic', 'Coat Weight', 'Coat Roughness'): p.inputs[k].default_value = q[k].default_value
    t = tex(AO, 'ao'); T.active = t; m['ao'] = t.name       # also the bake target
    if alpha == 1: o = T.new('ShaderNodeGroup'); o.node_tree = grp; L.new(split(t).outputs['Red'], o.inputs['Occlusion'])
    else: p.inputs['Base Color'].default_value = (.02, .024, .027, 1); p.inputs['Roughness'].default_value = .04; p.inputs['Alpha'].default_value = alpha
    m.use_backface_culling = True; return m
FLAT = [material('plain', True), material('paint', src=PAINT), material('glass', alpha=.45)]

# ---------------------------------------------------------------- meshes, UVs
web = bpy.data.collections.new('Web'); S.collection.children.link(web); O = {}
for n, bm in BM.items():
    uv = bm.loops.layers.uv.new('palette'); bm.loops.layers.uv.new('ao')
    for f in bm.faces:
        i = f.material_index; f.material_index = 1 if mats[i] == PAINT else 2 if i == glass else 0
        for l in f.loops: l[uv].uv = ((i + .5) / N, .5)
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free()
    for m in FLAT: me.materials.append(m)
    O[n] = bpy.data.objects.new(n, me); web.objects.link(O[n]); me.uv_layers.active = me.uv_layers['ao']
O['wheel'].matrix_world = wheels['wheel-fl'].matrix_world.copy()
for c in (g['CH'], g['BODY']):
    for o in list(c.all_objects): o.hide_render = True
W = {n: O['wheel'] if n == 'wheel-fl' else bpy.data.objects.new(n, O['wheel'].data) for n in wheels}
for n, o in W.items():
    if n != 'wheel-fl': web.objects.link(o); o.matrix_world = wheels[n].matrix_world.copy()
O.pop('wheel').name = 'wheel-fl'; unwrap = [*O.values(), W['wheel-fl']]
def pick(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
pick(unwrap); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(80), island_margin=0, area_weight=0, correct_aspect=False)
bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin_method='FRACTION', margin=.003, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')

# ---------------------------------------------------------------- ambient occlusion, the chassis without its body
g['use_gpu'](); S.cycles.samples = 256; S.cycles.use_denoising = False; S.world.light_settings.distance = AO_REACH
for o in list(g['LX'].objects): o.hide_render = True
b = S.render.bake; b.margin = 8; b.target = 'IMAGE_TEXTURES'; b.use_selected_to_active = False
O['body'].hide_render = True; b.use_clear = True; pick([o for o in unwrap if o != O['body']]); bpy.ops.object.bake(type='AO')
O['body'].hide_render = False; b.use_clear = False; pick([O['body']]); bpy.ops.object.bake(type='AO')
AO.scale(AO_SIZE, AO_SIZE)                                   # baked at twice the size, so thin bevels stay clean
path = os.path.join(OUT, 'ao.webp'); AO.filepath_raw = path; AO.file_format = 'WEBP'; AO.save(quality=85)
im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'
for m in FLAT: m.node_tree.nodes[m['ao']].image = im

# ---------------------------------------------------------------- metres, origin, export
move = lambda p: V((p[0], p[1] - WB / 2, p[2])) / 100
for n, o in O.items(): o.data.transform(M.Scale(.01, 4) @ M.Translation((0, -WB / 2, 0)))
W['wheel-fl'].data.transform(M.Scale(.01, 4))
for o in W.values(): o.location = move(o.location)
for m in FLAT: del m['ao']
pick([*O.values(), *W.values()]); glb = os.path.join(OUT, 'web.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_image_format='AUTO', export_animations=False, export_yup=True)

# The palette must never blend between neighbours, so switch off its mipmaps
raw = open(glb, 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]; j = json.loads(raw[20:20 + n])
for s in j['samplers']:
    if s.get('magFilter') == 9728: s['minFilter'] = 9728
j['asset'].pop('copyright', None); t = json.dumps(j, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4)
open(glb, 'wb').write(raw[:8] + struct.pack('<III', len(raw) - n + len(t), len(t), 0x4E4F534A) + t + raw[20 + n:])
print('DRAWS', sum(len(j['meshes'][x['mesh']]['primitives']) for x in j['nodes'] if 'mesh' in x), 'TRIS', sum(j['accessors'][p['indices']]['count'] // 3 for x in j['nodes'] if 'mesh' in x for p in j['meshes'][x['mesh']]['primitives']), 'KB', os.path.getsize(glb) >> 10)

# ---------------------------------------------------------------- web.json, all in the GLB's own coordinates
up = lambda p: [round(p[0], 5), round(p[2], 5), round(-p[1], 5)]
cam = g['cam']; m = cam.matrix_world.copy(); m.translation = move(m.translation); m = M(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1))) @ m
aim = lambda o: o.matrix_world.to_quaternion() @ V((0, 0, 1))
top = max(l['bare'] for l in bpy.data.lights)
json.dump({
    'camera': {'matrixWorld': [round(m[r][c], 6) for c in range(4) for r in range(4)], 'fov': round(math.degrees(2 * math.atan(18 / cam.data.lens * 2080 / 3800)), 4), 'aspect': round(3800 / 2080, 6), 'target': up(move(g['TARGET']))},
    'pins': {n: up(move(p)) for n, p in g['PINS']},
    'lights': [{'name': o.name, 'direction': up(aim(o)), 'position': up(move(o.location)), 'size': [o.data.size / 100, o.data.size_y / 100], 'color': [round(c, 3) for c in o.data.color],
                'bodyOff': round(o.data['bare'] / top, 3), 'bodyOn': round(o.data['full'] / top, 3), 'inReflections': o.visible_glossy} for o in g['LX'].objects if o.type == 'LIGHT'],
}, open(os.path.join(OUT, 'web.json'), 'w', newline='\n'), indent=1)
print('DONE')
