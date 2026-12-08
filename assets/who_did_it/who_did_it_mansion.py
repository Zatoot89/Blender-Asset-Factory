"""WHO DID IT? -- Victorian mansion architectural shell, Blender 4.x.

Run from Blender's Text Editor (Alt+P), or headlessly:
    blender -b -t 4 -P who_did_it_mansion.py
Geometry-only audit (no Blender needed):
    python who_did_it_mansion.py --audit
WARNING: running in Blender replaces the current scene's objects/collections.
Units: metres; Z up, north = +Y, east = +X. No external assets/add-ons needed.
The interior is deliberately single-skin, with inward-facing room boundaries;
solid decorative pieces have outward-facing normals. Not a collision/navmesh.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

try:
    import bpy
    from mathutils import Vector
except ImportError:
    bpy = None

# ------------------------------- Configuration -------------------------------
WALL = 0.24
GROUND_CEILING = 4.50
UPPER_FLOOR = 4.70
TOP = 8.50
ARCH_SEGMENTS = 10
DOOR_WIDTH, DOOR_HEIGHT = 1.60, 2.80
FACE_MIN, FACE_MAX = 5000, 15000  # strict bounds on Blender polygon count
EPS = 1e-7
SAVE_BLEND = False  # set True to save after building (see OUTPUT_DIR)
OUTPUT_DIR = Path.home() / "WHO_DID_IT"

COLLECTIONS = (
    "01_Foyer", "02_LivingRoom_CrimeScene", "03_DiningHall",
    "04_Conservatory", "05_Pantry", "06_MasterSuite", "07_Lighting_Cameras",
)
FOYER, LIVING, DINING, CONSERV, PANTRY, MASTER, LIGHTING = COLLECTIONS

# RGB values are authored as scene-linear values, not sRGB hex codes.
WOOD = "Mat_Wood_Mahogany"
MARBLE = "Mat_Floor_Marble"
HARDWOOD = "Mat_Floor_Hardwood"
CARPET = "Mat_Carpet_Burgundy"
PLASTER = "Mat_Wall_Plaster"
BRASS = "Mat_Trim_Brass"
GLASS = "Mat_Glass_Dark"
IRON = "Mat_Iron_Charcoal"
WOOD_DARK = "Mat_Wood_Recess"
WOOD_EDGE = "Mat_Wood_Molding"
OAK_ALT = "Mat_Floor_Hardwood_Alt"
MARBLE_LIGHT = "Mat_Floor_Marble_Light"
STONE = "Mat_Floor_ServiceStone"
STONE_ALT = "Mat_Floor_ServiceStone_Alt"
FIRE = "Mat_Fireplace_Soot"
PLASTER_TRIM = "Mat_Plaster_Relief"
# material: (linear RGB, roughness, metallic, alpha, specular IOR level)
MATERIALS = {
    WOOD: ((.105, .037, .020), .45, 0, 1, .50),
    MARBLE: ((.045, .052, .070), .20, 0, 1, .60),
    HARDWOOD: ((.12, .073, .036), .50, 0, 1, .50),
    CARPET: ((.135, .014, .035), .90, 0, 1, .35),
    PLASTER: ((.042, .055, .080), .80, 0, 1, .45),
    BRASS: ((.45, .25, .080), .35, .85, 1, .50),
    GLASS: ((.075, .18, .28), .10, 0, .35, .50),
    IRON: ((.025, .035, .042), .40, .75, 1, .50),
    WOOD_DARK: ((.052, .019, .011), .52, 0, 1, .50),
    WOOD_EDGE: ((.17, .065, .027), .42, 0, 1, .50),
    OAK_ALT: ((.092, .053, .027), .50, 0, 1, .50),
    MARBLE_LIGHT: ((.56, .55, .47), .20, 0, 1, .60),
    STONE: ((.11, .13, .14), .65, 0, 1, .50),
    STONE_ALT: ((.16, .17, .16), .65, 0, 1, .50),
    FIRE: ((.018, .014, .012), .90, 0, 1, .30),
    PLASTER_TRIM: ((.078, .092, .11), .72, 0, 1, .45),
}

# ------------------------- Geometry (pure Python) ----------------------------
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def mul(a, k): return tuple(x * k for x in a)
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def length(a): return math.sqrt(dot(a, a))
def unit(a):
    n = length(a)
    if n < EPS: raise ValueError("Zero vector")
    return mul(a, 1/n)
def normal(points):
    """Newell normal, robust for planar quads and n-gons."""
    n = (0., 0., 0.)
    for a, b in zip(points, points[1:] + points[:1]):
        n = add(n, cross(a, b))
    return n

def key(p): return tuple(round(v, 7) for v in p)

@dataclass
class MeshSpec:
    name: str
    collection: str
    vertices: list = field(default_factory=list)
    faces: list = field(default_factory=list)
    materials: list = field(default_factory=list)
    expected: list = field(default_factory=list)
    _index: dict = field(default_factory=dict, repr=False)

    def face(self, points, mat, toward=None):
        if mat not in MATERIALS: raise ValueError(mat)
        # Collapse consecutive equal points (e.g. arch endpoints).
        p = []
        for v in points:
            v = tuple(float(x) for x in v)
            if not p or key(v) != key(p[-1]): p.append(v)
        if len(p) > 1 and key(p[0]) == key(p[-1]): p.pop()
        if len(p) < 3: return
        n = normal(p)
        if length(n) < EPS: return
        if toward is not None and dot(n, toward) < 0:
            p.reverse()
        ids = []
        for v in p:
            k = key(v)
            if k not in self._index:
                self._index[k] = len(self.vertices)
                self.vertices.append(v)
            ids.append(self._index[k])
        if len(set(ids)) != len(ids): raise ValueError(f"Repeated vertex: {self.name}")
        self.faces.append(tuple(ids))
        self.materials.append(mat)
        self.expected.append(toward)

    def quad(self, a, b, c, d, mat, toward=None):
        self.face([a,b,c,d], mat, toward)

class Model:
    def __init__(self): self.meshes = {}
    def mesh(self, name, collection):
        if name not in self.meshes: self.meshes[name] = MeshSpec(name, collection)
        if self.meshes[name].collection != collection: raise ValueError(name)
        return self.meshes[name]

@dataclass(frozen=True)
class Room:
    name: str
    collection: str
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float

ROOMS = {
    "Foyer": Room("Foyer", FOYER, -6,6,-5,5,0,TOP),
    "LivingRoom": Room("LivingRoom", LIVING, -16.24,-6.24,-4,4,0,GROUND_CEILING),
    "DiningHall": Room("DiningHall", DINING, 6.24,16.24,-2,6,0,GROUND_CEILING),
    "Conservatory": Room("Conservatory", CONSERV, 8.24,16.24,6.24,13.24,0,GROUND_CEILING),
    "Pantry": Room("Pantry", PANTRY, 6.24,12.24,-7.24,-2.24,0,GROUND_CEILING),
    "MasterSuite": Room("MasterSuite", MASTER, -16.24,-6.24,-4,4,UPPER_FLOOR,TOP),
}

@dataclass(frozen=True)
class Wall:
    room: Room
    side: str
    u0: float
    u1: float
    coord: float
    inward: tuple

    def p(self, u, z, d=0):
        """Wall-local (horizontal u, absolute z, inward offset d)."""
        if self.side in ("North", "South"):
            return (u, self.coord + self.inward[1]*d, z)
        return (self.coord + self.inward[0]*d, u, z)


def wall(room, side):
    r = ROOMS[room] if isinstance(room, str) else room
    if side == "North": return Wall(r,side,r.x0,r.x1,r.y1,(0,-1,0))
    if side == "South": return Wall(r,side,r.x0,r.x1,r.y0,(0,1,0))
    if side == "West": return Wall(r,side,r.y0,r.y1,r.x0,(1,0,0))
    if side == "East": return Wall(r,side,r.y0,r.y1,r.x1,(-1,0,0))
    raise ValueError(side)

@dataclass(frozen=True)
class Opening:
    name: str
    center: float
    width: float
    sill: float
    height: float
    shape: str = "round"
    @property
    def lo(self): return self.center - self.width/2
    @property
    def hi(self): return self.center + self.width/2
    @property
    def top(self): return self.sill + self.height

    def arch(self):
        """Top boundary left-to-right, exactly ten curved segments."""
        c, w, z = self.center, self.width, self.top
        if self.shape == "rect": return [(self.lo,z),(self.hi,z)]
        if self.shape == "round":
            r = w/2; spring = z-r
            p = [(c+r*math.cos(math.pi*(1-i/ARCH_SEGMENTS)),
                  spring+r*math.sin(math.pi*(1-i/ARCH_SEGMENTS)))
                 for i in range(ARCH_SEGMENTS+1)]
        elif self.shape == "gothic":
            spring = z-math.sqrt(3)*w/2
            half = ARCH_SEGMENTS//2
            left = [(self.hi+w*math.cos(math.pi-i*math.pi/(3*half)),
                     spring+w*math.sin(math.pi-i*math.pi/(3*half)))
                    for i in range(half+1)]
            p = left + [(2*c-u,h) for u,h in reversed(left[:-1])]
        else: raise ValueError(self.shape)
        p[0] = (self.lo, p[0][1]); p[-1] = (self.hi,p[-1][1])
        return p

    def outline(self): return [(self.lo,self.sill)] + self.arch() + [(self.hi,self.sill)]

    def height_at(self, u):
        a = self.arch()
        for (x0,z0),(x1,z1) in zip(a,a[1:]):
            if x0-EPS <= u <= x1+EPS:
                return z0+(z1-z0)*max(0,min(1,(u-x0)/(x1-x0)))
        raise ValueError(f"Outside arch: {u}")

# One opening shared by two parallel room surfaces. Each throat built ONCE.
PORTALS = [
    ("Foyer_LivingRoom", "Foyer","West", "LivingRoom","East", -1.65,0),
    ("Foyer_DiningHall_01", "Foyer","East", "DiningHall","West", -.15,0),
    ("Foyer_DiningHall_02", "Foyer","East", "DiningHall","West", 2.05,0),
    ("Foyer_Pantry", "Foyer","East", "Pantry","West", -3.65,0),
    ("DiningHall_Pantry", "DiningHall","South", "Pantry","North", 9.35,0),
    ("DiningHall_Conservatory", "DiningHall","North", "Conservatory","South", 12.25,0),
    ("Foyer_MasterSuite", "Foyer","West", "MasterSuite","East", .85,UPPER_FLOOR),
]
WINDOWS = [Opening("LivingRoom_Window_Arch_01",-13.75,2.20,.55,3.40,"gothic"),
           Opening("LivingRoom_Window_Arch_02",-8.75,2.20,.55,3.40,"gothic")]
FIREPLACE = Opening("LivingRoom_Fireplace_Alcove",0,2.30,0,2.30,"round")


def opening_map():
    d = defaultdict(list)
    for name, a, sa, b, sb, u, z in PORTALS:
        o = Opening(name,u,DOOR_WIDTH,z,DOOR_HEIGHT)
        d[(a,sa)].append(o); d[(b,sb)].append(o)
    d[("LivingRoom","North")].extend(WINDOWS)
    d[("LivingRoom","West")].append(FIREPLACE)
    return d


def rect_xy(m,x0,x1,y0,y1,z,mat,up=True):
    if min(x1-x0,y1-y0)<EPS: return
    m.quad((x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z),mat,(0,0,1 if up else -1))


def box(m,lo,hi,mat,omit=()):
    """Axis-aligned solid; omit contacting/hidden sides to avoid duplicate faces."""
    x,y,z=lo; X,Y,Z=hi
    if min(X-x,Y-y,Z-z)<EPS: return
    sides = {
        "bottom": ([(x,y,z),(X,y,z),(X,Y,z),(x,Y,z)],(0,0,-1)),
        "top": ([(x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)],(0,0,1)),
        "west": ([(x,y,z),(x,Y,z),(x,Y,Z),(x,y,Z)],(-1,0,0)),
        "east": ([(X,y,z),(X,Y,z),(X,Y,Z),(X,y,Z)],(1,0,0)),
        "south": ([(x,y,z),(X,y,z),(X,y,Z),(x,y,Z)],(0,-1,0)),
        "north": ([(x,Y,z),(X,Y,z),(X,Y,Z),(x,Y,Z)],(0,1,0)),
    }
    for side,(p,n) in sides.items():
        if side not in omit: m.face(p,mat,n)


def beam(m, a, b, width, depth, mat, caps=(True,True)):
    """Rectangular rail/beam between arbitrary endpoints, oriented solid."""
    t=unit(sub(b,a)); guide=(0,0,1) if abs(t[2])<.95 else (0,1,0)
    u=unit(cross(guide,t)); v=unit(cross(t,u))
    offsets=[add(mul(u,s*width/2),mul(v,h*depth/2)) for s,h in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    r0=[add(a,p) for p in offsets]; r1=[add(b,p) for p in offsets]
    for i in range(4):
        j=(i+1)%4
        m.quad(r0[i],r0[j],r1[j],r1[i],mat,add(offsets[i],offsets[j]))
    if caps[0]: m.face(r0,mat,mul(t,-1))
    if caps[1]: m.face(r1,mat,t)


def floor(m,r,style):
    if style=="oak":
        rows=math.ceil((r.y1-r.y0)/.24)
        for j in range(rows):
            y0=r.y0+j*.24; y1=min(y0+.24,r.y1)
            x=r.x0; i=0
            while x<r.x1-EPS:
                seg=(1.4-(j%3)*.41) if i==0 else 1.4
                X=min(x+seg,r.x1)
                mat=OAK_ALT if (i+2*j)%5 in (0,1) else HARDWOOD
                rect_xy(m,x,X,y0,y1,r.z0,mat)
                x=X; i+=1
    else:
        tile=1.0 if style=="marble" else .60
        mats=(MARBLE,MARBLE_LIGHT) if style=="marble" else (STONE,STONE_ALT)
        for i in range(math.ceil((r.x1-r.x0)/tile)):
            for j in range(math.ceil((r.y1-r.y0)/tile)):
                x=r.x0+i*tile; y=r.y0+j*tile
                rect_xy(m,x,min(x+tile,r.x1),y,min(y+tile,r.y1),r.z0,mats[(i+j)%2])


def wall_rect(m,w,u0,u1,z0,z1,mat,d=0):
    if min(u1-u0,z1-z0)<EPS: return
    m.quad(w.p(u0,z0,d),w.p(u1,z0,d),w.p(u1,z1,d),w.p(u0,z1,d),mat,w.inward)


def wall_fill(m,w,u0,u1,z0,z1,wood=True):
    """Fill solid rectangle, split at the wainscot boundary."""
    cut=w.room.z0+1.13
    if not wood: wall_rect(m,w,u0,u1,z0,z1,PLASTER); return
    wall_rect(m,w,u0,u1,z0,min(z1,cut),WOOD_DARK)
    wall_rect(m,w,u0,u1,max(z0,cut),z1,PLASTER)


def wall_skin(m,w,holes,wood=True):
    """Non-overlapping wall strips with real openings; no boolean modifiers."""
    r=w.room; cursor=w.u0
    for o in sorted(holes,key=lambda h:h.lo):
        if o.lo<cursor-EPS or o.hi>w.u1+EPS or o.sill<r.z0-EPS or o.top>r.z1+EPS:
            raise ValueError(f"Opening outside or overlapping wall: {r.name}/{w.side}/{o.name}")
        wall_fill(m,w,cursor,o.lo,r.z0,r.z1,wood)
        wall_fill(m,w,o.lo,o.hi,r.z0,o.sill,wood)
        arch=o.arch()
        for (u0,z0),(u1,z1) in zip(arch,arch[1:]):
            m.quad(w.p(u0,z0),w.p(u1,z1),w.p(u1,r.z1),w.p(u0,r.z1),PLASTER,w.inward)
        cursor=o.hi
    wall_fill(m,w,cursor,w.u1,r.z0,r.z1,wood)


def clear_spans(w,holes,z0,z1,margin=.19):
    """Decorations avoid all opening bounding boxes at the relevant height."""
    a=w.u0+.12; b=w.u1-.12; result=[]
    for o in sorted(holes,key=lambda h:h.lo):
        if o.top<=z0+EPS or o.sill>=z1-EPS: continue
        pad=max(margin,.36) if o.name==FIREPLACE.name else margin
        lo=max(w.u0,o.lo-pad); hi=min(w.u1,o.hi+pad)
        if lo>a+EPS: result.append((a,lo))
        a=max(a,hi)
    if b>a+EPS: result.append((a,b))
    return result


def attached_rect(m,w,u0,u1,z0,z1,d,mat):
    """Wall-attached trim without a back face against the host wall."""
    if min(u1-u0,z1-z0,d)<EPS: return
    a=[w.p(u0,z0),w.p(u1,z0),w.p(u1,z1),w.p(u0,z1)]
    b=[w.p(u0,z0,d),w.p(u1,z0,d),w.p(u1,z1,d),w.p(u0,z1,d)]
    m.face(b,mat,w.inward)
    for i in range(4):
        j=(i+1)%4
        n=sub(mul(add(a[i],a[j]),.5),mul(add(a[0],a[2]),.5))
        m.quad(a[i],a[j],b[j],b[i],mat,n)


def ring_rect(m,w,u0,u1,z0,z1,mat,edge,profile):
    """Four-sided recessed panel with a shaped, bevelled molding profile.
    Profile pairs = (inset from boundary, depth toward room). The original wall
    remains the recess back; no coplanar backing faces are added.
    """
    if min(u1-u0,z1-z0)<=2*max(s for s,d in profile)+EPS: return
    rings=[]
    for s,d in profile:
        rings.append([w.p(u0+s,z0+s,d),w.p(u1-s,z0+s,d),
                      w.p(u1-s,z1-s,d),w.p(u0+s,z1-s,d)])
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(4):
            j=(i+1)%4
            # Some molding strips stand perpendicular to wall. Use a guide
            # from the profile cross section rather than forcing all inward.
            n=w.inward
            if abs(profile[k+1][0]-profile[k][0])<EPS:
                radial=sub(mul(add(a[i],a[j]),.5),mul(add(a[0],a[2]),.5))
                n=radial if profile[k+1][1]>profile[k][1] else mul(radial,-1)
            m.quad(a[i],a[j],b[j],b[i],edge if k in (1,2) else mat,n)


def decorate_wall(m,w,holes):
    z=w.room.z0
    for low,high,depth in [(z+.025,z+.16,.075),(z+1.03,z+1.14,.09)]:
        for a,b in clear_spans(w,holes,low,high): attached_rect(m,w,a,b,low,high,depth,WOOD_EDGE)
    for low,high,bay,mat,edge,profile in [
        (z+.22,z+.97,1.18,WOOD,WOOD_EDGE,[(0,0),(.022,.058),(.054,.048),(.080,0)]),
        (z+1.42,min(z+3.95,w.room.z1-.45),1.38,PLASTER_TRIM,WOOD_DARK,
         [(0,0),(.024,.046),(.060,0)]),
    ]:
        for a,b in clear_spans(w,holes,low,high):
            n=max(1,math.floor((b-a)/bay+.5))
            for j in range(n):
                u=a+(b-a)*j/n+.065; v=a+(b-a)*(j+1)/n-.065
                ring_rect(m,w,u,v,low,high,mat,edge,profile)
    # High foyer's second tier has its own large wall panel rhythm.
    if w.room.name=="Foyer":
        lo,hi=UPPER_FLOOR+.33,TOP-.45
        for a,b in clear_spans(w,holes,lo,hi):
            n=max(1,math.floor((b-a)/1.50+.5))
            for j in range(n):
                ring_rect(m,w,a+(b-a)*j/n+.09,a+(b-a)*(j+1)/n-.09,lo,hi,
                          PLASTER_TRIM,WOOD_DARK,[(0,0),(.032,.060),(.085,0)])
    # Cornice, broken around the real apertures if necessary.
    for a,b in clear_spans(w,holes,w.room.z1-.23,w.room.z1-.07):
        attached_rect(m,w,a,b,w.room.z1-.23,w.room.z1-.07,.11,WOOD_EDGE)


def offset_outline(o, amount):
    """Mitered 2D outward offset of open jamb/arch/jamb outline."""
    p=o.outline(); out=[]
    normals=[]
    for a,b in zip(p,p[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1]; n=math.hypot(dx,dy)
        normals.append((-dy/n,dx/n))
    for i,(u,z) in enumerate(p):
        if i==0: d=normals[0]
        elif i==len(p)-1: d=normals[-1]
        else:
            a,b=normals[i-1],normals[i]; s=(a[0]+b[0],a[1]+b[1]); L=math.hypot(*s)
            n=(s[0]/L,s[1]/L); k=max(.25,n[0]*b[0]+n[1]*b[1]); d=(n[0]/k,n[1]/k)
        out.append((u+amount*d[0],z+amount*d[1]))
    return out


def arch_trim(m,w,o,mat=WOOD_EDGE,accent=BRASS,width=.14):
    """Open-backed extruded arch ring. It does not reduce clear opening size."""
    profiles=[(0,0),(.025,.075),(width*.48,.085),(width,0)]
    rings=[[w.p(u,z,d) for u,z in offset_outline(o,a)] for a,d in profiles]
    center=w.p(o.center,o.sill+o.height/2)
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(len(a)-1):
            if abs(profiles[k+1][0]-profiles[k][0])<EPS:
                n=sub(mul(add(a[i],a[i+1]),.5),center)
                n=(n[0],n[1],n[2])
            else: n=w.inward
            m.quad(a[i],a[i+1],b[i+1],b[i],accent if k==1 else mat,n)
    # Bottom termination (omit at floor, to avoid contact with floor surface).
    if o.sill>w.room.z0+EPS and abs(o.sill-UPPER_FLOOR)>EPS and o.shape!="gothic":
        for i in (0,len(rings[0])-1):
            m.face([r[i] for r in rings],mat,(0,0,-1))


def reveal(m,w,o,depth,mat=PLASTER,threshold_mat=WOOD,back=None):
    """Jambs/arch soffit span outward from w. Threshold faces up."""
    p=o.outline()
    center=w.p(o.center,o.sill+o.height*.45,-depth*.5)
    for (u,z),(v,h) in zip(p,p[1:]):
        a,b=w.p(u,z),w.p(v,h); c,d=w.p(v,h,-depth),w.p(u,z,-depth)
        mid=mul(add(add(a,b),add(c,d)),.25)
        m.quad(a,b,c,d,mat,sub(center,mid))
    m.quad(w.p(o.lo,o.sill),w.p(o.hi,o.sill),w.p(o.hi,o.sill,-depth),w.p(o.lo,o.sill,-depth),threshold_mat,(0,0,1))
    if back is not None:
        # One face per top segment: simple planar polygon, no concave n-gon.
        for (u,z),(v,h) in zip(o.arch(),o.arch()[1:]):
            m.quad(w.p(u,o.sill,-depth),w.p(v,o.sill,-depth),w.p(v,h,-depth),w.p(u,z,-depth),back,w.inward)


def window(m,w,o):
    reveal(m,w,o,.22,PLASTER,STONE,GLASS)
    arch_trim(m,w,o,IRON,BRASS,.11)
    # Muntins behind the inner frame; avoid coplanarity with glazing.
    d=-.185
    for u in (o.center-o.width*.25,o.center,o.center+o.width*.25):
        beam(m,w.p(u,o.sill,d),w.p(u,o.height_at(u)-.035,d),.045,.045,IRON,caps=(False,True))
    for z in (o.sill+.72,o.sill+1.45):
        beam(m,w.p(o.lo+.035,z,d),w.p(o.hi-.035,z,d),.040,.040,IRON)
    attached_rect(m,w,o.lo-.12,o.hi+.12,o.sill-.085,o.sill,.16,STONE)


def fireplace(m,w,o):
    reveal(m,w,o,.45,FIRE,STONE,FIRE)
    arch_trim(m,w,o,WOOD_EDGE,BRASS,.20)
    # Mantel projects into the room, with no backing face against the wall.
    attached_rect(m,w,o.lo-.32,o.hi+.32,o.top+.10,o.top+.32,.34,WOOD_EDGE)
    # Hearth top just above floor; no separate coplanar bottom face.
    box(m,(w.coord,o.lo-.28,0),(w.coord+.48,o.hi+.28,.075),STONE,omit=("bottom","west"))

# ------------------------- Foyer stairs / mezzanine ---------------------------
BAL_X=4.65
LAND_X=1.40
LAND_Y=1.50
STAIR_HALF=1.30
MID_Z=UPPER_FLOOR/2
RISERS=13
START_Y=-3.80


def stair_flight(m, start, heading, run, width, rise, z0, steps=RISERS):
    """Continuous stair skin, integrated carpet (no overlay or stacked cubes)."""
    f=unit(heading); side=(-f[1],f[0],0)
    def p(s,t,z): return (start[0]+f[0]*s+side[0]*t,start[1]+f[1]*s+side[1]*t,z)
    def bottom(s): return max(0,z0+rise*s/run-.20)
    edges=(-width/2,-width*.33,width*.33,width/2)
    mats=(WOOD,CARPET,WOOD)
    for i in range(steps):
        a=run*i/steps; b=run*(i+1)/steps; low=z0+rise*i/steps; high=z0+rise*(i+1)/steps
        for l,r,mat in zip(edges,edges[1:],mats):
            m.quad(p(a,l,high),p(b,l,high),p(b,r,high),p(a,r,high),mat,(0,0,1))
            m.quad(p(a,l,low),p(a,r,low),p(a,r,high),p(a,l,high),mat,mul(f,-1))
        for t,n in [(-width/2,mul(side,-1)),(width/2,side)]:
            m.quad(p(a,t,bottom(a)),p(b,t,bottom(b)),p(b,t,high),p(a,t,high),WOOD_DARK,n)
        if bottom(a)>EPS or bottom(b)>EPS:
            m.quad(p(a,-width/2,bottom(a)),p(a,width/2,bottom(a)),p(b,width/2,bottom(b)),p(b,-width/2,bottom(b)),WOOD_DARK,(0,0,-1))
    return p


def baluster(m,x,y,z,h):
    """Six-sided turned low-poly brass baluster; ends hidden/open."""
    rings=[]
    for t,r in [(0,.046),(.50,.024),(1,.046)]:
        rings.append([(x+r*math.cos(2*math.pi*j/6),y+r*math.sin(2*math.pi*j/6),z+t*h) for j in range(6)])
    for a,b in zip(rings,rings[1:]):
        for i in range(6):
            j=(i+1)%6; theta=2*math.pi*(i+.5)/6
            m.quad(a[i],a[j],b[j],b[i],BRASS,(math.cos(theta),math.sin(theta),0))


def rail(m,a,b,base_at=None,spacing=.48):
    """Sloping handrail with vertical balusters, 1.05m above walk surface."""
    dx,dy=b[0]-a[0],b[1]-a[1]; horizontal=math.hypot(dx,dy)
    if horizontal<.12: return
    h=1.05
    a1=(a[0],a[1],a[2]+h); b1=(b[0],b[1],b[2]+h)
    beam(m,a1,b1,.12,.105,WOOD_EDGE)
    n=max(1,math.ceil(horizontal/spacing))
    for j in range(n):
        t=(j+.5)/n; x=a[0]+dx*t; y=a[1]+dy*t
        z=base_at(t) if base_at else a[2]+(b[2]-a[2])*t
        rail_z=a1[2]+(b1[2]-a1[2])*t-.045
        baluster(m,x,y,z,rail_z-z)


def slab(m,x0,x1,y0,y1,z,mat,edges=(),runner_axis=None):
    """Top + underside + explicitly exposed fascia only; no hidden side faces."""
    if runner_axis=="y":
        a=x0+.28; b=x1-.28
        for l,r,ma in [(x0,a,mat),(a,b,CARPET),(b,x1,mat)]: rect_xy(m,l,r,y0,y1,z,ma)
    elif runner_axis=="x":
        a=y0+.28; b=y1-.28
        for l,r,ma in [(y0,a,mat),(a,b,CARPET),(b,y1,mat)]: rect_xy(m,x0,x1,l,r,z,ma)
    else: rect_xy(m,x0,x1,y0,y1,z,mat)
    rect_xy(m,x0,x1,y0,y1,z-.20,WOOD_DARK,False)
    for a,b,n in edges:
        m.quad((a[0],a[1],z-.20),(b[0],b[1],z-.20),(b[0],b[1],z),(a[0],a[1],z),WOOD_EDGE,n)


def foyer_stairs(model):
    m=model.mesh("Foyer_Staircase",FOYER)
    stair_flight(m,(0,START_Y,0),(0,1,0),-START_Y,2*STAIR_HALF,MID_Z,0)
    for sign in (-1,1):
        stair_flight(m,(sign*LAND_X,LAND_Y/2,0),(sign,0,0),BAL_X-LAND_X,LAND_Y,MID_Z,MID_Z)
    landing=model.mesh("Foyer_Imperial_MidLanding",FOYER)
    slab(landing,-LAND_X,LAND_X,0,LAND_Y,MID_Z,CARPET,edges=[
        ((-LAND_X,LAND_Y),(LAND_X,LAND_Y),(0,1,0)),
        ((-LAND_X,0),(-STAIR_HALF,0),(0,-1,0)),
        ((STAIR_HALF,0),(LAND_X,0),(0,-1,0)),
    ])
    balcony=model.mesh("Foyer_UpperBalcony_Mezzanine",FOYER)
    for s in (-1,1):
        x0,x1=(-6,-BAL_X) if s<0 else (BAL_X,6)
        edge_x=s*BAL_X; n=(-s,0,0)
        slab(balcony,x0,x1,-5,5,UPPER_FLOOR,HARDWOOD,runner_axis="y",edges=[
            ((edge_x,-5),(edge_x,0),n),((edge_x,LAND_Y),(edge_x,3.5),n)])
    slab(balcony,-BAL_X,BAL_X,3.5,5,UPPER_FLOOR,HARDWOOD,runner_axis="x",edges=[
        ((-BAL_X,3.5),(BAL_X,3.5),(0,-1,0))])
    rails=model.mesh("Foyer_Staircase_And_Balcony_Railings",FOYER)
    def step_z(s,run,z0): return z0+MID_Z*min(RISERS,math.floor(s/run*RISERS)+1)/RISERS
    for s in (-1,1):
        x=s*(STAIR_HALF-.085)
        rail(rails,(x,START_Y+.04,0),(x,-.04,MID_Z),lambda t:step_z(.04+(-START_Y-.08)*t,-START_Y,0))
        for y in (.085,LAND_Y-.085):
            rail(rails,(s*(LAND_X+.04),y,MID_Z),(s*(BAL_X-.04),y,UPPER_FLOOR),lambda t:step_z(.04+(BAL_X-LAND_X-.08)*t,BAL_X-LAND_X,MID_Z))
        x=s*(BAL_X+.085)
        rail(rails,(x,-4.92,UPPER_FLOOR),(x,-.04,UPPER_FLOOR))
        rail(rails,(x,LAND_Y+.04,UPPER_FLOOR),(x,3.58,UPPER_FLOOR))
    rail(rails,(-LAND_X+.06,LAND_Y-.085,MID_Z),(LAND_X-.06,LAND_Y-.085,MID_Z))
    rail(rails,(-BAL_X+.04,3.585,UPPER_FLOOR),(BAL_X-.04,3.585,UPPER_FLOOR))

# ------------------------ Conservatory / dining hall -------------------------
def greenhouse(model):
    r=ROOMS["Conservatory"]
    g=model.mesh("Conservatory_Glass_Walls",CONSERV)
    frame=model.mesh("Conservatory_Iron_Framework",CONSERV)
    eave=GROUND_CEILING; ridge=eave+1.70; cx=(r.x0+r.x1)/2
    # The three exterior walls are glass; the fourth is a solid dining partition.
    for side in ("North","West","East"):
        w=wall(r,side); n=math.ceil((w.u1-w.u0)/1.18)
        for i in range(n):
            u=w.u0+(w.u1-w.u0)*i/n; v=w.u0+(w.u1-w.u0)*(i+1)/n
            for low,high in [(.35,2.45),(2.45,eave)]:
                wall_rect(g,w,u,v,low,high,GLASS)
            wall_rect(g,w,u,v,0,.35,STONE)
            # Mullions stop at the horizontal rails; no overlapping cross faces.
            if i>0:
                for low,high in [(.3925,2.4075),(2.4925,eave-.0875)]:
                    beam(frame,w.p(u,low,.065),w.p(u,high,.065),.085,.085,IRON,caps=(False,False))
        for z in (.35,2.45,eave-.045):
            beam(frame,w.p(w.u0+.15,z,.065),w.p(w.u1-.15,z,.065),.085,.085,IRON,caps=(False,False))
    for x in (r.x0+.085,r.x1-.085):
        for y in (r.y0+.085,r.y1-.085):
            beam(frame,(x,y,0),(x,y,eave),.13,.13,IRON,caps=(False,True))
    roof=model.mesh("Conservatory_Pitched_Glass_Roof",CONSERV)
    ribs=model.mesh("Conservatory_Roof_Iron_Ribs",CONSERV)
    count=7
    for i in range(count):
        y0=r.y0+(r.y1-r.y0)*i/count; y1=r.y0+(r.y1-r.y0)*(i+1)/count
        for x in (r.x0,r.x1):
            roof.quad((x,y0,eave),(x,y1,eave),(cx,y1,ridge),(cx,y0,ridge),GLASS,(0,0,-1))
    # Gables close the triangular north and south ends.
    for y,n in ((r.y0,(0,1,0)),(r.y1,(0,-1,0))):
        roof.face([(r.x0,y,eave),(r.x1,y,eave),(cx,y,ridge)],GLASS,n)
        yi=y+(.07 if y==r.y0 else -.07)
        beam(ribs,(cx,yi,eave),(cx,yi,ridge-.10),.075,.075,IRON)
    for i in range(count+1):
        y=r.y0+.16+(r.y1-r.y0-.32)*i/count
        for x in (r.x0,r.x1):
            sign=1 if x>cx else -1
            beam(ribs,(x+(-sign)*.06,y,eave-.03),(cx+sign*.09,y,ridge-.095),.09,.09,IRON,caps=(True,False))
    beam(ribs,(cx,r.y0+.02,ridge-.055),(cx,r.y1-.02,ridge-.055),.12,.10,IRON)
    for s in (-1,1):
        x=cx+s*(r.x1-r.x0)/4; z=(eave+ridge)/2-.065
        beam(ribs,(x,r.y0+.02,z),(x,r.y1-.02,z),.07,.07,IRON)


def dining_coffers(model):
    r=ROOMS["DiningHall"]; m=model.mesh("DiningHall_Coffered_Ceiling_Beams",DINING)
    xs=[r.x0+2.0*i for i in range(1,5)]; ys=[r.y0+2.0*j for j in range(1,4)]
    half=.14; z=r.z1-.24
    for x in xs: box(m,(x-half,r.y0,z),(x+half,r.y1,r.z1),WOOD,omit=("top","north","south"))
    # Crossbeams stop at the main beams instead of crossing inside them.
    a=r.x0
    intervals=[]
    for x in xs: intervals.append((a,x-half)); a=x+half
    intervals.append((a,r.x1))
    for y in ys:
        for a,b in intervals: box(m,(a,y-half,z),(b,y+half,r.z1),WOOD_EDGE,omit=("top","west","east"))
    # Recessed brass perimeter accent in every coffer, open-backed onto ceiling.
    ybounds=[r.y0]+ys+[r.y1]
    xbounds=[r.x0]+xs+[r.x1]
    for a,b in zip(xbounds,xbounds[1:]):
        for c,d in zip(ybounds,ybounds[1:]):
            l,h=a+.23,b-.23; s,t=c+.23,d-.23
            rings=[]
            for inset,z in [(0,r.z1),(.022,r.z1-.025),(.05,r.z1)]:
                rings.append([(l+inset,s+inset,z),(h-inset,s+inset,z),
                              (h-inset,t-inset,z),(l+inset,t-inset,z)])
            for p,q in zip(rings,rings[1:]):
                for k in range(4):
                    j=(k+1)%4; m.quad(p[k],p[j],q[j],q[k],BRASS,(0,0,-1))


def build_model():
    model=Model(); holes=opening_map()
    for r in ROOMS.values():
        style="marble" if r.name=="Foyer" else ("stone" if r.name in ("Pantry","Conservatory") else "oak")
        floor(model.mesh(r.name+"_Floor",r.collection),r,style)
        if r.name!="Conservatory":
            rect_xy(model.mesh(r.name+"_Ceiling",r.collection),r.x0,r.x1,r.y0,r.y1,r.z1,PLASTER,False)
        for side in ("North","South","West","East"):
            if r.name=="Conservatory" and side!="South": continue
            w=wall(r,side); hs=holes[(r.name,side)]
            wall_skin(model.mesh(r.name+"_Wall_"+side,r.collection),w,hs,r.name!="Conservatory")
            if r.name!="Conservatory":
                decorate_wall(model.mesh(r.name+"_Paneling_"+side,r.collection),w,hs)
            for o in hs:
                if o in WINDOWS or o==FIREPLACE: continue
                arch_trim(model.mesh(r.name+"_Arch_"+side+"_"+o.name,r.collection),w,o)
    for name,a,sa,b,sb,u,z in PORTALS:
        w=wall(a,sa); o=Opening(name,u,DOOR_WIDTH,z,DOOR_HEIGHT)
        reveal(model.mesh(name+"_Portal_Throat",w.room.collection),w,o,WALL,PLASTER,WOOD)
    for o in WINDOWS:
        window(model.mesh(o.name,LIVING),wall("LivingRoom","North"),o)
    fireplace(model.mesh("LivingRoom_Fireplace_Alcove",LIVING),wall("LivingRoom","West"),FIREPLACE)
    foyer_stairs(model); greenhouse(model); dining_coffers(model)
    return model

# --------------------------------- QA gates ----------------------------------
def audit(model):
    report={"rooms":{},"portals":[],"polygon_faces":0,"triangles":0,"mesh_objects":0,
            "vertices_before_uv_splits":0,"faces_by_collection":{},"errors":[],"notes":[]}
    err=report["errors"]; seen={}; counts=Counter(); graph=defaultdict(set)
    for name,r in ROOMS.items():
        report["rooms"][name]={"clear_size_m":[round(r.x1-r.x0,3),round(r.y1-r.y0,3),round(r.z1-r.z0,3)],"floor_z_m":r.z0}
    for name,a,sa,b,sb,u,z in PORTALS:
        A,B=wall(a,sa),wall(b,sb); o=Opening(name,u,DOOR_WIDTH,z,DOOR_HEIGHT)
        if abs(abs(A.coord-B.coord)-WALL)>EPS or dot(A.inward,B.inward)>-.999:
            err.append("Misaligned portal: "+name)
        for w in (A,B):
            if o.lo<w.u0-EPS or o.hi>w.u1+EPS or o.sill<w.room.z0-EPS or o.top>w.room.z1+EPS:
                err.append("Portal outside wall: "+name)
        if length(sub(A.p(u,z,-WALL),B.p(u,z)))>EPS: err.append("Portal wrong depth: "+name)
        graph[a].add(b); graph[b].add(a)
        report["portals"].append({"name":name,"rooms":[a,b],"clear_width_m":o.width,"clear_height_m":o.height,"floor_z_m":z})
    reached={"Foyer"}; q=deque(reached)
    while q:
        for n in graph[q.popleft()]-reached: reached.add(n); q.append(n)
    if reached!=set(ROOMS): err.append("Disconnected room graph")
    for name,m in model.meshes.items():
        if not m.faces: continue
        report["mesh_objects"]+=1; report["vertices_before_uv_splits"]+=len(m.vertices)
        counts[m.collection]+=len(m.faces)
        for f,mat,toward in zip(m.faces,m.materials,m.expected):
            p=[m.vertices[i] for i in f]; n=normal(p)
            if length(n)<EPS: err.append("Degenerate face: "+name)
            if toward is not None and dot(n,toward)<-EPS: err.append("Wrong winding: "+name)
            if any(not math.isfinite(v) for a in p for v in a): err.append("Nonfinite coordinate: "+name)
            if len(p)>3:
                N=unit(n)
                if max(abs(dot(sub(a,p[0]),N)) for a in p)>1e-5: err.append("Nonplanar face: "+name)
            k=tuple(sorted(key(a) for a in p))
            if k in seen: err.append(f"Exact coincident face: {seen[k]} / {name}")
            else: seen[k]=name
            report["polygon_faces"]+=1; report["triangles"]+=len(f)-2
    report["faces_by_collection"]=dict(counts)
    report["staircase"]={"rise_per_flight_m":MID_Z,"risers_per_flight":RISERS,
        "total_risers_per_route":2*RISERS,"riser_m":round(MID_Z/RISERS,4),
        "central_tread_m":round(-START_Y/RISERS,4),"branch_tread_m":round((BAL_X-LAND_X)/RISERS,4),
        "central_width_m":2*STAIR_HALF,"branch_width_m":LAND_Y,"balcony_width_m":6-BAL_X,
        "midlanding_underside_m":round(MID_Z-.20,2)}
    if not FACE_MIN<report["polygon_faces"]<FACE_MAX: err.append("Polygon count outside strict 5000-15000 range")
    report["staircase"]["balcony_width_m"]=round(report["staircase"]["balcony_width_m"],3)
    report["notes"]=["Exact duplicate faces, planarity, winding, finite coordinates, room graph and portal alignment checked.",
        "Not a global intersection test or a physics/navmesh certification.",
        "Single-skin room surfaces and open-backed attached trim are intentionally not watertight solids.",
        "Triangle count is before glTF material/UV vertex splitting."]
    if err: raise RuntimeError(json.dumps(report,indent=2))
    return report

# ------------------------- Blender scene / material setup --------------------
def make_materials():
    out={}
    for name,(rgb,rough,metal,alpha,spec) in MATERIALS.items():
        mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.use_nodes=True; mat.diffuse_color=(*rgb,alpha)
        nodes=mat.node_tree.nodes; nodes.clear()
        bs=nodes.new("ShaderNodeBsdfPrincipled"); bs.location=(-220,0)
        outnode=nodes.new("ShaderNodeOutputMaterial"); outnode.location=(140,0)
        mat.node_tree.links.new(bs.outputs["BSDF"],outnode.inputs["Surface"])
        bs.inputs["Base Color"].default_value=(*rgb,1)
        bs.inputs["Roughness"].default_value=rough; bs.inputs["Metallic"].default_value=metal
        bs.inputs["Alpha"].default_value=alpha
        bs.inputs["Specular IOR Level"].default_value=spec
        # Do not use procedural shaders: base colors, alpha and PBR values export.
        # Single-sided interior surfaces remain visible from inside; allow both
        # sides for practical editor preview and to protect transparent glazing.
        mat.use_backface_culling=False
        if alpha<1:
            if hasattr(mat,"surface_render_method"):
                mat.surface_render_method="BLENDED"  # Blender 4.2+
            elif hasattr(mat,"blend_method"):
                mat.blend_method="BLEND"  # Blender 4.0/4.1
            if hasattr(mat,"show_transparent_back"): mat.show_transparent_back=True
        out[name]=mat
    return out


def metric_uv(mesh):
    """Deterministic 1m cube-style projection in world-aligned mesh coordinates.
    Axis-aligned surfaces use cube projection. Sloped faces use an orthonormal
    planar basis to avoid roof/arch stretching. UVs intentionally tile beyond 0..1.
    """
    layer=mesh.uv_layers.new(name="UVMap_1m")
    for poly in mesh.polygons:
        n=poly.normal.normalized(); k=max(range(3),key=lambda i:abs(n[i]))
        if k==2: u=Vector((1,0,0)); v=Vector((0,1,0))
        elif k==1: u=Vector((1,0,0)); v=Vector((0,0,1))
        else: u=Vector((0,1,0)); v=Vector((0,0,1))
        if abs(n[k])<.999999:
            # Project the reference axis into the plane; orthogonalize second.
            u=(u-n*u.dot(n)).normalized(); v=n.cross(u).normalized()
        elif u.cross(v).dot(n)<0: v=-v
        for idx in poly.loop_indices:
            co=mesh.vertices[mesh.loops[idx].vertex_index].co
            layer.data[idx].uv=(co.dot(u),co.dot(v))
    mesh.uv_layers.active_index=0


def clear_scene():
    if bpy.context.object and bpy.context.object.mode!="OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    # Clear the active scene only, not unrelated scenes or the user's files.
    scene=bpy.context.scene
    for obj in list(scene.objects):
        # Objects shared with other scenes should not be deleted from them.
        if len(obj.users_scene)>1:
            for c in list(obj.users_collection):
                # Unlinking an object from a shared collection affects other
                # scenes; abort rather than destroying that shared content.
                if c.users>1: raise RuntimeError("Shared scene collection: run in a new Blender file")
                c.objects.unlink(obj)
        else: bpy.data.objects.remove(obj,do_unlink=True)
    for c in list(scene.collection.children):
        scene.collection.children.unlink(c)
        if c.users==0: bpy.data.collections.remove(c)
    # Keep no obsolete data from an earlier run when they are unused.
    for datablocks in (bpy.data.meshes,bpy.data.lights,bpy.data.cameras):
        for block in list(datablocks):
            if block.users==0: datablocks.remove(block)
    return scene


def make_objects(model,cols,mats):
    objects=[]
    for name,spec in model.meshes.items():
        if not spec.faces: continue
        mesh=bpy.data.meshes.new(name+"_Mesh")
        mesh.from_pydata(spec.vertices,[],spec.faces); mesh.update(calc_edges=True)
        # validate() should never modify authored geometry; fail if it does.
        if mesh.validate(verbose=True,clean_customdata=False):
            raise RuntimeError("Blender corrected authored mesh: "+name)
        mesh.update(calc_edges=True)
        if len(mesh.polygons)!=len(spec.faces): raise RuntimeError("Face count changed: "+name)
        material_names=list(dict.fromkeys(spec.materials))
        for mat in material_names: mesh.materials.append(mats[mat])
        lookup={name:i for i,name in enumerate(material_names)}
        for poly,mat in zip(mesh.polygons,spec.materials):
            poly.material_index=lookup[mat]; poly.use_smooth=False
        metric_uv(mesh)
        obj=bpy.data.objects.new(name,mesh); cols[spec.collection].objects.link(obj)
        # All world-space coordinates are baked into the mesh: identity TRS.
        obj.location=(0,0,0); obj.rotation_euler=(0,0,0); obj.scale=(1,1,1)
        obj["asset_role"]="architecture"; obj["units"]="metres"
        objects.append(obj)
    return objects


def setup_lighting(scene,col):
    def light(name,kind,location,color,power,size=.35,target=None):
        data=bpy.data.lights.new(name,kind); data.color=color; data.energy=power
        if kind=="POINT": data.shadow_soft_size=size
        if kind=="AREA": data.shape="DISK"; data.size=size
        obj=bpy.data.objects.new(name,data); col.objects.link(obj); obj.location=location
        if target is not None: obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
        return obj
    for name,pos,power in [
        ("Foyer",(0,-1.8,6.6),1050),("LivingRoom",(-11.24,0,3.4),550),
        ("DiningHall",(11.24,2,3.65),650),("Conservatory",(12.24,9.74,4.2),420),
        ("Pantry",(9.24,-4.74,3.35),320),("MasterSuite",(-11.24,0,7.7),520)]:
        light(name+"_Warm_Point","POINT",pos,(1,.72,.43),power,.5)
    light("North_Moonlight_Area","AREA",(-11.24,7.5,5.4),(.25,.45,1),1800,6,target=(-11.24,0,1.7))
    light("Conservatory_Moonlight_Area","AREA",(12.24,16.0,8.0),(.27,.46,1),1200,5,target=(12.24,9,2))
    def camera(name,pos,target,lens):
        data=bpy.data.cameras.new(name); data.lens=lens; data.clip_end=150
        obj=bpy.data.objects.new(name,data); col.objects.link(obj); obj.location=pos
        obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
        return obj
    scene.camera=camera("Camera_Foyer_Entrance",(0,-4.65,1.68),(0,.6,3.8),19)
    camera("Camera_CrimeScene",(-7.1,-3.2,1.68),(-14.4,1.5,1.9),23)
    camera("Camera_UpperBalcony",(5.35,3.8,6.25),(-2,-1.5,2.8),20)
    camera("Camera_Conservatory",(12.24,6.65,1.68),(12.24,12.7,3.2),22)
    world=bpy.data.worlds.new("Mansion_Midnight_World"); world.use_nodes=True
    bg=world.node_tree.nodes.get("Background"); bg.inputs[0].default_value=(.035,.055,.11,1); bg.inputs[1].default_value=.23
    scene.world=world
    scene.render.engine="CYCLES"; scene.cycles.samples=32
    scene.render.resolution_x=1600; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.view_settings.view_transform="AgX"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                sp=area.spaces.active; sp.clip_end=200
                sp.shading.type="SOLID"; sp.shading.color_type="MATERIAL"
                sp.region_3d.view_distance=31
                sp.region_3d.view_location=Vector((0,2,3))


def build_blender():
    if bpy is None: raise RuntimeError("Run in Blender 4.x, or use --audit with normal Python")
    if bpy.app.version[0]!=4: raise RuntimeError("This script targets Blender 4.x")
    # Validate all geometry BEFORE clearing the scene.
    model=build_model(); report=audit(model)
    scene=clear_scene(); scene.unit_settings.system="METRIC"; scene.unit_settings.scale_length=1.0
    scene.unit_settings.length_unit="METERS"
    cols={}
    for name in COLLECTIONS:
        c=bpy.data.collections.new(name); scene.collection.children.link(c); cols[name]=c
    mats=make_materials(); objects=make_objects(model,cols,mats)
    setup_lighting(scene,cols[LIGHTING])
    bpy.context.view_layer.update()
    actual=sum(len(o.data.polygons) for o in objects)
    for obj in objects:
        obj.data.calc_loop_triangles()
        if len(obj.data.uv_layers)!=1: raise RuntimeError("Missing UVs: "+obj.name)
        if any(abs(x)>EPS for x in obj.location) or any(abs(x)>EPS for x in obj.rotation_euler) or any(abs(x-1)>EPS for x in obj.scale):
            raise RuntimeError("Non-identity transform: "+obj.name)
    tris=sum(len(o.data.loop_triangles) for o in objects)
    if actual!=report["polygon_faces"] or tris!=report["triangles"]: raise RuntimeError("Blender topology differs from audited model")
    scene["WHO_DID_IT_polygon_count"]=actual; scene["WHO_DID_IT_triangle_count"]=tris
    scene["WHO_DID_IT_layout"]="Six connected spaces; imperial staircase; Z up, north +Y"
    scene["WHO_DID_IT_spawn"]=[0,-4.5,.02]
    print("\nWHO DID IT? -- Geometry audit\n"+json.dumps(report,indent=2))
    bpy.ops.object.select_all(action="DESELECT")
    if objects:
        objects[0].select_set(True); bpy.context.view_layer.objects.active=objects[0]
    if SAVE_BLEND:
        OUTPUT_DIR.mkdir(parents=True,exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_DIR/"WHO_DID_IT_Mansion.blend"))
    return report


if __name__=="__main__":
    if "--audit" in sys.argv:
        print(json.dumps(audit(build_model()),indent=2))
    else:
        build_blender()

# ----------------------------- Optional GLB export ---------------------------
# Uncomment and run AFTER a successful build. Select mesh objects only.
# OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
# bpy.ops.object.select_all(action='DESELECT')
# for obj in bpy.context.scene.objects:
#     if obj.type == 'MESH':
#         obj.select_set(True)
# bpy.ops.export_scene.gltf(
#     filepath=str(OUTPUT_DIR / 'WHO_DID_IT_Mansion.glb'),
#     export_format='GLB', use_selection=True, export_yup=True,
#     export_texcoords=True, export_normals=True, export_materials='EXPORT',
#     export_animations=False, export_cameras=False, export_lights=False,
#     export_extras=True,
#     export_draco_mesh_compression_enable=True,
#     export_draco_mesh_compression_level=6,
#     export_draco_position_quantization=16,
#     export_draco_texcoord_quantization=14,
# )
# For importers without KHR_draco_mesh_compression support, set the Draco option
# to False and export a second GLB. Three.js needs GLTFLoader + DRACOLoader for
# compressed files. Rebuild collision/navmesh separately in the game engine.
