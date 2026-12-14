# Verification record

The historical study was frozen before repository publication. Git status in dated receipts refers to that environment. This distribution preserves the original archive bytes. Use the repository history for later changes.

| Control | Evidence |
|---|---|
| WS-13 and WS-14 recovery | [24 matched objects](evidence-index/recovered.csv), including sidecars, registers and reports |
| Source identification | [Selected standalone files](evidence-index/selected-originals.csv) and [546 canonical references](evidence-index/members.csv) |
| Public provenance | [Source-to-path mapping](evidence-index/source-to-repository.csv) and [SHA-256 list](checksums/SHA256SUMS.txt) |
| Original engineering closure | [Frozen verification report](verification-reports/WS14_Verification_Report.pdf) and [issue receipt](reproducibility/WS14_Closure_Verification_Receipt.json) |
| Independent publication replay | [Fresh isolated run](reproducibility/publication-full.json) and [commands](../docs/methodology/README.md) |
| Historical WS-07–10 scope | [Campaign evidence](reproducibility/WS07/verification.json), [refinement](reproducibility/WS08/verification.json), [allocation](reproducibility/WS09/verification.json), [framework](reproducibility/WS10/verification.json) |

The clean replay matched 24 regenerated CAD exports and 15 numerical exports to WS-13, exercised ten regression tests, and checked 50,000 design brackets and 160,000 station values. Five WS-14 registers contain 16 sheets and 19 checked formula cells. The 110 historical unresolved cases are preserved in the public crosswalk and in both analytical subsets.

Every published payload is included in the SHA-256 list. The list excludes its own digest. The mapping leaves its own hash and the checksum-list hash empty to avoid circular references. Git binds both to the tree. Paths beginning M followed by three digits resolve via the canonical ledger. Source copies retain their original timestamps within the sealed archives. Generated documentation and mesh displays are publication aids.

For the historical CAD and capability boundaries see [open evidence](../docs/engineering-limitations/README.md).

## Final digital closeout

The [WS-16 execution record](reproducibility/WS16_checks.json) covers WS-01 through WS-15, including the historical external verifier runs. The [file manifest](../WS16_VERIFICATION_MANIFEST.csv) identifies the check applicable to each path. Inspection copies have byte integrity and source mapping. Tests use the complete dependency layouts. The [primary WS-15 list](evidence-index/WS15_SHA256SUMS.txt) refers to the extracted study root.

Run [the WS-16 comparison](../tests/verification/ws16.py) with `--full` for new outputs. Two implementations share geometric inputs and a statistical law, so their agreement tests implementation consistency. The common input assumptions require independent physical evidence.
