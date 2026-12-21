# 7OJH retrospective pose recovery

Does a single predefined docking configuration recover the deposited topotecan pose in the ABCG2 turnover-1 structure? **No.** Neither engine met the top-ranked heavy-atom RMSD criterion of less than 2 Å. This is a diagnostic control for experimental structure processing. It does not validate docking for prioritizing ADC components.

| Method | Poses returned | Top-ranked RMSD (Å) | Minimum RMSD (Å) | Poses below 2 Å |
|---|---:|---:|---:|---:|
| AutoDock Vina 1.2.7 | 9 | 7.152 | 3.474 | 0 |
| GNINA 1.3.3, CNN rescoring | 9 | 7.981 | 3.888 | 0 |

Both runs returned the same nine per-pose errors for each engine on this host. These are repeats of the same random seed. The minimum is an oracle diagnostic using the deposited pose. GNINA ran its own docking search with CNN rescoring. It did not rescore the nine outputs from the Python Vina run.

## Inputs and assumptions

- [7OJH](https://www.rcsb.org/structure/7OJH) is a 3.10 Å cryo-EM model. Use the deposited mmCIF and site A, residue TTC 702. The local RCSB and CCD paths and SHA-256 pins are in [redock.py](redock.py). Obtain [coordinates](https://files.rcsb.org/download/7OJH.cif), [TTC definition](https://files.rcsb.org/ligands/download/TTC.cif) and [ideal coordinates](https://files.rcsb.org/ligands/download/TTC_ideal.sdf) separately. Revisions require review.
- Read the first model, map 31 heavy atoms by component dictionary order and atom names, check element order and bond lengths and use the deposited centroid to define a 24 Å cube. Remove other ligands, waters and alternate conformers for the rigid protein input. This simplified preparation discards cofactors and does not explore protonation, membrane or conformational uncertainty.
- Use independent ideal coordinates for the initial ligand. Some SDF records have a 2D header and nonzero Z coordinates. RDKit interpreted them as 3D. Verify isomeric heavy-atom graph equality and evaluate the poses in the receptor frame with [RDKit CalcRMS](https://www.rdkit.org/docs/source/rdkit.Chem.rdMolAlign.html). Allow symmetry-equivalent mappings without superimposing ligands. A test checks a 5 Å translation with reversed atom order. A second rejects enantiomer mismatch.
- Each engine uses two CPU threads, seed 1729, exhaustiveness 4 and up to nine modes. The [GNINA executable](https://github.com/gnina/gnina/releases/tag/v1.3.3) was the CUDA 12.8 build. The dynamic runtime must be visible to the loader. The center uses the reference, so this cannot assess blind site identification. One structure and one fixed protocol cannot identify the cause of failure or quantify binding, transport or resistance.

## Reproduction

In Linux with Python 3.11 and uv, install [Meeko](https://meeko.readthedocs.io/), [Vina](https://autodock-vina.readthedocs.io/) and the other research dependencies separately. Make the GNINA executable available on PATH. SHA-256 of the tested gnina.cuda12.8.static binary was `3340c1f49cd3c7c84d8699182a1c6af13c7fa2a22448d1204640446106f72172`.

```bash
P="$HOME/.cache/adclens"
uv venv --python 3.11 "$P/dock"
uv pip install --python "$P/dock/bin/python" vina==1.2.7 meeko==0.9.0 gemmi==0.7.5 rdkit==2026.9.3 scipy
export PATH="$P/dock/bin:$P/bin:$PATH" OPENBLAS_NUM_THREADS=1
(cd research/cadd && python -m unittest -q)
python research/cadd/redock.py reports/cadd/new-control
```

Use a fresh output directory. Require a successful exit and both engine entries in pose.json. A partial file can remain when the second engine fails. Keep derived coordinates out of Git.

## Independent X-ray controls

We repeated the same site-informed Vina and GNINA searches on two classic X-ray complexes with different proteins and ligands from 7OJH. Each search returned nine poses. The primary criterion remains rank-one, symmetry-aware heavy-atom RMSD below 2 Å in the receptor frame.

| Assembly and ligand | Engine | Rank 1 (Å) | Minimum (Å) | Below 2 Å |
|---|---|---:|---:|---:|
| [1STP](https://www.rcsb.org/structure/1STP), biotin | Vina | 0.673 | 0.673 | 1/9 |
| 1STP | GNINA | 0.671 | 0.671 | 2/9 |
| [3PTB](https://www.rcsb.org/structure/3PTB), benzamidine | Vina | 0.393 | 0.377 | 2/9 |
| 3PTB | GNINA | 0.402 | 0.399 | 3/9 |

The tetramer of 1STP was retained with single-letter chain aliases. We used the chain A site only. For 3PTB, calcium and solvent were removed. Neutral CCD forms were used as supplied without pH-dependent corrections. The benzamidine SDF includes an explicit imine hydrogen, so all hydrogens are removed before heavy-atom graph checks. The SDF reader flagged 2D headers with nonzero Z coordinates and treated them as 3D. A preliminary inspection excluded [1ABE](https://www.rcsb.org/structure/1ABE) before docking because of two half-occupancy sugar forms. No coordinate was selected on the basis of a predicted pose.

These are software controls with two independent structures. The small soluble complexes do not establish transfer to membrane transporters. Prior exposure of the GNINA scoring model is unknown. Do not treat returned poses or engines as independent complexes. AutoDock-GPU and DiffDock-L were not repeated here.

Use the Linux environment above. Make the corresponding CUDA 12 and cuDNN 9 libraries visible to the dynamic loader. Check `ldd "$(command -v gnina.cuda12.8.static)"` for missing dependencies. The first attempts exposed an output path error, the explicit hydrogen mismatch and missing shared libraries. After correction, both searches were repeated from the beginning in new directories. Preserve the complete pose.json from each successful pair.

```bash
set -e
d=data/external/controls
mkdir -p "$d"
for id in 1STP 3PTB; do
  curl -fsSL "https://files.rcsb.org/download/$id-assembly1.cif" -o "$d/$id.cif"
done
for id in BTN BEN; do
  curl -fsSL "https://files.rcsb.org/ligands/download/$id.cif" -o "$d/$id.cif"
  curl -fsSL "https://files.rcsb.org/ligands/download/${id}_ideal.sdf" -o "$d/$id.sdf"
done
for id in 1STP 3PTB; do
  python research/cadd/controls.py "$id" "reports/cadd/$id-replay"
done
```
