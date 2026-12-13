# WS-05 · Coupled worst case

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS05_Multidimensional_WorstCase_Analysis.docx) · [Supporting record](../../analysis/worst-case/WS05_Common_Pose_Results.csv) · [All workstreams](../README.md)

## Objective

Test the every-pose bolt requirement under a single coherent set of errors.

## Inputs and dependencies

WS-04 chains and the hypothetical DTE-01 schedule of 123 deviations.

## Method and result

Solve three contacts first. Vary the common in-plane pose within guide engagement. Use conservative bounds for certification and feasible witnesses for failure.

At the documented adverse shift the original B3 clearance reaches about 0.140 mm. A favourable pose of that pair has about 0.320 mm.

## Verification and replay

The isolated replay invokes the issued WS-05 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

DTE-01 is hypothetical. One reachable failure settles the universal claim for that vector. The exact global minimum can remain unknown.
