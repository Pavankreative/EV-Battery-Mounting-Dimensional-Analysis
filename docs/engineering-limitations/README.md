# Engineering items still requiring evidence

The [WS-14 qualification register](../../registers/project-management/WS14_Open_Items_and_Qualification_Register.xlsx) groups 27 inherited issues into 18 actions. At the time of issue, eight actions were pending, six were unestablished and four were deferred.

| Action | Evidence needed |
|---|---|
| Q01–Q02 | Governing drawing system, licensed notation review, physical simulator design and bounded transfer |
| Q03–Q06 | Paired B3 data, thread and fastener guidance, entry equivalence, containment and limits on excess removal |
| Q07–Q09 | Seat and clamp contact, boundary conditions, loads, structure, material and thermal service |
| Q10–Q11 | Original Windows bytes and identity receipt, native Designcenter/NX import, coordinate checks and human-selected entities |
| Q12 | Resolve 110 crossing brackets with additional certified bounds or reachable witnesses |
| Q13–Q15 | Qualified physical metrology, uncertainty, Gauge R&R, representative production data and stable process evidence |
| Q16–Q17 | Matched-pair service rules for D and authorized drawing release |
| Q18 | Repository publication, deferred at issue. The subsequent commit history tracks this publication independently. |

The 196,003-byte issued WS-11 STEP and the reported 196,006-byte Windows rebuild have distinct identities. The reported SHA-256 for the latter is `1e9948e416f231e56ac1bd3e07ba6b0b2a67273ede94e01ef9d516ab986491d1`. The three CAD algorithms use the same geometric inputs. Their agreement checks the extraction methods; it does not establish physical repeatability or measurement uncertainty. Those require qualified observations.

The WS-13 matched panels each passed under their own alternative assumptions. They preserve the 110 original labels. Cp, Cpk, Pp, Ppk and production yield remain unavailable. [Historical subset](../../analysis/root-cause/unresolved_110_analysis.csv) · [Capability eligibility](../../analysis/process-capability/capability_eligibility.csv)
