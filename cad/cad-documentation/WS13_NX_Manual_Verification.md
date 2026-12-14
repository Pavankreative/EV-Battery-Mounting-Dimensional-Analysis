# WS-13 | NX Student verification record

**Revision 0.1 · 12 December 2026 · PENDING OPERATOR EXECUTION**

**Current status:** This file is an operator procedure, not a completed NX measurement record. Human-selected NX measurements have not been entered. Native import, face/entity selection and measurement evidence remain pending until an operator runs the checks in Siemens NX and saves the results.

Use a new verification directory for each import. Keep the source STEP, the two native imports, and the WS-11 and WS-12 records separate. Record the NX edition and build, operator, date, import log, file SHA-256, load status, part units, assembly transform and displayed precision in a copy of `nx_verification/operator_template.csv`. Use millimetres. Blank cells are pending. Retain the original numerical output and screenshots. The numbers below are CAD targets for comparison.

## 1. Establish identity before selecting faces

From the extracted WS13 folder in Windows CMD run the following.

```bat
certutil -hashfile "parametric_cad\Round\WS13_Round_Assembly.step" SHA256
certutil -hashfile "parametric_cad\E\WS13_E_Assembly.step" SHA256
```

Compare each digest to its entry in WS13_SHA256SUMS.txt. Use Round for A, B, C2 and D. They share the same ideal geometry. Their controls differ in the design register. Use E for the proposal. Log discrepancies and suspend that comparison until the correct import is identified.

1. Open each STEP assembly separately. Select assembly structure and solids in the STEP translator where offered. Record any healing, sewing, repositioning, scaling or import warning. Save translated work parts under distinct roots to prevent component name reuse.
2. Fully load child parts. Set the top assembly as work and display part. Expand ASM, C-FR and C-XM. Expect 13 nodes including the root, 3 group nodes and 10 solid occurrences. Confirm T-TR, B-1, B-2, B-3, C-RL, C-RR, C-P1, C-P2, C-XM-R and C-XM-F. Import suffixes can vary.
3. Run Examine Geometry or the available solid validity tool on all ten bodies. Save the diagnostic log. Confirm the model spans 420 × 288 × 28 mm with limits X ±210, Y ±144 and Z −16 to +12. Inspect the absolute assembly coordinate system. Record an axis triad and three reference checks. P1 is at (−150, −55), P2 at (+150, −55), and S3 at (+160, 0) on Z = 0. X points forward, Y left and Z up. Map any nonidentity import transform before measuring.
4. Compare component transforms with verification/geometry/<configuration>/frames.csv. Confirm the P1 to P2 spacing of 300 mm and B3 vector (310,55,0) from P1. In the nominal model the seats define the support plane, P1 fixes the in-plane reference and P2 defines transverse clocking. STEP carries placements. Record whether native mates exist separately.

## 2. Collect B3, locator and assembly evidence

Use Analysis → Measure or command search. Select Entire Assembly scope. Set the object filter to a single face, curve or point for each intended pick. Use Free for a cylinder radius or a point coordinate. Use two object sets in Pairs of Objects for two-point results. With a reference object, set the first object as reference and use the same assembly direction on each repeat. Enable distance, coordinates, projected components or angle in the results filter as appropriate. Record the returned quantity and unit. An orange selection alone has no reading. Use Apply to capture a result where available. Clear both selection sets, then reselect. OK closes or accepts the dialog according to the installed build. Avoid persistent measurement features in the source.

- Hide B-3 and section through Z = 4. Select the tray contour. At Y = 0 record the two X intersections. Compare Round 155.50 and 164.50 with E 155.23 and 164.77. At X = 160 both have Y intersections −4.50 and +4.50. E has two R4.50 ends centered at X = 159.73 and 160.27. Confirm 0.54 mm between cap centres, opposing straight boundaries parallel to X and a full 8 mm cut. Use the midpoint of both cap centres as the feature origin.
- Hide the tray in turn. Verify the C-XM-F receiver proxy Ø9.00 and the B-3 shank Ø8.00. Confirm common centre (160,0), axes parallel Z and the 8 mm pierced overlap. The nominal radial minimum is 0.50 mm. E has 0.77 mm axial-in-plan clearance on either X end. An unrestricted body minimum can return intended underhead contact at zero.
- Check all three bolts, seat-plane contacts and underhead footprints in isolated views. Record S3 face intersection area when available. Compare Round 316.515460 and E 311.655460 mm². Head proxy patches are 137.444679 and 132.584679 mm² respectively. These figures describe projected geometric overlap only.
- Verify Ø10 pins, Ø10.20 P1, 14.00 × 10.20 P2 along X and working engagement 6 mm. Inspect bolt access, vertical entry and exit in a disposable assembly copy with bolts suppressed. Check Z lifts 16, 8, 6 and 0 mm. Restore by reopening. These discrete checks supplement the continuous numerical sweep.
- Run assembly clearance/interference analysis where available. Check 45 unordered pairs against verification/geometry/<configuration>/pairs.csv. Separate the 11 intended touches from positive-volume overlap. Save all reported conflicts and tool accuracy. If a tool is unavailable, record that limitation with a screenshot and flag the item for review.

## 3. Repeat the eight station checks on each model

Work in model coordinates. Use fixed-X sections and exact intersections or point coordinates. Create any construction objects in a disposable copy. Retain at least six decimals when the interface permits and record the actual display setting. Use rear X = −180, front X = +180, left s = +1, right s = −1. Select the T-TR edge and inner C-RL wall on the left, or the T-TR edge and inner C-RR wall on the right.

- Gap at Z = 4. Pick tray edge first, inner rail wall second. Compute s × (Ywall − Yedge). The nominal result is 2.000000 mm.
- Flush at the same X. At Y = 136s record rail top Z first. At Y = 126s record tray top Z second. Compute Ztray − Zrail. Positive is proud. Nominal flush is 0.000000 mm. Both probes must intersect the intended lands.
- Clear selections and repeat in the same orientation, then reopen the file and repeat once more. Preserve all three results, frame, entity IDs, coordinate pairs and any discrepancy. Use the displayed resolution when comparing rounded numbers. Investigate mismatches against the imported solid, units and point choices before acceptance.
- Save a tree/triad screenshot, STEP import and diagnostic logs, section with picked entities and numerical result for every reading, and the interference listing. Use filenames of the form E_GAP-RL_R1.png. Record source and evidence hashes. If exact intersections are unavailable, record PENDING and cross-reference the numerical CAD result separately.

## 4. Review boundary

Return a copy of the filled CSV, import logs, model identity and screenshots for reconciliation. Do not mark the NX workstream complete from the STEP geometry checks alone. The operator must identify the measured entities in NX and retain the displayed numerical results and screenshots. Manual nominal checks provide import and selection evidence. The all-pose guarantee comes from the analytical model. Gauge R&R, capability, structural validation and drawing release each require their own evidence.

