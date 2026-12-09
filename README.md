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


## Mansion production stages

- **Architecture 001:** [successful run](https://github.com/Zatoot89/Blender-Asset-Factory/actions/runs/48147080051). 14,862 triangles, uncompressed and Draco GLB.
- **Dressing 001:** [successful run](https://github.com/Zatoot89/Blender-Asset-Factory/actions/runs/48217053690). Foyer and crime scene props; 18,524 combined triangles.
- **Materials 001:** [successful run](https://github.com/Zatoot89/Blender-Asset-Factory/actions/runs/48218607956). 22 generated 1024px maps, 16 textured materials and 14 normal-mapped materials; identical geometry count.
- **Rooms 002:** scripts/build_rooms_002.py and .github/workflows/build-rooms-002.yml. Adds the dining hall, conservatory, pantry and master suite prop layer, full GLBs, four camera renders, clearance and geometry reports, and a clue/footprint manifest. The CI workflow uses the pinned Materials 001 artifact when available or rebuilds it from source. Its additional geometry budget is 12,000 triangles. This stage is a candidate until runtime and visual checks pass.

Artifacts expire after 14 days; retain approved packages locally or rebuild using the recorded source revision. The project remains a low-poly environment, not a game-ready collision system or a certified photorealistic reconstruction. Preview lights are not embedded in GLB; configure target-engine lighting separately.
