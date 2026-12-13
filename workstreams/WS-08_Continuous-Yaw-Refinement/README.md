# WS-08 · B3 clearance refinement

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS08_B3_Clearance_Bound_Refinement_Report.docx) · [Supporting record](../../data/synthetic/classification_transitions.csv) · [All workstreams](../README.md)

## Objective

Resolve as many of the initial uncertain classifications as the geometric evidence permits.

## Inputs and dependencies

The original WS-07 classifications and the 2,505 unsettled synthetic pairs.

## Method and result

Bound continuous yaw over lateral slices. At fixed yaw and lateral offset, evaluate feasible longitudinal endpoint candidates for a reachable failure. Retain an open status where the bounds straddle the threshold.

2,289 additional passes and 106 additional failures. Final counts are 9,701 pass, 189 fail and 110 open. The fixed-sample interval is 97.01–98.11%.

## Verification and replay

The package checks archived evidence and reconciles the linked records. The publication check also reads the original classification crosswalk. The complete WS-10 predecessor chain is required for the original full historical jobs. Run `python -B tests/verification/check.py` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Retain the 110 unresolved cases. Reproducing the historical search from raw inputs requires the archived predecessor chain.
