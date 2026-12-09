"""Build the offline Explorer 001 from the pinned Rooms 002 GLB.

No binary assets committed. Preserve original GLB bytes and derive
navigation obstacles and clue centers from its POSITION accessors.
"""
from pathlib import Path
import argparse, base64, hashlib, json, struct

ROOT = Path(__file__).resolve().parent
DIGEST = "99b5dec0aa09e068b5a2bf6d85c8db4a13e0bc9b48d4667aa6025d4bf45176d2"
parser = argparse.ArgumentParser()
parser.add_argument("baseline", type=Path)
parser.add_argument("out", type=Path)
args = parser.parse_args()
raw = (args.baseline / "Victorian_Mansion_Furnished_002.glb").read_bytes()
assert hashlib.sha256(raw).hexdigest() == DIGEST, "Unexpected asset revision"
magic, version, size, json_size, kind = struct.unpack_from("<4sIIII", raw)
assert magic == b"glTF" and version == 2 and size == len(raw) and kind == 0x4E4F534A
doc = json.loads(raw[20:20+json_size])
assert not doc.get("extensionsRequired") or "KHR_draco_mesh_compression" not in doc["extensionsRequired"]
nodes = {n["name"]: n for n in doc["nodes"] if "mesh" in n}
assert len(nodes) == 135
def bounds(name):
    n = nodes[name]
    assert not set(n) & {"matrix", "translation", "rotation", "scale", "children"}
    access = [doc["accessors"][p["attributes"]["POSITION"]] for p in doc["meshes"][n["mesh"]]["primitives"]]
    lo = [min(a["min"][i] for a in access) for i in range(3)]
    hi = [max(a["max"][i] for a in access) for i in range(3)]
    # Blender x,y,z = glTF x,-z,y.
    return [lo[0], hi[0], -hi[2], -lo[2], lo[1], hi[1]]

triangles = sum(doc["accessors"][p["indices"]]["count"] // 3
                for n in nodes.values() for p in doc["meshes"][n["mesh"]]["primitives"])
assert triangles == 29678
manifest = json.loads((args.baseline/"room_manifest.json").read_text())
base_names = [
    "LivingRoom_Fireplace_Alcove", "Prop_CrimeScene_Chesterfield",
    "Prop_CrimeScene_Armchair_West", "Prop_CrimeScene_Armchair_East",
    "Prop_CrimeScene_EvidenceTable", "Prop_CrimeScene_Sideboard",
    "Prop_CrimeScene_FloorLamp",
]
obstacles = [{"name":name, "bounds":bounds(name)}
             for name in base_names+[o["name"] for o in manifest["solid_furniture_bounds"]]]
clue_specs = [
    ("Clue_SealedLetter","Sealed letter","Crime scene","A letter was sealed but never sent. Its contents suggest a private meeting."),
    ("Clue_MagnifyingGlass","Magnifying glass","Crime scene","A brass magnifier rests on the investigation table."),
    ("Clue_SmallBottle","Small bottle","Crime scene","An unlabelled green glass bottle. Its contents are not established."),
    ("DiningHall_Clue_Dinner_SeatingCard","Dinner seating card","Dining hall","A place card establishes who was expected at dinner."),
    ("Conservatory_Clue_Gardener_Notebook","Gardener's notebook","Conservatory","A notebook records work in the greenhouse."),
    ("Pantry_Clue_Service_Ledger","Service ledger","Pantry","The ledger records the household deliveries."),
    ("MasterSuite_Clue_Private_Letter","Private letter","Master suite","A sealed personal letter was left on the writing desk."),
]
clues=[]
for i,(name,title,room,description) in enumerate(clue_specs,1):
    b=bounds(name)
    clues.append(dict(id=str(i),name=name,title=title,room=room,description=description,position=[(b[j]+b[j+1])/2 for j in (0,2,4)]))
meta = {
    "version":1, "source":"Rooms 002 / GitHub Actions run 48224105517",
    "sha256":DIGEST, "triangles":triangles, "mesh_nodes":len(nodes),
    "rooms":{
      "Foyer":[-6,6,-5,5,0,8.5],
      "LivingRoom":[-16.24,-6.24,-4,4,0,4.5],
      "DiningHall":[6.24,16.24,-2,6,0,4.5],
      "Conservatory":[8.24,16.24,6.24,13.24,0,4.5],
      "Pantry":[6.24,12.24,-7.24,-2.24,0,4.5],
      "MasterSuite":[-16.24,-6.24,-4,4,4.7,8.5]
    },
    "portals":[[-6.24,-6,-2.45,-.85,0],[6,6.24,-.95,.65,0],[6,6.24,1.25,2.85,0],
               [6,6.24,-4.45,-2.85,0],[8.55,10.15,-2.24,-2,0],[11.45,13.05,6,6.24,0],
               [-6.24,-6,.05,1.65,4.7]],
    "obstacles":obstacles,"clues":clues,"spawn":[0,-4.5,0]
}
assert len(clues)==7 and len(obstacles)==32
def b64(data):return base64.b64encode(data).decode("ascii")
nav=json.dumps(meta,separators=(",",":")).encode()
template=(ROOT/"template.html").read_text()
assert template.count("__EMBEDDED_ASSETS_JSON__")==1
html=template.replace("__EMBEDDED_ASSETS_JSON__",json.dumps({"assets/mansion.glb":b64(raw),"assets/navigation.json":b64(nav)},separators=(",",":")))
args.out.mkdir(parents=True,exist_ok=True)
(args.out/"WHO_DID_IT_Explorer.html").write_text(html,encoding="utf-8")
(args.out/"navigation.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
print(json.dumps({"glb_sha256":DIGEST,"triangles":triangles,"objects":len(nodes),"obstacles":len(obstacles),"clues":len(clues),"html_bytes":len(html.encode())}))
