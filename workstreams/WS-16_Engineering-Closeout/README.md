# WS-16 · Final engineering closeout

**Closed with engineering limitations · 14 December 2026.** Retain Alternative E for development. A reachable 0.140 mm original B3 clearance fails the 0.200 mm requirement. E raises the conditional B3 lower bound to 0.254503 mm. B2 limits the set to 0.221388 mm. The drawing authority, metrology team and joint design owner still have release decisions.

[Closeout report](../../docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx) · [Completion matrix](../README.md) · [Engineering index](../../MASTER_ENGINEERING_INDEX.md) · [Release notes](../../RELEASE_NOTES.md) · [Verification manifest](../../WS16_VERIFICATION_MANIFEST.csv) · [Execution evidence](../../verification/reproducibility/WS16_checks.json)

## Source control

The audit started from public main at [acfbcd9](https://github.com/Pavankreative/EV-Battery-Mounting-Dimensional-Analysis/commit/acfbcd957ffa0d5e090a825eefcd2fd3a042da93). That tree contained 272 paths and WS-01 through WS-14. The release uses a clean checkout and verified project archives. The Windows project volume was outside the execution environment. The issued STEP is the reproducible WS-12 reference. The operator reported a separate 196,006-byte rebuild with SHA-256 `1e9948e416f231e56ac1bd3e07ba6b0b2a67273ede94e01ef9d516ab986491d1`. The local rebuild and manual selection history require separate evidence.

The [published record](../../verification/README.md) preserves the earlier dispositions. WS-03 and WS-09 controls remain proposals. WS-10 verifies the capability analysis framework with zero qualified production observations. WS-12 remains partially verified. WS-13 supplies the conditional decision. WS-15 adds numerical cross-checks in two distinct populations. Dated statements about repository access in frozen records refer to their own issue date.

## Native 3DCS and Siemens NX review

The vendor dates 3DCS Variation Analyst 8.0.0.2 to February 2024. The NX table lists the 8.0.0.0 row for NX 9–12 and 1953, with crosses for 2412 and 2512. It first shows 2412 in the 8.1.0.1–8.2.1.0 row and 2512 in the 8.2.2.0 row. It gives no explicit 8.0.0.2 row. A “2026” label alone leaves both the exact NX continuous release and Student Edition compatibility unresolved. Software presence, add-in loading and solver entitlement require evidence on the host. [DCS release record](https://community.3dcs.com/help_manual/whatsnewinthisrelease_8002.htm) · [DCS NX compatibility and constraint guidance](https://community.3dcs.com/help_manual/nx-general-information.htm) · [NX 2512 release entry](https://community.3dcs.com/help_manual/whatsnewin_8220.htm)

The Linux replay host exposed neither a licensed native session nor the Windows volume. The native run count is zero. The available solver is the archived Python implementation, with AP242 inspection through CadQuery and Open CASCADE. The application discovery utility and GEO files in the [primary package](../../archive/WS15_Reproducibility.zip) support a future licensed comparison.

| Gate | Required evidence or acceptance comparison |
|---|---|
| Host | Record actual NX build and edition, exact add-in build, vendor support for the pair, active entitlement and successful load. Retain the native file and reopen it |
| Import | Use one configuration at a time. Check 10 solids, 420 × 288 × 28 mm, +X front, +Y left and +Z up. Match the cradle and tray points to the exchange map |
| Kinematics | Fix six cradle solids. Seat at S1–S3. Use P1 XY and P2 transverse references for centring. Suppress duplicate driving constraints on a study copy. Release centring equalities when assessing feasible float. Bolt envelopes are inspection entities |
| Controls | Recover 2.000 mm gap, 0.000 mm flush, 0.500 mm nominal bolt reserve and 0.100 mm transverse guide play. At the adverse X case compare 0.140 / 0.348 / 0.410 mm for original / A / E using each design’s prescribed input |
| Simulation | Verify 123 bounded marginals, shared factors, common trial IDs and the pose policy. Compare matched vectors and raw signed outputs. Save settings, model, build log, failures, exports and residuals before asserting parity |

## Decision boundary

Qualify the 7 µm transfer assumption, actual locator profiles, contact and bolt guidance. The 9.54 × 9.00 mm relief reduces ideal head contact area by 4.86 mm². Bearing stress, fatigue, preload, thermal distortion, coating and durability remain open. The engineering authority must approve the governing standard, inspection controls and drawing. Hardware validation needs traceable repeated measurements, measurement-system analysis and representative process data. The 110 unresolved historical identities remain recorded. [Open evidence](../WS-15_Independent-3D-Variation/WS15_Limitations.csv) · [Qualification register](../../registers/project-management/WS14_Open_Items_and_Qualification_Register.xlsx)
