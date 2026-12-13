# WS-04 · One-dimensional stacks

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS04_1D_Stackup_Analysis.docx) · [Supporting record](../../registers/tolerance/WS04_Dimensional_Stackup_Registers.xlsx) · [All workstreams](../README.md)

## Objective

Determine which offsets increase or decrease each local gap and flush.

## Inputs and dependencies

WS-01 nominal dimensions, WS-02 contributors and WS-03 frame conventions.

## Method and result

Linearize the local separation equations. Substitute the support plane at each land. Keep alternative derivative bases separate to avoid double counting.

501 signed entries and 96 symbolic bounds. Differential support errors have more leverage at the front, where the absolute weight sum is 2.4625.

## Verification and replay

The isolated replay invokes the issued WS-04 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Local derivatives and symbolic budgets cannot certify nonlinear contact changes or finite yaw.
