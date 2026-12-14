# Sealed archives and external dependencies

| Archive | Bytes | Role |
|---|---:|---|
| [WS-15 Issue 1.0](WS15_Reproducibility.zip) · [SHA-256](WS15_Reproducibility.zip.sha256) | 6,069,987 | Exact 144-member primary study, offline dashboard, verifiers, three STEP witnesses and input decks |
| [WS-15 Rev02 companion](WS15_Rev02_companion.zip) | 1,193,385 | WS-16 selection of 135 original files plus the original 200-file digest list. Shares the repository WS-14 anchor |
| [WS-14](WS14_Reproducibility.zip) · [SHA-256](WS14_Reproducibility.zip.sha256) | 10,664,423 | Project closure with 224 entries, expanded WS-13, nested WS-11 and WS-12, selected earlier records |
| [WS-13](predecessor-packages/WS13_Reproducibility.zip) · [SHA-256](predecessor-packages/WS13_Reproducibility.zip.sha256) | 4,913,107 | Original standalone 135-entry design package, required for the independent outer digest |

Extract each into its own new directory. The [replay wrapper](../tests/verification/replay.py) uses only WS-14 and runs WS-13 from its preserved internal layout. [Tested instructions](../docs/methodology/README.md)

The [predecessor index](../verification/evidence-index/archives.csv) identifies the separate WS-10 chain by digest. The 143,378,196-byte WS-10, 141,782,944-byte WS-09 and 126,327,002-byte WS-08 packages exceed the [ordinary GitHub file limit](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github). Those originals remain external. The 57,202,475-byte WS-08 workbook is indexed as M087. The public crosswalk contains all original trial IDs and classifications. This layout avoids nesting the same large payloads or requiring LFS.

For the extensive historical source audit, obtain the exact WS-10 root and retain the original WS-11 and WS-12 packages inside WS-14. Use the archive README for the additional source-audit route. The 546-row [ledger](../verification/evidence-index/members.csv) includes 411 references directly resolvable inside the frozen closure, including repeats. The public repository adds selected separately recovered originals. [Archive audit](archive-index/technical-archives.csv)

The original WS-02 report cites the WS-01 record using a historical workspace link. The [public WS-01 report](../workstreams/WS-01_Problem-Definition/WS01_EV_Battery_Tray_Problem_Definition.docx) provides the same study reference. Historical statements about repository access describe their issue dates.

## Companion recovery

The companion is a curated numerical subset. The original Rev02 ZIP hash, size and CRC result are in [the audit](../verification/reproducibility/WS16_checks.json). The primary issue has its own unchanged ZIP. The companion reuses the existing WS-14 ZIP and omits duplicate CAD outputs, two large regenerated datasets, working logs and the request text. The [replay script](../tests/verification/ws16.py) checks the subset hash, restores the shared anchor in temporary storage and verifies both regenerated datasets against `issued_SHA256SUMS.txt`. That list describes the original input archive, including omitted items. Use the repository ledger for the distributed subset. The original Rev02 interpreter and CAD pins are historical. Run the integrated check with the repository pins.
