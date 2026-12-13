# WS-12 · Gap and flush

Revision 0.2 · **CLOSED WITH LIMITATIONS** · PARTIAL

[Main report](WS12_Formal_Engineering_Closure_Report.docx) · [Supporting record](../../registers/dimensional/WS12_Final_Measurement_Register.xlsx) · [All workstreams](../README.md)

## Objective

Compare the four lateral separations and four vertical offsets on the model.

## Inputs and dependencies

Issued WS-11 exchange solids plus an operator statement for a separate Windows rebuild.

## Method and result

Compare B-rep line intersections, plane solutions with trim checks and Boolean intersections with finite probes at each station.

The issued model gives 2.000000 mm for each gap and 0.000000 mm for each flush. All three geometric methods agree.

## Verification and replay

The isolated replay invokes the issued WS-12 checks on the preserved inputs. Use the stage result in the replay receipt. Run `python -B tests/verification/replay.py --full` from the repository root after [environment setup](../../docs/methodology/README.md). [Replay receipt](../../verification/reproducibility/publication-full.json)

## Limitations

Windows rebuild evidence remains operator-reported. Independent human selection, Gauge R&R and metrology qualification are open.
