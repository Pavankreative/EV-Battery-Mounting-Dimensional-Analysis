# WS-06 · Statistical model

Revision 0.1 · **COMPLETED** · VERIFIED

[Main report](WS06_Statistical_Tolerance_Architecture.docx) · [Supporting record](../../data/synthetic/STS_Parameter_Schedule.csv) · [All workstreams](../README.md)

## Objective

Specify a reproducible joint distribution for a synthetic study.

## Inputs and dependencies

WS-05 physical vector, WS-02 contributors and WS-04 first derivatives.

## Method and result

Assign 75 truncated normal, 26 bounded uniform and 22 beta marginals. Combine 69 named effects with primitive-specific residuals. Preserve setup sharing within a draw.

123 scalar errors with explicit support, sharing, provenance and mapping. The schedule separates assumed and production parameters.

## Verification and replay

The isolated replay invokes the issued WS-06 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

The assumed joint distribution requires measured, traceable production data before any capability interpretation.
