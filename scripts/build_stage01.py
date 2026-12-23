import bpy, os, math, heapq, json, hashlib
from collections import defaultdict
from mathutils import Vector
base=os.path.expanduser("~/workspace/proactivity/2026-12-23-violet-revive")
SRC=base+"/work/violet-mouth.blend"
bpy.ops.wm.open_mainfile(filepath=SRC)
body=bpy.data.objects["VioletBody"]; m=body.data
for kb in m.shape_keys.key_blocks: kb.value=0.0

def topo_hash(mesh):
    h=hashlib.sha256()
    for v in mesh.vertices: h.update(("%.6f,%.6f,%.6f;"%tuple(v.co)).encode())
    for p in mesh.polygons: h.update((",".join(map(str,p.vertices))+";").encode())
    return h.hexdigest()
hash_before=topo_hash(m)
blink_before=[tuple(k.co) for k in m.shape_keys.key_blocks["Blink"].data]
smile_before=[tuple(k.co) for k in m.shape_keys.key_blocks["Smile"].data]

# --- lip seeds from texture pinkness ---
img=None
for mat in m.materials:
    if mat and mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type=='TEX_IMAGE' and n.image: img=n.image
W,H=img.size; px=img.pixels[:]
uv=m.uv_layers.active.data; uvs=defaultdict(list)
for p in m.polygons:
    for li,vi in zip(p.loop_indices,p.vertices): uvs[vi].append(uv[li].uv)
def pink(i):
    us=uvs[i]; u=sum(a.x for a in us)/len(us)%1; v=sum(a.y for a in us)/len(us)%1
    idx=(int(v*(H-1))*W+int(u*(W-1)))*4; r,g,b=px[idx:idx+3]
    return r-max(g,b)
LINE=0.8542
upper=[]; lower=[]
for i,v in enumerate(m.vertices):
    c=v.co
    if abs(c.x)<0.017 and 0.844<c.z<0.864 and c.y<-0.068 and pink(i)>0.16:
        (upper if c.z>=LINE else lower).append(i)
print("SEEDS upper",len(upper),"lower",len(lower))
assert len(upper)>20 and len(lower)>20

# adjacency + dijkstra topological distance
adj=defaultdict(list)
for e in m.edges:
    a,b=e.vertices; d=(m.vertices[a].co-m.vertices[b].co).length
    adj[a].append((b,d)); adj[b].append((a,d))
def dist_field(seeds):
    dist={s:0.0 for s in seeds}; pq=[(0.0,s) for s in seeds]; heapq.heapify(pq)
    while pq:
        d,u=heapq.heappop(pq)
        if d>dist.get(u,1e9): continue
        if d>0.12: continue
        for w,ew in adj[u]:
            nd=d+ew
            if nd<dist.get(w,1e9): dist[w]=nd; heapq.heappush(pq,(nd,w))
    return dist
d_up=dist_field(upper); d_lo=dist_field(lower); d_lip=dist_field(upper+lower)
# corner seeds: nearest verts to anatomical corners
def nearest(pt):
    return min(range(len(m.vertices)),key=lambda i:(m.vertices[i].co-Vector(pt)).length)
cL=nearest((0.0155,-0.077,LINE)); cR=nearest((-0.0155,-0.077,LINE))
print("CORNERS",cL,tuple(m.vertices[cL].co),cR,tuple(m.vertices[cR].co))
d_cL=dist_field([cL]); d_cR=dist_field([cR])

def clamp01(x): return max(0.0,min(1.0,x))
def sstep(a,b,x):
    t=clamp01((x-a)/(b-a)); return t*t*(3-2*t)
def fall(d,r): return math.exp(-((d/r)**2)) if d<1e8 else 0.0

PIVOT_Y,PIVOT_Z=0.0,0.870
def jaw_rot(co,theta):
    ry,rz=co.y-PIVOT_Y,co.z-PIVOT_Z
    cy=math.cos(theta)*ry-math.sin(theta)*rz
    cz=math.sin(theta)*ry+math.cos(theta)*rz
    return Vector((0,cy-ry,cz-rz))
def jaw_weight(co,i):
    # anatomical lower-jaw region, sharp-ish transition across mouth line, topo-limited
    w=(1-sstep(0.8505,0.8575,co.z))          # upper lip/philtrum/nose -> 0
    w*=sstep(0.788,0.818,co.z)               # fade into neck
    w*=(1-sstep(0.048,0.078,abs(co.x)))      # lateral fade past jaw angle
    w*=1-sstep(-0.005,0.035,co.y)            # back of head/neck -> 0
    w*=1-sstep(0.06,0.10,d_lo.get(i,1e9))    # topological limit from lower lip
    return w

def disp(name,co,i):
    x,y,z=co.x,co.y,co.z; d=Vector((0,0,0))
    wl=fall(d_lip.get(i,1e9),0.010)          # perioral local mask
    wu=fall(d_up.get(i,1e9),0.007)
    wlo=fall(d_lo.get(i,1e9),0.007)
    wcL=fall(d_cL.get(i,1e9),0.009); wcR=fall(d_cR.get(i,1e9),0.009)
    if name=="JawOpen":
        d+=jaw_rot(co,0.095)*jaw_weight(co,i)
    elif name=="Mouth_A":
        d+=jaw_rot(co,0.085)*jaw_weight(co,i)
        d.x+=0.0022*(wcL-wcR); d.z-=0.0008*(wcL+wcR)
    elif name in ("Mouth_O","Mouth_U"):
        o = name=="Mouth_O"
        d+=jaw_rot(co,0.045 if o else 0.016)*jaw_weight(co,i)
        xs=0.60 if o else 0.44               # x scale at lip
        d.x+=x*(xs-1)*wl
        d.y-= (0.0042 if o else 0.0060)*wl   # forward (front is -y)
        d.z+=(LINE-z)*(0.18 if o else 0.38)*wl
    elif name=="Mouth_I":
        d+=jaw_rot(co,0.010)*jaw_weight(co,i)
        d.x+=0.0028*(wcL-wcR); d.z+=0.0012*(wcL+wcR)
    elif name=="Mouth_E":
        d+=jaw_rot(co,0.038)*jaw_weight(co,i)
        d.x+=0.0024*(wcL-wcR); d.z+=0.0006*(wcL+wcR)
    elif name=="Mouth_MBP":
        d.z-=0.0016*wu; d.z+=0.0026*wlo; d.y-=0.0006*wl
    elif name=="Mouth_FV":
        d.z+=0.0042*wlo; d.y+=0.0030*wlo     # lower lip up/back to upper incisors
        d.z-=0.0006*wu
    elif name=="SmileClosed":
        d.x+=0.0042*(wcL-wcR); d.z+=0.0048*(wcL+wcR); d.y-=0.0008*(wcL+wcR)
        d.z+=0.0012*wlo
    elif name=="WideSmile":
        d.x+=0.0062*(wcL-wcR); d.z+=0.0058*(wcL+wcR); d.y-=0.0010*(wcL+wcR)
        d+=jaw_rot(co,0.014)*jaw_weight(co,i)
    elif name=="Smirk":
        d.x+=0.0045*wcL; d.z+=0.0052*wcL; d.y-=0.0008*wcL
    # hard protection: nose/bridge/brows/eyes zone
    if z>0.866 and abs(x)<0.045 and y<-0.03:
        d=Vector((0,0,0))
    return d

KEYS=["JawOpen","Mouth_A","Mouth_O","Mouth_U","Mouth_I","Mouth_E","Mouth_MBP","Mouth_FV","SmileClosed","WideSmile","Smirk"]
metrics={}
for nm in KEYS:
    kb=m.shape_keys.key_blocks.get(nm) or body.shape_key_add(name=nm)
    deltas=[]
    for i,v in enumerate(m.vertices):
        dd=disp(nm,v.co,i); deltas.append(dd); kb.data[i].co=v.co+dd
    kb.value=0.0
    mags=sorted((dd.length for dd in deltas),reverse=True)
    nose=max((deltas[i].length for i,v in enumerate(m.vertices) if v.co.z>0.866 and abs(v.co.x)<0.045 and v.co.y<-0.03),default=0)
    metrics[nm]={"affected":sum(1 for x in mags if x>0.0001),"max":round(mags[0],5),
                 "p95_affected":round(sorted([x for x in mags if x>0.0001])[int(0.05*max(1,sum(1 for x in mags if x>0.0001)))] if any(x>0.0001 for x in mags) else 0,5),
                 "nose_zone_max":round(nose,6)}
    print("KEY",nm,metrics[nm])

# teeth/tongue: same jaw rotation, lower part only / tongue follows
JAW_THETA={"JawOpen":0.095,"Mouth_A":0.085,"Mouth_O":0.045,"Mouth_U":0.016,"Mouth_E":0.038,"Mouth_I":0.010,"WideSmile":0.014}
for obname in ("TeethReal","TongueReal"):
    ob=bpy.data.objects[obname]
    for nm,theta in JAW_THETA.items():
        kb=ob.data.shape_keys.key_blocks.get(nm) or ob.shape_key_add(name=nm)
        for i,v in enumerate(ob.data.vertices):
            co=ob.matrix_world@v.co
            if obname=="TeethReal":
                w=1-sstep(0.852,0.858,co.z)
            else:
                w=0.75
            kb.data[i].co=v.co+jaw_rot(co,theta)*w
        kb.value=0.0

print("HASH topo/basis before",hash_before)
print("HASH topo/basis after ",topo_hash(m))
print("BLINK unchanged",blink_before==[tuple(k.co) for k in m.shape_keys.key_blocks["Blink"].data])
print("SMILE unchanged",smile_before==[tuple(k.co) for k in m.shape_keys.key_blocks["Smile"].data])
print("BODY KEYS",[k.name for k in m.shape_keys.key_blocks])
json.dump(metrics,open(base+"/stage01-metrics.json","w"),indent=1)
bpy.ops.wm.save_as_mainfile(filepath=base+"/work/luna-face-stage01.blend")
print("SAVED luna-face-stage01.blend")
