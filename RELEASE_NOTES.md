# WS-16 · Final engineering release

**14 December 2026 · Closed with engineering limitations**

The original tray can seat and still leave only **0.140 mm** at B3. The 0.200 mm study requirement applies throughout reachable seated motion. The preferred development profile E gives a conditional B3 floor of **0.254503 mm** and a governing B2 floor of **0.221388 mm**. A remains the circular fallback. [Decision and conditions](docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx)

## Release contents

- The sixteen-workstream [engineering index](MASTER_ENGINEERING_INDEX.md) connects reports, registers, programs, figures, CAD, numerical exports and source archives. The [file manifest](WS16_VERIFICATION_MANIFEST.csv) describes each check and its limits.
- The [primary WS-15 issue](archive/WS15_Reproducibility.zip) retains its original bytes. The [Rev02 companion](archive/WS15_Rev02_companion.zip) adds an independent implementation, original inputs and selected results. It reuses the tracked WS-14 archive. The two large generated input and screening files regenerate on demand.
- The new [WS-16 replay](tests/verification/ws16.py) checks cross-workstream inputs, 40 common stack fields, two conditional enclosures, the matched diagnostic panels and two distinct populations. [Reproduction](docs/methodology/README.md)
- The [dashboard](visualizations/interactive/WS15_Dashboard.html) adds 13 distributions and a manipulable assembly. The original [solid viewer](visualizations/interactive/assembly.html) retains Round and E configurations.

## Verification record

| Scope | Observed result |
|---|---|
| WS-01–06, 11–14 | Clean WS-14 replay passed. The WS-13 rebuild matched 24 CAD and 15 numerical files and passed 10 regression tests |
| WS-07–10 external roots | 19, 22, 21 and 9 verifier groups passed respectively. WS-07 reproduced five exports from 110,000 evaluations. Fresh WS-07–09 verifier receipts matched published bytes |
| Issue 1.0 | 143 hashes, 20 tests, 758 formulas, 34 exact deterministic exports and two exact matched-panel exports |
| Rev02 | 200 original hashes and 16 tests passed. Numerical replay matched 12 of 18 result files exactly. Six CSVs differed at floating-point precision. Maximum length change was 8.88 × 10⁻¹⁶ mm. Classifications agreed |
| Geometry and visualization | The separate companion CAD pass rebuilt and inspected both configurations. Node exercised both embedded programs and verified selection, raster output and reset. Native browser layout remains untested |

The primary seven-probe screen found 34 failing evaluations across 20 original assemblies out of 10,000. A and E had zero detections. The companion used a different draw order with the same seed. Its 1,024 selected points per design passed. The [evidence record](verification/reproducibility/WS16_checks.json) retains both input digests. Direct row matching between these new populations is invalid.

## Release boundary

The historical baseline is [acfbcd9](https://github.com/Pavankreative/EV-Battery-Mounting-Dimensional-Analysis/commit/acfbcd957ffa0d5e090a825eefcd2fd3a042da93). All previously published workstream deliverables remain byte-preserved. The [archive guide](archive/README.md) identifies external source packages, shared inputs and the subset policy. Large original campaigns remain external. No Git LFS dependency is needed for the distributed tree.

The 110 historical unresolved assemblies retain their status. Geometry bounds depend on the assumed 7 µm transfer debit, guide and working-depth containment, rigid contacts and the bolt envelope. Native Siemens NX / 3DCS comparison, physical metrology, Gauge R&R, structural and service qualification, production capability and drawing approval remain open. The [closure guide](workstreams/WS-16_Engineering-Closeout/README.md) describes the evidence needed. The project owner's existing [rights statement](LICENSE) governs reuse.
