"""Stage 01B QA renders: тот же свет/камеры, что render_stage01.py, кадры 47+.
Файлы: mouthcomplex (основной), control, stage01 (до/после). Blend не перезаписывается.
"""
import bpy, os, sys
from mathutils import Vector
base = os.path.expanduser("~/workspace/proactivity/2026-12-23-violet-revive")
MC = base + "/work/luna-face-stage01b-mouthcomplex.blend"
CTRL = base + "/work/luna-face-stage01b.blend"
S01 = base + "/work/luna-face-stage01.blend"
FRONT = (0, -0.42, 0.855); PROF = (0.42, -0.02, 0.855); TQ = (0.24, -0.35, 0.855)
CLOSE = (0, -0.20, 0.852); CLOSE_PROF = (0.20, -0.04, 0.852)
TARGET = Vector((0, -0.02, 0.84)); TARGET_CLOSE = Vector((0, -0.07, 0.85))

def setup():
    scene = bpy.context.scene
    for ob in list(bpy.data.objects):
        if ob.type in ('CAMERA', 'LIGHT'): bpy.data.objects.remove(ob, do_unlink=True)
    scene.render.engine = 'CYCLES'; scene.cycles.samples = 6; scene.cycles.device = 'CPU'
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 720; scene.render.resolution_y = 820
    world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.08, 0.08, 0.1, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    def light(name, loc, energy, size=1.5):
        d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.shape = 'DISK'; d.size = size
        o = bpy.data.objects.new(name, d); o.location = loc; scene.collection.objects.link(o)
        o.rotation_euler = (Vector((0, 0, 0.6)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    light("Key", (-1.2, -2, 1.6), 600); light("Fill", (1.4, -1.6, 1.0), 250); light("Rim", (0.6, 1.8, 1.8), 400, 1.2)
    cam_data = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam); scene.camera = cam; cam_data.lens = 55
    return scene, cam

def set_keys(vals):
    rig = bpy.data.objects.get("VioletRig")
    if rig is not None and "JawOpen" in rig:
        for k in list(rig.keys()):
            if isinstance(rig[k], float): rig[k] = float(vals.get(k, 0.0))
    else:
        for ob in bpy.data.objects:
            if ob.type == 'MESH' and ob.data.shape_keys:
                for kb in ob.data.shape_keys.key_blocks:
                    if kb.name != 'Basis': kb.value = vals.get(kb.name, 0.0)
    bpy.context.view_layer.update()

def shot(scene, cam, name, vals, loc, target=TARGET):
    set_keys(vals)
    cam.location = loc
    cam.rotation_euler = (target - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = f"{base}/{name}.png"
    bpy.ops.render.render(write_still=True)
    print("SHOT", name, flush=True)

only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def want(name): return not only or name in only

# ---- основной файл: серии JawOpen/A, профиль, 3/4, крупно ----
bpy.ops.wm.open_mainfile(filepath=MC)
scene, cam = setup()
n = 47
series = []
for v in (0, 0.25, 0.5, 0.75, 1.0):
    series.append((f"{n}-stage01b-jawopen-{int(v*100):03d}-front", {"JawOpen": v}, FRONT)); n += 1
for v in (0, 0.25, 0.5, 0.75, 1.0):
    series.append((f"{n}-stage01b-A-{int(v*100):03d}-front", {"Mouth_A": v}, FRONT)); n += 1
for v in (0, 0.5, 1.0):
    series.append((f"{n}-stage01b-jawopen-{int(v*100):03d}-profile", {"JawOpen": v}, PROF)); n += 1
for v in (0.5, 1.0):
    series.append((f"{n}-stage01b-A-{int(v*100):03d}-profile", {"Mouth_A": v}, PROF)); n += 1
for v in (0, 0.5, 1.0):
    series.append((f"{n}-stage01b-jawopen-{int(v*100):03d}-34", {"JawOpen": v}, TQ)); n += 1
for name, vals, loc in series:
    if want(name): shot(scene, cam, name, vals, loc)
# губа крупным планом
close = [(f"{n}-stage01b-lipclose-jawopen-000", {}, CLOSE),
         (f"{n+1}-stage01b-lipclose-jawopen-050", {"JawOpen": 0.5}, CLOSE),
         (f"{n+2}-stage01b-lipclose-jawopen-100", {"JawOpen": 1.0}, CLOSE),
         (f"{n+3}-stage01b-lipclose-A-100", {"Mouth_A": 1.0}, CLOSE),
         (f"{n+4}-stage01b-lipclose-jawopen-100-profile", {"JawOpen": 1.0}, CLOSE_PROF)]
n += 5
for name, vals, loc in close:
    if want(name): shot(scene, cam, name, vals, loc, TARGET_CLOSE)
# после: O/U/Smile/SmileClosed
after = [(f"{n}-stage01b-O-after", {"Mouth_O": 1.0}), (f"{n+1}-stage01b-U-after", {"Mouth_U": 1.0}),
         (f"{n+2}-stage01b-smile-after", {"Smile": 1.0}), (f"{n+3}-stage01b-smileclosed-after", {"SmileClosed": 1.0}),
         (f"{n+4}-stage01b-widesmile-after", {"WideSmile": 1.0}), (f"{n+5}-stage01b-I-after", {"Mouth_I": 1.0}),
         (f"{n+6}-stage01b-E-after", {"Mouth_E": 1.0})]
n += 7
for name, vals in after:
    if want(name): shot(scene, cam, name, vals, FRONT)

# ---- карта масок + контур границы (материалы только в памяти) ----
def emission_mat(name, color):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (*color, 1); em.inputs[1].default_value = 1.0
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(em.outputs[0], out.inputs[0])
    return mat
if want(f"{n}-stage01b-boundary-front") or want(f"{n+1}-stage01b-boundary-profile"):
    set_keys({})
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.name not in ("VioletBody", "MouthComplex"):
            ob.hide_render = True
    bpy.data.objects["VioletBody"].data.materials.clear()
    bpy.data.objects["VioletBody"].data.materials.append(emission_mat("Grey", (0.25, 0.25, 0.28)))
    bpy.data.objects["MouthComplex"].data.materials.clear()
    bpy.data.objects["MouthComplex"].data.materials.append(emission_mat("Orange", (1.0, 0.45, 0.05)))
    if want(f"{n}-stage01b-boundary-front"):
        shot(scene, cam, f"{n}-stage01b-boundary-front", {}, FRONT)
    if want(f"{n+1}-stage01b-boundary-profile"):
        shot(scene, cam, f"{n+1}-stage01b-boundary-profile", {}, PROF)
    bpy.ops.wm.open_mainfile(filepath=MC)  # сбросить материалы
    scene, cam = setup()
n += 2
if want(f"{n}-stage01b-maskmap"):
    set_keys({})
    COLORS = {"UpperLip_Core": (1, 0.1, 0.1), "LowerLip_Core": (1, 0.55, 0),
              "OralUpper": (0, 0.9, 0.9), "OralLower": (0.1, 0.3, 1),
              "Lip_Commissure_L": (1, 1, 0), "Lip_Commissure_R": (1, 1, 0),
              "Jaw_Transition": (0.1, 0.9, 0.2), "OralTransition": (0.8, 0.2, 0.9)}
    for obname in ("VioletBody", "MouthComplex"):
        ob = bpy.data.objects[obname]
        layer = ob.data.color_attributes.new(name="maskmap", type='FLOAT_COLOR', domain='POINT')
        for i in range(len(ob.data.vertices)):
            layer.data[i].color = (0.22, 0.22, 0.25, 1)
        for gname, col in COLORS.items():
            vg = ob.vertex_groups.get(gname)
            if not vg: continue
            for i, v in enumerate(ob.data.vertices):
                for g in v.groups:
                    if g.group == vg.index and g.weight > 0.05:
                        layer.data[i].color = (*col, 1)
        mat = bpy.data.materials.new("MaskMat"); mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = "maskmap"
        em = nt.nodes.new('ShaderNodeEmission'); em.inputs[1].default_value = 1.0
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(vc.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], out.inputs[0])
        ob.data.materials.clear(); ob.data.materials.append(mat)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.name not in ("VioletBody", "MouthComplex"):
            ob.hide_render = True
    shot(scene, cam, f"{n}-stage01b-maskmap", {}, FRONT)
n += 1

# ---- до: Stage 01 O/U/Smile/SmileClosed/JawOpen ----
bpy.ops.wm.open_mainfile(filepath=S01)
scene, cam = setup()
before = [(f"{n}-stage01b-O-before", {"Mouth_O": 1.0}), (f"{n+1}-stage01b-U-before", {"Mouth_U": 1.0}),
          (f"{n+2}-stage01b-smile-before", {"Smile": 1.0}), (f"{n+3}-stage01b-smileclosed-before", {"SmileClosed": 1.0}),
          (f"{n+4}-stage01b-jawopen-100-before", {"JawOpen": 1.0})]
n += 5
for name, vals in before:
    if want(name): shot(scene, cam, name, vals, FRONT)

# ---- контроль без разделения ----
bpy.ops.wm.open_mainfile(filepath=CTRL)
scene, cam = setup()
if want(f"{n}-stage01b-control-jawopen-100-front"):
    shot(scene, cam, f"{n}-stage01b-control-jawopen-100-front", {"JawOpen": 1.0}, FRONT)
if want(f"{n+1}-stage01b-control-A-100-front"):
    shot(scene, cam, f"{n+1}-stage01b-control-A-100-front", {"Mouth_A": 1.0}, FRONT)
print("RENDER DONE up to frame", n + 1)
