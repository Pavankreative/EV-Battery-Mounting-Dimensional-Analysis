# WS-15 · Independent three-dimensional variation

**Completed with engineering limitations.** The same round opening that passes at the centred pose can lose its 0.200 mm reserve under seated float. The primary seven-pose study detects that loss on 20 of 10,000 synthetic assemblies. E meets the conditional B3 bound, and B2 governs the resulting bolt set.

[Technical report](WS15_Engineering_Report.docx) · [Workbook](../../registers/tolerance/WS15_Analysis.xlsx) · [Dashboard](../../visualizations/interactive/WS15_Dashboard.html) · [Open evidence](WS15_Limitations.csv) · [Run the checks](../../docs/methodology/README.md)

## How to interpret the counts

| Comparison | Identity and pose rule | What the evidence establishes |
|---|---|---|
| WS-08 historical | Seed 20261203, original 10,000 pairs | 9,701 universal passes, 189 reachable failures, 110 unresolved |
| Issue 1.0 historical replay | Same input digests, one archived witness per pair | Reproduced the 189 failures. A passing pose on each of the 110 open identities leaves their universal status open |
| Issue 1.0 fresh screen | Seed 20261213, 10,000 new draws, 7 common prescribed poses | Original 20 assemblies with ≥1 failure, A 0, E 0. The 34 failing evaluations include repeated identities |
| Rev02 reduced calculation | Seed 20261213, different ordering of latent random numbers, 10,000 input vectors | Linear station and nominal-section approximation for screening |
| Rev02 nonlinear calculation | First 1,024 Rev02 inputs, P1 anchored at z = 0 with zero yaw | All three designs passed the selected-point tests. A separate grid on 16 inputs retained 208 of 432 candidate poses |

The primary sampler draws the shared and individual deviations in one row per assembly. Rev02 draws the entire shared matrix first and then the individual matrix. Their serialized 10,000 × 123 float64 input hashes differ. Compare their common deterministic inputs and stack-up equations. Pooling trials, pairing row numbers across implementations, or treating the seven probes as equally probable assembly states would change the estimand.

At the matched 256 × 96 partition, the primary independent lower bound for E differs from WS-13 by −3.44 × 10⁻⁸ mm due to the guide-motion enclosure. Both round to 0.254503 mm. The Rev02 partition replay invokes the historical code. The 0.140 mm original failure is a constructed counterexample. A restricted planar search, the WS-05 search and the full-domain sufficient enclosure have different domains.

## Engineering interpretation

- With a 7 µm transfer allowance, A gives 0.204614 mm at B3. E extends the circular profile 0.270 mm each way along X, retains 9.00 mm width and leaves 0.221388 mm at the governing B2. The model assumes working-depth profile containment and a rigid, guided shank.
- The fixed 2,505-pair historical challenge set gave a median change of +0.094016 mm on cancelling local X contrast. Re-evaluating its 20,040 panel poses gave +0.094014 mm using recomputed upper endpoints. The fresh population at each original assembly’s most adverse tested pose gave +0.046480 mm. The sample selection and optimization differ.
- The synthetic T-SIDE-FL form ordinate has a ±0.420 mm support and contributes approximately 98.1% of the first-order signed variance allocation for the front-left gap. This sensitivity follows from the study assumptions. A factory-cause attribution needs paired measurements.
- The dashboard reads local embedded data. Open the HTML from the checkout. Select any of 13 channels, drag to rotate, change separation and use reset. The STEP files control geometric decisions.

## Source and replay

Use the [unchanged primary issue](../../archive/WS15_Reproducibility.zip) with its [digest](../../archive/WS15_Reproducibility.zip.sha256). After extraction the root is `WS15_3D_Dimensional_Variation`. `dv/` contains geometry, stack-up, statistics, CAD and verification routines. `exchange/` provides Round and E geometry, GEO point decks and the proposed commercial-model mapping. `results/` contains station values, bounds, STEP witnesses, 10,000 trial rows and diagnostics. `verification/paired/` contains the historical challenge set comparison.

The [Rev02 companion](../../archive/WS15_Rev02_companion.zip) supplies `framework/`, `config/`, original checkpoint inputs, selected numerical outputs, its test suite and methodology. [The integrated verifier](../../tests/verification/ws16.py) restores its common WS-14 anchor from the repository and recreates the omitted raw matrix and reduced screening table. [Archive scope](../../archive/README.md) · [Final closeout](../WS-16_Engineering-Closeout/README.md)
