# Reproduce the evidence

## Setup

Reference environment is CPython 3.12.16 on Linux. Use an isolated environment. The first two commands obtain the existing repository. The rest run from its root.

```bash
git clone https://github.com/Pavankreative/EV-Battery-Mounting-Dimensional-Analysis.git
cd EV-Battery-Mounting-Dimensional-Analysis
python -m pip install -r requirements.txt
python -B tests/verification/check.py
python -B tests/verification/replay.py
python -B tests/verification/replay.py --full
```

The reference host already had the pinned packages installed. The installation check used the local package environment with `--no-index`. A fresh environment needs access to compatible wheels. The check scripts resolve paths from their location. No drive letter is required. For Windows use a short checkout path, a writable short temporary path, and the interpreter that contains the pinned wheels. Platform or STEP writer differences can change export hashes. The Linux receipt controls the published replay claim.

1. **Publication check** verifies hashes, mapping, relative links, data identities, station signs, CAD and trial records, and visualization containers.
2. **Archive check** matches the outer SHA-256 and CRC, checks entry names and extracts into a new temporary directory. It invokes the original WS-14 verifier, which checks the sealed manifest, report structure, numbers and workbook formulas.
3. **Full replay** adds WS-01–06, WS-11, WS-12 and the WS-13 regression and rebuild. It uses four workers in WS-13. The temporary tree is removed on exit. To retain a fresh receipt, supply `--receipt` followed by a new file path outside the sealed tree. The [publication receipt](../../verification/reproducibility/publication-full.json) records the original run.

For manual inspection, extract [WS-14](../../archive/WS14_Reproducibility.zip) into an empty folder after verifying the detached SHA-256. The zip already contains the WS14 root. Read WS14/README.md and preserve its internal paths. Historical WS-07–10 campaign replay requires external archives. Their aggregate evidence, trial identity checks and historical receipts remain accessible here. [Archive scope](../../archive/README.md)

## Engineering calculations

Use G in mm, angles in radians. Three effective heights are seat rises minus tray-pad deviations. At a tray land (x,y), the support plane weights are λ₃ = (x+160)/320, λ₁ = (1−λ₃)/2 − y/180 and λ₂ = (1−λ₃)/2 + y/180. Flush equals the weighted sum of effective heights plus the local tray-land height minus rail-land height. The rigid plane extrapolates outside the support triangle. Common height shifts transfer one-for-one. Local bow and load-induced deformation require separate evidence.

Let s equal +1 at the left rail and −1 at the right. The side gap is s times the wall Y minus edge Y difference at Z = 4 mm. With translation v at G, roll α and yaw γ, its first-order change is s(δwall − δedge − v − xγ + 4α). A P1-based pose must be transformed into G before substitution. Exact contact and engagement checks use finite rotations in the original solvers.

For the same assembled vector, define Q as the set of reachable seated poses. F1 requires an entry path. F2 requires the infimum clearance over Q and the working depth of every bolt to reach 0.200 mm. A lower certificate at or above the target establishes the bound. A feasible upper witness below it disproves the condition. An overlapping bracket remains unresolved.

## Conditional design floor

WS-13 uses L = 0.200 + (P − K − t − d)/k. P = 0.082014489 mm is the available residual from the geometric enclosure, K ≈ 0.008400093 mm covers the two clock terms, t = 0.007 mm is assumed additional transfer and k ≈ 1.000000566 is the projection factor. The calculation reads unrounded values in [enclosure.json](../../analysis/design-improvement/enclosure.json).

- A, B and C2 consume the sum of the two position radii. D controls a matched pair and carries a residual orientation term.
- E uses rectangular local bounds of ±0.135 mm in X and ±0.006 mm in Y for each part. For half-run h, the aligned charge is hypot(max(0,0.270−h),0.012) + 0.000821 × 0.136 mm. A relative profile angle θ adds h|θ|. At h = 0.270 mm and θ = 0 the charge is 0.012111656 mm.
- The proof requires an aligned segment swept by a 4.490 mm radius disk inside the profile at every working depth. A nominal width reading alone cannot certify containment. The published partition is 256 yaw bands × 96 lateral slabs with 12,758 active tiles. Finer partitions are reported separately in [partition.csv](../../analysis/design-improvement/partition.csv).

For the nominal cut, extra section area is 2h × 9 = 4.86 mm². Multiplying by 8 gives 38.88 mm³. Dividing the area reduction by the round ideal head footprint yields 3.536%. Changes in preload or stress require joint analysis.

## Rebuild the displays

Use a disposable clone with the pinned Python packages and Node.js 24.24.0. These commands write only presentation exports and the signed-weight extract. Mesh generation must precede the plates. Fonts and graphics encoders can affect rendered bytes, so run the sealed publication check first.

```bash
python -B src/visualization/mesh.py
python -B src/visualization/plates.py
python -B src/visualization/graphs.py
node tests/verification/viewer.js
```

The Node test executes the embedded JavaScript and software rasterizer using an in-memory DOM adapter. It checks input handling and the pixel buffer. Browser layout, graphics in a specific client and human CAD selections require separate checks.

## Final comparison and visual tests

From the repository root with the environment above, choose new receipt filenames outside the checkout.

```sh
python -B tests/verification/ws16.py
python -B tests/verification/ws16.py --full --receipt ../WS16_replay.json
node tests/verification/viewer.js
npm install --no-save --no-package-lock @napi-rs/canvas@0.1.100
node tests/verification/dashboard.cjs
```

The short check unpacks the sealed primary issue and a curated Rev02 companion, validates their hashes and runs the primary audit, workbook check, common geometry and stack comparisons, and 16 companion tests. The full check adds the 20 primary tests, the 34-file exact replay, both paired-panel exports, the Rev02 numerical campaign and the inherited five-design partition. Allow a writable temporary directory. Assertion optimization must be off. The solver uses the environment in [requirements.txt](../../requirements.txt). The Node checks used v24.24.0. The canvas package is optional for the separate dashboard test.

The six cross-interpreter CSV comparisons use an absolute numerical guard of 10⁻¹² in each column’s native units. String labels, identity fields and classifications must match. This guard controls floating-point replay only. It carries no engineering tolerance. Exact hashing applies to the remaining twelve result files, including regenerated sample inputs, plus four verification files. The [workstream guide](../../workstreams/WS-15_Independent-3D-Variation/README.md) distinguishes the samplers and outcomes.

The original external WS-07–10 archives each have a separate working root. With the [archive digests](../../verification/evidence-index/archives.csv) checked, extract each into its own fresh directory and run the command for that root from [the WS-16 receipt](../../verification/reproducibility/WS16_checks.json). The published record includes their verifier evidence and trial crosswalk. The public integrated checks cover the distributed inputs. The large historical ZIPs stay external.
