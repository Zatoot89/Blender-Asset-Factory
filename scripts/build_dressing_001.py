"""Dressing pack 001: foyer + crime scene. Run in Blender 4.5 LTS.
Original architecture remains unchanged and separately exportable.
"""
import math, json, sys, struct, hashlib
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"assets/who_did_it"))
import who_did_it_mansion as shell
OUT=ROOT/"dist_dressing"
OUT.mkdir(exist_ok=True)

shell_report=shell.build_blender()
scene=bpy.context.scene
architecture=[o for o in scene.objects if o.type=="MESH"]
COL="08_Dressing_Pack_001"
col=bpy.data.collections.new(COL)
scene.collection.children.link(col)
M=shell.Model()
WOOD=shell.WOOD
EDGE=shell.WOOD_EDGE
BRASS=shell.BRASS
IRON=shell.IRON
VELVET="Prop_Velvet_Oxblood"
GREEN="Prop_Velvet_Olive"
PAPER="Prop_Aged_Paper"
WAX="Prop_Candle_Ivory"
GLOW="Prop_Candle_Emissive"
RUG="Prop_Rug_Indigo"
BORDER="Prop_Rug_Gold"
LEATHER="Prop_Leather"
PAINT="Prop_Portrait_Ground"
for name,rgb,rough,metal in [
    (VELVET,(.14,.018,.032),.88,0),
    (GREEN,(.052,.10,.055),.85,0),
    (PAPER,(.58,.44,.26),.91,0),
    (WAX,(.75,.56,.31),.65,0),
    (GLOW,(1,.40,.06),.45,0),
    (RUG,(.025,.045,.085),.92,0),
    (BORDER,(.29,.14,.035),.90,0),
    (LEATHER,(.08,.025,.014),.48,0),
    (PAINT,(.047,.023,.015),.85,0)]:
    shell.MATERIALS[name]=(rgb,rough,metal,1,.5)
def mesh(name): return M.mesh(name,COL)
def box(m,center,dimensions,mat):
    shell.box(m,tuple(c-d/2 for c,d in zip(center,dimensions)),tuple(c+d/2 for c,d in zip(center,dimensions)),mat)
def lathe(m,x,y,profile,mat,n=8,caps=True):
    rings=[[(x+r*math.cos(2*math.pi*i/n),y+r*math.sin(2*math.pi*i/n),z) for i in range(n)] for z,r in profile]
    for a,b in zip(rings,rings[1:]):
        for i in range(n):
            j=(i+1)%n
            t=2*math.pi*(i+.5)/n
            m.quad(a[i],a[j],b[j],b[i],mat,(math.cos(t),math.sin(t),0))
    if caps:
        m.face(rings[0],mat,(0,0,-1))
        m.face(rings[-1],mat,(0,0,1))
def ring(m,x,y,z,r,width,mat,n=12):
    inner=r-width/2
    outer=r+width/2
    for i in range(n):
        a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
        def p(rad,t,h):return (x+rad*math.cos(t),y+rad*math.sin(t),h)
        h=.03
        m.quad(p(inner,a,z+h),p(outer,a,z+h),p(outer,b,z+h),p(inner,b,z+h),mat,(0,0,1))
        m.quad(p(inner,a,z-h),p(inner,b,z-h),p(outer,b,z-h),p(outer,a,z-h),mat,(0,0,-1))
        t=(a+b)/2
        m.quad(p(outer,a,z-h),p(outer,b,z-h),p(outer,b,z+h),p(outer,a,z+h),mat,(math.cos(t),math.sin(t),0))
        m.quad(p(inner,a,z-h),p(inner,a,z+h),p(inner,b,z+h),p(inner,b,z-h),mat,(-math.cos(t),-math.sin(t),0))
def cushion(m,x,y,z,w,d,h,mat):
    # Closed chamfered octagonal prism; modest soft silhouette at low cost.
    c=min(.085,w/5,d/5)
    pts=[(-w/2+c,-d/2),(w/2-c,-d/2),(w/2,-d/2+c),(w/2,d/2-c),(w/2-c,d/2),(-w/2+c,d/2),(-w/2,d/2-c),(-w/2,-d/2+c)]
    a=[(x+u,y+v,z-h/2) for u,v in pts]
    b=[(x+u,y+v,z+h/2) for u,v in pts]
    m.face(a,mat,(0,0,-1));m.face(b,mat,(0,0,1))
    for i in range(8):
        j=(i+1)%8
        m.quad(a[i],a[j],b[j],b[i],mat,(pts[i][0]+pts[j][0],pts[i][1]+pts[j][1],0))
def seat(name,x,y,w,face,mat):
    m=mesh(name)
    for s in (-1,1):
        for t in (-1,1):
            lathe(m,x+s*(w/2-.16),y+t*.31,[(.008,.055),(.07,.075),(.24,.045),(.28,.07)],WOOD)
    box(m,(x,y,.34),(w,.91,.14),WOOD)
    cushion(m,x,y,.49,w-.19,.79,.18,mat)
    cushion(m,x,y-face*.40,.86,w,.18,.73,mat)
    for s in (-1,1):
        cushion(m,x+s*(w/2-.095),y,.73,.19,.83,.18,mat)
        box(m,(x+s*(w/2-.095),y,.57),(.13,.63,.12),WOOD)
    return m
# Foyer chandelier: central suspended brass crown, two tiers, candles.
m=mesh("Prop_Foyer_Imperial_Chandelier")
cx,cy=0,-.85
lathe(m,cx,cy,[(8.34,.23),(8.46,.30),(8.49,.30)],BRASS,12)
lathe(m,cx,cy,[(6.03,.08),(6.15,.13),(8.34,.045)],BRASS)
for z,r,n in [(6.05,.93,8),(6.55,.51,6)]:
    ring(m,cx,cy,z,r,.075,BRASS)
    for i in range(n):
        t=2*math.pi*i/n
        x,y=cx+r*math.cos(t),cy+r*math.sin(t)
        shell.beam(m,(cx,cy,z-.18),(x,y,z),.035,.035,BRASS)
        lathe(m,x,y,[(z+.035,.10),(z+.09,.075),(z+.12,.045)],BRASS,8)
        lathe(m,x,y,[(z+.125,.045),(z+.35,.045)],WAX,8)
        lathe(m,x,y,[(z+.354,.028),(z+.416,.009)],GLOW,6)
# Living room rug: flat contiguous surfaces, geometric gold border.
m=mesh("Prop_CrimeScene_Rug")
x0,x1,y0,y1=-14.65,-9.65,-1.60,2.76
z=.018
for inset,mat in [(0,BORDER),(.10,RUG),(.20,BORDER),(.27,RUG)]:
    a,b,c,d=x0+inset,x1-inset,y0+inset,y1-inset
    if inset==.27:shell.rect_xy(m,a,b,c,d,z,mat);break
    next_inset={0:.10,.10:.20,.20:.27}[inset]-inset
    e=next_inset
    for X,Y,U,V in [(a,b,c,c+e),(a,b,d-e,d),(a,a+e,c+e,d-e),(b-e,b,c+e,d-e)]:
        shell.rect_xy(m,X,Y,U,V,z,mat)
# Furniture placed well clear of the east entrance and west hearth.
seat("Prop_CrimeScene_Chesterfield", -12.25,2.34,2.85,-1,VELVET)
seat("Prop_CrimeScene_Armchair_West",-13.70,-.96,1.03,1,GREEN)
seat("Prop_CrimeScene_Armchair_East",-10.80,-.96,1.03,1,GREEN)
m=mesh("Prop_CrimeScene_EvidenceTable")
tx,ty=-12.25,.73
for s in (-1,1):
    for t in (-1,1):
        lathe(m,tx+s*.74,ty+t*.35,[(.025,.052),(.10,.07),(.31,.04),(.49,.067)],WOOD)
box(m,(tx,ty,.52),(1.80,.94,.08),WOOD)
box(m,(tx,ty,.585),(1.95,1.05,.05),EDGE)
# Evidence meshes are separately named so gameplay can attach interactions.
m=mesh("Clue_SealedLetter")
box(m,(tx-.40,ty-.10,.625),(.28,.19,.014),PAPER)
lathe(m,tx-.40,ty-.10,[(.635,.032),(.646,.032)],VELVET)
m=mesh("Clue_MagnifyingGlass")
ring(m,tx+.37,ty+.04,.665,.115,.027,BRASS)
shell.beam(m,(tx+.37,ty-.08,.665),(tx+.37,ty-.27,.665),.037,.035,WOOD)
m=mesh("Clue_SmallBottle")
lathe(m,tx+.05,ty+.22,[(.615,.056),(.735,.056),(.765,.028),(.815,.028)],GREEN,8)
lathe(m,tx+.05,ty+.22,[(.818,.027),(.84,.028)],PAPER,8)
# Sideboard against south wall, away from room entry.
m=mesh("Prop_CrimeScene_Sideboard")
box(m,(-13.5,-3.48,.48),(2.35,.62,.85),WOOD)
box(m,(-13.5,-3.48,.96),(2.48,.72,.08),EDGE)
for x in [-14.2,-13.5,-12.8]:
    box(m,(x,-3.143,.50),(.62,.045,.61),EDGE)
    box(m,(x,-3.10,.52),(.10,.07,.04),BRASS)
# Standing lamp in north-east corner, away from the doorway.
m=mesh("Prop_CrimeScene_FloorLamp")
x,y=-7.0,3.02
lathe(m,x,y,[(.025,.23),(.08,.23),(.14,.09),(1.82,.04)],BRASS,12)
lathe(m,x,y,[(1.72,.34),(2.08,.18)],PAPER,12,caps=False)
# Convert and independently count meshes.
mats=shell.make_materials()
bs=mats[GLOW].node_tree.nodes.get("Principled BSDF")
bs.inputs["Emission Color"].default_value=(1,.32,.055,1)
bs.inputs["Emission Strength"].default_value=3.0
props=shell.make_objects(M,{COL:col},mats)
for o in props:
    o["asset_role"]="dressing"
    o.data.calc_loop_triangles()
    assert o.data.uv_layers.active and all(p.area>1e-10 for p in o.data.polygons),o.name
triangles=sum(len(o.data.loop_triangles) for o in props)
assert 0<triangles<=4500,triangles
assert sum(len(o.data.polygons) for o in architecture)==shell_report["polygon_faces"]
def light(name,loc,color,power,radius):
    data=bpy.data.lights.new(name,"POINT")
    data.color=color;data.energy=power;data.shadow_soft_size=radius
    ob=bpy.data.objects.new(name,data)
    col.objects.link(ob);ob.location=loc
    return {"name":name,"position_blender_m":list(loc),"color_linear":list(color),"power_blender_w":power}
lights=[light("Dressing_Chandelier_Warm",(0,-.85,5.95),(1,.60,.28),1250,.55),
        light("Dressing_Lamp_Warm",(-7,3.02,1.72),(1,.68,.35),125,.16),
        light("Dressing_Table_Fill",(-12.25,.73,2.75),(1,.75,.52),155,.75)]
scene.objects["Foyer_Warm_Point"].data.energy=350
scene.objects["LivingRoom_Warm_Point"].data.energy=360
# Preserve original cameras but use improved framing in the new dressed scene.
for name,pos,target,lens in [
    ("Camera_Foyer_Entrance",(0,-4.75,1.72),(0,.75,4.8),17),
    ("Camera_CrimeScene",(-7.05,-3.0,1.68),(-12.75,1.4,1.60),22)]:
    c=scene.objects[name]
    c.location=pos;c.rotation_euler=(Vector(target)-c.location).to_track_quat("-Z","Y").to_euler();c.data.lens=lens
scene.render.engine="CYCLES"
scene.cycles.device="CPU";scene.cycles.samples=32;scene.cycles.use_denoising=True
scene.render.resolution_x=1280;scene.render.resolution_y=800;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.camera=scene.objects["Camera_Foyer_Entrance"]
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Victorian_Mansion_Dressed_001.blend"))
bpy.ops.object.select_all(action="DESELECT")
for o in props:o.select_set(True)
path=OUT/"Mansion_Dressing_001.glb"
assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials="EXPORT",export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
raw=path.read_bytes()
magic,version,size,jlen,jtype=struct.unpack_from("<4sIIII",raw)
assert magic==b"glTF" and version==2 and size==len(raw) and jtype==0x4e4f534a
doc=json.loads(raw[20:20+jlen])
prims=[p for m in doc["meshes"] for p in m["primitives"]]
exported=sum(doc["accessors"][p["indices"]]["count"]//3 for p in prims)
assert exported==triangles
report={"shell_triangles":shell_report["triangles"],"dressing_triangles":triangles,"combined_triangles":triangles+shell_report["triangles"],"dressing_meshes":len(props),"export_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"lights":lights,"notes":["Dressing exports separately, at original mansion world coordinates.","No furniture in circulation clearance at the living room east entrance by design; engine collision tests pending.","No external textures. Art review and engine import pending."]}
(OUT/"dressing_validation.json").write_text(json.dumps(report,indent=2))
for name in ["Camera_Foyer_Entrance","Camera_CrimeScene"]:
    scene.camera=scene.objects[name]
    scene.render.filepath=str(OUT/(name+"_Dressed.png"))
    assert "FINISHED" in bpy.ops.render.render(write_still=True)
print("DRESSING COMPLETE",json.dumps(report))
