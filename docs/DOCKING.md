# Choosing a docking control for ADCLens

**Keep docking outside ADC ranking.** We ran two additional controls on the local GPU. [AutoDock-GPU](../research/cadd/adgpu/README.md) used a known site. [DiffDock-L](../research/cadd/diffdock/README.md) searched the supplied dimer without a site hint. The other six candidates remain untested.

## What failed on 7OJH

The [retrospective control](../research/cadd/README.md) asked whether the highest-ranked pose of topotecan reproduced the deposited coordinates in the ABCG2 turnover-1 homodimer. The 24 Å cube was centered on the deposited ligand. Both searches used a rigid, ligand-stripped receptor, independent starting ligand coordinates, exhaustiveness 4 and seed 1729. GNINA ran its own search with convolutional neural network rescoring.

| Method | Top-ranked heavy-atom RMSD (Å) | Lowest RMSD among returned poses (Å) | Below 2 Å |
|---|---:|---:|---:|
| AutoDock Vina 1.2.7 | 7.152 | 3.474 | 0/9 |
| GNINA 1.3.3 | 7.981 | 3.888 | 0/9 |

RMSD denotes root-mean-square deviation in the receptor frame. Both methods failed the predefined top-ranked criterion of strictly less than 2 Å. Reordering either set of nine could not produce a pass. The saved poses cannot show whether an earlier search step visited and discarded a qualifying pose. Repeating the same seed reproduced the outputs and supplied no estimate of variability across seeds.

**The experimental reference is ambiguous.** The [7OJH coordinate file](https://files.rcsb.org/download/7OJH.cif) used by the [evaluation script](../research/cadd/redock.py) contains one set of 31 heavy-atom coordinates for author chain A, TTC 702. [Yu et al., Fig. 1d](https://www.nature.com/articles/s41467-021-24651-2#Fig1) describe two orientations about 180° apart that fit the turnover-1 density. The polycyclic core lies between Phe439 residues from the two protomers. The reported failures establish disagreement with the deposited orientation. The second orientation has no separate deposited coordinates.

## Orientation sensitivity

We fitted the two chains to each other in both directions in one proper rigid transformation using 569 matched Cα positions per protomer. The exchange fit had an RMS error of 0.375 Å. Applying the transform to the deposited ligand gave a proxy 7.164 Å from the original. No predicted pose entered this transformation. We retained the original rankings and measured heavy-atom RMSD in the receptor frame.

| Method and seed | Poses | Rank 1 vs deposit (Å) | Best vs deposit (Å) | Best vs proxy (Å) |
|---|---:|---:|---:|---:|
| Vina 1729 | 9 | 7.152 | 3.474 | 3.538 |
| GNINA 1729 | 9 | 7.981 | 3.888 | 2.917 |
| AutoDock-GPU 1729 | 9 | 3.716 | 3.553 | 3.760 |
| DiffDock-L 1729 | 10 | 5.626 | 5.626 | 9.622 |
| DiffDock-L 1730 | 10 | 9.647 | 9.647 | 5.063 |

Zero of 47 returned poses fell below 2 Å against either reference. These are repeated samples from **one complex**. The best pose uses hindsight. DiffDock-L emitted numerical warnings in both runs. Its first seed placed the top centroid within 3.16 Å of the deposited centroid, but the closest protein contact was only 1.38 Å, suggesting a clash. Neither blind run supports a clean performance estimate.

The [EMD-12951 map](https://files.wwpdb.org/pub/emdb/structures/EMD-12951/map/emd_12951.map.gz) provided 2,443 voxels within 2 Å of either reference and outside the 2 Å protein exclusion region. We correlated observed density with a sum of atomic-number-weighted Gaussian kernels. At widths of 0.8, 1.0 and 1.3 Å, Pearson correlations were 0.603, 0.590 and 0.544 for the deposit and 0.471, 0.465 and 0.434 for the proxy. Spatial dependence, mask selection and reuse of the experimental map limit interpretation. These descriptive scores cannot determine occupancy or resolve the true second pose.

Save the compressed map as `data/external/emdb/EMD-12951.map.gz`. After the engine runs, execute `python research/cadd/orientations.py` from the repository root with Python 3.11+, Gemmi, SciPy, NumPy and RDKit. Inspect `reports/cadd/orientation/audit.json` for missing methods and hashes. The companion CSV includes both Phe439 distances. Density scores are omitted when every ligand atom lies more than four kernel widths from the mask or the correlation is undefined.

## Eight methods address different questions

| Method | Input and output relevant to this control | Decision |
|---|---|---|
| [AutoDock-GPU](https://pubmed.ncbi.nlm.nih.gov/33403848/) | A prepared ligand and [AutoGrid receptor maps](https://github.com/forlilab/AutoDock-GPU) support an AutoDock4 search using a Lamarckian genetic algorithm and local optimization. | First alternative for the known site. Keep both protomers and match the grid extent. Search, scoring and map preparation all change, so a difference cannot isolate one cause. |
| [Uni-Dock](https://doi.org/10.1021/acs.jctc.2c01145) | GPU-accelerated docking with [Vina, Vinardo or AutoDock4 scoring](https://github.com/dptech-corp/Uni-Dock). | Useful if repeated search becomes the bottleneck. Vina scoring shares assumptions with the baseline. Published throughput gives no estimate of recovery for one ligand. |
| [DiffDock](https://arxiv.org/abs/2210.01776) | The original diffusion model samples ligand translations, rotations and torsions relative to a supplied receptor and ranks poses by confidence. | Retain only for a historical comparison. Pin the original weights and source revision to avoid inadvertently testing DiffDock-L twice. |
| [DiffDock-L](https://arxiv.org/abs/2402.18396) | The [repository default](https://github.com/gcorso/DiffDock) can place a ligand across a supplied protein structure without the reference centroid. | First choice for a separate blind-site control. Report cavity localization and pose accuracy separately. Confidence estimates pose quality and has no established conversion to affinity. |
| [DynamicBind](https://www.nature.com/articles/s41467-024-45461-2) | Generates ligand-specific receptor conformations and ligand poses from a starting structure. The [reference workflow](https://github.com/luwei0917/DynamicBind) includes relaxation. | Reserve for a receptor-flexibility question. Check the dimer interface and turnover state before interpreting ligand RMSD. A predicted conformational change cannot establish a transport trajectory. |
| [Boltz-2](https://github.com/jwohlwend/boltz/blob/main/docs/prediction.md) | Joint complex prediction from molecular inputs, with optional templates, pocket constraints and separate affinity outputs. | Consider for a future complex prediction study. A reference-derived pocket supplies site information. The affinity output cannot substitute for measured cell potency or efflux. |
| [Chai-1](https://github.com/chaidiscovery/chai-lab) | Predicts complex structures from sequences and ligand SMILES, with optional templates and experimental restraints. | Defer. A restrained reconstruction would require a separate comparison, and the local GPU lacks the documented native precision support. |
| [Protenix](https://github.com/bytedance/Protenix) | Predicts biomolecular structures. Template support and training cutoff depend on the [checkpoint](https://github.com/bytedance/Protenix/blob/main/docs/supported_models.md). The repository separately lists the classical Protenix-Dock project. | Defer cofolding. Record the exact version and weight terms. The v2 weights have separate restrictions. |

## Proposed checks before interpreting another result

1. **Review the existing outputs first.** Keep the original RMSD and rank unchanged. Inspect each pose against [EMD-12951](https://www.ebi.ac.uk/emdb/EMD-12951) and both Phe439 contacts. Define any alternate reference independently of the predictions, document how the density supports it and report that comparison separately. An arbitrary 180° rotation is insufficient. Leave this comparison unresolved if the map cannot discriminate the fits.
2. **Preserve the measurement frame.** Check stereochemistry and atom correspondence. Allow chemically equivalent atom permutations without fitting the ligand onto the reference. For moving receptors, predefine the common observed transmembrane backbone atoms and chain mapping, superpose the receptor once and apply that transform to the ligand. Report sensitivity to homodimer chain exchange separately from ligand symmetry. Reject a missing protomer as an input failure.
3. **Check physical plausibility.** Report chemical identity, bond geometry, stereochemistry, internal strain and protein clashes alongside RMSD, using a pinned [PoseBusters](https://pubs.rsc.org/en/content/articlehtml/2024/sc/d3sc04185a) configuration. Preserve the original top-ranked result even if it fails these checks. Distinguish raw and relaxed outputs. Record omitted cofactors, waters, protonation assumptions and the absence of a membrane environment.
4. **Separate sampling from ranking.** Before another run, freeze the inputs, a small common list of distinct seeds, the search budget per method and a cap of nine returned poses per seed. Report top-one recovery, best-of-nine recovery, actual pose counts, failures and elapsed time. The minimum uses the answer key. Seeds measure run variability within this complex. They do not increase the number of independent complexes.
5. **Audit prior exposure.** [7OJH was released on 21 July 2021](https://www.rcsb.org/structure/7OJH), before the documented 30 September 2021 cutoff for `protenix_base_default_v1.0.0`. This permits overlap but does not prove inclusion. Check each checkpoint's training records, homologous pockets, related ligands, templates and sequence database dates. Label unknown exposure explicitly. Keep reference-informed, blind and template-assisted evaluations separate. [7OJI](https://www.rcsb.org/structure/7OJI) can probe state sensitivity within the same study. It cannot establish independent generalization.

## Local feasibility and decision boundary

The reviewed workstation reported an RTX 2070 SUPER with 8 GiB of GPU memory and compute capability 7.5. [NVIDIA's capability table](https://docs.nvidia.com/cuda/cuda-programming-guide/05-appendices/compute-capabilities.html) places native BF16 arithmetic outside the 7.x generation. The [Chai-1 package](https://github.com/chaidiscovery/chai-lab) requires a CUDA GPU with BF16 support. For scale, the [Protenix inference guide](https://github.com/bytedance/Protenix/blob/main/docs/training_inference_instructions.md#inference-cost) reports 18.2 GB peak memory for one 1,000-token, 10,000-atom workload. That benchmark gives no exact memory estimate for 7OJH.

Both additional controls ran on the desktop without paid compute. Their search spaces, pose counts and timing boundaries differ. See the linked engine notes for reproduction details.

Even a successful recovery would support only this structural control. Transport, resistance, ADC cell potency and drug-to-antibody ratio retention each require their own experimental endpoints and independent validation. Keep predicted poses separate from observed structural contacts and the [measurement workflows](../README.md).

## Independent system checks

Both Vina and GNINA recovered the reference at rank one on [1STP and 3PTB](../research/cadd/README.md#independent-x-ray-controls). These checks help distinguish a general coordinate-processing failure from a case-specific problem. They do not explain the 7OJH failure or validate ADC ranking.
