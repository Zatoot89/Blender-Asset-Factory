# Blender Asset Factory
Reproducible headless Blender 4.5 LTS production pipeline for game assets.

## First asset: WHO DID IT? Victorian mansion
Original generator: assets/who_did_it/who_did_it_mansion.py
Build entry point: scripts/build_mansion.py

Open Actions > Build Victorian Mansion > Run workflow. Download the artifact from a successful run. The workflow also runs on changes to the generator, build script or workflow itself.

Outputs: Victorian_Mansion.blend, Victorian_Mansion.glb, Victorian_Mansion_Draco.glb, validation.json, and four camera PNGs.

Use the uncompressed GLB for maximum compatibility. Three.js compressed loading requires DRACOLoader. GLBs intentionally omit preview lights/cameras. Geometry is an architectural shell, not a collision/navmesh. Runtime checks do not establish aesthetic quality or guarantee import compatibility.

Local build: blender -b -t 4 --python-exit-code 1 -P scripts/build_mansion.py

The first build is experimental until workflow, render review and engine import checks pass. CPU runner time is capped at 30 minutes per run. No Spline credits are used.
