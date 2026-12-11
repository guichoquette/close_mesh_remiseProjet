# 🧠 Brain Surface Hole Closing – Internship Project

Automatically close an open mesh with a plane and headband. Also does a color transfer for brain meshes.

This project provides a full workflow to:

1. **Automatically detect and close the openings of a 3D surface mesh**, with a planar cap when the opening allows it and a curved cap otherwise,
2. **Repair the defects of scanned meshes** that prevent a clean closing (duplicated triangles, flaps, non-manifold edges, inconsistent orientation),
3. **Copy the vertex colors** (e.g., a sulcal/gyral texture) from the original open mesh to the closed mesh.
4. **Calculate the volume of closed meshes**, after making sure the new mesh is watertight. The script prints it; `utils/compute_volume.py` computes it for any closed mesh.

---

## 📁 Project Structure

```text
close_mesh/
│
├── brain_data/
│   ├── sub-02_epo-01_ref-01_mesh.ply        # Original mesh with openings
│   ├── sub-02_epo-01_ref-01_mesh.jpg        # Original color map
│   ├── closed_solid/
│   │   ├── output.ply                       # Closed mesh produced by script
│   │   └── output_scalar_fields.ply         # Mesh with copied scalars
│
├── abstract/
│   ├── abstract.tex / abstract.pdf          # ISMRM 2027 abstract
│   ├── scripts/                             # Diagnostics and figures of the abstract
│   ├── diagnostics/                         # Their results (CSV, logs, summaries)
│   └── figures/                             # Figures of the abstract
│
├── report/
│   ├── rapport.tex / rapport.pdf            # Internship report (in French)
│   ├── SYNTHESE.md                          # One-page summary of the work (in French)
│   ├── scripts/make_figures.py              # Figures and table of the report
│   ├── data/                                # Volumes and option comparison used by the report
│   └── tables/                              # Generated LaTeX table
│
├── close_opening_scripts/
│   └── close_planar_hole.py                 # Main hole-closing algorithm
│
├── experiments/
│   ├── close_planar_hole_option_a.py        # Option A: larger straightening of folds
│   ├── close_planar_hole_option_b.py        # Option B: option A + guard on the added volume
│   └── compare_options.py                   # Compares the current script, A and B on problem epochs
│
├── tests/
│   └── test_close_planar_hole.py            # Unit tests of the closing pipeline
│
├── utils/
│   ├── compute_volume.py                    # Script to compute the volume of a closed mesh
│   ├── copy_colors.py                       # Scalar-field transfer tool
│   └── find_and_split_volumes.py            # Debug tool to inspect individual disconnected surfaces
│
├── batch_close_all.py                       # Closes every epoch of every specimen + results.csv
├── batch-extraction.sh                      # Older per-epoch script for spc-02, kept for debugging
├── requirements.txt
├── ruff.toml                                # Code style rules (ruff check .)
├── view_ply.sh                              # Quick PyVista viewer for the quick test run
└── README.md
```

The full write-up of the 2026 work (method, results on BraDiPho, what was tried and abandoned, conclusion on the acquisition of the meshes) is in the report: [`report/rapport.pdf`](report/rapport.pdf), with a one-page summary in [`report/SYNTHESE.md`](report/SYNTHESE.md) (both in French).

---

# 🧠 Brain Data for the Project

You can download the meshes used during development from the official BraDiPho dataset:

🔗 **BraDiPho – Brain Digital Fossils Archive**
https://bradipho.org/6-download.html

All specimens and epochs are publicly available and easy to download. Only the `.ply` files are needed (the `.bin` files are CloudCompare projects).

The folder `brain_data` also contains the **first epoch** of a specimen along with its **texture file**.
These two files are confirmed to work well with the full pipeline and are ideal for a **quick test run** of the scripts.

Downloaded specimens (`brain_data/*_epo-all_dissection/`) are ignored by git.

# 📦 Installation

Create a virtual environment:

python3.12 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\Activate.ps1

Install dependencies:

pip install -r requirements.txt

Main libraries:

- pyvista / vtk
- numpy
- scipy (sparse solver, Qhull Delaunay, connected components)
- shapely (polygon validity and inward offset)
- triangle (constrained Delaunay triangulation of the planar cap)
- trimesh
- matplotlib

---

# 🏃 Quick Test Run

This part runs the full hole-closing and scalar-transfer pipeline on the epoch included in `brain_data/`.

After the [installation](#-installation):

```bash
# Close holes
python close_opening_scripts/close_planar_hole.py \
    -i brain_data/sub-02_epo-01_ref-01_mesh.ply \
    -o brain_data/closed_solid/output.ply \
    --meshFilter 1e-5 \
    --debug brain_data/closed_solid/

# Transfer scalar fields
python utils/copy_colors.py
```

You can now view the closed mesh in Cloudcompare or MeshLab. You can find the closed mesh in brain_data/closed_solid. The interesting files for this quick test run are: `output.ply` and `output_scalar_fields.ply`.

If you don't have Cloudcompare or MeshLab, I made a quick viewer for you. All you need to do is type in the terminal:

```bash
./view_ply.sh
```

NOTE: You will be able to see the closed mesh followed by the closed mesh with his scalars fields once you closed the first opened window.

# 🔧 Cap Closing Algorithm (`close_planar_hole.py`)

This script **automatically closes every open boundary loop** of a triangulated mesh and checks that the result is watertight.

### How it works

**1. Load and clean the mesh**

- Read and triangulate the mesh, merge duplicated points.
- Optionally collapse edges shorter than `--meshFilter` (recommended: `1e-5` for BraDiPho meshes).

**2. Repair the input mesh**

Scanned dissection meshes contain defects that make the boundary ambiguous. They are repaired before any cap is built:

- `remove_duplicate_faces` — removes triangles present twice (often two copies wound in opposite directions, a zero-thickness flap).
- `remove_small_flaps` — removes small patches (≤ 20 faces) that are only glued on the surface by a non-manifold edge.
- `remove_small_open_fragments` — removes the small isolated parts that are open (≤ 1000 faces): pieces of scan debris that would otherwise be closed as tiny flat parts, possibly wound inward (seen as blue spots on the cap).
- `split_non_manifold_edges` — where two sheets of surface meet along an edge shared by more than two faces, the faces are paired by angle around the edge and the vertices are duplicated so that each sheet becomes manifold. No geometry is moved or removed. Vertices on a boundary are not split, so that two openings touching at a vertex keep two separate caps.
- `make_orientation_consistent` — propagates a consistent winding across manifold edges only (VTK's own propagation also crosses non-manifold edges and can flip whole regions), keeping the majority winding of each patch.
- `orient_outward` — flips the whole mesh if its signed volume is negative.

**3. Extract the boundary loops**

`extract_boundary_loops` walks the boundary edge by edge. Where two openings share a vertex, the loop is cut into simple loops. A non-manifold edge can cut the boundary of an opening into open chains: they are joined end to end through the non-manifold edges linking their ends (`_join_open_chains`), which rebuilds the opening; only a chain that cannot be joined is closed between its two ends (closing every chain on itself added an edge of up to 10 cm across the opening).

**4. Build one cap per loop**

- The loop is ordered **against the mesh winding** (`_orient_loop_against_mesh`), so that the cap is oriented consistently with the mesh by construction.
- A plane is fitted to the loop by **SVD**. If the loop projects onto it as a **simple polygon**, a **planar cap** is built. A projected loop that crosses itself only at folds of at most 10 % of its vertices (at least 20; often a micro-fold of three vertices) is first straightened (`untangle_projected_loop`): the vertices of each fold are aligned on its chord, in the plane. When a fold larger than 20 vertices had to be straightened, the planar cap is kept only if the wedge of volume it adds (between the cap and a flat fan on the loop) is at most 5 % of the brain volume (`MAX_WEDGE_FRACTION`); otherwise the opening gets a curved cap, because a plane at the top of a deeply hollowed opening would add volume that does not exist.
  1. The plane is moved to the highest point of the loop, **on the outer side of the mesh** (given by the normals of the faces along the boundary). The sign of the SVD normal is arbitrary: without this, the plane could land inside the brain and the cap would cut through the mesh.
  2. The loop is projected onto the plane and a regular grid of seed points is kept inside an inward offset of the polygon.
  3. The polygon is triangulated with **Triangle** (constrained Delaunay): every loop edge is kept, triangles outside the polygon are removed, and no point is added on the loop.
  4. A **side band** connects the original 3D loop to its projection.
- Otherwise (the opening is really folded, or the wedge guard rejected the planar cap), a **curved cap** is built (`make_curved_cap`) and a `WARNING` is printed:
  1. The loop is mapped onto a unit disk by arc length, seeds are placed inside the polygon, and the disk is triangulated (Qhull).
  2. Loop vertices keep their exact position; interior vertices are placed by **harmonic interpolation** (Laplace equation), which gives a smooth membrane spanning the loop.

**5. Assemble**

- Every cap starts with its loop vertices, in loop order. Caps are attached to the mesh **by vertex index** (`_attach_caps`), never by merging coincident points, which would join again the vertices duplicated in step 2 (a loop may even go through two coincident copies of a vertex).

**6. Final repair passes**

On the capped mesh, up to three passes fix what step 2 had to leave:

- `split_non_manifold_edges` again: the caps are attached, so the vertices that were on a boundary can now be split safely.
- `drop_extra_faces_on_non_manifold_edges`: some non-manifold edges cannot be split (the faces around them reconnect around both vertices: a small fold or pocket of the scan). Only the two faces that best continue the surface are kept.
- The tiny holes this opens are capped (`_make_repair_cap`): the regular cap, or a fan around the hole centroid (`make_fan_cap`) when the regular cap would link two loop vertices already linked in the mesh.

**7. Clean the closed parts**

- `remove_inner_and_far_parts`: the parts floating **inside the brain** (scan debris, whose volume was subtracted or counted twice) and the parts **far from it** (blobs, more than 5 % of the brain size away, about 10 mm) are removed. Small fragments close to the outer surface are kept.
- `orient_parts_outward`: every remaining part is oriented outward (not only the mesh as a whole); flat parts, which have no inside, are left as they are.

**8. Check**

- Normals are computed without letting VTK reorder faces.
- The result is **watertight** when it has no boundary edge and no non-manifold edge; only then is the volume computed and printed.

### Run

python close_opening_scripts/close_planar_hole.py \
 -i brain_data/sub-02_epo-01_ref-01_mesh.ply \
 -o brain_data/closed_solid/output.ply \
 --meshFilter 1e-5

The script prints `watertight=True  volume=...` or `watertight=False  volume=N/A`.

---

# 🗂️ Batch Processing of All Specimens (`batch_close_all.py`)

Closes every epoch of every specimen downloaded in `brain_data/`, and summarises the results in a CSV file.

### Input

The specimen folders as unzipped from BraDiPho:

```text
brain_data/<specimen>_hem-<L|R>_epo-all_dissection/bradipho_data/<specimen>/dissection/*_dissection.ply
```

### Run

```bash
python batch_close_all.py
```

Options:

- `--data` — folder containing the specimen folders (default: `brain_data`)
- `--out` — output folder (default: `brain_data/output`)
- `--workers` — number of epochs processed in parallel (default: 4; each worker needs about 2 GB of RAM)
- `--meshFilter` — short edge collapse tolerance (default: `1e-5`)
- `--overwrite` — process again the epochs already done

### Output

```text
brain_data/output/
├── results.csv                              # One line per epoch
├── spc-01/
│   ├── spc-01_hem-R_epo-01_closed.ply       # Closed mesh of each epoch
│   └── ...
└── ...
```

`results.csv` columns: `specimen`, `hemisphere`, `epoch`, `watertight`, `volume` (empty when not watertight), `curved_caps` (number of openings closed with a curved cap), `seconds`, `input`, `output`, `error`.

Each epoch goes through exactly the same code as the command line script. The CSV is written after every epoch, and epochs already in it are skipped, so an interrupted run can simply be started again. All 130 epochs take about 30 to 45 minutes with 4 workers. `brain_data/output/` is ignored by git.

`batch-extraction.sh` is the older per-epoch script for spc-02, kept for debugging. Its input paths (`brain_data/spc-02/dissection/`) follow an older folder layout and must be adapted before use.

---

# 📊 Results on BraDiPho

All 130 epochs of the 12 dissected specimens available on BraDiPho were closed with `--meshFilter 1e-5` (closing of 2026-11-04, `brain_data/output_v2/`):

- **130/130 epochs are watertight** and get a volume.
- **11 epochs** keep at least one curved cap (7 of them from spc-07): their opening is really folded, or the wedge guard rejected the planar cap.
- The volumes differ by **0.36 %** on average (3.9 % at most) from [MeshFix](https://github.com/pyvista/pymeshfix) (Attene 2010), an independent repair tool, and by 0.53 % on average (3.7 % at most) from a flat fan closing of the same openings.
- **The limit is the acquisition, not the closing.** A dissection only removes tissue, yet 15 of the 104 changes between consecutive epochs show a volume increase (up to +15.3 %), and all three closings find the same 15. In most of them, the scanned edge on the unphotographed face stops a few millimetres further out, and each millimetre changes the volume by 2 to 4 %.

The details (tables per specimen and per epoch, visual checks, experiments, causes of the increases, suggestions for the acquisition) are in the report, [`report/rapport.pdf`](report/rapport.pdf) (in French), and in the ISMRM 2027 abstract, [`abstract/abstract.pdf`](abstract/abstract.pdf).

### The "b" epochs

The meaning of the "b" epochs (e.g. `epo-07` and `epo-07b`) is not documented in the downloaded data. Visually, an epoch and its "b" variant are very similar: they could be two versions of the same mesh. In some cases one could replace the other:

| Specimen | Candidate replacement |
|---|---|
| spc-10 | epo-07b could replace epo-07, and epo-10b could replace epo-10 |
| spc-12 | epo-09 could replace epo-09b |

Until their meaning is known, the "b" epochs should not be mixed with the main sequence when comparing volumes across epochs.

---

# 🧪 Experiments (`experiments/`)

Two versions of a larger straightening of the folds were tested in separate files, before option B was integrated into `close_planar_hole.py` (2026-11-04):

- **Option A** (`close_planar_hole_option_a.py`): folds of up to 10 % of the loop vertices (at least 20) are straightened, so more openings get a planar cap.
- **Option B** (`close_planar_hole_option_b.py`): as option A, but a planar cap that needed a fold larger than 20 vertices to be straightened is kept only if the wedge of volume it adds is at most 5 % of the brain volume.

```bash
python experiments/compare_options.py [EPOCH ...]
```

It closes each epoch with the current script, option A and option B, exports the closed meshes with the caps in red to `brain_data/verification/options/option_a/` and `option_b/`, and writes `comparison.csv`. Without arguments, it uses the 12 epochs that still had a defect at the second visual check. Option A was rejected because it adds 5.7 to 11 % of volume on 4 deeply hollowed openings (section 6.4 of the report).

---

# 📝 ISMRM 2027 Abstract (`abstract/`)

*Automatic mesh closure and limits of volume measurement in brain dissection photogrammetry*: the pipeline above, its validation on the 130 BraDiPho epochs, and the limit found on volume measurement (the moving cut face).

```bash
cd abstract
pdflatex abstract.tex            # compile
python scripts/count_words.py    # body ≤ 750 words, impact ≤ 40, synopsis ≤ 100
```

`\todo{...}` notes in `abstract.tex` mark what remains to be checked.

### Diagnostic scripts (`abstract/scripts/`)

They check the volume changes between epochs and write their results to `abstract/diagnostics/` (summary: `abstract/diagnostics/volume_increases.md`). They were run on the closing of 2026-10-24 (`brain_data/output/`), before option B was integrated.

| Script | Role |
|---|---|
| `diagnose_volume_increases.py` | Shape, openings, cap wedges, ICP and volume outside the previous epoch, for each increase and control |
| `cap_plane_offset.py` | Angle and offset of the main cap between two epochs, and the slab it represents |
| `classify_increases.py` | Assigns a cause to each increase (`volume_increases.csv`) |
| `closing_uncertainty.py` | Wedge of the caps against a flat fan, for all 130 epochs |
| `compare_meshfix.py`, `meshfix_increases.py` | Closes all epochs with MeshFix (resumable) and lists the increases |
| `change_uncertainty.py` | Spread of each change between the three closings |
| `fig1_concept.py`, `fig2_volume_vs_epoch.py`, `render_figures.py`, `preview_figure.py` | Figures of the abstract |
| `count_words.py` | Word count of the abstract against the ECHO limits |

The scripts read the batch output (`brain_data/output/results.csv`), so `batch_close_all.py` must be run first. `compare_meshfix.py` needs `pymeshfix`.

---

# 🧰 Utilities (`utils/`)

### Scalar transfer (`copy_colors.py`)

Transfers the **vertex colors** of the open mesh (a texture is first baked into vertex colors) to the closed mesh, using **KD-Tree nearest-neighbor mapping**: cap vertices take the color of the nearest point of the original surface.

```bash
python utils/copy_colors.py [-s SOURCE] [-t TARGET] [-o OUTPUT]
```

Defaults: `brain_data/sub-02_epo-01_ref-01_mesh.ply` → `brain_data/closed_solid/output.ply` → `brain_data/closed_solid/output_scalar_fields.ply`.

### Volume (`compute_volume.py`)

Prints the signed and absolute volume of a closed mesh (divergence theorem, in double precision).

```bash
python utils/compute_volume.py [-i brain_data/closed_solid/output.ply]
```

### Disconnected parts (`find_and_split_volumes.py`)

Counts the disconnected parts of a mesh and exports each one as `mesh_body_XXX.ply`, with its number of points, cells and volume.

```bash
python utils/find_and_split_volumes.py -i INPUT.ply -o OUTPUT_DIR
```

---

# 🧪 Debug Outputs

When using `--debug`, the script exports, for each loop (`loop1/`, `loop2/`, ...):

- the boundary loop
- the projected loop and the inward-offset polygon
- grid seeds and filtered seeds
- the planar triangulation, or the curved cap (`debug_curved_cap.ply`)

and, for the whole mesh, the filtered mesh (`--meshFilter`) and the remaining open edges.

These outputs help inspect and validate each internal step.

---

# 📘 Examples

### Example 1 — Generate caps only

python close_opening_scripts/close_planar_hole.py \
 -i brain_data/sub-02_epo-01_ref-01_mesh.ply \
 -o brain_data/closed_solid/caps_only.ply \
 --capsOnly

### Example 2 — Transfer curvature/thickness fields

python utils/copy_colors.py \
 -s brain_data/sub-02_epo-01_ref-01_mesh.ply \
 -t brain_data/closed_solid/output.ply \
 -o brain_data/closed_solid/output_scalar_fields.ply

---

# ⚠️ Limitations / Known Issues

### 🔹 1. Warped openings get a curved cap

The planar cap needs the opening to project onto its best-fit plane as a simple (non self-intersecting) polygon. When it does not, the opening is closed with a curved (harmonic) cap instead and a `WARNING` is printed. Such a cap is not flat, which slightly changes how the closed volume is defined at that opening.

The planar cap is placed on the outer side of the opening, at its highest point; it therefore adds a small wedge of volume (typically under 1 %, up to ~3 % on very warped openings).

### 🔹 2. Input defects are repaired locally

Small flaps, small open fragments, the extra faces of non-manifold edges that cannot be split, and the parts floating inside the brain or far from it are removed; the holes this opens are capped. The output is therefore not strictly the input surface plus caps.

### 🔹 3. Duplicated vertices in the output

Non-manifold edges are repaired by duplicating vertices at the same position. The output must not be cleaned with point merging (e.g. `clean()` with default options), or the repaired sheets would be joined again.

### 🔹 4. Sensitive to boundary noise

Meshes with extremely short or irregular edges should be pre-filtered using `--meshFilter`.

### 🔹 5. Processing time

The repair passes are written in Python: a BraDiPho epoch takes from a few seconds to about 6 minutes (median under a minute).

### 🔹 6. Scalar transfer uses nearest-neighbor

This may smooth or blur sharp scalar variations.

### 🔹 7. Large meshes increase debug output size

The triangulation and debug exports scale with mesh size.

### 🔹 8. The volume depends on where the scan stops

The caps close the surface where the scanned mesh ends. On BraDiPho, this edge moves by a few millimetres between epochs on the unphotographed face, and each millimetre changes the volume by 2 to 4 % (see [Results on BraDiPho](#-results-on-bradipho)). Volume changes between epochs smaller than this are not reliable, whatever the closing method.

---

# 🛠️ Development

### Tests

```bash
python -m unittest tests.test_close_planar_hole -v
```

The tests cover the side band winding, the input repairs, boundary loop extraction (pinched boundaries), loop orientation, planar, curved and fan caps for every combination of mesh winding and loop order, the side of the cap plane, and regressions found on BraDiPho meshes.

### Code style

The code follows PEP 8 and documents every module and function with a [numpydoc](https://numpydoc.readthedocs.io/en/latest/format.html) docstring (PEP 257). The rules are set in `ruff.toml`:

```bash
pip install ruff
ruff check .
```

Command line options keep their original names (`--meshFilter`, `--capsOnly`, `--seedStepFactor`, `--seedDecimator`) for compatibility.

### Layout of `close_planar_hole.py`

| Section | Content |
|---|---|
| Debug exports | `_save`, `_save_lines`, `_save_points` |
| Mesh helpers | edge incidence, manifold patches, signed area and volume; `_get_bool_attr_or_method` (not used at the moment) |
| Input repair | `collapse_short_edges`, `remove_duplicate_faces`, `remove_small_flaps`, `remove_small_open_fragments`, `split_non_manifold_edges`, `drop_extra_faces_on_non_manifold_edges`, `make_orientation_consistent`, `orient_outward`, `repair_input_mesh` |
| Boundary loops | `extract_boundary_loops`, `_join_open_chains`, loop orientation, outward direction |
| Planar cap | plane fit and placement, `untangle_projected_loop`, seeding, `triangulate_planar_cap`, `create_side_band`, `make_cap`; `keep_seeds_far_from_loop` (not used at the moment) |
| Curved and fan caps | `make_curved_cap`, `make_fan_cap`, repair caps |
| Fragments of the closed mesh | `remove_inner_and_far_parts`, `orient_parts_outward`, `clean_closed_parts` |
| Hole-closing pipeline | `_attach_caps`, final repair passes, `create_caps`, `close_mesh_holes` |
| Command line | `build_argparser`, `main` |

Functions marked *not used at the moment* are kept for possible later use; their docstring explains why they are not called (see the `Notes` section).

---

# 👤 Author

Developed by **Guillaume Choquette**
Université de Sherbrooke — **SCIL** Internship Project (2025, continued in 2026)
