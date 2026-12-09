"""Dressing 002: remaining four Victorian rooms.
Input: validated Materials 001 Blender scene. Build a separate prop layer,
then export both the layer and a complete furnished mansion. All units metres.
"""
import json, math, struct, hashlib, sys
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"assets/who_did_it"))
import who_did_it_mansion as S
OUT=ROOT/"dist_rooms"
OUT.mkdir(exist_ok=True)
scene=bpy.context.scene
baseline=[o for o in scene.objects if o.type=="MESH"]
def tri_count(obs):
    for o in obs:o.data.calc_loop_triangles()
    return sum(len(o.data.loop_triangles) for o in obs)
assert tri_count(baseline)==18524,"Unexpected baseline; use Materials 001"
M=S.Model()
ROOMS=("DiningHall","Conservatory","Pantry","MasterSuite")
cols={}
for room in ROOMS:
    col=bpy.data.collections.new("10_RoomDressing_"+room)
    scene.collection.children.link(col);cols[room]=col
matnames={}
for name,m in bpy.data.materials.items():
    if m.use_nodes:
        bs=next((n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED"),None)
        if bs:
            S.MATERIALS[name]=(tuple(m.diffuse_color[:3]),float(bs.inputs["Roughness"].default_value),float(bs.inputs["Metallic"].default_value),float(bs.inputs["Alpha"].default_value),.5)
            matnames[name]=m
# Keep all previous texture nodes and only create new materials.
palette={
    "Room_Linen":((.67,.56,.40),.87,0),
    "Room_Porcelain":((.73,.71,.59),.27,0),
    "Room_BoneChinaBlue":((.045,.082,.18),.30,0),
    "Room_Copper":((.32,.12,.057),.40,.75),
    "Room_Terracotta":((.24,.085,.037),.82,0),
    "Room_Soil":((.043,.025,.013),.99,0),
    "Room_LeafDark":((.028,.105,.033),.78,0),
    "Room_LeafLight":((.095,.20,.046),.68,0),
    "Room_LeafStem":((.12,.16,.036),.83,0),
    "Room_CandleWax":((.78,.65,.42),.65,0),
    "Room_CandleFlame":((1,.32,.04),.6,0),
    "Room_Ink":((.015,.018,.026),.65,0),
    "Room_Label":((.52,.39,.21),.88,0),
    "Room_Painting":((.055,.070,.095),.8,0),
}
for name,(rgb,rough,metal) in palette.items():
    S.MATERIALS[name]=(rgb,rough,metal,1,.5)
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*rgb,1)
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*rgb,1)
    bs.inputs["Roughness"].default_value=rough;bs.inputs["Metallic"].default_value=metal
    if name=="Room_CandleFlame":
        bs.inputs["Emission Color"].default_value=(1,.28,.035,1)
        bs.inputs["Emission Strength"].default_value=2.8
    matnames[name]=m
WOOD=S.WOOD; EDGE=S.WOOD_EDGE; DARK=S.WOOD_DARK; BRASS=S.BRASS; IRON=S.IRON
RED="Prop_Velvet_Oxblood"; GREEN="Prop_Velvet_Olive"; RUG="Prop_Rug_Indigo"
LINEN="Room_Linen"; CHINA="Room_Porcelain"; BLUE="Room_BoneChinaBlue"
COPPER="Room_Copper"; TERRA="Room_Terracotta"; SOIL="Room_Soil"
LEAVES=("Room_LeafDark","Room_LeafLight"); STEM="Room_LeafStem"
LABEL="Room_Label"; INK="Room_Ink"; FLAME="Room_CandleFlame"; WAX="Room_CandleWax"
# Reduce the over-strong wood relief noticed in actual renders.
for name in [S.WOOD,S.WOOD_EDGE,S.WOOD_DARK,S.HARDWOOD,S.OAK_ALT]:
    for node in matnames[name].node_tree.nodes:
        if node.type=="NORMAL_MAP":node.inputs["Strength"].default_value=.18

roles={}; obstacles=set(); flat=set(); clues={}
def mesh(room,name,role="prop",solid=True):
    m=M.mesh(room+"_"+name,room)
    roles[m.name]=role
    if solid:obstacles.add(m.name)
    else:flat.add(m.name)
    return m
def box(m,p,d,mat,omit=()):
    S.box(m,tuple(a-b/2 for a,b in zip(p,d)),tuple(a+b/2 for a,b in zip(p,d)),mat,omit)
def trans(p,origin,yaw):
    x,y,z=p;c,s=math.cos(yaw),math.sin(yaw)
    return (origin[0]+x*c-y*s,origin[1]+x*s+y*c,origin[2]+z)
def bevel(m,p,d,mat,c=.045,yaw=0):
    # Three planar ring bands, chamfered vertical corners and inset caps.
    w,l,h=d;c=min(c,w*.18,l*.18,h*.24)
    rings=[]
    # Small trim uses only vertical corner chamfers; reserve three bevel bands for large volumes.
    profiles=[(-h/2,0),(h/2,0)] if min(d)<.16 else [(-h/2,c),(-h/2+c,0),(h/2-c,0),(h/2,c)]
    for z,inset in profiles:
        a=w/2-inset;b=l/2-inset;k=min(c,a*.35,b*.35)
        pts=[(-a+k,-b),(a-k,-b),(a,-b+k),(a,b-k),(a-k,b),(-a+k,b),(-a,b-k),(-a,-b+k)]
        rings.append([trans((x,y,z),p,yaw) for x,y in pts])
    m.face(rings[0],mat,(0,0,-1));m.face(rings[-1],mat,(0,0,1))
    for a,b in zip(rings,rings[1:]):
        for i in range(8):
            j=(i+1)%8
            q=(a[i],a[j],b[j],b[i])
            m.quad(*q,mat)
def lathe(m,x,y,profile,mat,n=8,caps=(True,True)):
    rings=[[(x+r*math.cos(2*math.pi*i/n),y+r*math.sin(2*math.pi*i/n),z) for i in range(n)] for z,r in profile]
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        dz=profile[k+1][0]-profile[k][0];dr=profile[k+1][1]-profile[k][1]
        for i in range(n):
            j=(i+1)%n;t=2*math.pi*(i+.5)/n
            m.quad(a[i],a[j],b[j],b[i],mat,(dz*math.cos(t),dz*math.sin(t),-dr))
    if caps[0]:m.face(rings[0],mat,(0,0,-1))
    if caps[1]:m.face(rings[-1],mat,(0,0,1))
def chair(room,name,x,y,z,yaw,upholstery=RED):
    m=mesh(room,name)
    origin=(x,y,z)
    for u in (-.20,.20):
        for v in (-.22,.22):
            X,Y,_=trans((u,v,0),origin,yaw)
            lathe(m,X,Y,[(z+.008,.042),(z+.065,.050),(z+.30,.031),(z+.41,.048)],WOOD,6)
    def b(p,d,mat,c=.025):bevel(m,trans(p,origin,yaw),d,mat,c,yaw)
    b((0,0,.46),(.55,.59,.11),EDGE)
    b((0,.015,.565),(.48,.49,.10),upholstery)
    for u in (-.235,.235):
        b((u,-.245,.81),(.065,.075,.61),WOOD,.014)
    b((0,-.245,1.09),(.52,.095,.15),EDGE)
    b((0,-.237,.86),(.39,.095,.30),upholstery)
    return m
def candle(m,x,y,z,scale=1):
    def L(p,mat,n=8):lathe(m,x,y,[(z+a*scale,b*scale) for a,b in p],mat,n)
    L([(.002,.095),(.035,.105),(.07,.052),(.18,.029),(.30,.055),(.335,.064)],BRASS)
    L([(.338,.034),(.53,.032)],WAX)
    L([(.533,.016),(.57,.026),(.61,.006)],FLAME,6)
def plate(m,x,y,z,r=.13):
    lathe(m,x,y,[(z+.004,r*.58),(z+.018,r*.93),(z+.033,r),(z+.043,r*.94),(z+.025,r*.66)],CHINA,8)
def jar(m,x,y,z,r=.08,h=.24,mat=CHINA):
    lathe(m,x,y,[(z+.006,r*.78),(z+.035,r),(z+h*.73,r),(z+h*.84,r*.73),(z+h,r*.72)],mat,6)
    lathe(m,x,y,[(z+h+.002,r*.75),(z+h+.028,r*.68)],DARK,6)
def rug(room,name,x,y,z,w,d):
    m=mesh(room,name,"walkable_decor",False)
    a,b=x-w/2,x+w/2;c,e=y-d/2,y+d/2;t=.095
    for X,Y,U,V in [(a,b,c,c+t),(a,b,e-t,e),(a,a+t,c+t,e-t),(b-t,b,c+t,e-t)]:
        S.rect_xy(m,X,Y,U,V,z,"Prop_Rug_Gold")
    S.rect_xy(m,a+t,b-t,c+t,e-t,z,RUG)
    return m
# DINING: eight place settings, upholstered chairs, sideboard and central candelabra.
r="DiningHall";x,y=12.30,1.45
rug(r,"Banquet_Rug",x,y,.012,3.7,5.4)
m=mesh(r,"Banquet_Table")
for X in (x-.52,x+.52):
    for Y in (y-1.35,y+1.35):
        lathe(m,X,Y,[(.015,.075),(.10,.095),(.31,.058),(.60,.09),(.67,.075)],WOOD,8)
bevel(m,(x,y,.725),(1.45,3.40,.14),EDGE,.05)
box(m,(x,y,.622),(1.28,3.12,.07),DARK)
# Runner sits above table, does not merge into the table top.
m=mesh(r,"TableRunner","table_decor",False)
S.rect_xy(m,x-.20,x+.20,y-1.55,y+1.55,.799,LINEN)
for i,Y in enumerate((.35,1.45,2.55)):
    chair(r,"Chair_West_%02d"%i,11.04,Y,0,-math.pi/2)
    chair(r,"Chair_East_%02d"%i,13.56,Y,0,math.pi/2)
chair(r,"Chair_South",x,-.82,0,0)
chair(r,"Chair_North",x,3.72,0,math.pi)
m=mesh(r,"Banquet_Tableware","table_decor",False)
for i,Y in enumerate((.35,1.45,2.55)):
    for s in (-1,1):
        X=x+s*.45;plate(m,X,Y,.80)
        box(m,(X,Y+.20,.81),(.16,.022,.014),BRASS)
        box(m,(X,Y-.20,.81),(.16,.026,.014),BRASS)
for Y in (y-1.42,y+1.42):
    plate(m,x,Y,.80)
for Y in (y-.83,y,y+.83):candle(m,x,Y,.80,.88)
m=mesh(r,"Serving_Sideboard")
bevel(m,(15.50,2.15,.49),(.72,2.65,.88),WOOD,.04)
bevel(m,(15.50,2.15,.975),(.80,2.78,.09),EDGE,.025)
for Y in (1.31,2.15,2.99):
    bevel(m,(15.12,Y,.54),(.045,.72,.57),DARK,.009)
    box(m,(15.085,Y,.62),(.045,.17,.035),BRASS)
m=mesh(r,"Clue_Dinner_SeatingCard","clue",False)
box(m,(15.50,2.15,1.032),(.24,.16,.018),LABEL)
box(m,(15.50,2.15,1.045),(.12,.013,.006),INK)
clues[m.name]={"kind":"seating_card","position_blender_m":[15.5,2.15,1.05],"description":"A handwritten place card from the dinner."}

# CONSERVATORY: planters and folded leaves, iron bench, gardening accessories.
r="Conservatory"
def plant(name,x,y,h,seed):
    m=mesh(r,name)
    lathe(m,x,y,[(.012,.23),(.065,.29),(.50,.37),(.54,.40),(.60,.39)],TERRA,12)
    lathe(m,x,y,[(.604,.345),(.625,.345)],SOIL,12)
    for i in range(9):
        t=2*math.pi*i/9+seed
        L=.43+.16*math.sin(i*1.9+seed)**2
        H=.57+h*(.47+.50*((i*7)%9)/8)
        dx,dy=math.cos(t),math.sin(t)
        a=(x,y,.63);b=(x+dx*L*.42,y+dy*L*.42,H);c=(x+dx*L,y+dy*L,H-.28)
        S.beam(m,a,b,.017,.017,STEM)
        left=(b[0]-dy*.17,b[1]+dx*.17,b[2]-.065)
        right=(b[0]+dy*.17,b[1]-dx*.17,b[2]-.065)
        leaf=LEAVES[i%2]
        for p,q,w in [(a,left,b),(a,b,right),(left,c,b),(b,c,right)]:
            m.face((p,q,w),leaf,(0,0,1))
    return m
for i,(X,Y,H) in enumerate([(9.20,8.05,1.05),(9.20,10.25,1.42),(9.20,12.15,1.22),(15.25,10.30,1.40),(15.25,12.15,1.10)]):
    plant("Fern_%02d"%i,X,Y,H,i*.73)
m=mesh(r,"Iron_Garden_Bench")
bx,by=14.73,8.12
for Y in (by-.67,by+.67):
    for X in (bx-.25,bx+.25):S.beam(m,(X,Y,.015),(X,Y,.43),.055,.055,IRON)
    S.beam(m,(bx+.24,Y,.36),(bx+.24,Y,.98),.065,.065,IRON)
for i in range(4):box(m,(bx-.22+i*.145,by,.47),(.112,1.54,.075),WOOD)
for z in (.68,.83,.98):box(m,(bx+.29,by,z),(.065,1.54,.095),EDGE)
m=mesh(r,"Clue_Gardener_Notebook","clue",False)
bevel(m,(bx-.10,by+.40,.522),(.21,.26,.035),DARK,.007)
box(m,(bx-.10,by+.40,.542),(.17,.21,.006),LABEL)
clues[m.name]={"kind":"notebook","position_blender_m":[bx-.10,by+.40,.55],"description":"The gardener's notebook."}

# PANTRY: crockery, pantry shelving, counter and jars; leave both entries clear.
r="Pantry"
for i,x in enumerate((8.35,10.65)):
    y=-6.72;m=mesh(r,"Storage_Shelf_%02d"%i)
    for X in (x-.89,x+.89):
        box(m,(X,y,1.17),(.075,.65,2.29),WOOD)
    for z in (.18,.69,1.20,1.71,2.24):
        box(m,(x,y,z),(1.71,.62,.075),EDGE)
    m=mesh(r,"Shelf_Crockery_%02d"%i,"shelf_decor",False)
    for row,z in enumerate((.73,1.24,1.75)):
        for j in range(4):
            X=x-.62+j*.41
            if row==0:plate(m,X,y,z,.12)
            else:jar(m,X,y,z,.084+.012*((i+j)%2),.18+.03*(j%2),CHINA if (i+j)%2 else BLUE)
m=mesh(r,"Preparation_Counter")
bevel(m,(11.53,-4.76,.47),(.82,2.47,.84),WOOD,.035)
bevel(m,(11.53,-4.76,.94),(.94,2.57,.10),S.STONE,.022)
for Y in (-5.52,-4.76,-4.00):
    bevel(m,(11.10,Y,.53),(.045,.62,.59),DARK,.008)
    box(m,(11.065,Y,.67),(.045,.17,.03),BRASS)
m=mesh(r,"Counter_Utensils","table_decor",False)
lathe(m,11.57,-5.50,[(.996,.17),(1.035,.20),(1.16,.21),(1.19,.17),(1.06,.145)],COPPER,12)
for i in range(3):
    jar(m,11.55,-4.20-i*.31,.995,.085,.21,CHINA)
m=mesh(r,"Clue_Service_Ledger","clue",False)
bevel(m,(11.55,-4.93,1.02),(.27,.35,.043),DARK,.009)
box(m,(11.55,-4.93,1.045),(.18,.24,.004),LABEL)
clues[m.name]={"kind":"service_ledger","position_blender_m":[11.55,-4.93,1.05],"description":"A ledger of household deliveries."}

# MASTER SUITE: four-poster bed, wardrobe, writing desk and bedside tables.
r="MasterSuite";z=4.70;x,y=-13.25,2.00
rug(r,"Bed_Rug",x,1.6,z+.012,3.65,3.85)
m=mesh(r,"FourPoster_Bed")
bevel(m,(x,y,z+.37),(2.24,2.68,.38),WOOD,.06)
bevel(m,(x,y,z+.66),(2.13,2.53,.24),LINEN,.08)
bevel(m,(x,y-.34,z+.82),(2.12,1.72,.11),RED,.038)
bevel(m,(x,y+1.29,z+1.10),(2.18,.17,1.05),EDGE,.05)
bevel(m,(x,y+1.19,z+1.15),(1.92,.10,.73),RED,.03)
bevel(m,(x,y-1.31,z+.64),(2.17,.15,.53),WOOD,.035)
for X in (x-.51,x+.51):
    bevel(m,(X,y+.77,z+.87),(.83,.57,.19),LINEN,.065)
for X in (x-1.08,x+1.08):
    for Y in (y-1.27,y+1.27):
        lathe(m,X,Y,[(z+.01,.09),(z+.10,.105),(z+.36,.075),(z+.72,.10),(z+2.55,.063),(z+2.76,.12),(z+2.87,.055)],WOOD,8)
for X in (x-1.08,x+1.08):
    box(m,(X,y,z+2.67),(.11,2.40,.13),EDGE)
for Y in (y-1.27,y+1.27):
    box(m,(x,Y,z+2.67),(2.02,.11,.13),EDGE)
for i,X in enumerate((x-1.65,x+1.65)):
    m=mesh(r,"Bedside_Table_%02d"%i)
    bevel(m,(X,2.83,z+.35),(.67,.60,.63),WOOD,.04)
    bevel(m,(X,2.83,z+.70),(.76,.69,.08),EDGE,.02)
    box(m,(X,2.51,z+.42),(.15,.045,.035),BRASS)
    m=mesh(r,"Bedside_Candle_%02d"%i,"table_decor",False);candle(m,X,2.83,z+.743,.80)
m=mesh(r,"Wardrobe")
bevel(m,(-15.57,-1.58,z+1.12),(.86,2.32,2.14),WOOD,.04)
bevel(m,(-15.57,-1.58,z+2.26),(.96,2.44,.12),EDGE,.025)
for Y in (-2.13,-1.03):
    bevel(m,(-15.10,Y,z+1.12),(.055,1.0,1.85),DARK,.012)
    box(m,(-15.059,Y+.32,z+1.12),(.045,.04,.17),BRASS)
m=mesh(r,"Writing_Desk")
dx,dy=-10.55,-3.10
for X in (dx-.70,dx+.70):
    for Y in (dy-.29,dy+.29):
        lathe(m,X,Y,[(z+.008,.053),(z+.09,.070),(z+.63,.042),(z+.70,.060)],WOOD,8)
bevel(m,(dx,dy,z+.77),(1.75,.83,.12),EDGE,.035)
box(m,(dx,dy,z+.65),(1.52,.63,.10),DARK)
chair(r,"Writing_Chair",dx,-2.12,z,math.pi,GREEN)
m=mesh(r,"Clue_Private_Letter","clue",False)
box(m,(dx-.28,dy,z+.841),(.23,.30,.012),LABEL)
lathe(m,dx-.28,dy,[(z+.854,.028),(z+.866,.028)],RED,8)
clues[m.name]={"kind":"private_letter","position_blender_m":[dx-.28,dy,z+.86],"description":"A sealed personal letter on the writing desk."}
# Portraits: relief silhouettes rather than pretending to supply paintings.
m=mesh(r,"Portrait_Frame","wall_decor",False)
px,py=-10.55,-3.86
bevel(m,(px,py,z+2.07),(1.11,.11,1.39),BRASS,.03)
box(m,(px,py+.069,z+2.07),(.91,.025,1.19),"Room_Painting")
# A modest geometric cameo in the frame.
for X,Z,W,H in [(px,z+2.19,.30,.40),(px,z+1.90,.54,.20)]:
    bevel(m,(X,py+.091,Z),(W,.024,H),LABEL,.006)

# Independent checks: bounds, finite data, winding and duplicate faces.
# Door approach rectangles are hard forbidden for solid floor props.
protected={
 "DiningHall":[(6.24,9.10,-1.03,.73),(6.24,9.10,1.17,2.93),(8.47,10.23,-2,.15),(11.37,13.13,4.30,6)],
 "Conservatory":[(11.37,13.13,6.24,13.24)],
 "Pantry":[(6.24,10.18,-4.53,-2.77),(8.47,10.23,-4.53,-2.24)],
 "MasterSuite":[(-9.70,-6.24,-.03,1.73)],
}
def overlap(a,b):return min(a[1],b[1])-max(a[0],b[0])>1e-5 and min(a[3],b[3])-max(a[2],b[2])>1e-5
seen=set();footprints=[];authored_tri=0
for name,m in M.meshes.items():
    rr=S.ROOMS[m.collection];vs=m.vertices
    assert vs and all(math.isfinite(a) for p in vs for a in p),name
    bounds=tuple(v for axis in range(3) for v in (min(p[axis] for p in vs),max(p[axis] for p in vs)))
    a,b,c,d,e,f=bounds
    assert rr.x0<=a and b<=rr.x1 and rr.y0<=c and d<=rr.y1 and rr.z0<=e and f<=rr.z1,(name,bounds)
    if name in obstacles:
        assert not any(overlap(bounds[:4],p) for p in protected[m.collection]),("Door clearance",name,bounds)
        footprints.append({"name":name,"room":m.collection,"bounds_blender_m":list(bounds)})
    for face,want in zip(m.faces,m.expected):
        pts=[vs[i] for i in face]
        n=S.normal(pts);assert S.length(n)>S.EPS,name
        if want is not None:assert S.dot(n,want)>=-S.EPS,name
        if len(pts)>3:
            assert max(abs(S.dot(S.sub(p,pts[0]),S.unit(n))) for p in pts)<1e-5,("Nonplanar",name)
        key=tuple(sorted(S.key(p) for p in pts))
        assert key not in seen,("Duplicate face",name)
        seen.add(key);authored_tri+=len(face)-2
for i,a in enumerate(footprints):
    for b in footprints[i+1:]:
        if a["room"]==b["room"]:
            assert not overlap(a["bounds_blender_m"][:4],b["bounds_blender_m"][:4]),("Overlapping furniture footprints",a["name"],b["name"])
assert 0<authored_tri<=12000,authored_tri
props=S.make_objects(M,cols,matnames)
for obj in props:
    obj["asset_role"]=roles[obj.name]
    obj["room"]=M.meshes[obj.name].collection
    assert obj.data.uv_layers.active and all(p.area>1e-10 for p in obj.data.polygons),obj.name
    if obj.name in clues:
        obj["clue_id"]=clues[obj.name]["kind"]
        obj["interaction"]="inspect"
assert tri_count(props)==authored_tri
assert tri_count(baseline)==18524
assert tri_count(baseline+props)<=30524

# Room-specific camera views and lighting; no lights embedded in game GLBs.
lighting=bpy.data.collections.new("11_RoomDressing_Preview");scene.collection.children.link(lighting)
def camera(name,pos,target,lens):
    o=scene.objects.get(name)
    if o is None:
        data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);lighting.objects.link(o)
    o.location=pos;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
    o.data.lens=lens;o.data.clip_end=150
    return o
views=[
 ("Camera_DiningHall",(7.0,-1.18,1.68),(12.65,2.2,1.46),22),
 ("Camera_Conservatory",(12.24,6.70,1.70),(12.18,11.6,1.75),19),
 ("Camera_Pantry",(7.05,-2.72,1.68),(10.05,-6.28,1.25),19),
 ("Camera_MasterSuite",(-7.02,-2.92,6.40),(-13.7,1.55,6.25),20),
]
for params in views:camera(*params)
light_manifest=[]
for name,pos,target,color,power,size in [
 ("Dining_Warm_Fill",(10.1,3.9,3.8),(12.3,1.4,.8),(1,.72,.45),240,2.0),
 ("Conservatory_Cool_Fill",(12.24,9.1,3.8),(12.24,10.8,.8),(.58,.73,1),250,2.4),
 ("Pantry_Warm_Fill",(8.0,-3.4,3.3),(10.7,-6.0,1.0),(1,.77,.52),135,1.7),
 ("Suite_Warm_Fill",(-10.0,-1.4,7.8),(-13.3,1.8,5.6),(1,.73,.49),235,2.0),
]:
    data=bpy.data.lights.new(name,"AREA");data.energy=power;data.color=color;data.shape="DISK";data.size=size
    o=bpy.data.objects.new(name,data);lighting.objects.link(o);o.location=pos
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
    light_manifest.append({"name":name,"position_blender_m":list(pos),"target_blender_m":list(target),"power_blender_w":power,"color_linear":list(color),"size_m":size})
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=40;scene.cycles.use_denoising=True
scene.render.resolution_x=1280;scene.render.resolution_y=800;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.camera=scene.objects["Camera_DiningHall"]
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Victorian_Mansion_Furnished_002.blend"))
def export(name,objects,draco=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:o.select_set(True)
    path=OUT/name
    assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials="EXPORT",export_animations=False,export_cameras=False,export_lights=False,export_extras=True,export_draco_mesh_compression_enable=draco)
    raw=path.read_bytes();magic,ver,size,jlen,jtype=struct.unpack_from("<4sIIII",raw)
    assert magic==b"glTF" and ver==2 and size==len(raw) and jtype==0x4e4f534a
    doc=json.loads(raw[20:20+jlen]);ps=[p for m in doc["meshes"] for p in m["primitives"]]
    tris=sum(doc["accessors"][p["indices"]]["count"]//3 for p in ps)
    assert tris==tri_count(objects)
    assert all("TEXCOORD_0" in p["attributes"] and "NORMAL" in p["attributes"] for p in ps)
    assert all("bufferView" in i for i in doc.get("images",[]))
    assert ("KHR_draco_mesh_compression" in doc.get("extensionsUsed",[]))==draco
    assert set(clues)<=set(n["name"] for n in doc["nodes"] if "name" in n)
    assert len(raw)<38*1024*1024
    return {"bytes":len(raw),"triangles":tris,"sha256":hashlib.sha256(raw).hexdigest(),"embedded_images":len(doc.get("images",[]))}
report={"baseline_triangles":18524,"new_triangles":authored_tri,"combined_triangles":18524+authored_tri,"new_meshes":len(props),"rooms":list(ROOMS),"exports":{},"checks":["finite coordinates","face winding","face planarity","exact coincident new faces","room bounds","protected doorway approaches","solid furniture footprint pairs","UV and normal attributes","GLB triangle parity"],"limitations":["Clearance checks are geometric footprint tests, not player capsule/navmesh or global mesh intersection tests.","Furniture connections and layered items may have intended internal overlaps.","Procedural low-poly furniture; visual quality requires rendered review."]}
for name,objects,draco in [("Mansion_RoomDressing_002.glb",props,False),("Victorian_Mansion_Furnished_002.glb",baseline+props,False),("Victorian_Mansion_Furnished_002_Draco.glb",baseline+props,True)]:
    report["exports"][name]=export(name,objects,draco)
(OUT/"room_validation.json").write_text(json.dumps(report,indent=2))
(OUT/"room_manifest.json").write_text(json.dumps({"units":"metres","coordinates":"Blender Z-up; convert to glTF as (x,z,-y)","clues":clues,"solid_furniture_bounds":footprints,"doorway_approaches_xy":protected,"preview_lights":light_manifest},indent=2))
for name,*_ in views:
    scene.camera=scene.objects[name];scene.render.filepath=str(OUT/(name+"_Furnished.png"))
    assert "FINISHED" in bpy.ops.render.render(write_still=True)
print("ROOM DRESSING COMPLETE",json.dumps(report))
