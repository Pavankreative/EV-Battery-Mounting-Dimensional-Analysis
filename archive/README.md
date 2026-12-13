# Sealed archives and external dependencies

| Archive | Bytes | Role |
|---|---:|---|
| [WS-14](WS14_Reproducibility.zip) · [SHA-256](WS14_Reproducibility.zip.sha256) | 10,664,423 | Project closure with 224 entries, expanded WS-13, nested WS-11 and WS-12, selected earlier records |
| [WS-13](predecessor-packages/WS13_Reproducibility.zip) · [SHA-256](predecessor-packages/WS13_Reproducibility.zip.sha256) | 4,913,107 | Original standalone 135-entry design package, required for the independent outer digest |

Extract each into its own new directory. The [replay wrapper](../tests/verification/replay.py) uses only WS-14 and runs WS-13 from its preserved internal layout. [Tested instructions](../docs/methodology/README.md)

The [predecessor index](../verification/evidence-index/archives.csv) identifies the separate WS-10 chain by digest. The 143,378,196-byte WS-10, 141,782,944-byte WS-09 and 126,327,002-byte WS-08 packages exceed the [ordinary GitHub file limit](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github). Those originals remain external. The 57,202,475-byte WS-08 workbook is indexed as M087. The public crosswalk contains all original trial IDs and classifications. This layout avoids nesting the same large payloads or requiring LFS.

For the extensive historical source audit, obtain the exact WS-10 root and retain the original WS-11 and WS-12 packages inside WS-14. Use the archive README for the additional source-audit route. The 546-row [ledger](../verification/evidence-index/members.csv) includes 411 references directly resolvable inside the frozen closure, including repeats. The public repository adds selected separately recovered originals. [Archive audit](archive-index/technical-archives.csv)

The original WS-02 report cites the WS-01 record using a historical workspace link. The [public WS-01 report](../workstreams/WS-01_Problem-Definition/WS01_EV_Battery_Tray_Problem_Definition.docx) provides the same study reference. Historical statements about repository access describe their issue dates.
