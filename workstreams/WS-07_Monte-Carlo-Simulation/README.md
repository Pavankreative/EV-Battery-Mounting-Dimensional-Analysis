# WS-07 · Monte Carlo

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS07_Monte_Carlo_Assembly_Reliability_Report.docx) · [Supporting record](../../registers/tolerance/WS07_Monte_Carlo_Results.xlsx) · [All workstreams](../README.md)

## Objective

Estimate how much of the synthetic population can be classified by a bounded search.

## Inputs and dependencies

STS-01 sampling rules, sealed nominal geometry, seeded identities and service requirements.

## Method and result

Use seed 20261203 and test all-pose certificates and adverse poses. Keep unresolved intervals distinct from binomial sampling uncertainty. Ten additional sensitivity scenarios bring the historical total to 110,000 trials.

7,412 pass, 83 fail, 2,505 unresolved. The fixed-sample interval is 74.12–99.17%. The separate 95% sampling envelope is 73.25–99.34%.

## Verification and replay

The package checks archived evidence and reconciles the linked records. The publication check also reads the original classification crosswalk. The complete WS-10 predecessor chain is required for the original full historical jobs. Run `python -B tests/verification/check.py` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

These are synthetic draws. Reproducing the historical raw campaign requires the complete predecessor environment.
