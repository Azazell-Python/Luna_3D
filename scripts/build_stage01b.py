"""Stage 01B (ТЗ Луны 2026-12-23): нижняя губа жёстко с челюстью, улыбка -20% по горизонтали.

Два файла из luna-face-stage01.blend (оригинал не перезаписывается):
  work/luna-face-stage01b.blend             — контроль без разделения, исправленная маска
  work/luna-face-stage01b-mouthcomplex.blend — основной эксперимент: губы + соединённая
                                               внутренняя поверхность рта выделены в MouthComplex
Дельты считаются один раз в пространстве исходных индексов VioletBody и применяются
к обеим частям по карте orig_index, поэтому парные вершины шва получают одинаковые дельты.
"""
import bpy, os, math, heapq, json, hashlib, bmesh
from collections import defaultdict, Counter
from mathutils import Vector

base = os.path.expanduser("~/workspace/proactivity/2026-12-23-violet-revive")
SRC = base + "/work/luna-face-stage01.blend"
LINE = 0.8542
PIVOT_Y, PIVOT_Z = 0.0, 0.870
metrics = {}

def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()
metrics["src_sha256_before"] = sha(SRC)

bpy.ops.wm.open_mainfile(filepath=SRC)
body = bpy.data.objects["VioletBody"]; m = body.data
for ob in bpy.data.objects:
    if ob.type == 'MESH' and ob.data.shape_keys:
        for kb in ob.data.shape_keys.key_blocks:
            if kb.name != 'Basis': kb.value = 0.0
basis = [v.co.copy() for v in m.vertices]
orig_keys = {kb.name: [k.co.copy() for k in kb.data] for kb in m.shape_keys.key_blocks}
orig_key_meta = {kb.name: (kb.slider_min, kb.slider_max, kb.relative_key.name if kb.relative_key else None)
                 for kb in m.shape_keys.key_blocks}

# ---------- семена губ по розовой кайме (как Stage 01) ----------
img = None
for mat in m.materials:
    if mat and mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image: img = n.image
W, H = img.size; px = img.pixels[:]
uv = m.uv_layers.active.data; uvs = defaultdict(list)
for p in m.polygons:
    for li, vi in zip(p.loop_indices, p.vertices): uvs[vi].append(uv[li].uv)
def pink(i):
    us = uvs[i]; u = sum(a.x for a in us) / len(us) % 1; v = sum(a.y for a in us) / len(us) % 1
    idx = (int(v * (H - 1)) * W + int(u * (W - 1))) * 4; r, g, b = px[idx:idx + 3]
    return r - max(g, b)
upper, lower = [], []
for i, v in enumerate(m.vertices):
    c = v.co
    if abs(c.x) < 0.017 and 0.844 < c.z < 0.864 and c.y < -0.068 and pink(i) > 0.16:
        (upper if c.z >= LINE else lower).append(i)
print("SEEDS upper", len(upper), "lower", len(lower))

adj = defaultdict(list)
for e in m.edges:
    a, b = e.vertices; d = (basis[a] - basis[b]).length
    adj[a].append((b, d)); adj[b].append((a, d))
def dist_field(seeds, limit=0.2):
    dist = {s: 0.0 for s in seeds}; pq = [(0.0, s) for s in seeds]; heapq.heapify(pq)
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e9) or d > limit: continue
        for w, ew in adj[u]:
            nd = d + ew
            if nd < dist.get(w, 1e9): dist[w] = nd; heapq.heappush(pq, (nd, w))
    return dist
d_up = dist_field(upper); d_lo = dist_field(lower); d_lip = dist_field(upper + lower)
def nearest(pt):
    return min(range(len(basis)), key=lambda i: (basis[i] - Vector(pt)).length)
cL = nearest((0.0155, -0.077, LINE)); cR = nearest((-0.0155, -0.077, LINE))
d_cL = dist_field([cL]); d_cR = dist_field([cR])
print("CORNERS", cL, tuple(basis[cL]), cR, tuple(basis[cR]))

def clamp01(x): return max(0.0, min(1.0, x))
def sstep(a, b, x):
    t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t)
def fall(d, r): return math.exp(-((d / r) ** 2)) if d < 1e8 else 0.0

# ---------- диагностика Stage 01 ----------
def jaw_weight_old(co, i):
    w = (1 - sstep(0.8505, 0.8575, co.z))
    w *= sstep(0.788, 0.818, co.z)
    w *= (1 - sstep(0.048, 0.078, abs(co.x)))
    w *= 1 - sstep(-0.005, 0.035, co.y)
    w *= 1 - sstep(0.06, 0.10, d_lo.get(i, 1e9))
    return w
old_w = sorted(jaw_weight_old(basis[i], i) for i in lower)
metrics["diagnosis"] = {
    "z_mult_at_LINE_0.8542": round(1 - sstep(0.8505, 0.8575, LINE), 4),
    "z_mult_at_0.852": round(1 - sstep(0.8505, 0.8575, 0.852), 4),
    "lower_seed_jaw_weight_min": round(old_w[0], 4),
    "lower_seed_jaw_weight_median": round(old_w[len(old_w) // 2], 4),
    "lower_seed_jaw_weight_max": round(old_w[-1], 4),
}
print("DIAGNOSIS", metrics["diagnosis"])

# ---------- группы / маски ----------
def is_interior(i):
    c = basis[i]
    return c.y > -0.0675 and abs(c.x) < 0.024 and 0.836 < c.z < 0.874 and d_lip.get(i, 9) <= 0.05
upper_core = {i for i in range(len(basis))
              if d_up.get(i, 9) <= 0.004 and basis[i].y < -0.066 and basis[i].z >= LINE and abs(basis[i].x) <= 0.0145}
lower_core = {i for i in range(len(basis))
              if d_lo.get(i, 9) <= 0.004 and basis[i].y < -0.066 and basis[i].z < LINE and abs(basis[i].x) <= 0.0145}
oral_upper = {i for i in range(len(basis)) if is_interior(i) and basis[i].z >= LINE}
oral_lower = {i for i in range(len(basis)) if is_interior(i) and basis[i].z < LINE}
oral_trans = {i for i in range(len(basis)) if is_interior(i) and (abs(basis[i].z - LINE) < 0.003 or basis[i].y > -0.05)}
comm_l = {i for i in range(len(basis)) if d_cL.get(i, 9) <= 0.005}
comm_r = {i for i in range(len(basis)) if d_cR.get(i, 9) <= 0.005}
print("GROUPS upper_core", len(upper_core), "lower_core", len(lower_core),
      "oral_upper", len(oral_upper), "oral_lower", len(oral_lower), "oral_trans", len(oral_trans),
      "comm", len(comm_l), len(comm_r))

def posterior_factor(co):
    # задняя стенка полости: плавный переход, не жёсткий блок
    return 1.0 - 0.75 * sstep(-0.052, -0.038, co.y)

def jaw_weight_new(co, i):
    """Исправленная маска: ядро нижней губы w=1 без z-множителя, верх защищён,
    затухание вынесено в переходные зоны вне каймы."""
    if i in upper_core:
        return 0.0
    if i in lower_core:
        return 1.0
    if is_interior(i):
        if co.z >= LINE + 0.001:
            return 0.0                      # верхняя часть полости неподвижна
        if co.z < LINE - 0.001:
            return posterior_factor(co)     # нижняя внутренняя поверхность с челюстью
        return (1 - sstep(LINE - 0.001, LINE + 0.001, co.z)) * posterior_factor(co)
    if co.z >= LINE and d_up.get(i, 9) <= 0.008:
        return 0.0                          # верхняя губа / фильтрум
    f = sstep(0.788, 0.818, co.z)           # шея
    f *= 1 - sstep(0.048, 0.078, abs(co.x)) # боковой спад за угол челюсти
    f *= 1 - sstep(-0.005, 0.035, co.y)     # зад головы/шеи
    f *= 1 - sstep(0.06, 0.10, d_lo.get(i, 1e9))  # топологический предел от нижней губы
    f *= 1 - sstep(LINE - 0.004, LINE + 0.003, co.z)  # переход через линию рта ВНЕ ядра каймы
    return f

jaw_w = [jaw_weight_new(basis[i], i) for i in range(len(basis))]
jaw_trans = {i for i in range(len(basis)) if 0.02 < jaw_w[i] < 0.98 and basis[i].z < 0.865 and d_lip.get(i, 9) < 0.06}
groups = {
    "UpperLip_Core": {i: 1.0 for i in upper_core},
    "LowerLip_Core": {i: 1.0 for i in lower_core},
    "OralUpper": {i: 1.0 for i in oral_upper},
    "OralLower": {i: 1.0 for i in oral_lower},
    "OralTransition": {i: 1.0 for i in oral_trans},
    "Lip_Commissure_L": {i: fall(d_cL.get(i, 9), 0.005) for i in comm_l},
    "Lip_Commissure_R": {i: fall(d_cR.get(i, 9), 0.005) for i in comm_r},
    "Jaw_Transition": {i: jaw_w[i] for i in jaw_trans},
}
metrics["group_sizes"] = {k: len(v) for k, v in groups.items()}
metrics["jaw_weight_lower_core"] = [min(jaw_w[i] for i in lower_core), max(jaw_w[i] for i in lower_core)]
metrics["jaw_weight_upper_core_max"] = max(jaw_w[i] for i in upper_core)

# ---------- вращение челюсти ----------
def jaw_rot_delta(co, theta):
    ry, rz = co.y - PIVOT_Y, co.z - PIVOT_Z
    cy = math.cos(theta) * ry - math.sin(theta) * rz
    cz = math.sin(theta) * ry + math.cos(theta) * rz
    return Vector((0, cy - ry, cz - rz))
def rot_yz(dy, dz, theta):
    return (math.cos(theta) * dy - math.sin(theta) * dz,
            math.sin(theta) * dy + math.cos(theta) * dz)

c_up = sum((basis[i] for i in upper), Vector()) / len(upper)
c_lo = sum((basis[i] for i in lower), Vector()) / len(lower)

JAW_THETA = {"JawOpen": 0.095, "Mouth_A": 0.085, "Mouth_O": 0.045, "Mouth_U": 0.016,
             "Mouth_E": 0.038, "Mouth_I": 0.010, "WideSmile": 0.014}

def disp(name, i):
    co = basis[i]; x, y, z = co.x, co.y, co.z
    wl = fall(d_lip.get(i, 1e9), 0.010)
    wu = fall(d_up.get(i, 1e9), 0.007)
    wlo = fall(d_lo.get(i, 1e9), 0.007)
    wcL = fall(d_cL.get(i, 1e9), 0.009); wcR = fall(d_cR.get(i, 1e9), 0.009)
    d = Vector((0, 0, 0))
    theta = JAW_THETA.get(name, 0.0)
    if theta:
        d += jaw_rot_delta(co, theta) * jaw_w[i]
    if name == "JawOpen":
        pass
    elif name == "Mouth_A":
        # добавочные дельты уголков — вне центрального ядра каймы
        core_fade = sstep(0.0, 0.0155, abs(x))
        d.x += 0.0022 * (wcL - wcR) * core_fade
        d.z -= 0.0008 * (wcL + wcR) * core_fade
    elif name in ("Mouth_O", "Mouth_U"):
        o = name == "Mouth_O"
        xs = 0.60 if o else 0.44
        k = 0.18 if o else 0.38
        fwd = 0.0042 if o else 0.0060
        # формообразование относительно повёрнутой системы: центр рта после поворота челюсти
        c_lo_rot = c_lo + jaw_rot_delta(c_lo, theta)
        center_z = 0.5 * (c_up.z + c_lo_rot.z)
        p_rot = co + jaw_rot_delta(co, theta) * jaw_w[i]
        d.x += x * (xs - 1) * wl
        dy = -fwd * wl
        dz = (center_z - p_rot.z) * k * wl
        dy, dz = rot_yz(dy, dz, theta * jaw_w[i])   # локальная ось повёрнутой нижней губы
        d.y += dy; d.z += dz
    elif name == "Mouth_I":
        d.x += 0.0028 * (wcL - wcR); d.z += 0.0012 * (wcL + wcR)
    elif name == "Mouth_E":
        d.x += 0.0024 * (wcL - wcR); d.z += 0.0006 * (wcL + wcR)
    elif name == "SmileClosed":
        d.x += 0.00336 * (wcL - wcR)   # было 0.0042: горизонтальное разведение -20%
        d.z += 0.0048 * (wcL + wcR); d.y -= 0.0008 * (wcL + wcR)
        d.z += 0.0012 * wlo
    elif name == "WideSmile":
        d.x += 0.0062 * (wcL - wcR); d.z += 0.0058 * (wcL + wcR); d.y -= 0.0010 * (wcL + wcR)
    if z > 0.866 and abs(x) < 0.045 and y < -0.03:
        d = Vector((0, 0, 0))          # жёсткая защита носа/переносицы/бровей
    return d

# дельты всех ключей в исходных индексах
deltas = {}
for nm in ["JawOpen", "Mouth_A", "Mouth_O", "Mouth_U", "Mouth_I", "Mouth_E",
           "SmileClosed", "WideSmile"]:
    deltas[nm] = [disp(nm, i) for i in range(len(basis))]
# Smile: горизонтальная составляющая зоны уголков x0.8, остальное прежнее
smile_old = [orig_keys["Smile"][i] - basis[i] for i in range(len(basis))]
smile_new = []
for i in range(len(basis)):
    wc = max(fall(d_cL.get(i, 1e9), 0.009), fall(d_cR.get(i, 1e9), 0.009))
    mask = sstep(0.25, 0.75, wc)
    dd = smile_old[i].copy(); dd.x *= (1 - 0.2 * mask)
    smile_new.append(dd)
deltas["Smile"] = smile_new
# MBP/FV/Smirk/Blink: без изменений (копия Stage 01)
for nm in ["Mouth_MBP", "Mouth_FV", "Smirk", "Blink"]:
    deltas[nm] = [orig_keys[nm][i] - basis[i] for i in range(len(basis))]

# ---------- зубы / язык: проверка систем координат ----------
teeth = bpy.data.objects["TeethReal"]; tongue = bpy.data.objects["TongueReal"]
for ob in (teeth, tongue):
    lin = ob.matrix_world.to_3x3()
    dev = max(abs(lin[r][c] - (1.0 if r == c else 0.0)) for r in range(3) for c in range(3))
    metrics.setdefault("teeth_tongue_linear_dev_from_identity", {})[ob.name] = dev
    print("COORD", ob.name, "loc", tuple(ob.location), "linear dev from I:", dev)
    assert dev < 1e-6, "трансформация не чисто трансляционная — нужен перевод дельты в local"
# => мировая дельта == локальная дельта точно (только сдвиг origin)

def teeth_tongue_deltas(obname):
    ob = bpy.data.objects[obname]; out = {}
    for nm, theta in JAW_THETA.items():
        ds = []
        for v in ob.data.vertices:
            co = ob.matrix_world @ v.co
            if obname == "TeethReal":
                # нижний ряд + плоскость смыкания жёстко с челюстью, верх неподвижен,
                # переход в боковых стенках верхнего блока выше плоскости смыкания
                w = 1 - sstep(0.8549, 0.8647, co.z)
            else:
                w = 0.75
            ds.append(jaw_rot_delta(co, theta) * w)
        out[nm] = ds
    return out
tt_deltas = {nm: teeth_tongue_deltas(nm) for nm in ("TeethReal", "TongueReal")}
tt_basis = {nm: [v.co.copy() for v in bpy.data.objects[nm].data.vertices] for nm in tt_deltas}

# ---------- метрики QA (аналитика по дельтам) ----------
def edge_stats(idxs, ds):
    s = set(idxs); rel = []
    for e in m.edges:
        a, b = e.vertices
        if a in s and b in s:
            l0 = (basis[a] - basis[b]).length
            if l0 > 1e-9:
                l1 = ((basis[a] + ds[a]) - (basis[b] + ds[b])).length
                rel.append(abs(l1 - l0) / l0)
    rel.sort()
    return {"edges": len(rel), "max_rel_change": round(rel[-1], 6) if rel else 0,
            "p99_rel_change": round(rel[int(0.99 * (len(rel) - 1))], 6) if rel else 0}
def rigid_residual(idxs, ds, theta, value=1.0):
    return max(((basis[i] + ds[i] * value) - (basis[i] + jaw_rot_delta(basis[i], theta * value))).length
               for i in idxs)
qa = {}
for nm in ("JawOpen", "Mouth_A"):
    qa[nm] = {
        "lower_core_edges": edge_stats(lower_core, deltas[nm]),
        "rigid_residual_core_v1": rigid_residual(lower_core, deltas[nm], JAW_THETA[nm]),
        "interp_dev_from_R_half_v0.5": rigid_residual(lower_core, deltas[nm], JAW_THETA[nm], 0.5),
        "upper_core_max_delta": max(deltas[nm][i].length for i in upper_core),
        "nose_zone_max_delta": max((deltas[nm][i].length for i in range(len(basis))
                                    if basis[i].z > 0.866 and abs(basis[i].x) < 0.045 and basis[i].y < -0.03), default=0),
    }
# толщина каймы: внешняя точка ядра -> ближайшая внутренняя поверхность в том же срезе x
def lip_thickness(ds, x0):
    outer = min((i for i in lower_core if abs(basis[i].x - x0) < 0.003),
                key=lambda i: abs(basis[i].z - 0.850), default=None)
    if outer is None: return None
    po = basis[outer] + ds[outer]
    cand = [basis[i] + ds[i] for i in oral_lower if abs(basis[i].x - x0) < 0.003]
    return round(min((po - p).length for p in cand), 5) if cand else None
zero = [Vector((0, 0, 0))] * len(basis)
qa["lip_thickness"] = {str(x0): {"neutral": lip_thickness(zero, x0),
                                 "JawOpen": lip_thickness(deltas["JawOpen"], x0),
                                 "Mouth_A": lip_thickness(deltas["Mouth_A"], x0),
                                 "Mouth_O": lip_thickness(deltas["Mouth_O"], x0),
                                 "Mouth_U": lip_thickness(deltas["Mouth_U"], x0)}
                       for x0 in (-0.008, 0.0, 0.008)}
central_core = {i for i in lower_core if abs(basis[i].x) <= 0.008}
qa["central_core"] = {"verts": len(central_core),
    "JawOpen_edges": edge_stats(central_core, deltas["JawOpen"]),
    "Mouth_A_edges": edge_stats(central_core, deltas["Mouth_A"]),
    "Mouth_A_rigid_residual": rigid_residual(central_core, deltas["Mouth_A"], JAW_THETA["Mouth_A"])}
for nm in ("Mouth_O","Mouth_U","Mouth_I","Mouth_E","WideSmile","SmileClosed"):
    qa[nm] = {"lower_core_edges": edge_stats(lower_core, deltas[nm]),
              "upper_core_max_delta": max(deltas[nm][i].length for i in upper_core)}
stage01_ds = {nm: [orig_keys[nm][i]-basis[i] for i in range(len(basis))] for nm in ("JawOpen","Mouth_A")}
qa["stage01_lower_core_edges"] = {nm: edge_stats(lower_core, stage01_ds[nm]) for nm in stage01_ds}
qa["smile_corner_dx"] = {
    "before": [round(smile_old[cL].x, 6), round(smile_old[cR].x, 6)],
    "after": [round(smile_new[cL].x, 6), round(smile_new[cR].x, 6)],
    "dz_before": [round(smile_old[cL].z, 6), round(smile_old[cR].z, 6)],
    "dz_after": [round(smile_new[cL].z, 6), round(smile_new[cR].z, 6)],
    "max_abs_dx_before": round(max(abs(d.x) for d in smile_old), 6),
    "max_abs_dx_after": round(max(abs(d.x) for d in smile_new), 6),
}
sc_old = [orig_keys["SmileClosed"][i] - basis[i] for i in range(len(basis))]
qa["smileclosed_corner"] = {
    "dx_before": [round(sc_old[cL].x, 6), round(sc_old[cR].x, 6)],
    "dx_after": [round(deltas["SmileClosed"][cL].x, 6), round(deltas["SmileClosed"][cR].x, 6)],
    "dz_before": [round(sc_old[cL].z, 6), round(sc_old[cR].z, 6)],
    "dz_after": [round(deltas["SmileClosed"][cL].z, 6), round(deltas["SmileClosed"][cR].z, 6)],
}
for nm in deltas:
    qa.setdefault("keys", {})[nm] = {
        "affected": sum(1 for d in deltas[nm] if d.length > 0.0001),
        "max": round(max(d.length for d in deltas[nm]), 5)}
# растяжение шва зубов JawOpen: новая маска vs Stage 01
def teeth_stretch(wfun):
    ob = teeth; rel = []
    pos = []
    for v in ob.data.vertices:
        co = ob.matrix_world @ v.co
        pos.append(co + jaw_rot_delta(co, 0.095) * wfun(co.z))
    for e in ob.data.edges:
        a, b = e.vertices
        l0 = ((ob.matrix_world @ ob.data.vertices[a].co) - (ob.matrix_world @ ob.data.vertices[b].co)).length
        if l0 > 1e-9: rel.append(abs((pos[a] - pos[b]).length - l0) / l0)
    return round(max(rel), 4)
qa["teeth_edge_stretch_jawopen"] = {
    "stage01_mask": teeth_stretch(lambda z: 1 - sstep(0.852, 0.858, z)),
    "stage01b_mask": teeth_stretch(lambda z: 1 - sstep(0.8549, 0.8647, z))}
metrics["qa"] = qa
print("QA", json.dumps(qa, indent=1)[:3000])

# ---------- применение ----------
CTRL_KEYS = ["Blink", "JawOpen", "Smile", "Mouth_A", "Mouth_O", "Mouth_U", "Mouth_I",
             "Mouth_E", "Mouth_MBP", "Mouth_FV", "SmileClosed", "WideSmile", "Smirk"]
def apply_deltas(ob, orig_map=None):
    """orig_map: new_index -> исходный индекс VioletBody; None = тождество."""
    for nm, ds in deltas.items():
        kb = ob.data.shape_keys.key_blocks.get(nm) or ob.shape_key_add(name=nm)
        for ni in range(len(ob.data.vertices)):
            oi = orig_map[ni] if orig_map else ni
            kb.data[ni].co = basis[oi] + ds[oi]
        kb.value = 0.0
def apply_tt(obname):
    ob = bpy.data.objects[obname]
    for nm, ds in tt_deltas[obname].items():
        kb = ob.data.shape_keys.key_blocks.get(nm) or ob.shape_key_add(name=nm)
        for i in range(len(ob.data.vertices)):
            kb.data[i].co = tt_basis[obname][i] + ds[i]
        kb.value = 0.0
def add_groups(ob, orig_map=None):
    for gname, wmap in groups.items():
        vg = ob.vertex_groups.get(gname) or ob.vertex_groups.new(name=gname)
        for ni in range(len(ob.data.vertices)):
            oi = orig_map[ni] if orig_map else ni
            if oi in wmap:
                vg.add([ni], float(wmap[oi]), 'REPLACE')
def add_controller(objs):
    """Один логический контроллер: свойства на VioletRig, драйверы на одноимённые ключи всех объектов."""
    rig = bpy.data.objects["VioletRig"]
    for nm in CTRL_KEYS:
        rig[nm] = 0.0
        rig.id_properties_ui(nm).update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0,
                                        description="Stage01B logical controller: " + nm)
    for ob in objs:
        if not (ob.type == 'MESH' and ob.data.shape_keys): continue
        for kb in ob.data.shape_keys.key_blocks:
            if kb.name not in CTRL_KEYS: continue
            fc = kb.driver_add("value")
            drv = fc.driver; drv.type = 'SCRIPTED'; drv.expression = "ctrl"
            var = drv.variables.new(); var.name = "ctrl"; var.type = 'SINGLE_PROP'
            var.targets[0].id = rig
            var.targets[0].data_path = '["%s"]' % kb.name
def set_ctrl(vals):
    rig = bpy.data.objects["VioletRig"]
    for nm in CTRL_KEYS: rig[nm] = float(vals.get(nm, 0.0))
    bpy.context.view_layer.update()

# ===== 1) контроль без разделения =====
apply_deltas(body); apply_tt("TeethReal"); apply_tt("TongueReal")
add_groups(body)
add_controller([body, teeth, tongue])
bpy.ops.wm.save_as_mainfile(filepath=base + "/work/luna-face-stage01b.blend")
print("SAVED luna-face-stage01b.blend (control)")

# ===== 2) основной эксперимент MouthComplex =====
bpy.ops.wm.open_mainfile(filepath=SRC)
body = bpy.data.objects["VioletBody"]; m = body.data
# выбор граней комплекса: внешняя часть по топологической дистанции от каймы +
# соединённая внутренняя поверхность (полость не замкнутый карман: сзади переходит
# во внутреннюю оболочку головы, поэтому задняя граница — скрытая, за зубами)
sel = set()
for p in m.polygons:
    c = p.center
    dmin = min(d_lip.get(v, 9) for v in p.vertices)
    ext = dmin <= 0.012 and all(d_lip.get(v, 9) <= 0.016 for v in p.vertices)
    inter = (c.y > -0.070 and abs(c.x) < 0.022 and 0.838 < c.z < 0.872 and dmin <= 0.04)
    if ext or inter: sel.add(p.index)
e2f = defaultdict(list)
for p in m.polygons:
    vs = list(p.vertices)
    for a, b in zip(vs, vs[1:] + vs[:1]): e2f[tuple(sorted((a, b)))].append(p.index)
for _ in range(5):  # закрытие мелких дыр: грань с >=3 выбранными соседями
    add = []
    for p in m.polygons:
        if p.index in sel: continue
        nb = set()
        vs = list(p.vertices)
        for a, b in zip(vs, vs[1:] + vs[:1]):
            for f in e2f[tuple(sorted((a, b)))]: nb.add(f)
        nb.discard(p.index)
        if sum(1 for f in nb if f in sel) >= 3: add.append(p.index)
    if not add: break
    sel.update(add)
ec = Counter()
for pi in sel:
    vs = list(m.polygons[pi].vertices)
    for a, b in zip(vs, vs[1:] + vs[:1]): ec[tuple(sorted((a, b)))] += 1
bnd = [e for e, c in ec.items() if c == 1]
badj = defaultdict(list)
for a, b in bnd: badj[a].append(b); badj[b].append(a)
seen, loops = set(), []
for s in list(badj):
    if s in seen: continue
    stack = [s]; seen.add(s); comp = []
    while stack:
        u = stack.pop(); comp.append(u)
        for w in badj[u]:
            if w not in seen: seen.add(w); stack.append(w)
    pts = [basis[i] for i in comp]
    loops.append({"verts": len(comp),
                  "x": [round(min(p.x for p in pts), 4), round(max(p.x for p in pts), 4)],
                  "y": [round(min(p.y for p in pts), 4), round(max(p.y for p in pts), 4)],
                  "z": [round(min(p.z for p in pts), 4), round(max(p.z for p in pts), 4)]})
metrics["mouthcomplex_selection"] = {"faces": len(sel), "boundary_edges": len(bnd), "boundary_loops": loops}
print("SELECTION", metrics["mouthcomplex_selection"])

dup = body.copy(); dup.data = body.data.copy(); dup.name = "VioletBody01B"
bpy.context.scene.collection.objects.link(dup)
attr = dup.data.attributes.new(name="orig_index", type='FLOAT', domain='POINT')
for i, dd in enumerate(attr.data): dd.value = float(i)
bpy.ops.object.select_all(action='DESELECT')
dup.select_set(True); bpy.context.view_layer.objects.active = dup
bpy.ops.object.mode_set(mode='EDIT')
bpy.context.tool_settings.mesh_select_mode = (False, False, True)
bm = bmesh.from_edit_mesh(dup.data); bm.faces.ensure_lookup_table()
for f in bm.faces: f.select = f.index in sel
bmesh.update_edit_mesh(dup.data)
bpy.ops.mesh.separate(type='SELECTED')
bpy.ops.object.mode_set(mode='OBJECT')
parts = [ob for ob in bpy.data.objects if ob.name.startswith("VioletBody01B")]
complex_ob = min(parts, key=lambda o: len(o.data.polygons))
rest_ob = max(parts, key=lambda o: len(o.data.polygons))
print("PARTS", [(o.name, len(o.data.vertices), len(o.data.polygons)) for o in parts])

def orig_map_of(ob):
    return [int(round(dd.value)) for dd in ob.data.attributes["orig_index"].data]
map_complex = orig_map_of(complex_ob); map_rest = orig_map_of(rest_ob)
seam_orig = sorted(set(map_complex) & set(map_rest))
metrics["split"] = {
    "complex_verts": len(map_complex), "complex_faces": len(complex_ob.data.polygons),
    "body_verts": len(map_rest), "body_faces": len(rest_ob.data.polygons),
    "orig_verts": len(basis), "orig_faces": len(m.polygons),
    "faces_sum_eq_orig": len(complex_ob.data.polygons) + len(rest_ob.data.polygons) == len(m.polygons),
    "seam_pair_verts": len(seam_orig),
    "complex_keys": [k.name for k in complex_ob.data.shape_keys.key_blocks],
    "complex_custom_normals": bool(complex_ob.data.has_custom_normals),
    "complex_uv": [u.name for u in complex_ob.data.uv_layers],
    "complex_mods": [x.type for x in complex_ob.modifiers],
    "complex_vg_before_masks": [g.name for g in complex_ob.vertex_groups],
}
# эквивалентность ДО редактирования мимики: все прежние ключи обеих частей vs исходник
equiv = {}
for ob, mp in ((complex_ob, map_complex), (rest_ob, map_rest)):
    for kb in ob.data.shape_keys.key_blocks:
        dev = max((kb.data[ni].co - orig_keys[kb.name][mp[ni]]).length
                  for ni in range(len(mp))) if mp else 0
        equiv[kb.name] = max(equiv.get(kb.name, 0.0), dev)
metrics["pre_edit_equivalence_max_dev"] = {k: float(v) for k, v in equiv.items()}
print("EQUIV max dev", max(equiv.values()))
assert max(equiv.values()) < 1e-6, "выделение потеряло ключи/форму — STOP"

# переименовать и убрать исходный объект-дубль сцены
bpy.data.objects.remove(body, do_unlink=True)
rest_ob.name = "VioletBody"; complex_ob.name = "MouthComplex"
teeth = bpy.data.objects["TeethReal"]; tongue = bpy.data.objects["TongueReal"]
apply_deltas(rest_ob, map_rest); apply_deltas(complex_ob, map_complex)
apply_tt("TeethReal"); apply_tt("TongueReal")
add_groups(rest_ob, map_rest); add_groups(complex_ob, map_complex)
add_controller([rest_ob, complex_ob, teeth, tongue])

# зазор шва: аналитика по ключам + комбинации
idx_c = {oi: ni for ni, oi in enumerate(map_complex)}
idx_r = {oi: ni for ni, oi in enumerate(map_rest)}
def seam_gap(vals):
    g = 0.0
    for oi in seam_orig:
        pc = basis[oi] + sum((deltas[nm][oi] * v for nm, v in vals.items()), Vector())
        pr = basis[oi] + sum((deltas[nm][oi] * v for nm, v in vals.items()), Vector())
        # реальные данные ключей в объектах:
        pc = complex_ob.data.shape_keys.key_blocks["Basis"].data[idx_c[oi]].co + sum(
            ((complex_ob.data.shape_keys.key_blocks[nm].data[idx_c[oi]].co -
              complex_ob.data.shape_keys.key_blocks["Basis"].data[idx_c[oi]].co) * v
             for nm, v in vals.items()), Vector())
        pr = rest_ob.data.shape_keys.key_blocks["Basis"].data[idx_r[oi]].co + sum(
            ((rest_ob.data.shape_keys.key_blocks[nm].data[idx_r[oi]].co -
              rest_ob.data.shape_keys.key_blocks["Basis"].data[idx_r[oi]].co) * v
             for nm, v in vals.items()), Vector())
        g = max(g, (pc - pr).length)
    return g
metrics["seam_gap"] = {str(v): seam_gap({"JawOpen": v}) for v in (0, 0.25, 0.5, 0.75, 1.0)}
metrics["seam_gap"]["combo_Jaw0.6_SmileClosed0.5"] = seam_gap({"JawOpen": 0.6, "SmileClosed": 0.5})
metrics["seam_gap"]["combo_A1_Smirk0.5"] = seam_gap({"Mouth_A": 1.0, "Smirk": 0.5})
print("SEAM GAP", metrics["seam_gap"])

# зазор шва при повороте головы (оценённая геометрия, арматура)
rig = bpy.data.objects["VioletRig"]
head = rig.pose.bones.get("Head")
if head:
    set_ctrl({"JawOpen": 1.0})
    head.rotation_mode = 'XYZ'; head.rotation_euler = (0.15, 0.0, 0.35)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev_c = complex_ob.evaluated_get(dg); ev_r = rest_ob.evaluated_get(dg)
    mesh_c = ev_c.to_mesh(); mesh_r = ev_r.to_mesh()
    gap = max(((ev_c.matrix_world @ mesh_c.vertices[idx_c[oi]].co) -
               (ev_r.matrix_world @ mesh_r.vertices[idx_r[oi]].co)).length for oi in seam_orig)
    metrics["seam_gap_head_turn_jawopen1"] = gap
    print("SEAM GAP head turn", gap)
    ev_c.to_mesh_clear(); ev_r.to_mesh_clear()
    head.rotation_euler = (0, 0, 0)
set_ctrl({})
bpy.ops.wm.save_as_mainfile(filepath=base + "/work/luna-face-stage01b-mouthcomplex.blend")
print("SAVED luna-face-stage01b-mouthcomplex.blend")

metrics["src_sha256_after"] = sha(SRC)
metrics["control_sha256"] = sha(base + "/work/luna-face-stage01b.blend")
metrics["mouthcomplex_sha256"] = sha(base + "/work/luna-face-stage01b-mouthcomplex.blend")
json.dump(metrics, open(base + "/stage01b-metrics.json", "w"), indent=1, default=str)
print("METRICS WRITTEN")
