# WS-09 · B3 root cause and tolerance allocation

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS09_B3_Root_Cause_and_Functional_Tolerance_Allocation_Report.docx) · [Supporting record](../../registers/tolerance/WS09_Functional_Tolerance_Allocation.xlsx) · [All workstreams](../README.md)

## Objective

Locate the dominant relative error and budget it against the clearance floor.

## Inputs and dependencies

WS-05 common-pose witness and WS-08 matched state, clearance and sensitivity records.

## Method and result

Remove signed local X mismatch in a matched calculation. Compare independent position budgets with a serialized pair restriction under a common transfer allowance.

The median adverse upper estimate improved by 0.094016 mm. A uses two Ø0.062 mm zones with a conditional 0.204614 mm floor. See WS-13 for the geometry alternative.

## Verification and replay

The package checks archived evidence and reconciles the linked records. The publication check also reads the original classification crosswalk. The complete WS-10 predecessor chain is required for the original full historical jobs. Run `python -B tests/verification/check.py` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Geometric attribution is conditional. Source attribution needs paired physical measurements. No allocation has drawing authority.
