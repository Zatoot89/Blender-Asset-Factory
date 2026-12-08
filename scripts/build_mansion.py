"""Run inside Blender 4.5 LTS. Preserve original generator."""
import sys, json, hashlib, struct
from pathlib import Path
import bpy
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets/who_did_it"))
from who_did_it_mansion import build_blender
OUT = ROOT / "dist"
OUT.mkdir(exist_ok=True)
report = build_blender()
scene = bpy.context.scene
meshes = [o for o in scene.objects if o.type == "MESH"]
assert 5000 < report["polygon_faces"] < 15000
assert report["triangles"] <= 15000
assert len(meshes) > 0
for o in meshes:
    assert o.data.uv_layers.active is not None, o.name
    assert all(p.area > 1e-10 for p in o.data.polygons), o.name
report["blender_version"] = bpy.app.version_string
report["runtime_validation"] = "passed"
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 800
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "Victorian_Mansion.blend"))
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
def export(name, draco):
    path = OUT / name
    result = bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True,
        export_yup=True, export_texcoords=True, export_normals=True,
        export_materials="EXPORT", export_animations=False,
        export_cameras=False, export_lights=False, export_extras=True,
        export_draco_mesh_compression_enable=draco)
    assert "FINISHED" in result
    raw = path.read_bytes()
    magic, version, size, jsonsize, chunktype = struct.unpack_from("<4sIIII", raw)
    assert magic == b"glTF" and version == 2 and size == len(raw)
    assert chunktype == 0x4E4F534A
    doc = json.loads(raw[20:20+jsonsize])
    assert doc.get("meshes")
    assert ("KHR_draco_mesh_compression" in doc.get("extensionsUsed", [])) == draco
    primitives = [p for m in doc["meshes"] for p in m["primitives"]]
    assert all("POSITION" in p["attributes"] and "NORMAL" in p["attributes"] and "TEXCOORD_0" in p["attributes"] for p in primitives)
    tris = sum(doc["accessors"][p["indices"]]["count"] // 3 for p in primitives)
    assert tris == report["triangles"], (name, tris)
    return {"bytes":len(raw), "triangles":tris, "sha256":hashlib.sha256(raw).hexdigest(), "draco":draco}
report["exports"] = {}
for name, draco in [("Victorian_Mansion.glb",False),("Victorian_Mansion_Draco.glb",True)]:
    report["exports"][name] = export(name, draco)
(OUT / "validation.json").write_text(json.dumps(report, indent=2))
for camera in sorted([o for o in scene.objects if o.type == "CAMERA"], key=lambda o:o.name):
    scene.camera = camera
    scene.render.filepath = str(OUT / (camera.name + ".png"))
    assert "FINISHED" in bpy.ops.render.render(write_still=True)
print("BUILD COMPLETE")
