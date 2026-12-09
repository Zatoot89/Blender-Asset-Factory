"""Material enhancement 001. Run on Dressing 001 .blend in Blender 4.5.
Deterministic, periodic 1024px procedural PBR maps, embedded in GLB.
No shell or furniture mesh geometry is modified.
"""
import math, struct, zlib, hashlib, json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"dist_materials"
TEX=OUT/"textures"
TEX.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
meshes=[o for o in scene.objects if o.type=="MESH"]
def topology():
    for o in meshes:o.data.calc_loop_triangles()
    return {"objects":len(meshes),"faces":sum(len(o.data.polygons) for o in meshes),"triangles":sum(len(o.data.loop_triangles) for o in meshes)}
before=topology()
assert before["triangles"]==18524,before

N=1024
tau=2*np.pi
u,v=np.meshgrid((np.arange(N,dtype=np.float32)+.5)/N,1-(np.arange(N,dtype=np.float32)+.5)/N)
rng=np.random.default_rng(20261209)
def wave(a,b,phase=0): return np.sin(tau*(a*u+b*v)+phase)
def noise(freqs):
    total=np.zeros((N,N),np.float32)
    for f,amp in freqs:
        for _ in range(4):
            x=int(rng.integers(-f,f+1));y=int(rng.integers(-f,f+1))
            if not x and not y:x=1
            total+=amp*.25*wave(x,y,rng.uniform(0,tau))
    return total
cloud=noise([(2,1),(5,.6),(11,.35),(23,.2),(53,.12),(107,.055)])
fine=noise([(31,.6),(71,.45),(137,.22),(223,.12)])
warp=wave(2,1)*.13+wave(3,-2)*.07+cloud*.065
wood_phase=23*v+wave(2,0)*.46+wave(3,2)*.17+cloud*.55
wood=np.sin(tau*wood_phase)
wood_fine=np.sin(tau*(wood_phase*2+wave(3,1)*.18))
wood_color=.94+.13*wood+.04*wood_fine+.20*cloud+.045*fine
oak_phase=33*v+wave(2,1)*.41+cloud*.65
oak_color=.96+.10*np.sin(tau*oak_phase)+.035*np.sin(tau*(oak_phase*3))+.17*cloud+.035*fine
marble_vein=np.exp(-((np.sin(tau*(u+2*v+warp)))/.12)**2)
marble_branch=np.exp(-((np.sin(tau*(2*u-v+warp*.7)))/.072)**2)*(.25+.75*np.maximum(0,wave(1,2)))
marble=np.clip(marble_vein*.75+marble_branch*.38,0,1)
# Small, symmetrical damask medallions repeated 2x per metre.
a=((2*u+.5)%1)-.5;b=((2*v+.5)%1)-.5
def ellipse(cx,cy,rx,ry,angle):
    c,s=np.cos(angle),np.sin(angle)
    x=a-cx;y=b-cy
    r=((c*x+s*y)/rx)**2+((-s*x+c*y)/ry)**2
    return np.clip((1.06-r)*12,0,1)
damask=ellipse(0,0,.045,.36,0)
for s in (-1,1):
    for t in (-1,1):
        damask=np.maximum(damask,ellipse(s*.105,t*.15,.055,.18,-s*t*.64))
        damask=np.maximum(damask,ellipse(s*.19,t*.05,.035,.085,s*t*.7))
    damask=np.maximum(damask,ellipse(0,s*.29,.068,.085,0))
damask=np.maximum(damask,ellipse(0,0,.095,.085,0))
weave=wave(165,0)*wave(0,165)
fabric=.96+.09*cloud+.035*fine+.028*weave
brushed=.98+.06*wave(0,197)+.09*cloud+.02*fine

def png(path,arr):
    arr=np.ascontiguousarray(arr,dtype=np.uint8)
    assert arr.shape==(N,N,3)
    def chunk(tag,buf):
        return struct.pack(">I",len(buf))+tag+buf+struct.pack(">I",zlib.crc32(tag+buf)&0xffffffff)
    raw=b"".join(b"\0"+row.tobytes() for row in arr)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",N,N,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(raw,6))+chunk(b"IEND",b""))
def image(name,arr,noncolor=False):
    path=TEX/(name+".png")
    png(path,arr)
    im=bpy.data.images.load(str(path),check_existing=False)
    im.name=name
    im.colorspace_settings.name="Non-Color" if noncolor else "sRGB"
    im.pack()
    return im
def srgb(linear):
    a=np.clip(linear,0,1)
    return np.rint(255*np.where(a<=.0031308,a*12.92,1.055*a**(1/2.4)-.055)).astype(np.uint8)
def normals(name,h,scale):
    # Periodic central differences; V increases upwards, unlike PNG rows.
    dx=(np.roll(h,-1,axis=1)-np.roll(h,1,axis=1))*scale
    dy=(np.roll(h,1,axis=0)-np.roll(h,-1,axis=0))*scale
    inv=1/np.sqrt(1+dx*dx+dy*dy)
    rgb=np.stack([-dx*inv,-dy*inv,inv],axis=-1)
    return image(name,np.rint((rgb*.5+.5)*255),True)

normal_maps={
    "wood":normals("Normal_Mahogany",wood*.7+wood_fine*.25+fine*.15,.65),
    "oak":normals("Normal_Oak",np.sin(tau*oak_phase)+fine*.15,.5),
    "wall":normals("Normal_Damask",damask*.55+fine*.13,.38),
    "fabric":normals("Normal_Woven",weave*.45+fine*.25,.25),
    "metal":normals("Normal_Brushed",wave(0,197)*.2+fine*.15,.17),
    "stone":normals("Normal_Stone",fine*.8,.22),
}
# Keep ceiling plaster plain. Reuse original scalar PBR values.
plaster=bpy.data.materials["Mat_Wall_Plaster"]
ceiling=plaster.copy();ceiling.name="Mat_Ceiling_Plaster"
for o in meshes:
    if "ceiling" in o.name.lower():
        for i,mat in enumerate(o.data.materials):
            if mat==plaster:o.data.materials[i]=ceiling

specs={
    "Mat_Wood_Mahogany":("wood",wood_color),
    "Mat_Wood_Recess":("wood",wood_color*.95),
    "Mat_Wood_Molding":("wood",wood_color),
    "Mat_Floor_Hardwood":("oak",oak_color),
    "Mat_Floor_Hardwood_Alt":("oak",oak_color*.96),
    "Mat_Floor_Marble":("darkmarble",None),
    "Mat_Floor_Marble_Light":("lightmarble",None),
    "Mat_Wall_Plaster":("wall",.84+.10*cloud+.34*damask),
    "Mat_Carpet_Burgundy":("fabric",fabric),
    "Mat_Trim_Brass":("metal",brushed),
    "Mat_Floor_ServiceStone":("stone",.95+.21*cloud+.06*fine),
    "Mat_Floor_ServiceStone_Alt":("stone",.95+.21*cloud+.06*fine),
    "Prop_Velvet_Oxblood":("fabric",fabric),
    "Prop_Velvet_Olive":("fabric",fabric),
    "Prop_Rug_Indigo":("fabric",fabric*(.92+.15*damask)),
    "Prop_Rug_Gold":("fabric",fabric),
}
applied=[]
for name,(kind,field) in specs.items():
    mat=bpy.data.materials.get(name)
    if not mat or mat.users==0:continue
    nodes=mat.node_tree.nodes;links=mat.node_tree.links
    bs=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    base=np.array(bs.inputs["Base Color"].default_value[:3],np.float32)
    if kind=="darkmarble":
        col=base*(.87+.22*cloud)[...,None]+marble[...,None]*np.array([.12,.13,.15])
    elif kind=="lightmarble":
        col=base*(.94+.10*cloud)[...,None]*(1-marble[...,None]*.46)
    else:
        col=base*field[...,None]
    tex=nodes.new("ShaderNodeTexImage");tex.image=image(name+"_BaseColor",srgb(col));tex.extension="REPEAT";tex.location=(-650,180)
    links.new(tex.outputs["Color"],bs.inputs["Base Color"])
    bs.inputs["Base Color"].default_value=(1,1,1,1)
    if kind in normal_maps:
        nmtex=nodes.new("ShaderNodeTexImage");nmtex.image=normal_maps[kind];nmtex.extension="REPEAT";nmtex.location=(-650,-150)
        nm=nodes.new("ShaderNodeNormalMap");nm.inputs["Strength"].default_value=.48;nm.location=(-400,-120)
        links.new(nmtex.outputs["Color"],nm.inputs["Color"]);links.new(nm.outputs["Normal"],bs.inputs["Normal"])
    applied.append(name)
assert len(applied)>=14,applied

# Add controlled bounce/fill lights in the preview scene only.
col=bpy.data.collections.new("09_Material_Preview_Lighting");scene.collection.children.link(col)
def area(name,pos,target,color,power,size):
    data=bpy.data.lights.new(name,"AREA");data.energy=power;data.color=color;data.shape="DISK";data.size=size
    obj=bpy.data.objects.new(name,data);col.objects.link(obj);obj.location=pos
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
area("Foyer_Soft_Warm_Fill",(0,-4.1,4.2),(0,1.0,2.6),(1,.76,.55),420,3.0)
area("CrimeScene_Fireplace_Accent",(-15.5,-.1,2.8),(-13.4,.7,.8),(1,.68,.39),120,1.1)
area("CrimeScene_Soft_Fill",(-8.3,-2.7,3.5),(-12.5,1.5,.8),(.79,.86,1),175,2.0)
scene.view_settings.view_transform="AgX"
scene.view_settings.exposure=.55
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=40;scene.cycles.use_denoising=True
scene.render.resolution_x=1280;scene.render.resolution_y=800;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
assert topology()==before
scene.camera=scene.objects["Camera_Foyer_Entrance"]
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Victorian_Mansion_Textured_001.blend"))
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:o.select_set(True)
def export(name,draco):
    path=OUT/name
    assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials="EXPORT",export_animations=False,export_cameras=False,export_lights=False,export_extras=True,export_draco_mesh_compression_enable=draco)
    raw=path.read_bytes()
    magic,version,size,jlen,jtype=struct.unpack_from("<4sIIII",raw)
    assert magic==b"glTF" and version==2 and size==len(raw) and jtype==0x4e4f534a
    doc=json.loads(raw[20:20+jlen]);ps=[p for m in doc["meshes"] for p in m["primitives"]]
    tris=sum(doc["accessors"][p["indices"]]["count"]//3 for p in ps)
    assert tris==before["triangles"]
    assert ("KHR_draco_mesh_compression" in doc.get("extensionsUsed",[]))==draco
    assert all("TEXCOORD_0" in p["attributes"] for p in ps)
    assert all("bufferView" in im for im in doc["images"])
    textured=[m for m in doc["materials"] if "baseColorTexture" in m.get("pbrMetallicRoughness",{})]
    assert len(textured)>=14
    assert sum("normalTexture" in m for m in doc["materials"])>=10
    assert len(raw)<35*1024*1024,"GLB exceeds 35 MiB texture budget"
    return {"bytes":len(raw),"triangles":tris,"images":len(doc["images"]),"textured_materials":len(textured),"normal_mapped_materials":sum("normalTexture" in m for m in doc["materials"]),"sha256":hashlib.sha256(raw).hexdigest()}
report={"geometry":before,"material_names":applied,"texture_resolution":N,"generated_textures":len(list(TEX.glob("*.png"))),"exports":{},"limitations":["Procedural textures, not scanned PBR materials. Scalar roughness and metallic values retained.","Preview lighting not exported; game lighting must be configured separately.","Visual review, collision and target engine import still required."]}
for name,draco in [("Victorian_Mansion_Textured_001.glb",False),("Victorian_Mansion_Textured_001_Draco.glb",True)]:
    report["exports"][name]=export(name,draco)
(OUT/"material_validation.json").write_text(json.dumps(report,indent=2))
for name in ["Camera_Foyer_Entrance","Camera_CrimeScene","Camera_UpperBalcony","Camera_Conservatory"]:
    scene.camera=scene.objects[name];scene.render.filepath=str(OUT/(name+"_Textured.png"))
    assert "FINISHED" in bpy.ops.render.render(write_still=True)
print("MATERIAL BUILD COMPLETE",json.dumps(report))
