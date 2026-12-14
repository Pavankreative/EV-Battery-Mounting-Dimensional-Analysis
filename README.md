# EV battery mounting assembly: dimensional analysis

This project studies a removable battery tray located by pins and seated on three supports. The main question is whether the tray can reach a seated position while retaining **at least 0.200 mm radial clearance at every bolt, across all reachable seated poses**.

The original round B3 opening has a reachable case with **0.140 mm** clearance. Alternative E extends the opening along the X direction. Under the stated profile, registration and fastener assumptions, its conditional B3 lower bound is **0.254503 mm**. B2 becomes the governing location at **0.221388 mm**.

![Nominal ten-solid tray and cradle in the seated position, with B3 at the front](visualizations/assembly/isometric.png)

[WS-16 closeout](docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx) · [Engineering index](MASTER_ENGINEERING_INDEX.md) · [Release notes](RELEASE_NOTES.md) · [Verification manifest](WS16_VERIFICATION_MANIFEST.csv)

[WS-14 summary](docs/executive-summary/WS14_Executive_Summary.pdf) · [WS-14 report](docs/final-engineering-report/WS14_Final_Engineering_Project_Report.pdf) · [Interactive 3D model](visualizations/interactive/assembly.html) · [E assembly STEP](cad/assemblies/E/WS13_E_Assembly.step) · [Reproduce the study](docs/methodology/README.md)

**Scope — completed with engineering limitations.** This independent computational study uses a hypothetical tolerance envelope and synthetic populations. The clearance bounds depend on profile containment, registration and fastener assumptions. Physical qualification and drawing release remain open.

![Exploded STEP assembly showing the load path from bolt envelopes through the tray to the support beams](animations/assembly-exploded/assembly-exploded.gif)

*Exploded view of the ten nominal solids. Separation is illustrative. For the controlled vertical motion see [tray entry](animations/insertion-motion/insertion-motion.gif).*

## 1. Project overview

A removable 400 × 260 mm tray sits between fixed rails with a 264 mm opening. At the centred nominal pose a Ø8 shank has 0.50 mm radial clearance in a Ø9 hole. The pins also allow the seated tray to move. A receiver and bore can each satisfy their individual position assumptions and still lose too much clearance once the tray shifts.

The work is organized into **16 workstreams**. It starts with the interface definition and tolerance contributors, then develops worst-case and statistical models, investigates the B3 failure mechanism, compares design changes and checks the resulting CAD geometry. [Workstream guide](workstreams/README.md)

## 2. Engineering objectives

| Function | Study requirement | How it is checked |
|---|---|---|
| F1 · Installation | At least one feasible downward path to three seats | Check both guides over their engagement and the swept tray against the fixed structure |
| F2 · Bolt access | ≥0.200 mm radial clearance throughout all three passages | Minimize clearance through flange depth over every reachable seated pose |
| F3 · Side gap | 1.00–3.00 mm at four sections | Project wall-to-edge separation along the side direction |
| F4 · Flush | −0.50 to +0.50 mm at four sections | Subtract the rail-land elevation from the tray-land elevation |

F2–F4 apply to the **same assembly and common pose**. The limits above are study requirements. Release limits require a drawing decision.

## 3. Assembly architecture

Global +X points forward, +Y to vehicle left and +Z upward. Three non-collinear supports define a 28,800 mm² triangle. P1 limits X and Y translation. P2, 300 mm from P1, uses the straight flanks of an X-directed slot to limit yaw. The ideal centred rank rises from three to five to six. At a seated pose inside the guide clearances, two planar translations and yaw can still vary.

![Seat triangle with the two opposed guide features in the cradle](visualizations/datum-architecture/features.png)

The Ø10 pins have 0.10 mm nominal radial play at P1 and 0.10 mm lateral play at P2. The 14.00 × 10.20 mm slot permits ±2.00 mm of axial travel at zero lateral offset. Its rounded ends couple those allowances. A second round hole would also constrain locator pitch. Bolt shanks and rail walls can introduce unintended contacts if clearance runs out.

[Locating sequence](animations/locator-constraints/locator-constraints.gif) · [Dimensioned tray](visualizations/assembly/dimensions.png) · [Feature and interface register](registers/dimensional/WS02_Architecture_Registers.xlsx)

## 4. GD&T and datum strategy

| Constraint | Cradle A–B–C | Tray D–E–F |
|---|---|---|
| Height, roll, pitch | A · three seat targets | D · three underside targets |
| In-plane translation | B · installed P1 barrel | E · round locator bore |
| Yaw | C · P2 transverse centre relative to B | F · P2 straight-flank median plane |

The architecture links **57 features, 29 interfaces and 189 contributors** through 576 interface inputs. WS-03 proposes 35 control provisions and 12 inspection methods. Six notation questions and seven open items require review. ASME Y14.5 and ISO GPS remain separate routes. Datum E names the locator feature. Alternative E names a design. [Datum and control register](registers/gdt/WS03_GDT_Registers.xlsx)

## 5. 1D tolerance stack-up

WS-04 records 501 signed sensitivities and 96 symbolic bounds. For flush, a plane through the three effective support heights gives the local tray displacement. At the front probes the sum of absolute weights is **2.4625**, versus **1.4625** at the rear. Differential support errors can therefore have more influence at the front. A common rise still transfers one-for-one.

![Signed flush response to support height at four probes](visualizations/tolerance-stack-up/weights.png)

[Extracted signed terms](analysis/tolerance-stack-up/flush_weights.csv) · [Stack-up workbook](registers/tolerance/WS04_Dimensional_Stackup_Registers.xlsx)

## 6. Multidimensional worst-case analysis

The hypothetical DTE-01 envelope has 123 primitive deviations. Three seated contacts fix the out-of-plane pose. The remaining translations and yaw must satisfy both locators. A single reachable counterexample disproves an all-pose requirement. Proving a pass requires a bound covering the full feasible domain.

At B3, receiver X = −0.135 mm and bore X = +0.135 mm consume 0.270 mm. A further +0.090 mm tray shift leaves 0.010 mm at P1 and 0.100 mm laterally at P2. The round-hole clearance falls to **0.500 − 0.270 − 0.090 = 0.140 mm**. This witness establishes failure without claiming the exact global minimum. [Common-pose records](analysis/worst-case/WS05_Common_Pose_Results.csv)

## 7. Statistical tolerance analysis

STS-01 assigns 75 truncated normal, 26 uniform and 22 beta marginals. Shared setup, part and hardware effects link deviations. The primary Monte Carlo run used seed `20261203`. WS-08 retained the same 10,000 identities, bounded continuous yaw and searched feasible interval endpoints for adverse poses.

| Synthetic study | Pass | Fail | Unresolved | Fixed-sample pass interval |
|---|---:|---:|---:|---:|
| WS-07 | 7,412 | 83 | 2,505 | 74.12–99.17% |
| WS-08 | 9,701 | 189 | 110 | 97.01–98.11% |

![Pass, fail and unresolved counts before and after continuous-yaw refinement](visualizations/statistical-analysis/classification.png)

The interval spans confirmed passes through all possible passes. WS-07 separately reports a 95% sampling envelope of 73.25–99.34%. The changed counts reflect improved classification of the same synthetic pairs. **Production yield remains unknown.** [Trial crosswalk](data/synthetic/classification_transitions.csv) · [Model schedule](data/synthetic/STS_Parameter_Schedule.csv)

## 8. B3 root-cause investigation

Across the 2,505 initially open cases, removing signed local X mismatch improved the median adverse upper clearance estimate by 0.094016 mm. This matched calculation isolates a geometric mechanism. Identifying a machining or fixture cause requires paired measurements.

![B3 clearance consumed by the same receiver offset and tray motion in two opening profiles](visualizations/root-cause/b3.png)

[Animated X section](animations/tolerance-variation/tolerance-variation.gif) · [Matched diagnostic](analysis/monte-carlo/sensitivity.csv) · [Relative-location budget](analysis/root-cause/relative_location_budget.csv)

## 9. Functional tolerance allocation

All five candidates use the same conditional calculation with **7 µm of assumed transfer consumption**. Values for A, B and C2 are diameters of independent position zones. D requires pair control. E uses the legacy rectangular location envelope and a guaranteed inner profile.

| Design | Receiver / tray provision (mm) | B3 lower bound (mm) | B3 margin (µm) |
|---|---|---:|---:|
| A · WS-09 round candidate | Ø0.062 / Ø0.062 | 0.204614 | 4.614 |
| B | Ø0.042 / Ø0.084 | 0.203614 | 3.614 |
| C2 | Ø0.084 / Ø0.042 | 0.203614 | 3.614 |
| D | Matched radial contrast ≤0.063 | 0.203503 | 3.503 |
| **E** | **X-directed 9.54 × 9.00 opening** | **0.254503** | **54.503** |

At 12 µm of transfer consumption, A falls to 0.199614 mm and E retains 0.249503 mm. This sensitivity is one reason to qualify datum transfer. [Calculation and assumptions](docs/methodology/README.md) · [Allocation workbook](registers/gdt/WS13_GDT_and_Tolerance_Allocation.xlsx)

## 10. CAD development

CadQuery and Open CASCADE generate two rails, two crossmembers with seats, two pins, a tray and three simplified bolt envelopes. The 420 × 288 × 28 mm AP242 assemblies each have 13 tree nodes and ten solids. Reimport checks cover all 45 body pairs per assembly and a separate 16 mm vertical approach with bolts suppressed.

[Interactive assembly](visualizations/interactive/assembly.html) · [Round STEP](cad/assemblies/Round/WS13_Round_Assembly.step) · [E STEP](cad/assemblies/E/WS13_E_Assembly.step) · [Exploded plate](visualizations/assembly/exploded.png) · [Side view](visualizations/assembly/side.png)

Open `visualizations/interactive/assembly.html` from a clone or save the raw HTML and open it locally. Drag to rotate, Shift-drag to pan and scroll to zoom. Choose **Inspect B3**, then switch between Round and E. The display uses meshes derived from the component STEPs. [CAD sources and scope](cad/README.md)

## 11. Gap and flush analysis

At X = −180 and +180 mm on both sides, gap uses the signed lateral separation at Z = 4 mm. Flush compares tray and rail heights at |Y| = 126 and 136 mm. Three extraction methods on the issued STEP agree at **2.000000 mm gap and 0.000000 mm flush** at each section. The separate Windows rebuild has operator-reported agreement. Native NX selection and physical metrology remain open.

[Station plan](visualizations/gap-flush/top.png) · [Eight results](visualizations/gap-flush/nominals.png) · [24 issued extraction rows](analysis/gap-flush/extractions.csv) · [Windows evidence class](analysis/gap-flush/rebuilt_reported.csv)

## 12. Design improvement — Alternative E

E adds 0.270 mm of half-run along X. The straight portion absorbs the maximum combined X mismatch while the width stays 9.00 mm. The 8 mm flange loses 38.88 mm³ of material. Nominal bolt-head bearing area falls by 3.536%. Local stress, clamp load and durability require further analysis.

![Round and E profiles shown at the same scale](animations/alternative-e/alternative-e.gif)

The design decision maximized the conditional B3 floor after common checks. E now leaves **21.388 µm of system margin** at B2. The selected-pose comparison still favoured A in 1,155 of 10,000 pairs. A remains the circular fallback.

![Conditional bounds for the five alternatives and B2 in E](visualizations/design-comparison/floors.png)

[Decision register](analysis/design-improvement/decision.csv) · [Design study](workstreams/WS-13_Design-Improvement/WS13_Design_Improvement_Report.docx)

### What the independent WS-15 checks added

The seven-pose screen found **34 failing pose evaluations on 20 distinct original assemblies** out of 10,000. Checking the centred pose alone found zero. A and E each had zero detected failures in this screen. Each assembly contributes once to its design count. The all-pose design argument comes from the conditional bounds in section 9.

A separate Rev02 implementation verified 1,024 selected poses per design. Both analyses use seed `20261213`. They draw the shared and individual errors in different orders. The two populations have different SHA-256 identities. All 40 matched gap and flush stack-up fields agreed within 10⁻¹² mm.

[WS-15 study](workstreams/WS-15_Independent-3D-Variation/README.md) · [Interactive distributions](visualizations/interactive/WS15_Dashboard.html) · [Calculation workbook](registers/tolerance/WS15_Analysis.xlsx) · [WS-16 check record](verification/reproducibility/WS16_checks.json)

## 13. Verification and reproducibility

The frozen [WS-14 package](archive/WS14_Reproducibility.zip) contains 224 entries including its manifest. The replay checks its SHA-256, CRC and 223 payload hashes before reconciling the numerical and Office records. The full run also rebuilds both design configurations and compares their numerical exports.

```bash
git clone https://github.com/Pavankreative/EV-Battery-Mounting-Dimensional-Analysis.git
cd EV-Battery-Mounting-Dimensional-Analysis
python -m pip install -r requirements.txt
python -B tests/verification/check.py
python -B tests/verification/replay.py
python -B tests/verification/replay.py --full
python -B tests/verification/ws16.py --full
```

Use Python 3.12 in an isolated environment. The last command regenerates WS-15, audits the complementary Rev02 numerical run and checks the matched sensitivity panels. The original WS-07–10 campaign verifiers require the [external archives](archive/README.md). [Setup and extraction](docs/methodology/README.md) · [Source inventory](registers/project-management/WS14_Source_Inventory.xlsx) · [Checksums](verification/checksums/SHA256SUMS.txt) · [Full replay receipt](verification/reproducibility/publication-full.json) · [Verification reports](verification/verification-reports/)

## 14. Engineering limitations and qualification

WS-14 consolidated 27 inherited issues into 18 actions. Open engineering work includes transfer qualification, fastener guidance, engagement equivalence, actual B3 profile containment, support and structural behaviour, thermal service, manual Designcenter/NX checks, physical metrology, Gauge R&R and drawing approval. The **110 unresolved original assemblies** retain their initial evidence status through the design comparison.

WS-10 registered 216 characteristics with zero qualified production observations. Cp, Cpk, Pp, Ppk and supplier capability remain unestablished. [Qualification register](registers/project-management/WS14_Open_Items_and_Qualification_Register.xlsx) · [Unresolved cases](analysis/design-improvement/prior_unresolved.csv) · [Evidence limits](docs/engineering-limitations/README.md)

The Python solver implements the seated geometry and conditional searches. CAD checks use neutral AP242 STEP and Open CASCADE. Native 3DCS/NX execution and the exact host pairing remain open. [Host compatibility and verification scope](workstreams/WS-16_Engineering-Closeout/README.md)

## 15. Repository navigation

| Review task | Start here |
|---|---|
| Read the project in order | [16 workstreams](workstreams/README.md) · [WS-14 tracker](registers/project-management/WS14_Master_Project_Tracker.xlsx) |
| Review the design decision | [Reports](docs/) · [Registers](registers/) · [Analysis](analysis/) |
| Inspect geometry and motion | [CAD](cad/) · [Figures](visualizations/) · [Animations](animations/) |
| Inspect the evidence chain | [Data dictionary](data/data-dictionary/README.md) · [Source mapping](verification/evidence-index/source-to-repository.csv) · [Archive policy](archive/README.md) |
| Inspect the implementation | [Source](src/) · [Tests](tests/) · [Verification](verification/) |

## 16. Methods and tools used

The work uses mechanical design, GD&T, signed tolerance stack-ups, constrained 3D geometry, worst-case bounds and Monte Carlo simulation. Python scripts connect the tolerance models to CAD generation, geometry checks and the project records. The repository contains the inputs, source code, generated outputs and verification instructions used in the study.

## 17. Scope and limitations

This is a computational engineering study based on parametric CAD, analytical geometry, numerical tolerance models and synthetic statistical populations. It does not report physical validation. Datum-transfer qualification, metrology, Gauge R&R, structural and service qualification, manufacturing capability and engineering drawing approval remain outstanding.

**AI-use note:** AI tools assisted with parts of the coding, analysis workflow and documentation. The repository links the methods, inputs, source files and verification records. Responsibility for the engineering decisions and published claims rests with the project author.

### References and acknowledgements

The [engineering index](MASTER_ENGINEERING_INDEX.md) connects the stage reports, model inputs and original verifiers. The study uses NumPy and SciPy for computation, CadQuery and Open CASCADE for solid geometry, and openpyxl and python-docx for technical records. The independent portfolio has no implied vehicle manufacturer or software vendor endorsement. See [citation](CITATION.cff), [rights and attribution](LICENSE), [DCS release notes](https://community.3dcs.com/help_manual/whatsnewinthisrelease_8002.htm) and the [NX support table](https://community.3dcs.com/help_manual/nx-general-information.htm).
