# AutoDock-GPU on the fixed 7OJH control

**Failed the strict top-one threshold of 2 Å.** Topotecan (A:TTC702) had a receptor-frame heavy-atom RMSD of 3.716 Å at rank 1 (run 5, AD4 score −9.24 kcal/mol). The closest pose was rank 9 at 3.553 Å. Zero of nine run winners passed. Eight fell in one AutoDock-GPU cluster and one in a second. The nine outputs include near duplicates. The minimum uses the reference and cannot select a pose prospectively.

This single-seed retrospective check reuses the rigid ABCG2 dimer, ligand PDBQT prepared from independent coordinates and known 24 Å box of the [original control](../README.md). AutoGrid4 used 64 intervals per axis at 0.375 Å and the deposited heavy-atom centroid rounded to 0.001 Å. Nine Lamarckian genetic algorithm runs used seed 1729, ADADELTA, disabled heuristics and disabled AutoStop. With a target of 2,500,000 evaluations and a limit of 42,000 generations, the DLG reported 2,509,029 evaluations and 150 generations. The budgets differ from Vina and GNINA. The score serves only to rank this run. [Reference orientation ambiguity](../../../docs/DOCKING.md) remains unresolved.

## Local reproduction

Use the original WSL docking environment at `~/.cache/adclens/dock` (Meeko 0.9.0 and RDKit 2026.09.3) and existing `reports/cadd/control2` inputs. The runner checks the exact input hashes. The local tool directory `~/.cache/adclens/adgpu` contains these files.

| File | Source | SHA-256 |
|---|---|---|
| adgpu | [AutoDock-GPU v1.6 Linux x64 CUDA12 128wi](https://github.com/forlilab/AutoDock-GPU/releases/tag/v1.6), executable | 04870ff6cf3451f97540748fa2d20f2b261c9b30bc312ecfc6adb09246dbb276 |
| usr/bin/autogrid4 | Ubuntu 22.04 autogrid 4.2.6-9, extracted with dpkg-deb | 91621b89d13410efde31aed2a0934b15837172ef167d783bec0b3a94d384dc72 |
| libcudart.so.12 | nvidia/cuda:12.9.0-cudnn-runtime-ubuntu24.04 | 381c0faae2678098eb2aef376ff04ef7129d86e28d0cc0fd2c83d4b6d75c0098 |
| libcurand.so.10 | same local image | ab8c07338fa663c018b16df5b3f3878c84aaae98bda930e9e8bad340427b0faa |

From the repository root, `bash research/cadd/adgpu/run.sh` regenerates maps and replaces outputs under `reports/cadd/adgpu`. The recorded run used these steps in stages. AutoGrid took 54.11 s. The CUDA log identified the NVIDIA GeForce RTX 2070 SUPER, reported 1.328 s for docking and 2.272 s for the entire AutoDock-GPU job. Peak memory was not measured.

[Meeko](https://github.com/forlilab/Meeko) exports all DLG runs to `raw.sdf`. The evaluator restores the XML energy order (retaining XML order for rounded ties), verifies each set of 31 heavy-atom coordinates against the DLG, then invokes the existing `redock.score` on `poses.sdf` and the deposited `observed.sdf`. The engine's internal reference RMSD uses the starting ligand and is unsuitable for this comparison. See `pose.json` for the full rank sequence. Recorded `poses.sdf` SHA-256 was `41874f6cc0da008a4b2b9eeff8bd0dcaa955421183849dec759a932cee462339`. GPU reruns may vary.
