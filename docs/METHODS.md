# Methods and model card

## What a score means

The development endpoint is the supplied 10 nM class in one pinned workbook. The [ADCNet methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC12107246/) describe a 100 nM primary threshold, heterogeneous assay types and clinical-status rules. The workbook lacks the individual experimental histories needed to reconstruct its 10 nM column. Development scores cannot be used for treatment selection, dose selection, affinity estimation or expected patient response.

## Exact controls

Define an antibody by the two raw chain strings and chemistry by the two raw component strings. Within antigen and raw drug-to-antibody ratio (DAR) strata, enumerate all pairs of antibodies sharing two different chemical combinations. Reused rows make the resulting rectangles dependent. A mixed-label cell takes precedence over pattern classification. Repeat using numeric DAR and ignoring DAR. Preserve original whitespace for exact diagnostics.

Each row is evaluated once per rule. Remove that row, then remove every row matching **any** forbidden key. Estimate the prior from the remaining labels. Within the identical raw DAR stratum, use two pseudo-observations at the training prior.

$$
p_D = \frac{\sum_{j \in D}y_j+2\bar y_{\rm train}}{|D|+2}.
$$

The length controls replace the stratum by exact lengths of all three protein strings or both component strings and use $p_D$ as their shrinkage target. Neither comparison uses other threshold labels.

## Grouped development experiment

1. Remove whitespace, uppercase antibody chains and require the standard 20 amino acids. Keep all exclusions and source rows. These fields can contain full chains. No assumption of isolated variable domains enters the calculations.
2. Use the smaller normalized Levenshtein similarity of the two corresponding chains. For each chain the similarity is $1-d_{\rm edit}/\max(n_1,n_2)$. For chemistry, average the two role-matched Tanimoto similarities of chiral Morgan fingerprints (radius 2, 2048 bits). Each similarity is intersection size over union size. The parent is RDKit FragmentParent followed by sanitization. Store the full isomeric form and raw string separately.
3. Use connected components at 0.80 for antibody and 0.70 for chemistry. These are operational group definitions. Transitive connectivity can put weakly similar endpoints in the same group. Inspect the group counts at 0.70, 0.80 and 0.90 for sequence and 0.50, 0.70 and 0.85 for chemistry. The extra scaffold diagnostic counts remaining rows after forbidding either matching component scaffold and the antibody group. Treat acyclic components as one category per role.
4. The exact arm groups raw strings. In both arms, sort each axis by descending group size and greedily allocate to five bins, breaking ties deterministically. Evaluate each nonempty intersection of a row and column bin. Training excludes the entire corresponding row and column. This removes more data than exact leave-one-out. Save group membership and all outer IDs before fitting. Inner folds repeat the construction with three bins on the training set. No disjoint calibration set exists.
5. The sequence model uses L2-normalized concatenated chain dipeptide counts. The chemical model uses two normalized bit vectors and calculated MW, TPSA, HBD, HBA, charge, logP and rotatable bonds divided by fixed scales 1000, 200, 10, 20, 5, 10 and 20. Fit default L2 logistic regression with convergence tolerance $10^{-7}$ and a 500-iteration ceiling. A single-class fit returns its empirical prevalence. A separate logistic stack consumes inner out-of-fold (OOF) scores from DAR, sequence and chemistry. There is no parameter sweep.
6. The error ranker fits ridge regression with penalty 1 to the squared errors of the **inner three-model mean**. Its inputs are nearest training distances on each axis, base-score standard deviation and uncertainty of the mean. This is an error proxy for ranking the fixed stack. Its output has no probability interpretation. Compare to stack uncertainty and each single-axis distance. Predictors and ranker never see the outer labels.
7. Size controls draw ten random training sets of equal size from rows outside each test cell for the DAR baseline. A single separate control permutes training labels within antigen strata. Both use seed 1729. These controls diagnose potential artifacts and do not yield a significance test.

### Selection and uncertainty

At coverage $c$, take the lowest-scored $\max(1,\lfloor cN\rfloor)$ rows, breaking ties by record ID. Re-select for every policy with the same fixed predictor. Report the actual count.

$$
R(c)=\frac{1}{|S_c|}\sum_{i\in S_c}(p_i-y_i)^2.
$$

The reported difference is the smallest of three simple risks minus the combined risk. The minimum is a retrospective comparator. A negative value favors a simple policy. Average precision uses the non-interpolated sum of precision over recall increments. Reliability bins are descriptive. Overlapping training sets and one joint connected component preclude a meaningful independent-group bootstrap. Intervals and external performance remain null.

## FabSite

The structure command uses an already prepared biological assembly and a user-declared heavy, light and antigen author-chain triplet. It retains author and label sequence indices, insertion codes, model 1 and coordinate provenance. It uses ATOM rows, removes hydrogens, deuterium, tritium and zero-occupancy atoms, and picks the highest occupancy per atom with alternate ID as tie break. A lysine NZ or cysteine SG distance requires that atom. Missing sequence-scheme positions remain unknown. This parser does not reconstruct an assembly from symmetry operators.

For a residue, use the smallest observed distance to the opposing partner. A pair within 4.5 Å establishes a contact. Repeat at 5 Å. Where none is observed, incomplete standard heavy-atom sets on the scored residue produce a null label. A negative means no observed partner contact under these rules. Missing partner atoms and omitted hetero residues can still hide contacts. Shrake–Rupley SASA uses 100 points per atom and a 1.4 Å probe. The difference is isolated chain minus selected three-chain subcomplex. Other partners, including the second Fab in 6OGE, are excluded. These measurements cannot establish site occupancy.

For the SAbDab2 pilot, require the official antibody–antigen component split to be disjoint. Select in filename order, at most one entry per component, PDB, recorded heavy-chain ID, light-chain ID and antigen-cluster value, with a single protein antigen. Use unique exact sequence correspondence to the archive numbering list. Reject ambiguous mappings. [IMGT regions](https://www.imgt.org/IMGTScientificChart/Numbering/IMGTIGVLsuperfamily.html) use indices 27–38, 56–65 and 105–117. Insertions inherit their integer region.

The position control estimates contact frequency at a chain and IMGT position with five pseudo-observations at the global train frequency. The sequence control adds residue identity with five pseudo-observations at the position estimate. Fit at 4.5 Å. Reuse those scores for the 5 Å sensitivity comparison. Score only known labels at each cutoff. Top-20 recall uses eligible residues per antibody and archive order for ties. This is an antigen-independent baseline on known complexes. No binding classifier, foundation model, fine-tuning or independent external validation is implied.

## Paired laboratory measurements

One row is a matched comparison in an independent experiment. A condition is defined by study, sample including chemical form, protocol, cell background or matrix, and elapsed hours. For cells the key also includes endpoint and ordered control and test IDs. Pairing occurs **within a row**. Duplicate experiment IDs within a condition are rejected. The software cannot verify independence, fit quality, batch identity or concentration basis. Filtered rows are included. Technical replicates need an upstream prespecified summary. Unknown values and inequality bounds are unsupported.

### Cell endpoints

Use fitted, strictly positive concentrations in nM after unit conversion. Let $C_i$ and $T_i$ denote the control and test concentrations in pair $i$. The effect is a geometric mean of within-experiment ratios. The pointwise interval estimates the exponentiated mean log ratio.

$$
z_i=\log_2(T_i/C_i),\qquad \widehat R=2^{\bar z},\qquad
s_z^2=\frac{1}{n-1}\sum_{i=1}^{n}(z_i-\bar z)^2.
$$

$$
\mathrm{CI}_{95\%}=\left[2^{\bar z-t_{0.975,n-1}s_z/\sqrt n},\;2^{\bar z+t_{0.975,n-1}s_z/\sqrt n}\right].
$$

This Student interval assumes independent, identically distributed normal log ratios. It ignores curve-fit uncertainty and any covariance due to shared controls across conditions. No multiplicity adjustment or equivalence margin is applied. For $n<3$ or when the extreme ratios agree to a relative tolerance of $10^{-12}$ we withhold the interval as a reporting choice. Three experiments provide little evidence for checking normality. A direction label concerns the point estimate or the interval relative to 1. Neither establishes biological importance.

As a numerical check, paired ratios 2, 4 and 1 have logs 1, 2 and 0, with sample mean and sample standard deviation both equal to 1. An independent Wolfram evaluation returned 2 and [0.3574621235894744, 11.18999674660295]. Synthetic tests also compare the log-base-2 implementation to a natural-log [SciPy one-sample interval](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_1samp.html) and verify inversion when swapping arms. Separate reference checks cover a Brier value of 0.15625, a shrunken DAR probability of 0.55 and 331 of 414 rows selected.

### DAR retention

For each matched experiment the initial average loading $D_{i,0}$ is positive and the later measurement $D_{i,t}$ is nonnegative. Compute

$$
r_i = \frac{D_{i,t}}{D_{i,0}},\qquad \bar r = \frac{1}{n}\sum_{i=1}^n r_i.
$$

Report $100\bar r$ percent with the minimum and maximum observed percentages. Each independent experiment has the same weight. A ratio of pooled sums would weight higher initial loadings more heavily. No confidence interval, kinetic fit or model of antibody recovery is implied. A measured zero is valid. Censored values require a different analysis. Reports retain ratios above unity and call attention to them.

### Decision on model complexity

The current estimands concern observed contacts, paired responses, retention and error under group exclusion. For contact prediction [Paraplume](https://doi.org/10.1371/journal.pcbi.1013981) motivates evaluating language-model representations against explicit position controls. See the [separate ESM-2 experiment](../research/esm/README.md) for a split confined to the official training partition. The 24 development complexes differ from the 24 evaluation complexes in the CPU experiment. No comparison across these splits estimates an improvement.

Conditional diffusion or flow matching would require a generative endpoint, a defined sample space and a separate validation design. The available paired study summaries do not supply those targets. The current priority is a study-disjoint measurement cohort with consistent endpoints. Only then could a hierarchical model estimate between-study heterogeneity and a separate calibration set support an empirical coverage assessment.
