# Engineering project index

**Workstreams WS-01 to WS-16 · 289 tracked paths · 14 December 2026**

[Final report](docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx) · [Release notes](RELEASE_NOTES.md) · [Verification manifest](WS16_VERIFICATION_MANIFEST.csv) · [Checksums](verification/checksums/SHA256SUMS.txt)

## Workstreams

| Stage | Engineering question or method | Main report | Closure status |
|---|---|---|---|
| [WS-01](workstreams/WS-01_Problem-Definition/README.md) | Problem definition | [Report](workstreams/WS-01_Problem-Definition/WS01_EV_Battery_Tray_Problem_Definition.docx) | Verified within stated scope |
| [WS-02](workstreams/WS-02_Dimensional-Architecture/README.md) | Dimensional architecture | [Report](workstreams/WS-02_Dimensional-Architecture/WS02_Dimensional_Architecture.docx) | Verified within stated scope |
| [WS-03](workstreams/WS-03_GDT-Datum-Strategy/README.md) | GD&T and datums | [Report](workstreams/WS-03_GDT-Datum-Strategy/WS03_GDT_Datum_Strategy.docx) | Verified within stated scope |
| [WS-04](workstreams/WS-04_1D-Stack-Up/README.md) | One-dimensional stacks | [Report](workstreams/WS-04_1D-Stack-Up/WS04_1D_Stackup_Analysis.docx) | Verified within stated scope |
| [WS-05](workstreams/WS-05_Multidimensional-Worst-Case/README.md) | Worst case and feasibility | [Report](workstreams/WS-05_Multidimensional-Worst-Case/WS05_Multidimensional_WorstCase_Analysis.docx) | Verified within stated scope |
| [WS-06](workstreams/WS-06_Statistical-Tolerance-Architecture/README.md) | Statistical assumptions | [Report](workstreams/WS-06_Statistical-Tolerance-Architecture/WS06_Statistical_Tolerance_Architecture.docx) | Verified within stated scope |
| [WS-07](workstreams/WS-07_Monte-Carlo-Simulation/README.md) | Monte Carlo | [Report](workstreams/WS-07_Monte-Carlo-Simulation/WS07_Monte_Carlo_Assembly_Reliability_Report.docx) | Verified within stated scope |
| [WS-08](workstreams/WS-08_Continuous-Yaw-Refinement/README.md) | Continuous yaw | [Report](workstreams/WS-08_Continuous-Yaw-Refinement/WS08_B3_Clearance_Bound_Refinement_Report.docx) | Verified within stated scope |
| [WS-09](workstreams/WS-09_B3-Root-Cause-Tolerance-Allocation/README.md) | B3 root cause and allocation | [Report](workstreams/WS-09_B3-Root-Cause-Tolerance-Allocation/WS09_B3_Root_Cause_and_Functional_Tolerance_Allocation_Report.docx) | Verified within stated scope |
| [WS-10](workstreams/WS-10_Process-Capability/README.md) | Capability framework | [Report](workstreams/WS-10_Process-Capability/WS10_Process_Capability_and_Manufacturing_Readiness_Report.docx) | Verified within stated scope |
| [WS-11](workstreams/WS-11_Parametric-CAD/README.md) | Parametric assembly | [Report](workstreams/WS-11_Parametric-CAD/WS11_CAD_Assembly_Report.docx) | Verified within stated scope |
| [WS-12](workstreams/WS-12_Gap-and-Flush/README.md) | Gap and flush | [Report](workstreams/WS-12_Gap-and-Flush/WS12_Formal_Engineering_Closure_Report.docx) | Partial, with limitations |
| [WS-13](workstreams/WS-13_Design-Improvement/README.md) | Design comparison | [Report](workstreams/WS-13_Design-Improvement/WS13_Design_Improvement_Report.docx) | Digital checks completed |
| [WS-14](workstreams/WS-14_Final-Engineering-Closure/README.md) | Frozen project baseline | [Report](docs/final-engineering-report/WS14_Final_Engineering_Project_Report.docx) | Digital checks completed |
| [WS-15](workstreams/WS-15_Independent-3D-Variation/README.md) | Independent 3D variation | [Report](workstreams/WS-15_Independent-3D-Variation/WS15_Engineering_Report.docx) | Computational checks completed |
| [WS-16](workstreams/WS-16_Engineering-Closeout/README.md) | Final closeout | [Report](docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx) | Closed with limitations |

## Where to start

- **Design decision.** Start with the [five-option comparison](analysis/design-improvement/decision.csv), the [input budget](analysis/design-improvement/enclosure.json) and the [B3 profile controls](docs/methodology/README.md).
- **CAD geometry.** Inspect the [Round STEP](cad/assemblies/Round/WS13_Round_Assembly.step) and [E STEP](cad/assemblies/E/WS13_E_Assembly.step). Rotate the [mesh model](visualizations/interactive/assembly.html) and compare the [probe records](analysis/gap-flush/extractions.csv).
- **Statistical model.** Follow the [input schedule](data/synthetic/STS_Parameter_Schedule.csv), [refinement labels](data/synthetic/classification_transitions.csv), [trial crosswalk](data/synthetic/trials.csv), [workbook](registers/tolerance/WS15_Analysis.xlsx) and [fresh dashboard](visualizations/interactive/WS15_Dashboard.html).
- **Reproduction.** Use the [instructions](docs/methodology/README.md), [repository gate](tests/verification/check.py), [closure replay](tests/verification/replay.py), [WS-15 comparison](tests/verification/ws16.py) and [machine record](verification/reproducibility/WS16_checks.json).
- **Source history.** Read the [archive guide](archive/README.md), [source map](verification/evidence-index/source-to-repository.csv) and [original member ledger](verification/evidence-index/members.csv). Executable layouts are preserved inside the packages. The standalone source tree supports inspection.

## Inside the WS-15 packages

| Package | Entry points | Models and evidence |
|---|---|---|
| [Primary issue](archive/WS15_Reproducibility.zip) | `run.py`, `verification/verify.py`, `verification/compare_panels.py`, `verification/check_workbook.py` | `dv/` modules, `exchange/` STEP and GEO, `reference/`, `results/` trial tables and three STEP witnesses, `deliverables/` report and workbook. [All 143 paths](verification/evidence-index/WS15_SHA256SUMS.txt) |
| [Rev02 companion](archive/WS15_Rev02_companion.zip) | `run.py`, `verify_partition.py` and `framework/` with shared WS-14 restored by the wrapper | `config/`, `frozen/WS15_checkpoint01/`, `execution/results/`, `execution/verification/`, `reports/` and the 200-entry original inventory `issued_SHA256SUMS.txt` |

## Repository contents

The sections below list the tracked files by type. The [verification manifest](WS16_VERIFICATION_MANIFEST.csv) lists additions, changes and preserved items against the published parent.

<details>
<summary>Release and attribution · 10</summary>

- [.gitattributes](.gitattributes)
- [.gitignore](.gitignore)
- [CITATION.cff](CITATION.cff)
- [CONTRIBUTING.md](CONTRIBUTING.md)
- [LICENSE](LICENSE)
- [MASTER_ENGINEERING_INDEX.md](MASTER_ENGINEERING_INDEX.md)
- [README.md](README.md)
- [RELEASE_NOTES.md](RELEASE_NOTES.md)
- [WS16_VERIFICATION_MANIFEST.csv](WS16_VERIFICATION_MANIFEST.csv)
- [requirements.txt](requirements.txt)

</details>

<details>
<summary>Engineering reports and methodology · 10</summary>

- [docs/README.md](docs/README.md)
- [docs/engineering-limitations/README.md](docs/engineering-limitations/README.md)
- [docs/executive-summary/WS14_Executive_Summary.docx](docs/executive-summary/WS14_Executive_Summary.docx)
- [docs/executive-summary/WS14_Executive_Summary.pdf](docs/executive-summary/WS14_Executive_Summary.pdf)
- [docs/final-engineering-report/WS14_Final_Engineering_Project_Report.docx](docs/final-engineering-report/WS14_Final_Engineering_Project_Report.docx)
- [docs/final-engineering-report/WS14_Final_Engineering_Project_Report.pdf](docs/final-engineering-report/WS14_Final_Engineering_Project_Report.pdf)
- [docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx](docs/final-engineering-report/WS16_Final_Engineering_Closeout_Report.docx)
- [docs/methodology/README.md](docs/methodology/README.md)
- [docs/project-directory-guide/WS14_Project_Directory_Guide.docx](docs/project-directory-guide/WS14_Project_Directory_Guide.docx)
- [docs/project-directory-guide/WS14_Project_Directory_Guide.pdf](docs/project-directory-guide/WS14_Project_Directory_Guide.pdf)

</details>

<details>
<summary>Stage records · 32</summary>

- [workstreams/README.md](workstreams/README.md)
- [workstreams/WS-01_Problem-Definition/README.md](workstreams/WS-01_Problem-Definition/README.md)
- [workstreams/WS-01_Problem-Definition/WS01_EV_Battery_Tray_Problem_Definition.docx](workstreams/WS-01_Problem-Definition/WS01_EV_Battery_Tray_Problem_Definition.docx)
- [workstreams/WS-02_Dimensional-Architecture/README.md](workstreams/WS-02_Dimensional-Architecture/README.md)
- [workstreams/WS-02_Dimensional-Architecture/WS02_Dimensional_Architecture.docx](workstreams/WS-02_Dimensional-Architecture/WS02_Dimensional_Architecture.docx)
- [workstreams/WS-03_GDT-Datum-Strategy/README.md](workstreams/WS-03_GDT-Datum-Strategy/README.md)
- [workstreams/WS-03_GDT-Datum-Strategy/WS03_GDT_Datum_Strategy.docx](workstreams/WS-03_GDT-Datum-Strategy/WS03_GDT_Datum_Strategy.docx)
- [workstreams/WS-04_1D-Stack-Up/README.md](workstreams/WS-04_1D-Stack-Up/README.md)
- [workstreams/WS-04_1D-Stack-Up/WS04_1D_Stackup_Analysis.docx](workstreams/WS-04_1D-Stack-Up/WS04_1D_Stackup_Analysis.docx)
- [workstreams/WS-05_Multidimensional-Worst-Case/README.md](workstreams/WS-05_Multidimensional-Worst-Case/README.md)
- [workstreams/WS-05_Multidimensional-Worst-Case/WS05_Multidimensional_WorstCase_Analysis.docx](workstreams/WS-05_Multidimensional-Worst-Case/WS05_Multidimensional_WorstCase_Analysis.docx)
- [workstreams/WS-06_Statistical-Tolerance-Architecture/README.md](workstreams/WS-06_Statistical-Tolerance-Architecture/README.md)
- [workstreams/WS-06_Statistical-Tolerance-Architecture/WS06_Statistical_Tolerance_Architecture.docx](workstreams/WS-06_Statistical-Tolerance-Architecture/WS06_Statistical_Tolerance_Architecture.docx)
- [workstreams/WS-07_Monte-Carlo-Simulation/README.md](workstreams/WS-07_Monte-Carlo-Simulation/README.md)
- [workstreams/WS-07_Monte-Carlo-Simulation/WS07_Monte_Carlo_Assembly_Reliability_Report.docx](workstreams/WS-07_Monte-Carlo-Simulation/WS07_Monte_Carlo_Assembly_Reliability_Report.docx)
- [workstreams/WS-08_Continuous-Yaw-Refinement/README.md](workstreams/WS-08_Continuous-Yaw-Refinement/README.md)
- [workstreams/WS-08_Continuous-Yaw-Refinement/WS08_B3_Clearance_Bound_Refinement_Report.docx](workstreams/WS-08_Continuous-Yaw-Refinement/WS08_B3_Clearance_Bound_Refinement_Report.docx)
- [workstreams/WS-09_B3-Root-Cause-Tolerance-Allocation/README.md](workstreams/WS-09_B3-Root-Cause-Tolerance-Allocation/README.md)
- [workstreams/WS-09_B3-Root-Cause-Tolerance-Allocation/WS09_B3_Root_Cause_and_Functional_Tolerance_Allocation_Report.docx](workstreams/WS-09_B3-Root-Cause-Tolerance-Allocation/WS09_B3_Root_Cause_and_Functional_Tolerance_Allocation_Report.docx)
- [workstreams/WS-10_Process-Capability/README.md](workstreams/WS-10_Process-Capability/README.md)
- [workstreams/WS-10_Process-Capability/WS10_Process_Capability_and_Manufacturing_Readiness_Report.docx](workstreams/WS-10_Process-Capability/WS10_Process_Capability_and_Manufacturing_Readiness_Report.docx)
- [workstreams/WS-11_Parametric-CAD/README.md](workstreams/WS-11_Parametric-CAD/README.md)
- [workstreams/WS-11_Parametric-CAD/WS11_CAD_Assembly_Report.docx](workstreams/WS-11_Parametric-CAD/WS11_CAD_Assembly_Report.docx)
- [workstreams/WS-12_Gap-and-Flush/README.md](workstreams/WS-12_Gap-and-Flush/README.md)
- [workstreams/WS-12_Gap-and-Flush/WS12_Formal_Engineering_Closure_Report.docx](workstreams/WS-12_Gap-and-Flush/WS12_Formal_Engineering_Closure_Report.docx)
- [workstreams/WS-13_Design-Improvement/README.md](workstreams/WS-13_Design-Improvement/README.md)
- [workstreams/WS-13_Design-Improvement/WS13_Design_Improvement_Report.docx](workstreams/WS-13_Design-Improvement/WS13_Design_Improvement_Report.docx)
- [workstreams/WS-14_Final-Engineering-Closure/README.md](workstreams/WS-14_Final-Engineering-Closure/README.md)
- [workstreams/WS-15_Independent-3D-Variation/README.md](workstreams/WS-15_Independent-3D-Variation/README.md)
- [workstreams/WS-15_Independent-3D-Variation/WS15_Engineering_Report.docx](workstreams/WS-15_Independent-3D-Variation/WS15_Engineering_Report.docx)
- [workstreams/WS-15_Independent-3D-Variation/WS15_Limitations.csv](workstreams/WS-15_Independent-3D-Variation/WS15_Limitations.csv)
- [workstreams/WS-16_Engineering-Closeout/README.md](workstreams/WS-16_Engineering-Closeout/README.md)

</details>

<details>
<summary>Spreadsheets · 22</summary>

- [registers/dimensional/WS02_Architecture_Registers.xlsx](registers/dimensional/WS02_Architecture_Registers.xlsx)
- [registers/dimensional/WS11_CAD_Registers.xlsx](registers/dimensional/WS11_CAD_Registers.xlsx)
- [registers/dimensional/WS12_Final_Measurement_Register.xlsx](registers/dimensional/WS12_Final_Measurement_Register.xlsx)
- [registers/dimensional/WS13_Design_Alternatives_Register.xlsx](registers/dimensional/WS13_Design_Alternatives_Register.xlsx)
- [registers/dimensional/WS13_Dimensional_Comparison_Register.xlsx](registers/dimensional/WS13_Dimensional_Comparison_Register.xlsx)
- [registers/gdt/WS03_GDT_Registers.xlsx](registers/gdt/WS03_GDT_Registers.xlsx)
- [registers/gdt/WS13_GDT_and_Tolerance_Allocation.xlsx](registers/gdt/WS13_GDT_and_Tolerance_Allocation.xlsx)
- [registers/project-management/WS12_Final_Open_Items_Register.xlsx](registers/project-management/WS12_Final_Open_Items_Register.xlsx)
- [registers/project-management/WS13_Open_Items_Register.xlsx](registers/project-management/WS13_Open_Items_Register.xlsx)
- [registers/project-management/WS13_Source_Inventory.xlsx](registers/project-management/WS13_Source_Inventory.xlsx)
- [registers/project-management/WS14_Final_Deliverables_Register.xlsx](registers/project-management/WS14_Final_Deliverables_Register.xlsx)
- [registers/project-management/WS14_Master_Project_Tracker.xlsx](registers/project-management/WS14_Master_Project_Tracker.xlsx)
- [registers/project-management/WS14_Open_Items_and_Qualification_Register.xlsx](registers/project-management/WS14_Open_Items_and_Qualification_Register.xlsx)
- [registers/project-management/WS14_Source_Inventory.xlsx](registers/project-management/WS14_Source_Inventory.xlsx)
- [registers/tolerance/WS04_Dimensional_Stackup_Registers.xlsx](registers/tolerance/WS04_Dimensional_Stackup_Registers.xlsx)
- [registers/tolerance/WS05_WorstCase_Model_Registers.xlsx](registers/tolerance/WS05_WorstCase_Model_Registers.xlsx)
- [registers/tolerance/WS06_Statistical_Distribution_Registers.xlsx](registers/tolerance/WS06_Statistical_Distribution_Registers.xlsx)
- [registers/tolerance/WS07_Monte_Carlo_Results.xlsx](registers/tolerance/WS07_Monte_Carlo_Results.xlsx)
- [registers/tolerance/WS09_Functional_Tolerance_Allocation.xlsx](registers/tolerance/WS09_Functional_Tolerance_Allocation.xlsx)
- [registers/tolerance/WS10_Process_Capability_Registers.xlsx](registers/tolerance/WS10_Process_Capability_Registers.xlsx)
- [registers/tolerance/WS15_Analysis.xlsx](registers/tolerance/WS15_Analysis.xlsx)
- [registers/verification/WS14_Evidence_and_Verification_Register.xlsx](registers/verification/WS14_Evidence_and_Verification_Register.xlsx)

</details>

<details>
<summary>Calculations and simulation outputs · 60</summary>

- [analysis/design-improvement/alternatives.csv](analysis/design-improvement/alternatives.csv)
- [analysis/design-improvement/b3_summary.csv](analysis/design-improvement/b3_summary.csv)
- [analysis/design-improvement/decision.csv](analysis/design-improvement/decision.csv)
- [analysis/design-improvement/enclosure.json](analysis/design-improvement/enclosure.json)
- [analysis/design-improvement/partition.csv](analysis/design-improvement/partition.csv)
- [analysis/design-improvement/prior_unresolved.csv](analysis/design-improvement/prior_unresolved.csv)
- [analysis/design-improvement/profile_sensitivity.csv](analysis/design-improvement/profile_sensitivity.csv)
- [analysis/design-improvement/reachable_x_case.csv](analysis/design-improvement/reachable_x_case.csv)
- [analysis/design-improvement/selection.json](analysis/design-improvement/selection.json)
- [analysis/design-improvement/stations.csv](analysis/design-improvement/stations.csv)
- [analysis/design-improvement/transfer.csv](analysis/design-improvement/transfer.csv)
- [analysis/gap-flush/extractions.csv](analysis/gap-flush/extractions.csv)
- [analysis/gap-flush/rebuilt_reported.csv](analysis/gap-flush/rebuilt_reported.csv)
- [analysis/gap-flush/statistics_mm.csv](analysis/gap-flush/statistics_mm.csv)
- [analysis/monte-carlo/WS07/summary.csv](analysis/monte-carlo/WS07/summary.csv)
- [analysis/monte-carlo/WS08/summary.csv](analysis/monte-carlo/WS08/summary.csv)
- [analysis/monte-carlo/sensitivity.csv](analysis/monte-carlo/sensitivity.csv)
- [analysis/monte-carlo/stages.csv](analysis/monte-carlo/stages.csv)
- [analysis/process-capability/B3_functional_data_architecture.csv](analysis/process-capability/B3_functional_data_architecture.csv)
- [analysis/process-capability/MSA_plan.csv](analysis/process-capability/MSA_plan.csv)
- [analysis/process-capability/PFMEA_linkage.csv](analysis/process-capability/PFMEA_linkage.csv)
- [analysis/process-capability/allocation_readiness.csv](analysis/process-capability/allocation_readiness.csv)
- [analysis/process-capability/capability_eligibility.csv](analysis/process-capability/capability_eligibility.csv)
- [analysis/process-capability/characteristic_register.csv](analysis/process-capability/characteristic_register.csv)
- [analysis/process-capability/control_plan.csv](analysis/process-capability/control_plan.csv)
- [analysis/process-capability/data_validation.csv](analysis/process-capability/data_validation.csv)
- [analysis/process-capability/decision_log.csv](analysis/process-capability/decision_log.csv)
- [analysis/process-capability/distribution_diagnostics.csv](analysis/process-capability/distribution_diagnostics.csv)
- [analysis/process-capability/evidence_classes.csv](analysis/process-capability/evidence_classes.csv)
- [analysis/process-capability/executive_summary.csv](analysis/process-capability/executive_summary.csv)
- [analysis/process-capability/manufacturing_readiness_matrix.csv](analysis/process-capability/manufacturing_readiness_matrix.csv)
- [analysis/process-capability/open_evidence_register.csv](analysis/process-capability/open_evidence_register.csv)
- [analysis/process-capability/paired_analysis.csv](analysis/process-capability/paired_analysis.csv)
- [analysis/process-capability/sampling_plan.csv](analysis/process-capability/sampling_plan.csv)
- [analysis/root-cause/CMM_verification_plan.csv](analysis/root-cause/CMM_verification_plan.csv)
- [analysis/root-cause/GDT_control_proposals.csv](analysis/root-cause/GDT_control_proposals.csv)
- [analysis/root-cause/MSA_plan.csv](analysis/root-cause/MSA_plan.csv)
- [analysis/root-cause/allocation_feature_detail.csv](analysis/root-cause/allocation_feature_detail.csv)
- [analysis/root-cause/corner_witnesses.csv](analysis/root-cause/corner_witnesses.csv)
- [analysis/root-cause/datum_review.csv](analysis/root-cause/datum_review.csv)
- [analysis/root-cause/derived_budget_limits.csv](analysis/root-cause/derived_budget_limits.csv)
- [analysis/root-cause/design_authority_decisions.csv](analysis/root-cause/design_authority_decisions.csv)
- [analysis/root-cause/manufacturing_strategy_comparison.csv](analysis/root-cause/manufacturing_strategy_comparison.csv)
- [analysis/root-cause/measurement_uncertainty_budget.csv](analysis/root-cause/measurement_uncertainty_budget.csv)
- [analysis/root-cause/open_evidence.csv](analysis/root-cause/open_evidence.csv)
- [analysis/root-cause/relative_location_budget.csv](analysis/root-cause/relative_location_budget.csv)
- [analysis/root-cause/robust_allocation_scenarios.csv](analysis/root-cause/robust_allocation_scenarios.csv)
- [analysis/root-cause/root_cause_matrix.csv](analysis/root-cause/root_cause_matrix.csv)
- [analysis/root-cause/standard_review.csv](analysis/root-cause/standard_review.csv)
- [analysis/root-cause/statistical_comparison.csv](analysis/root-cause/statistical_comparison.csv)
- [analysis/root-cause/synthetic_dependence_basis.csv](analysis/root-cause/synthetic_dependence_basis.csv)
- [analysis/root-cause/tolerance_allocation_options.csv](analysis/root-cause/tolerance_allocation_options.csv)
- [analysis/root-cause/uniform_budget.json](analysis/root-cause/uniform_budget.json)
- [analysis/root-cause/unresolved_110_analysis.csv](analysis/root-cause/unresolved_110_analysis.csv)
- [analysis/statistical/Anchor_moments.csv](analysis/statistical/Anchor_moments.csv)
- [analysis/statistical/scenario.json](analysis/statistical/scenario.json)
- [analysis/tolerance-stack-up/flush_weights.csv](analysis/tolerance-stack-up/flush_weights.csv)
- [analysis/worst-case/WS05_Common_Pose_Results.csv](analysis/worst-case/WS05_Common_Pose_Results.csv)
- [analysis/worst-case/b3_pair.json](analysis/worst-case/b3_pair.json)
- [analysis/worst-case/ws05_results.json](analysis/worst-case/ws05_results.json)

</details>

<details>
<summary>CAD assemblies, parts and inspections · 22</summary>

- [cad/README.md](cad/README.md)
- [cad/assemblies/E/WS13_E_Assembly.step](cad/assemblies/E/WS13_E_Assembly.step)
- [cad/assemblies/E/configuration.json](cad/assemblies/E/configuration.json)
- [cad/assemblies/Round/WS13_Round_Assembly.step](cad/assemblies/Round/WS13_Round_Assembly.step)
- [cad/assemblies/Round/configuration.json](cad/assemblies/Round/configuration.json)
- [cad/cad-documentation/WS13_NX_Manual_Verification.md](cad/cad-documentation/WS13_NX_Manual_Verification.md)
- [cad/cad-documentation/checks.json](cad/cad-documentation/checks.json)
- [cad/cad-documentation/parameters.json](cad/cad-documentation/parameters.json)
- [cad/components/E/B-1.step](cad/components/E/B-1.step)
- [cad/components/E/B-2.step](cad/components/E/B-2.step)
- [cad/components/E/B-3.step](cad/components/E/B-3.step)
- [cad/components/E/C-P1.step](cad/components/E/C-P1.step)
- [cad/components/E/C-P2.step](cad/components/E/C-P2.step)
- [cad/components/E/C-RL.step](cad/components/E/C-RL.step)
- [cad/components/E/C-RR.step](cad/components/E/C-RR.step)
- [cad/components/E/C-XM-F.step](cad/components/E/C-XM-F.step)
- [cad/components/E/C-XM-R.step](cad/components/E/C-XM-R.step)
- [cad/components/E/T-TR.step](cad/components/E/T-TR.step)
- [cad/components/Round/T-TR.step](cad/components/Round/T-TR.step)
- [cad/neutral-exports/WS11_EV_Battery_Mounting_Assembly.step](cad/neutral-exports/WS11_EV_Battery_Mounting_Assembly.step)
- [cad/stl/WS13_E_Assembly.stl](cad/stl/WS13_E_Assembly.stl)
- [cad/stl/WS13_Round_Assembly.stl](cad/stl/WS13_Round_Assembly.stl)

</details>

<details>
<summary>Inputs, trials and templates · 13</summary>

- [data/data-dictionary/README.md](data/data-dictionary/README.md)
- [data/data-dictionary/input_dictionary.csv](data/data-dictionary/input_dictionary.csv)
- [data/derived/station_projection.csv](data/derived/station_projection.csv)
- [data/synthetic/DTE01_Primitive_Schedule.csv](data/synthetic/DTE01_Primitive_Schedule.csv)
- [data/synthetic/STS_Parameter_Schedule.csv](data/synthetic/STS_Parameter_Schedule.csv)
- [data/synthetic/classification_transitions.csv](data/synthetic/classification_transitions.csv)
- [data/synthetic/trials.csv](data/synthetic/trials.csv)
- [data/templates/MSA_collection_template.csv](data/templates/MSA_collection_template.csv)
- [data/templates/approval_template.json](data/templates/approval_template.json)
- [data/templates/operator_template.csv](data/templates/operator_template.csv)
- [data/templates/paired_B3_measurement_template.csv](data/templates/paired_B3_measurement_template.csv)
- [data/templates/process_metadata_template.csv](data/templates/process_metadata_template.csv)
- [data/templates/production_measurement_template.csv](data/templates/production_measurement_template.csv)

</details>

<details>
<summary>Source and visualization generators · 39</summary>

- [src/README.md](src/README.md)
- [src/analysis/WS01/ws01_nominal_check.py](src/analysis/WS01/ws01_nominal_check.py)
- [src/analysis/WS05/ws05_analysis.py](src/analysis/WS05/ws05_analysis.py)
- [src/analysis/WS06/WS06_Statistical_Model.py](src/analysis/WS06/WS06_Statistical_Model.py)
- [src/analysis/WS07/WS07_Diagnostics.py](src/analysis/WS07/WS07_Diagnostics.py)
- [src/analysis/WS07/WS07_Monte_Carlo.py](src/analysis/WS07/WS07_Monte_Carlo.py)
- [src/analysis/WS08/WS08_Analysis.py](src/analysis/WS08/WS08_Analysis.py)
- [src/analysis/WS08/WS08_B3_Refinement.py](src/analysis/WS08/WS08_B3_Refinement.py)
- [src/analysis/WS08/WS08_Interval_Bounds.py](src/analysis/WS08/WS08_Interval_Bounds.py)
- [src/analysis/WS09/WS09_Budget.py](src/analysis/WS09/WS09_Budget.py)
- [src/analysis/WS09/WS09_Engineering_Registers.py](src/analysis/WS09/WS09_Engineering_Registers.py)
- [src/analysis/WS09/WS09_Functional_Allocation.py](src/analysis/WS09/WS09_Functional_Allocation.py)
- [src/analysis/WS10/WS10_Process_Capability.py](src/analysis/WS10/WS10_Process_Capability.py)
- [src/geometry/WS11/assembly.py](src/geometry/WS11/assembly.py)
- [src/geometry/WS11/battery_tray.py](src/geometry/WS11/battery_tray.py)
- [src/geometry/WS11/bolt_interfaces.py](src/geometry/WS11/bolt_interfaces.py)
- [src/geometry/WS11/cradle.py](src/geometry/WS11/cradle.py)
- [src/geometry/WS11/entry_check.py](src/geometry/WS11/entry_check.py)
- [src/geometry/WS11/fasteners.py](src/geometry/WS11/fasteners.py)
- [src/geometry/WS11/geometry_checks.py](src/geometry/WS11/geometry_checks.py)
- [src/geometry/WS11/geometry_parameters.py](src/geometry/WS11/geometry_parameters.py)
- [src/geometry/WS11/locators.py](src/geometry/WS11/locators.py)
- [src/geometry/WS11/step_exchange.py](src/geometry/WS11/step_exchange.py)
- [src/geometry/WS12/WS12_Complete_Analysis.py](src/geometry/WS12/WS12_Complete_Analysis.py)
- [src/models/WS13/WS13_Decision.py](src/models/WS13/WS13_Decision.py)
- [src/models/WS13/WS13_Geometry_Verification.py](src/models/WS13/WS13_Geometry_Verification.py)
- [src/models/WS13/WS13_Model.py](src/models/WS13/WS13_Model.py)
- [src/models/WS13/WS13_Parametric_CAD_Generator.py](src/models/WS13/WS13_Parametric_CAD_Generator.py)
- [src/models/WS13/WS13_Statistical_Comparison.py](src/models/WS13/WS13_Statistical_Comparison.py)
- [src/models/WS13/protocol.py](src/models/WS13/protocol.py)
- [src/models/WS13/robustness.py](src/models/WS13/robustness.py)
- [src/utilities/verify_numbers.py](src/utilities/verify_numbers.py)
- [src/visualization/controls.js](src/visualization/controls.js)
- [src/visualization/frames.js](src/visualization/frames.js)
- [src/visualization/graphs.py](src/visualization/graphs.py)
- [src/visualization/mesh.py](src/visualization/mesh.py)
- [src/visualization/plates.py](src/visualization/plates.py)
- [src/visualization/renderer.js](src/visualization/renderer.js)
- [src/visualization/viewer.template](src/visualization/viewer.template)

</details>

<details>
<summary>Verification and regression programs · 23</summary>

- [tests/regression/check_bounds.py](tests/regression/check_bounds.py)
- [tests/regression/check_population.py](tests/regression/check_population.py)
- [tests/regression/test_regression.py](tests/regression/test_regression.py)
- [tests/regression/test_ws12.py](tests/regression/test_ws12.py)
- [tests/verification/WS02/verify_ws02.py](tests/verification/WS02/verify_ws02.py)
- [tests/verification/WS03/verify_ws03.py](tests/verification/WS03/verify_ws03.py)
- [tests/verification/WS04/verify_ws04.py](tests/verification/WS04/verify_ws04.py)
- [tests/verification/WS05/verify_ws05.py](tests/verification/WS05/verify_ws05.py)
- [tests/verification/WS06/verify_ws06.py](tests/verification/WS06/verify_ws06.py)
- [tests/verification/WS07/verify_ws07.py](tests/verification/WS07/verify_ws07.py)
- [tests/verification/WS08/verify_ws08.py](tests/verification/WS08/verify_ws08.py)
- [tests/verification/WS09/check_package.py](tests/verification/WS09/check_package.py)
- [tests/verification/WS09/verify_ws09.py](tests/verification/WS09/verify_ws09.py)
- [tests/verification/WS10/test_safeguards.py](tests/verification/WS10/test_safeguards.py)
- [tests/verification/WS10/verify_ws10.py](tests/verification/WS10/verify_ws10.py)
- [tests/verification/WS12/WS12_Verify_Closure.py](tests/verification/WS12/WS12_Verify_Closure.py)
- [tests/verification/WS13/verify_ws13.py](tests/verification/WS13/verify_ws13.py)
- [tests/verification/WS14/verify_ws14.py](tests/verification/WS14/verify_ws14.py)
- [tests/verification/check.py](tests/verification/check.py)
- [tests/verification/dashboard.cjs](tests/verification/dashboard.cjs)
- [tests/verification/replay.py](tests/verification/replay.py)
- [tests/verification/viewer.js](tests/verification/viewer.js)
- [tests/verification/ws16.py](tests/verification/ws16.py)

</details>

<details>
<summary>Figures and interactive pages · 14</summary>

- [visualizations/README.md](visualizations/README.md)
- [visualizations/assembly/dimensions.png](visualizations/assembly/dimensions.png)
- [visualizations/assembly/exploded.png](visualizations/assembly/exploded.png)
- [visualizations/assembly/isometric.png](visualizations/assembly/isometric.png)
- [visualizations/assembly/side.png](visualizations/assembly/side.png)
- [visualizations/datum-architecture/features.png](visualizations/datum-architecture/features.png)
- [visualizations/design-comparison/floors.png](visualizations/design-comparison/floors.png)
- [visualizations/gap-flush/nominals.png](visualizations/gap-flush/nominals.png)
- [visualizations/gap-flush/top.png](visualizations/gap-flush/top.png)
- [visualizations/interactive/WS15_Dashboard.html](visualizations/interactive/WS15_Dashboard.html)
- [visualizations/interactive/assembly.html](visualizations/interactive/assembly.html)
- [visualizations/root-cause/b3.png](visualizations/root-cause/b3.png)
- [visualizations/statistical-analysis/classification.png](visualizations/statistical-analysis/classification.png)
- [visualizations/tolerance-stack-up/weights.png](visualizations/tolerance-stack-up/weights.png)

</details>

<details>
<summary>Motion sequences · 6</summary>

- [animations/README.md](animations/README.md)
- [animations/alternative-e/alternative-e.gif](animations/alternative-e/alternative-e.gif)
- [animations/assembly-exploded/assembly-exploded.gif](animations/assembly-exploded/assembly-exploded.gif)
- [animations/insertion-motion/insertion-motion.gif](animations/insertion-motion/insertion-motion.gif)
- [animations/locator-constraints/locator-constraints.gif](animations/locator-constraints/locator-constraints.gif)
- [animations/tolerance-variation/tolerance-variation.gif](animations/tolerance-variation/tolerance-variation.gif)

</details>

<details>
<summary>Reproducibility archives and digests · 9</summary>

- [archive/README.md](archive/README.md)
- [archive/WS14_Reproducibility.zip](archive/WS14_Reproducibility.zip)
- [archive/WS14_Reproducibility.zip.sha256](archive/WS14_Reproducibility.zip.sha256)
- [archive/WS15_Reproducibility.zip](archive/WS15_Reproducibility.zip)
- [archive/WS15_Reproducibility.zip.sha256](archive/WS15_Reproducibility.zip.sha256)
- [archive/WS15_Rev02_companion.zip](archive/WS15_Rev02_companion.zip)
- [archive/archive-index/technical-archives.csv](archive/archive-index/technical-archives.csv)
- [archive/predecessor-packages/WS13_Reproducibility.zip](archive/predecessor-packages/WS13_Reproducibility.zip)
- [archive/predecessor-packages/WS13_Reproducibility.zip.sha256](archive/predecessor-packages/WS13_Reproducibility.zip.sha256)

</details>

<details>
<summary>Execution receipts, manifests and lineage · 29</summary>

- [verification/README.md](verification/README.md)
- [verification/checksums/SHA256SUMS.txt](verification/checksums/SHA256SUMS.txt)
- [verification/evidence-index/WS13_SHA256SUMS.txt](verification/evidence-index/WS13_SHA256SUMS.txt)
- [verification/evidence-index/WS14_SHA256SUMS.txt](verification/evidence-index/WS14_SHA256SUMS.txt)
- [verification/evidence-index/WS15_SHA256SUMS.txt](verification/evidence-index/WS15_SHA256SUMS.txt)
- [verification/evidence-index/archives.csv](verification/evidence-index/archives.csv)
- [verification/evidence-index/members.csv](verification/evidence-index/members.csv)
- [verification/evidence-index/recovered.csv](verification/evidence-index/recovered.csv)
- [verification/evidence-index/selected-originals.csv](verification/evidence-index/selected-originals.csv)
- [verification/evidence-index/source-to-repository.csv](verification/evidence-index/source-to-repository.csv)
- [verification/reproducibility/WS06/verification.json](verification/reproducibility/WS06/verification.json)
- [verification/reproducibility/WS07/verification.json](verification/reproducibility/WS07/verification.json)
- [verification/reproducibility/WS08/verification.json](verification/reproducibility/WS08/verification.json)
- [verification/reproducibility/WS09/verification.json](verification/reproducibility/WS09/verification.json)
- [verification/reproducibility/WS10/verification.json](verification/reproducibility/WS10/verification.json)
- [verification/reproducibility/WS12_Final_Closure_Verification_Receipt.json](verification/reproducibility/WS12_Final_Closure_Verification_Receipt.json)
- [verification/reproducibility/WS13_Closure_Verification_Receipt.json](verification/reproducibility/WS13_Closure_Verification_Receipt.json)
- [verification/reproducibility/WS14_Closure_Verification_Receipt.json](verification/reproducibility/WS14_Closure_Verification_Receipt.json)
- [verification/reproducibility/WS16_checks.json](verification/reproducibility/WS16_checks.json)
- [verification/reproducibility/portable_full.json](verification/reproducibility/portable_full.json)
- [verification/reproducibility/predecessor_runs.json](verification/reproducibility/predecessor_runs.json)
- [verification/reproducibility/publication-full.json](verification/reproducibility/publication-full.json)
- [verification/reproducibility/reconciliation.json](verification/reproducibility/reconciliation.json)
- [verification/reproducibility/source_audit.json](verification/reproducibility/source_audit.json)
- [verification/reproducibility/ws13_check.json](verification/reproducibility/ws13_check.json)
- [verification/verification-reports/WS13_Source_Audit_Report.docx](verification/verification-reports/WS13_Source_Audit_Report.docx)
- [verification/verification-reports/WS13_Verification_Report.docx](verification/verification-reports/WS13_Verification_Report.docx)
- [verification/verification-reports/WS14_Verification_Report.docx](verification/verification-reports/WS14_Verification_Report.docx)
- [verification/verification-reports/WS14_Verification_Report.pdf](verification/verification-reports/WS14_Verification_Report.pdf)

</details>
