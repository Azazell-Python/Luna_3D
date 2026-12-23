import bpy, os, sys
from mathutils import Vector
base=os.path.expanduser("~/workspace/proactivity/2026-12-23-violet-revive")
bpy.ops.wm.open_mainfile(filepath=base+"/work/luna-face-stage01.blend")
scene=bpy.context.scene
for ob in list(bpy.data.objects):
    if ob.type in ('CAMERA','LIGHT'): bpy.data.objects.remove(ob,do_unlink=True)
scene.render.engine='CYCLES'; scene.cycles.samples=8; scene.cycles.device='CPU'; scene.cycles.use_denoising=True
scene.render.resolution_x=720; scene.render.resolution_y=820
world=bpy.data.worlds.new("W"); scene.world=world; world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=(0.08,0.08,0.1,1)
world.node_tree.nodes["Background"].inputs[1].default_value=0.6
def light(name,loc,energy,size=1.5):
    d=bpy.data.lights.new(name,'AREA'); d.energy=energy; d.shape='DISK'; d.size=size
    o=bpy.data.objects.new(name,d); o.location=loc; scene.collection.objects.link(o)
    o.rotation_euler=(Vector((0,0,0.6))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
light("Key",(-1.2,-2,1.6),600); light("Fill",(1.4,-1.6,1.0),250); light("Rim",(0.6,1.8,1.8),400,1.2)
cam_data=bpy.data.cameras.new("Cam"); cam=bpy.data.objects.new("Cam",cam_data); scene.collection.objects.link(cam); scene.camera=cam
cam_data.lens=55
def set_cam(loc):
    cam.location=loc
    cam.rotation_euler=(Vector((0,-0.02,0.84))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
def set_keys(vals):
    for ob in bpy.data.objects:
        if ob.type=='MESH' and ob.data.shape_keys:
            for kb in ob.data.shape_keys.key_blocks:
                if kb.name!='Basis': kb.value=vals.get(kb.name,0.0)
FRONT=(0,-0.42,0.855); PROF=(0.42,-0.02,0.855); TQ=(0.24,-0.35,0.855)
shots=[("31-stage01-neutral",{},FRONT),
 ("32-stage01-jawopen-05",{"JawOpen":0.5},FRONT),
 ("33-stage01-jawopen-10",{"JawOpen":1.0},FRONT),
 ("34-stage01-jawopen-profile",{"JawOpen":1.0},PROF),
 ("35-stage01-O",{"Mouth_O":1.0},FRONT),
 ("36-stage01-U",{"Mouth_U":1.0},FRONT),
 ("37-stage01-O-profile",{"Mouth_O":1.0},PROF),
 ("38-stage01-A",{"Mouth_A":1.0},FRONT),
 ("39-stage01-I",{"Mouth_I":1.0},FRONT),
 ("40-stage01-E",{"Mouth_E":1.0},FRONT),
 ("41-stage01-MBP",{"Mouth_MBP":1.0},FRONT),
 ("42-stage01-FV",{"Mouth_FV":1.0},FRONT),
 ("43-stage01-smileclosed",{"SmileClosed":1.0},FRONT),
 ("44-stage01-widesmile",{"WideSmile":1.0},FRONT),
 ("45-stage01-smirk",{"Smirk":1.0},FRONT),
 ("46-stage01-jawopen-34",{"JawOpen":1.0},TQ)]
only=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
for name,vals,loc in shots:
    if only and name not in only: continue
    set_keys(vals); set_cam(loc)
    scene.render.filepath=f"{base}/{name}.png"
    bpy.ops.render.render(write_still=True)
    print("SHOT",name,flush=True)
